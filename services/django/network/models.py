from uuid import uuid4

from django.conf import settings
from django.db import models


class NetworkInterface(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4)
    agent = models.ForeignKey("agents.Agent", on_delete=models.PROTECT)
    name = models.CharField(max_length=15)
    source = models.CharField(max_length=16)
    original = models.ForeignKey(
        "IdentitySnapshot", on_delete=models.PROTECT, null=True, related_name="+"
    )
    baseline = models.ForeignKey(
        "IdentitySnapshot", on_delete=models.PROTECT, null=True, related_name="+"
    )
    current = models.ForeignKey(
        "IdentitySnapshot", on_delete=models.PROTECT, null=True, related_name="+"
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["agent", "source", "name"], name="unique_agent_interface"
            )
        ]


class IdentitySnapshot(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4)
    interface = models.ForeignKey(
        NetworkInterface, on_delete=models.PROTECT, related_name="history"
    )
    delivery = models.OneToOneField("telemetry.Delivery", on_delete=models.PROTECT)
    observed = models.DateTimeField()
    identity = models.JSONField()
    first_egress = models.JSONField()
    last_egress = models.JSONField()
    digest = models.CharField(max_length=64)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["interface", "observed"], name="unique_interface_time"
            )
        ]


class IdentityChangeEvent(models.Model):
    previous = models.ForeignKey(
        IdentitySnapshot, on_delete=models.PROTECT, related_name="+"
    )
    snapshot = models.OneToOneField(
        IdentitySnapshot, on_delete=models.PROTECT, related_name="change"
    )
    fields = models.JSONField()
    status = models.CharField(max_length=24)
    cause = models.CharField(max_length=64, default="unknown")
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True
    )
    job = models.UUIDField(null=True)
    restoration = models.CharField(max_length=32, null=True)


class BaselineSelection(models.Model):
    request_id = models.UUIDField(primary_key=True)
    snapshot = models.OneToOneField(
        IdentitySnapshot, on_delete=models.PROTECT, related_name="selection"
    )
    previous = models.ForeignKey(
        IdentitySnapshot, on_delete=models.PROTECT, related_name="+"
    )
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    at = models.DateTimeField(auto_now_add=True)


class CaptureSession(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4)
    snapshot = models.OneToOneField(
        IdentitySnapshot, on_delete=models.PROTECT, related_name="capture"
    )
    started = models.DateTimeField()
    ended = models.DateTimeField()
    dropped = models.PositiveBigIntegerField()
    status = models.CharField(max_length=16)


class FlowSummary(models.Model):
    capture = models.ForeignKey(
        CaptureSession, on_delete=models.PROTECT, related_name="flows"
    )
    ordinal = models.PositiveSmallIntegerField()
    metadata = models.JSONField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["capture", "ordinal"], name="unique_capture_row"
            )
        ]


class RouteObservation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4)
    snapshot = models.OneToOneField(
        IdentitySnapshot, on_delete=models.PROTECT, related_name="route"
    )
    at = models.DateTimeField()
    destination = models.GenericIPAddressField()
    status = models.CharField(max_length=16)


class RouteHop(models.Model):
    route = models.ForeignKey(
        RouteObservation, on_delete=models.PROTECT, related_name="hops"
    )
    ttl = models.PositiveSmallIntegerField()
    address = models.GenericIPAddressField(null=True)
    rtt_ms = models.FloatField(null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["route", "ttl"], name="unique_run_hop")
        ]
        ordering = ["ttl"]


class NetworkChangeRequest(models.Model):
    id = models.UUIDField(primary_key=True)
    agent = models.ForeignKey("agents.Agent", on_delete=models.PROTECT)
    requester = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created = models.DateTimeField(auto_now_add=True)
    expires = models.DateTimeField()
    approved = models.DateTimeField(null=True)
    operator = models.CharField(max_length=32, blank=True)
    approval_id = models.UUIDField(null=True)
    finished = models.DateTimeField(null=True)
    cancelled = models.DateTimeField(null=True)
    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT, related_name="+"
    )
    backend = models.CharField(max_length=16)
    interface = models.CharField(max_length=16)
    profile = models.CharField(max_length=40)
    cycles = models.PositiveSmallIntegerField()
    interval_seconds = models.PositiveSmallIntegerField()
    original = models.JSONField()
    proposed = models.JSONField()
    status = models.CharField(max_length=24, default="requested")

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["agent", "interface"],
                condition=models.Q(
                    status__in=[
                        "requested",
                        "approved",
                        "running",
                        "cancel_requested",
                        "restore_required",
                    ]
                ),
                name="one_lab_test_per_interface",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    cycles__range=(1, 3), interval_seconds__range=(5, 30)
                ),
                name="finite_lab_cycles",
            ),
        ]
        indexes = [models.Index(fields=["agent", "-created"])]


