"""One-shot read-only inventory and opt-in import of lab metadata."""

import argparse
import json
import os
import re
import selectors
import socket
import sqlite3
import stat
import subprocess
import sys
import time
from datetime import UTC, datetime, timedelta
from ipaddress import ip_interface
from pathlib import Path
from uuid import UUID, uuid4

from .collector import get, open_state, put
from .network_schema import (
    FAMILIES,
    MAC,
    NAME,
    check,
    fields,
    ip,
    lab_target,
    route,
    timestamp,
    validate,
)
from .transport import Client


def now():
    return datetime.now(UTC)


def read_json(path, private=False):
    with os.fdopen(
        os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb"
    ) as file:
        info = os.fstat(file.fileno())
        check(stat.S_ISREG(info.st_mode))
        if private:
            check(info.st_uid == os.getuid() and not info.st_mode & 0o077)
        data = file.read(131073)
        check(len(data) <= 131072)
        return json.loads(data)


def output(argv, limit=65536):
    """Bound both runtime and stdout, including a malformed or stalled producer."""
    deadline = time.monotonic() + 4
    with (
        subprocess.Popen(
            argv,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env={"LC_ALL": "C"},
            shell=False,
        ) as proc,
        selectors.DefaultSelector() as poll,
    ):
        try:
            poll.register(proc.stdout, selectors.EVENT_READ)
            data = bytearray()
            while True:
                if not poll.select(deadline - time.monotonic()):
                    raise TimeoutError
                chunk = os.read(proc.stdout.fileno(), limit + 1 - len(data))
                if not chunk:
                    break
                data.extend(chunk)
                check(len(data) <= limit)
            check(proc.wait(timeout=deadline - time.monotonic()) == 0)
            return data.decode("ascii")
        finally:
            if proc.poll() is None:
                proc.kill()


def profile_modes(name):
    """Read only the active NetworkManager profile method. Never infer from an address."""
    check(re.fullmatch(NAME, name))
    try:
        ref = output(
            ["/usr/bin/nmcli", "-g", "GENERAL.CON-UUID", "device", "show", name], 128
        ).strip()
        profile = str(UUID(ref))
        method = output(
            [
                "/usr/bin/nmcli",
                "-g",
                "ipv4.method,ipv6.method",
                "connection",
                "show",
                "uuid",
                profile,
            ],
            64,
        ).strip()
        v4, _, v6 = method.partition("\n")
        # IPv6 auto can use SLAAC and is insufficient evidence of DHCP.
        modes = {"manual": "static", "disabled": "disabled"}
        return {**modes, "auto": "dhcp"}.get(v4, "unknown"), {
            **modes,
            "dhcp": "dhcp",
        }.get(v6, "unknown")
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return "unknown", "unknown"


def ipv4_mode(name):
    return profile_modes(name)[0]


def openvpn_status(profile, lan):
    """Inspect only a locally selected NetworkManager OpenVPN profile."""

    def read(field):
        return output(
            [
                "/usr/bin/nmcli",
                "--escape",
                "no",
                "-g",
                field,
                "connection",
                "show",
                "uuid",
                str(UUID(str(profile))),
            ],
            2048,
        ).strip()

    try:
        if read("vpn.service-type") != "org.freedesktop.NetworkManager.openvpn":
            return {"state": "unknown", "addresses": []}
        state = read("GENERAL.STATE")
        if state in ("", "--", "deactivated"):
            return {"state": "disconnected", "addresses": []}
        if state != "activated":
            return {"state": "unknown", "addresses": []}
        lan_ips = {ip_interface(v).ip for v in lan}
        assigned = []
        for field in ("IP4.ADDRESS", "IP6.ADDRESS"):
            for value in read(field).splitlines():
                if not value or value == "--":
                    continue
                address = ip_interface(value)
                if address.ip not in lan_ips:
                    assigned.append(str(address))
        check(len(assigned) <= 16)
        return {"state": "connected", "addresses": sorted(set(assigned))}
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return {"state": "unknown", "addresses": []}


