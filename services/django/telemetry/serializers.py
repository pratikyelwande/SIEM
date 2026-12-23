import re
from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers

SEVERITIES = ("info", "warning", "error", "critical")
SECRET = re.compile(
    r"(?i)(?:authorization|password|passwd|token|secret|api[_-]?key|cookie|bearer|private key)"
)
IDENT = r"\A[a-zA-Z0-9_.-]{1,64}\Z"


class Event(serializers.Serializer):
    event_id = serializers.UUIDField()
    schema_version = serializers.ChoiceField(choices=["1"])
    observed_at_utc = serializers.DateTimeField()
    source = serializers.ChoiceField(
        choices=["fixture", "linux.auth", "linux.system", "linux.app"]
    )
    event_type = serializers.RegexField(IDENT)
    severity = serializers.ChoiceField(choices=SEVERITIES)
    message = serializers.CharField(max_length=2048)
    attributes = serializers.DictField(
        child=serializers.CharField(max_length=128), allow_empty=True
    )
    parser_version = serializers.RegexField(IDENT)

    def to_internal_value(self, data):
        if not isinstance(data, dict) or data.keys() != self.fields.keys():
            raise serializers.ValidationError("Unexpected or missing event fields.")
        if (
            not isinstance(data["attributes"], dict)
            or not all(isinstance(v, str) for v in data["attributes"].values())
            or not all(isinstance(v, str) for k, v in data.items() if k != "attributes")
        ):
            raise serializers.ValidationError(
                "Expected string fields and string attributes."
            )
        if not data["observed_at_utc"].endswith(("Z", "+00:00")):
            raise serializers.ValidationError("Explicit UTC timestamp required.")
        return super().to_internal_value(data)

    def validate(self, attrs):
        if attrs["source"] in ("linux.system", "linux.app"):
            signal = (
                attrs["source"] == "linux.app"
                and attrs["event_type"] == "app.sql_signal"
            )
            attrs.update(
                message=attrs["source"] + " " + attrs["severity"] + " entry",
                event_type="app.sql_signal" if signal else attrs["source"] + ".entry",
                attributes={"time_basis": "collector"},
            )
        return attrs

    def validate_observed_at_utc(self, value):
        if value > timezone.now() + timedelta(minutes=5):
            raise serializers.ValidationError("Future timestamp.")
        return value

    def validate_message(self, value):
        return "[redacted]" if SECRET.search(value) else value

    def validate_attributes(self, value):
        if not value.keys() <= {"host", "service", "time_basis"}:
            raise serializers.ValidationError("Unknown attribute.")
        return {k: self.validate_message(v) for k, v in value.items()}


class Batch(serializers.Serializer):
    def to_internal_value(self, data):
        if (
            not isinstance(data, dict)
            or set(data) != {"agent_id", "events"}
            or not isinstance(data["agent_id"], str)
        ):
            raise serializers.ValidationError("Expected agent_id and events.")
        return super().to_internal_value(data)

    agent_id = serializers.UUIDField()
    events = Event(many=True, allow_empty=False, max_length=100)


class Search(serializers.Serializer):
    agent_id = serializers.UUIDField(required=False)
    severity = serializers.ChoiceField(choices=SEVERITIES, required=False)
    source = serializers.ChoiceField(
        choices=[
            "fixture",
            "linux.auth",
            "linux.system",
            "linux.app",
            "linux.network",
            "linux.health",
            "inventory",
        ],
        required=False,
    )
    q = serializers.CharField(max_length=128, required=False)
    page = serializers.IntegerField(min_value=1, max_value=400, default=1)
    since = serializers.DateTimeField(required=False)
    until = serializers.DateTimeField(required=False)

    def validate(self, attrs):
        if "since" in attrs and "until" in attrs and attrs["since"] > attrs["until"]:
            raise serializers.ValidationError("Reversed date range.")
        return attrs