class NetworkChangeRun(models.Model):
    request = models.ForeignKey(
        NetworkChangeRequest, on_delete=models.PROTECT, related_name="runs"
    )
    number = models.PositiveSmallIntegerField()
    receipt = models.UUIDField(unique=True)
    started = models.DateTimeField(auto_now_add=True)
    finished = models.DateTimeField(null=True)
    result = models.JSONField(null=True)
    status = models.CharField(max_length=24, default="running")
    rollback = models.CharField(max_length=20, default="pending")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["request", "number"], name="one_lab_cycle")
        ]
        ordering = ["number"]


class LabAsset(models.Model):
    role = models.CharField(max_length=16, default="unknown")
    exposure = models.CharField(max_length=16, default="unknown")
    reachability = models.CharField(max_length=16, default="unknown")
    id = models.UUIDField(primary_key=True, default=uuid4)
    workspace = models.ForeignKey("accounts.Workspace", on_delete=models.PROTECT)
    target = models.GenericIPAddressField()
    agent = models.ForeignKey("agents.Agent", null=True, on_delete=models.PROTECT)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    approved = models.DateTimeField(auto_now_add=True)
    retired = models.DateTimeField(null=True)
    fixture = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["workspace", "target"],
                condition=models.Q(retired__isnull=True),
                name="single_approved_target",
            )
        ]


class ServiceReport(models.Model):
    os_guess = models.CharField(max_length=96, blank=True)
    os_confidence = models.PositiveSmallIntegerField(null=True)
    coverage = models.CharField(max_length=16, default="unknown")
    id = models.UUIDField(primary_key=True, default=uuid4)
    asset = models.ForeignKey(
        LabAsset, related_name="reports", on_delete=models.PROTECT
    )
    imported_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    imported = models.DateTimeField(auto_now_add=True)
    reported = models.DateTimeField()
    digest = models.CharField(max_length=64)
    # Normalized, bounded observations. No commands, banners or XML.
    ports = models.JSONField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["asset", "reported"], name="unique_asset_report"
            )
        ]
        ordering = ["-reported", "id"]


class MaintenanceWindow(models.Model):
    requested = models.CharField(max_length=64, blank=True)
    id = models.UUIDField(primary_key=True, default=uuid4)
    interface = models.ForeignKey(NetworkInterface, on_delete=models.PROTECT)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    reason = models.CharField(max_length=250)
    kind = models.CharField(max_length=8)
    start = models.DateTimeField()
    end = models.DateTimeField()
    created = models.DateTimeField(auto_now_add=True)
    matches = models.ManyToManyField(IdentityChangeEvent, related_name="windows")

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(end__gt=models.F("start")),
                name="window_end_after_start",
            )
        ]


class Schedule(models.Model):
    id = models.UUIDField(primary_key=True)
    interface = models.ForeignKey(NetworkInterface, on_delete=models.PROTECT)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    kind = models.CharField(max_length=16)
    start = models.DateTimeField()
    count = models.PositiveSmallIntegerField()
    interval = models.PositiveIntegerField()
    created = models.DateTimeField(auto_now_add=True)
    approved = models.DateTimeField(null=True)
    operator = models.CharField(max_length=32, blank=True)
    approval = models.UUIDField(null=True, unique=True)
    cancelled = models.DateTimeField(null=True)


class Occurrence(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4)
    schedule = models.ForeignKey(
        Schedule, related_name="runs", on_delete=models.PROTECT
    )
    due = models.DateTimeField()
    started = models.DateTimeField(null=True)
    finished = models.DateTimeField(null=True)
    status = models.CharField(max_length=16, default="pending")
    reading = models.ForeignKey(IdentitySnapshot, null=True, on_delete=models.PROTECT)
    result = models.JSONField(null=True)
    rollback = models.CharField(max_length=16, blank=True)

    class Meta:
        ordering = ["due"]
        constraints = [
            models.UniqueConstraint(
                fields=["schedule", "due"], name="single_scheduled_occurrence"
            )
        ]


class ServiceFinding(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4)
    before = models.ForeignKey(
        ServiceReport, related_name="prior_findings", on_delete=models.PROTECT
    )
    after = models.ForeignKey(
        ServiceReport, related_name="findings", on_delete=models.PROTECT
    )
    protocol = models.CharField(max_length=4)
    port = models.PositiveIntegerField()
    created = models.DateTimeField(auto_now_add=True)
    rule = models.CharField(max_length=32, default="service-open-v1")

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["after", "protocol", "port"], name="one_service_transition"
            )
        ]
        ordering = ["-created", "id"]
