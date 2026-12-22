"""Fixed, disposable test fixture. No target, command or address arguments.

The Linux child starts inside new user and network namespaces. Before creating
its dummy link it requires a single non-root UID mapping, a different namespace
from its parent, no default route and only loopback. Never adopt a host link.
"""

import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from python_agent.lab_schema import INTERFACE, ORIGINAL, PROPOSED
from python_agent.network import output
from python_agent.network_schema import check


class Simulator:
    def __init__(self):
        self.current = ORIGINAL.copy()

    def read(self):
        return self.current.copy()

    def set_profile(self, profile):
        check(profile in (ORIGINAL, PROPOSED))
        self.current = profile.copy()


def result(error, before=None, observed=None, after=None, elapsed_ms=0):
    return dict(
        before=before,
        observed=observed,
        after=after,
        error=error,
        elapsed_ms=elapsed_ms,
    )


def execute(adapter):
    start = time.monotonic()
    try:
        before = adapter.read()
        check(before == ORIGINAL)
    except Exception:
        return result("preflight")
    observed = after = None
    error = ""
    try:
        adapter.set_profile(PROPOSED)
        observed = adapter.read()
        if observed != PROPOSED:
            observed = observed if observed == ORIGINAL else None
            error = "verification"
    except (Exception, KeyboardInterrupt):
        error = "interrupted"
    finally:
        try:
            adapter.set_profile(ORIGINAL)
            after = adapter.read()
            if after != ORIGINAL:
                after = after if after == PROPOSED else None
                error = "restore"
        except (Exception, KeyboardInterrupt):
            error = "restore"
    return result(
        error,
        before,
        observed,
        after,
        min(60000, round(1000 * (time.monotonic() - start))),
    )


def read_ip(*args):
    return json.loads(output(["/usr/sbin/ip", "-j", *args]))


def ensure_isolated():
    mapping = Path("/proc/self/uid_map").read_text().split()
    check(
        len(mapping) == 3
        and mapping[0] == "0"
        and int(mapping[1]) > 0
        and mapping[2] == "1"
    )
    check(
        os.getppid() > 1
        and os.stat("/proc/self/ns/net").st_ino
        != os.stat(f"/proc/{os.getppid()}/ns/net").st_ino
    )
    for family in ("-4", "-6"):
        check(read_ip(family, "route", "show", "table", "all", "default") == [])


class DisposableLink:
    """This object owns the dummy created in this child. It never accepts a device name."""

    def __init__(self):
        ensure_isolated()
        check({name for _, name in socket.if_nameindex()} == {"lo"})
        output(["/usr/sbin/ip", "link", "add", INTERFACE, "type", "dummy"])
        self.index = socket.if_nametoindex(INTERFACE)
        self.set_profile(ORIGINAL)

    def guard(self):
        ensure_isolated()
        check({name for _, name in socket.if_nameindex()} == {"lo", INTERFACE})
        check(socket.if_nametoindex(INTERFACE) == self.index)
        (link,) = read_ip("-d", "link", "show", "dev", INTERFACE)
        check(link["linkinfo"]["info_kind"] == "dummy" and "master" not in link)

    def read(self):
        self.guard()
        (row,) = read_ip("address", "show", "dev", INTERFACE)
        (addr,) = [a for a in row["addr_info"] if a["family"] == "inet"]
        check("UP" in row["flags"] and not addr.get("dynamic"))
        return dict(
            address=f"{addr['local']}/{addr['prefixlen']}",
            mac=row["address"],
            mode="static",
        )

    def set_profile(self, profile):
        check(profile in (ORIGINAL, PROPOSED))
        self.guard()
        # Only the pinned, newly created dummy can reach these fixed operations.
        output(["/usr/sbin/ip", "link", "set", "dev", INTERFACE, "down"])
        for row in read_ip("-4", "address", "show", "dev", INTERFACE):
            for addr in row["addr_info"]:
                current = f"{addr['local']}/{addr['prefixlen']}"
                check(current in (ORIGINAL["address"], PROPOSED["address"]))
                output(
                    ["/usr/sbin/ip", "-4", "address", "del", current, "dev", INTERFACE]
                )
        output(
            ["/usr/sbin/ip", "link", "set", "dev", INTERFACE, "address", profile["mac"]]
        )
        output(
            [
                "/usr/sbin/ip",
                "-4",
                "address",
                "add",
                profile["address"],
                "dev",
                INTERFACE,
            ]
        )
        output(["/usr/sbin/ip", "link", "set", "dev", INTERFACE, "up"])


def isolated_cycle():
    """No inherited agent credentials, control channel, network or privileged fallback."""
    if os.geteuid() == 0:
        return result("preflight")
    try:
        child = subprocess.run(
            [
                "/usr/bin/unshare",
                "--user",
                "--map-root-user",
                "--net",
                "--",
                sys.executable,
                "-I",
                str(Path(__file__).resolve()),
            ],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env={"LC_ALL": "C"},
            timeout=30,
            check=False,
        )
    except (KeyboardInterrupt, subprocess.TimeoutExpired):
        return result("timeout")
    except OSError:
        return result("preflight")
    if child.returncode != 0:
        # A rejected namespace launch has no measurements. Never retry on the host.
        return result("interrupted")
    try:
        check(len(child.stdout) < 2048)
        return json.loads(child.stdout)
    except (TypeError, ValueError):
        return result("interrupted")


if __name__ == "__main__":
    try:
        check(len(sys.argv) == 1)
        adapter = DisposableLink()
    except Exception:
        print(json.dumps(result("preflight")))
    else:
        print(json.dumps(execute(adapter)))
