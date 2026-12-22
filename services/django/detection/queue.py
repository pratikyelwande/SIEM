import re
from datetime import datetime, timedelta

from .models import ScoreJob, Stream

BGL = re.compile(r"bgl\.([A-Za-z0-9_-]+)\.([A-Za-z0-9_-]+)")
TRANSFORMER = "transformer"
RULE = "auth_failures"
IDENTITY = "identity_change"
FEATURES = "flow5-bgl8-v1"


def enqueue(delivery):
    """Inside the receipt transaction, called once for each new event."""
    doc = delivery.document
    event = doc["event_type"]
    if doc["source"] == "fixture" and BGL.fullmatch(event):
        detector = TRANSFORMER
        limit = 8
    elif event in {"auth.failure", "auth.success"}:
        detector = RULE
        limit = 3
    else:
        return
    stream, _ = Stream.objects.get_or_create(
        agent_id=delivery.agent_id, source=doc["source"], detector=detector
    )
    entry = [str(delivery.event_id), doc["observed_at_utc"]]
    observed = datetime.fromisoformat(entry[1])
    if detector == RULE:
        # A successful login or a timestamp regression starts a fresh series.
        if event == "auth.success" or (
            stream.buffered
            and observed < datetime.fromisoformat(stream.buffered[-1][1])
        ):
            stream.buffered = []
        stream.buffered = [
            row
            for row in stream.buffered
            if observed - datetime.fromisoformat(row[1]) <= timedelta(minutes=5)
        ]
    if event != "auth.success":
        stream.buffered.append(entry)
    if len(stream.buffered) == limit:
        rows = sorted(stream.buffered, key=lambda row: datetime.fromisoformat(row[1]))
        ScoreJob.objects.create(
            stream=stream,
            last=delivery,
            event_ids=[i for i, _ in rows],
            observed=datetime.fromisoformat(rows[-1][1]),
            version="rule-v1" if detector == RULE else "",
            feature_version="auth-v1" if detector == RULE else FEATURES,
        )
        stream.buffered = []
    stream.save(update_fields=["buffered"])
