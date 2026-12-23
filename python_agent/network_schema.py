"""Network v1 wire contract. Pure standard library, enforced at both ends."""

import math
import re
from datetime import UTC, datetime, timedelta
from ipaddress import ip_address, ip_interface, ip_network
from uuid import UUID

PROTOCOLS = ("tcp", "udp", "icmp", "icmpv6", "other")
FAMILIES = ("ipv4", "ipv6")
NAME = r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,14}"
MAC = r"(?:[0-9a-f]{2}:){5}[0-9a-f]{2}"


def check(condition):
    if not condition:
        raise ValueError("Invalid network observation")


def fields(value, keys):
    check(isinstance(value, dict) and set(value) == set(keys.split()))


def number(value, low=0, high=2**32 - 1):
    check(type(value) is int and low <= value <= high)


def timestamp(value):
    check(
        isinstance(value, str)
        and re.fullmatch(
            r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?(?:Z|\+00:00)",
            value,
        )
    )
    actual = datetime.fromisoformat(value)
    check(actual.tzinfo == UTC and actual <= datetime.now(UTC) + timedelta(minutes=5))
    return actual


def ip(value):
    check(isinstance(value, str) and "%" not in value)
    result = ip_address(value)
    check(str(result) == value)
    return result


def addresses(values, prefix=False):
    check(isinstance(values, list) and len(values) <= 32)
    for value in values:
        if prefix:
            check(
                isinstance(value, str)
                and "%" not in value
                and str(ip_interface(value)) == value
            )
        else:
            ip(value)
    check(values == sorted(set(values)))


def capture(data, observed):
    fields(data, "started ended status dropped flows")
    start, end = timestamp(data["started"]), timestamp(data["ended"])
    check(timedelta(0) < end - start <= timedelta(seconds=60) and end <= observed)
    number(data["dropped"])
    check(data["status"] in ("complete", "incomplete"))
    check(not data["dropped"] or data["status"] == "incomplete")
    check(isinstance(data["flows"], list) and len(data["flows"]) <= 64)
    last = start
    for row in data["flows"]:
        fields(
            row,
            "at direction protocol src dst src_port dst_port length packets bytes duration_ms",
        )
        when = timestamp(row["at"])
        number(row["duration_ms"], 0, 60000)
        check(last <= when <= end - timedelta(milliseconds=row["duration_ms"]))
        last = when
        check(row["direction"] in ("in", "out") and row["protocol"] in PROTOCOLS)
        version = ip(row["src"]).version
        check(ip(row["dst"]).version == version)
        if row["protocol"].startswith("icmp"):
            check(row["protocol"] == ("icmp" if version == 4 else "icmpv6"))
        for key in ("src_port", "dst_port"):
            if row["protocol"] in ("tcp", "udp"):
                number(row[key], 0, 65535)
            else:
                check(row[key] is None)
        number(row["packets"], 1, 10**7)
        number(row["length"], 1, 65535)
        number(row["bytes"], row["length"] + row["packets"] - 1, 65535 * row["packets"])


def lab_target(value):
    target = ip(value)
    check(
        any(
            target in ip_network(block)
            for block in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7")
        )
    )
    return target


def route(data, observed):
    fields(data, "at destination status hops")
    check(timestamp(data["at"]) <= observed)
    target = lab_target(data["destination"])
    check(data["status"] in ("reached", "incomplete", "unavailable"))
    hops = data["hops"]
    check(isinstance(hops, list) and len(hops) <= 8)
    check(bool(hops) == (data["status"] != "unavailable"))
    for n, hop in enumerate(hops, 1):
        fields(hop, "ttl address rtt_ms")
        number(hop["ttl"], n, n)
        rtt = hop["rtt_ms"]
        if hop["address"] is None:
            check(rtt is None)
        else:
            address = ip(hop["address"])
            check(address.version == target.version)
            check(address != target or n == len(hops))
            check(
                rtt is None
                or (
                    type(rtt) in (int, float)
                    and math.isfinite(rtt)
                    and 0 <= rtt <= 1000
                )
            )
    check(
        (data["status"] == "reached")
        == bool(hops and hops[-1]["address"] == str(target))
    )


def validate(data):
    fields(data, "agent_id observation_id source observed name identity capture route")
    for key in ("agent_id", "observation_id"):
        check(isinstance(data[key], str) and str(UUID(data[key])) == data[key])
    check(data["source"] in ("fixture", "linux.network"))
    check(isinstance(data["name"], str) and re.fullmatch(NAME, data["name"]))
    observed = timestamp(data["observed"])
    identity = data["identity"]
    required = "state mac permanent_mac addresses gateways ipv4 ipv6"
    check(isinstance(identity, dict))
    for key in ("ipv4_mode", "ipv6_mode"):
        if key in identity:
            check(identity[key] in ("static", "dhcp", "disabled", "unknown"))
            required += " " + key
    if "scopes" in identity:
        scopes = identity["scopes"]
        check(
            isinstance(scopes, list)
            and len(scopes) == len(identity.get("addresses", []))
        )
        check(
            all(
                s in ("global", "link", "host", "site", "nowhere", "unknown")
                for s in scopes
            )
        )
        required += " scopes"
    if "vpn" in identity:
        vpn = identity["vpn"]
        fields(vpn, "state addresses")
        check(vpn["state"] in ("connected", "disconnected", "unknown"))
        addresses(vpn["addresses"], True)
        check(
            len(vpn["addresses"]) <= 16
            and (vpn["state"] == "connected" or not vpn["addresses"])
        )
        required += " vpn"
    fields(identity, required)
    check(
        identity["state"]
        in (
            "up",
            "down",
            "unknown",
            "dormant",
            "lowerlayerdown",
            "testing",
            "notpresent",
        )
    )
    for key in ("mac", "permanent_mac"):
        value = identity[key]
        check(value is None or (isinstance(value, str) and re.fullmatch(MAC, value)))
    addresses(identity["addresses"], True)
    addresses(identity["gateways"])
    for family in FAMILIES:
        item = identity[family]
        fields(item, "status address checked")
        check(item["status"] in ("disabled", "observed", "error", "unknown"))
        if item["status"] == "observed":
            address = ip(item["address"])
            check(f"ipv{address.version}" == family)
            check(
                data["source"] == "fixture"
                or (address.is_global and not address.is_multicast)
            )
        else:
            check(item["address"] is None)
        if item["status"] in ("disabled", "unknown"):
            check(item["checked"] is None)
        else:
            check(
                timedelta(0)
                <= observed - timestamp(item["checked"])
                <= timedelta(seconds=330)
            )
    if data["capture"] is not None:
        capture(data["capture"], observed)
        local = {ip_interface(value).ip for value in identity["addresses"]}
        for flow in data["capture"]["flows"]:
            check(ip(flow["src" if flow["direction"] == "out" else "dst"]) in local)
    if data["route"] is not None:
        route(data["route"], observed)
    return observed
