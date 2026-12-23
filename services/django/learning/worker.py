"""Single durable worker. The database owns the queue and immutable release history."""

import fcntl
import json
import os
import subprocess
import tempfile
import time
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path

from accounts.models import Audit
from django.db import connection, transaction
from django.utils import timezone

from ml.triage import (
    MAX_FILE,
    POLICY,
    Skip,
    decision,
    digest,
    drift,
    encode,
    load,
    partition,
    require,
    root,
    snapshot,
    store,
)

from .data import collect
from .models import (
    DatasetSnapshot,
    DriftReport,
    EvaluationResult,
    ModelVersion,
    Policy,
    TrainingRun,
)

LIMIT = 3
LOCK = 9184031
BASE = Path(__file__).resolve().parents[3]


def audit(policy, action, target, actor=None):
    Audit.objects.create(
        workspace_id=policy.workspace_id,
        action="training." + action,
        target=str(target),
        actor=actor,
    )


def enqueue(policy, actor=None):
    """Caller holds the policy row lock."""
    if (
        not policy.enabled
        or policy.runs.filter(status__in=["queued", "running"]).exists()
    ):
        return None
    row = TrainingRun.objects.create(
        policy=policy, requester=actor, config=POLICY, generation=policy.generation
    )
    audit(policy, "queued" if actor else "scheduled", row.pk, actor)
    return row


def close(row, status, reason=""):
    row.status = status
    row.finished = timezone.now()
    row.reason = reason
    row.save(update_fields=["status", "finished", "reason"])
    audit(row.policy, status, row.pk)


@contextmanager
def exclusive():
    # Inherit the lock in the child so an orphaned trainer cannot overlap recovery.
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_try_advisory_lock(%s)", [LOCK])
        if not cursor.fetchone()[0]:
            raise BlockingIOError
    try:
        with os.fdopen(
            os.open(root() / ".worker", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600),
            "r+",
        ) as f:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            yield f.fileno()
    finally:
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_unlock(%s)", [LOCK])


@transaction.atomic
def claim():
    now = timezone.now()
    for policy in (
        Policy.objects.select_for_update()
        .filter(enabled=True, hours__gt=0, due__lte=now)
        .order_by("due")[:32]
    ):
        enqueue(policy)
        policy.due = now + timedelta(hours=policy.hours)
        policy.save(update_fields=["due"])
    # No other worker exists under both locks. Recover abandoned running jobs first.
    job = (
        TrainingRun.objects.filter(status__in=["queued", "running"])
        .order_by("-status", "created")
        .first()
    )
    if not job:
        return None
    policy = Policy.objects.select_for_update().get(pk=job.policy_id)
    job = TrainingRun.objects.select_for_update().get(pk=job.pk)
    if job.cancelled or not policy.enabled:
        close(job, "cancelled", "Cancelled before training")
    elif job.attempts >= LIMIT:
        close(job, "failed", "Restart limit reached")
    elif job.config != POLICY:
        close(job, "failed", "Policy changed. Queue a fresh evaluation")
    else:
        if job.status == "running":
            audit(policy, "recovered", job.pk)
        job.status = "running"
        job.attempts += 1
        job.generation = policy.generation
        job.started = now
        job.reason = ""
        job.save()
        audit(policy, "started", job.pk)
    return job


def prepare(job):
    policy = job.policy
    source, rows, excluded = collect(policy.workspace_id, policy.family)
    report = dict(
        **drift(rows),
        eligible=len(rows),
        excluded=excluded,
        fresh=sum(r["at"] > policy.cutoff for r in rows),
    )
    DriftReport.objects.update_or_create(run=job, defaults={"report": report})
    parts = partition(
        rows,
        policy.family,
        policy.frozen,
        policy.cutoff,
        separate_hosts=source == "local",
    )
    data = snapshot(policy.workspace_id, source, policy.family, parts)
    key = digest(data)
    if job.snapshot_id and key != job.snapshot_id:
        raise Skip("Reviews changed during recovery. Queue a fresh run")
    if TrainingRun.objects.filter(snapshot_id=key, status="completed").exists():
        raise Skip("This snapshot and configuration have already been evaluated")
    store(data)
    with transaction.atomic():
        job.snapshot, _ = DatasetSnapshot.objects.get_or_create(
            digest=key, defaults=dict(policy=policy, manifest=data["manifest"])
        )
        job.save(update_fields=["snapshot"])
    return data


