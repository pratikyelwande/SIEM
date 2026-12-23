"""Generate transient documentation-only reports for tests. No external input."""


def sample(second=False):
    rows = [
        (22, "open", "ssh"),
        (80, "closed", "http"),
        (443, "open", "http"),
        (8080, "open", "http"),
    ]
    if second:
        rows = [(22, "closed", "ssh"), (80, "open", "http"), (443, "open", "https")]
    entries = "".join(
        f'<port protocol="tcp" portid="{n}"><state state="{s}"/><service name="{label}"/></port>'
        for n, s, label in rows
    )
    return (
        f'<nmaprun scanner="nmap" start="{1735725600 + int(second) * 60}"><host><address addrtype="ipv4" addr="192.0.2.20"/><ports>{entries}</ports></host></nmaprun>'
    ).encode()