def inventory(name):
    check(re.fullmatch(NAME, name))

    def query(*words):
        return json.loads(output(["/usr/sbin/ip", "-j", *words, "dev", name]))

    (link,) = query("address", "show")
    check(link["ifname"] == name)

    def mac(key):
        value = link.get(key, "")
        return (
            value if re.fullmatch(MAC, value) and value != "00:00:00:00:00:00" else None
        )

    addresses = {
        str(ip_interface(f"{row['local']}/{row['prefixlen']}")): row.get(
            "scope", "unknown"
        )
        for row in link["addr_info"]
        if row["family"] in ("inet", "inet6")
    }
    gateways = {
        str(ip(row["gateway"]))
        for family in ("-4", "-6")
        for row in query(family, "route", "show", "default")
        if row.get("gateway")
    }
    v4, v6 = profile_modes(name)
    return dict(
        state=link.get("operstate", "UNKNOWN").lower(),
        ipv4_mode=v4,
        ipv6_mode=v6,
        scopes=[
            addresses[x]
            if addresses[x] in ("global", "link", "host", "site", "nowhere")
            else "unknown"
            for x in sorted(addresses)
        ],
        mac=mac("address"),
        permanent_mac=mac("permaddr"),
        addresses=sorted(addresses),
        gateways=sorted(gateways),
    )


def egress(db, name, family, consent):
    if not consent:
        return dict(status="disabled", checked=None, address=None)
    key = f"egress:{name}:{family}"
    cached = get(db, key)
    if cached:
        item = json.loads(cached)
        if timedelta(0) <= now() - timestamp(item["checked"]) < timedelta(minutes=5):
            return item
    host = {"ipv4": "api.ipify.org", "ipv6": "api6.ipify.org"}[family]
    item = dict(status="error", checked=now().isoformat(), address=None)
    try:
        value = output(
            [
                "/usr/bin/curl",
                "-q",
                "--fail",
                "--silent",
                "--max-time",
                "3",
                "--interface",
                "if!" + name,
                "--" + family,
                "https://" + host,
            ],
            64,
        ).strip()
        address = ip(value)
        check(
            f"ipv{address.version}" == family
            and address.is_global
            and not address.is_multicast
        )
        item.update(status="observed", address=value)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        pass
    with db:
        put(db, key, json.dumps(item))
    return item


def approved_export(directory, name, path):
    """Consume only fresh, explicitly authorized measurements. No probe or packet socket."""
    policy = read_json(directory / "network-policy.json", True)
    fields(policy, "interface allow_flows route_destination")
    check(policy["interface"] == name)
    data = read_json(path, True)
    fields(data, "interface capture route")
    check(
        data.pop("interface") == name
        and (data["capture"] is not None or data["route"] is not None)
    )
    if data["capture"] is not None:
        check(policy["allow_flows"] is True)
        check(
            timedelta(0)
            <= now() - timestamp(data["capture"]["ended"])
            <= timedelta(seconds=60)
        )
    if data["route"] is not None:
        check(policy["route_destination"] == data["route"]["destination"])
        check(
            timedelta(0)
            <= now() - timestamp(data["route"]["at"])
            <= timedelta(seconds=60)
        )
    return data


def reserve_lab_run(db):
    # Reserve before requesting a measurement, including on failures and timeouts.
    with db:
        db.execute("BEGIN IMMEDIATE")
        last = get(db, "network.last_export")
        check(not last or now() - timestamp(last) >= timedelta(minutes=1))
        put(db, "network.last_export", now().isoformat())


