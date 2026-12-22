import json
import time
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from urllib.parse import urlsplit

from .collector import acknowledge, get, pending


class Client:
    def __init__(self, url, token):
        dest = urlsplit(url)
        if (
            not dest.hostname
            or dest.username is not None
            or dest.path not in ("", "/")
            or dest.query
            or dest.fragment
        ):
            raise ValueError("Expected a server origin")
        if dest.scheme == "https":
            self.connection = HTTPSConnection
        elif dest.scheme == "http" and dest.hostname in {"127.0.0.1", "::1"}:
            self.connection = HTTPConnection
        else:
            raise ValueError("HTTPS required outside loopback")
        self.dest = dest
        self.token = token

    def post(self, path, data):
        payload = json.dumps(data).encode()
        if len(payload) > 262144:
            raise ValueError("Batch too large")
        for attempt in range(3):
            connection = self.connection(self.dest.hostname, self.dest.port, timeout=8)
            try:
                connection.request(
                    "POST",
                    "/api/v1/" + path,
                    payload,
                    {
                        "Content-Type": "application/json",
                        "Authorization": "Bearer " + self.token,
                    },
                )
                response = connection.getresponse()
                if response.status in (200, 202):
                    return json.loads(response.read(4096))
                if response.status < 500 and response.status != 429:
                    raise ValueError(f"Agent request rejected ({response.status})")
            except (OSError, HTTPException):
                pass
            finally:
                connection.close()
            if attempt < 2:
                time.sleep(2**attempt)
        raise ConnectionError("Service unavailable")


def sync(db, client):
    identity = get(db, "id")
    reply = client.post(f"agents/{identity}/heartbeat/", {})
    if not isinstance(reply, dict) or reply.get("agent_id") != identity:
        raise ValueError("Heartbeat not confirmed")
    sent = 0
    for _ in range(10):
        events = pending(db)
        if not events:
            break
        result = client.post("events/batch/", {"agent_id": identity, "events": events})
        acknowledge(db, events, result)
        sent += len(events)
    return sent