class Cancelled(Exception):
    pass


def execute(job, data, fd):
    previous = load(job.policy.champion_id) if job.policy.champion_id else None
    executable = Path(os.environ["SIEM_TRAINING_PYTHON"])
    require(executable.is_absolute())
    env = dict(
        PYTHONHASHSEED=str(POLICY["seed"]),
        OPENBLAS_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        NUMEXPR_NUM_THREADS="1",
        CUDA_VISIBLE_DEVICES="",
        LC_ALL="C.UTF-8",
    )
    start = time.monotonic()
    with tempfile.TemporaryFile() as incoming, tempfile.TemporaryFile() as outgoing:
        incoming.write(encode(dict(snapshot=data, champion=previous)))
        incoming.seek(0)
        with subprocess.Popen(
            [str(executable), "-m", "ml.continuous"],
            cwd=BASE,
            env=env,
            stdin=incoming,
            stdout=outgoing,
            stderr=subprocess.DEVNULL,
            pass_fds=(fd,),
        ) as proc:
            try:
                while proc.poll() is None:
                    if time.monotonic() - start > POLICY["seconds"]:
                        raise TimeoutError
                    if TrainingRun.objects.filter(pk=job.pk, cancelled=True).exists():
                        raise Cancelled
                    try:
                        if (
                            int(Path(f"/proc/{proc.pid}/statm").read_text().split()[1])
                            * os.sysconf("SC_PAGE_SIZE")
                            > POLICY["max_rss_mb"] * 1024**2
                        ):
                            raise MemoryError
                    except FileNotFoundError:
                        pass
                    try:
                        proc.wait(timeout=0.5)
                    except subprocess.TimeoutExpired:
                        continue
            finally:
                if proc.poll() is None:
                    proc.kill()
        require(proc.returncode == 0 and outgoing.tell() <= MAX_FILE)
        outgoing.seek(0)
        return json.load(outgoing)


@transaction.atomic
def register(job, result, data):
    policy = Policy.objects.select_for_update().get(pk=job.policy_id)
    row = TrainingRun.objects.select_for_update().get(pk=job.pk)
    if row.cancelled or not policy.enabled:
        close(row, "cancelled", "Cancelled before registration")
        return
    if policy.generation != row.generation:
        raise Skip("Champion changed during evaluation")
    blob = result["artifact"]
    card = result["card"]
    require(
        blob["snapshot"] == row.snapshot_id
        and blob["workspace"] == policy.workspace_id
        and blob["family"] == policy.family
        and blob["features"] == data["manifest"]["features"]
        and blob["source"] == data["manifest"]["source"]
        and card["threshold"] == blob["threshold"]
    )
    require((result["champion"] is None) == (policy.champion_id is None))
    reasons = decision(result["candidate"], result["champion"], card["peak_mb"])
    require(reasons == result["reasons"])
    key = store(blob)
    version = ModelVersion.objects.create(
        digest=key, run=row, card=card, verdict="rejected" if reasons else "passed"
    )
    EvaluationResult.objects.create(
        version=version,
        candidate=result["candidate"],
        champion=result["champion"],
        compared=policy.champion_id or "",
        reasons=reasons,
    )
    policy.frozen = [r["key"] for r in data["parts"]["holdout"]]
    policy.cutoff = data["parts"]["fresh"][-1]["at"]
    policy.save(update_fields=["frozen", "cutoff"])
    close(
        row,
        "completed",
        "Rejected by release gates" if reasons else "Awaiting human approval",
    )
    audit(policy, version.verdict, key)


def work():
    with exclusive() as fd:
        job = claim()
        if not job or job.status != "running":
            return job
        try:
            data = prepare(job)
            result = execute(job, data, fd)
            register(job, result, data)
        except Exception as exc:
            with transaction.atomic():
                row = TrainingRun.objects.select_for_update().get(pk=job.pk)
                if row.cancelled or isinstance(exc, Cancelled):
                    close(row, "cancelled", "Cancelled by administrator")
                elif isinstance(exc, Skip):
                    close(row, "skipped", str(exc))
                else:
                    reason = {
                        MemoryError: "Memory budget exceeded",
                        TimeoutError: "Time budget exceeded",
                        OSError: "Storage or trainer unavailable",
                        KeyError: "Worker settings or contract missing",
                    }.get(type(exc), "Training or artifact validation failed")
                    close(row, "failed", reason)
        job.refresh_from_db()
        return job