def request_route(db, directory, name):
    """Request one observation through a site-owned local adapter only."""
    policy = read_json(directory / "network-policy.json", True)
    fields(policy, "interface allow_flows route_destination")
    check(policy["interface"] == name)
    target = str(lab_target(policy["route_destination"]))
    reserve_lab_run(db)
    request = dict(interface=name, destination=target, max_hops=8, timeout_ms=1000)
    started = now()
    deadline = time.monotonic() + 10
    path = directory / "lab-route.sock"
    try:
        info = path.lstat()
        check(
            stat.S_ISSOCK(info.st_mode)
            and info.st_uid == os.getuid()
            and not info.st_mode & 0o077
        )
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as local:
            local.settimeout(1)
            local.connect(str(path))
            local.sendall(json.dumps(request).encode() + b"\n")
            data = bytearray()
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError
                local.settimeout(remaining)
                chunk = local.recv(8193 - len(data))
                if not chunk:
                    break
                data.extend(chunk)
                check(len(data) <= 8192)
    except OSError:
        return dict(
            at=now().isoformat(), destination=target, status="unavailable", hops=[]
        )
    result = json.loads(data)
    route(result, now())
    check(
        result["destination"] == target
        and timestamp(result["at"]) >= started - timedelta(seconds=1)
    )
    return result


def prepare(db, args, *, observation_id=None):
    if args.fixture:
        data = read_json(args.fixture)
        check(
            isinstance(data, dict)
            and data.get("source") == "fixture"
            and "agent_id" not in data
        )
    else:
        name = args.interface
        identity = inventory(name)
        if getattr(args, "openvpn_profile", None):
            identity["vpn"] = openvpn_status(
                args.openvpn_profile, identity["addresses"]
            )
        extras = dict(capture=None, route=None)
        if args.lab_export:
            extras = approved_export(args.state, name, args.lab_export)
            reserve_lab_run(db)
        elif args.lab_route:
            extras["route"] = request_route(db, args.state, name)
        for family in FAMILIES:
            identity[family] = egress(db, name, family, args.public_egress)
        data = dict(
            name=name,
            identity=identity,
            source="linux.network",
            observation_id=str(observation_id or uuid4()),
            observed=now().isoformat(),
            **extras,
        )
    data["agent_id"] = get(db, "id")
    validate(data)
    body = json.dumps(data)
    check(len(body) <= 262144)
    with db:
        db.execute("BEGIN IMMEDIATE")
        check(not get(db, "network.pending"))
        put(db, "network.pending", body)


def flush(db, client):
    body = get(db, "network.pending")
    if not body:
        return False
    data = json.loads(body)
    validate(data)
    reply = client.post("network/observations/", data)
    check(
        isinstance(reply, dict)
        and reply.get("observation_id") == data["observation_id"]
        and type(reply.get("duplicate")) is bool
    )
    with db:
        db.execute(
            "DELETE FROM settings WHERE key='network.pending' AND value=?", (body,)
        )
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--state", type=Path, default=Path.home() / ".local/state/siem-agent"
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--fixture", type=Path)
    source.add_argument("--interface")
    source.add_argument("--flush", action="store_true")
    parser.add_argument(
        "--public-egress",
        action="store_true",
        help="Consent to HTTPS queries to api.ipify.org and api6.ipify.org",
    )
    parser.add_argument(
        "--openvpn-profile",
        type=UUID,
        help="Read-only status of this approved NetworkManager OpenVPN UUID",
    )
    lab = parser.add_mutually_exclusive_group()
    lab.add_argument(
        "--lab-route",
        action="store_true",
        help="Request one observation from the approved local lab adapter",
    )
    lab.add_argument(
        "--lab-export",
        type=Path,
        help="Fresh metadata from an approved local collector",
    )
    args = parser.parse_args()
    if not args.interface and (
        args.openvpn_profile or args.public_egress or args.lab_export or args.lab_route
    ):
        parser.error("Live options require --interface")
    os.umask(0o077)
    db = open_state(args.state)
    check(get(db, "token"))
    client = Client(get(db, "origin"), get(db, "token"))
    if not args.flush:
        if get(db, "network.pending"):
            sys.exit("A network report is pending. Retry with --flush first.")
        prepare(db, args)
    print(
        "Network observation acknowledged."
        if flush(db, client)
        else "No pending report."
    )


if __name__ == "__main__":
    try:
        main()
    except (
        ValueError,
        OSError,
        KeyError,
        TypeError,
        OverflowError,
        RecursionError,
        sqlite3.Error,
        subprocess.TimeoutExpired,
    ):
        sys.exit(
            "Check enrollment, interface, lab policy, input and connectivity. Pending report retained if queued."
        )
