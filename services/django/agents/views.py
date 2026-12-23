import re
from ipaddress import ip_address

from accounts.models import Audit, Membership
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.views.decorators.cache import never_cache
from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.exceptions import PermissionDenied
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from .models import Agent


class AgentInfo(serializers.ModelSerializer):
    active = serializers.SerializerMethodField()
    endpoint = serializers.SerializerMethodField()

    def get_endpoint(self, obj):
        return (
            obj.endpoint if obj.workspace_id in self.context.get("admins", []) else None
        )

    def get_active(self, obj):
        return bool(obj.key_digest)

    class Meta:
        model = Agent
        fields = (
            "id",
            "name",
            "workspace_id",
            "registered_at",
            "last_seen",
            "active",
            "kind",
            "endpoint",
        )


class Registration(serializers.Serializer):
    workspace_id = serializers.IntegerField(min_value=1, max_value=2**63 - 1)
    name = serializers.CharField(max_length=100)
    id = serializers.UUIDField(required=False)
    kind = serializers.ChoiceField(
        choices=Agent._meta.get_field("kind").choices, default="unknown"
    )
    endpoint = serializers.CharField(max_length=253, allow_blank=True, default="")

    def validate_endpoint(self, value):
        if not value:
            return ""
        try:
            if "%" not in value:
                return str(ip_address(value))
        except ValueError:
            pass
        if re.fullmatch(r"[0-9.]+", value) or not all(
            re.fullmatch(r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?", label)
            for label in value.split(".")
        ):
            raise serializers.ValidationError("Use an IP address or hostname.")
        return value.lower()


def info(request):
    return {
        "admins": set(
            request.user.memberships.filter(role="admin").values_list(
                "workspace_id", flat=True
            )
        )
    }


def visible(user):
    return Agent.objects.filter(workspace__membership__user=user)


def require_admin(user, workspace_id):
    membership = get_object_or_404(
        user.memberships.select_for_update(), workspace_id=workspace_id
    )
    if membership.role != Membership.Role.ADMIN:
        raise PermissionDenied()


@never_cache
@api_view(["GET"])
def listing(request):
    pages = PageNumberPagination()
    pages.page_size = 50
    agents = pages.paginate_queryset(
        visible(request.user).order_by("name", "id"), request
    )
    return pages.get_paginated_response(
        AgentInfo(agents, many=True, context=info(request)).data
    )


@never_cache
@api_view(["GET"])
def detail(request, pk):
    return Response(
        AgentInfo(
            get_object_or_404(visible(request.user), pk=pk), context=info(request)
        ).data
    )


def save_action(request, agent, action, token=None):
    agent.save(force_insert=action == "register")
    Audit.objects.create(
        actor=request.user,
        workspace_id=agent.workspace_id,
        target=str(agent.pk),
        action="agent." + action,
    )
    data = {"agent": AgentInfo(agent, context=info(request)).data}
    if token:
        data["token"] = token
    return Response(data, status=201 if action == "register" else 200)


@never_cache
@api_view(["POST"])
def register(request):
    form = Registration(data=request.data)
    form.is_valid(raise_exception=True)
    agent = Agent(**form.validated_data)
    try:
        with transaction.atomic():
            require_admin(request.user, agent.workspace_id)
            return save_action(request, agent, "register", agent.issue())
    except IntegrityError:
        return Response({"detail": "Agent ID unavailable."}, status=409)


@never_cache
@api_view(["POST"])
@transaction.atomic
def credential(request, pk, action):
    agent = get_object_or_404(
        visible(request.user).select_for_update(of=("self",)), pk=pk
    )
    require_admin(request.user, agent.workspace_id)
    agent.key_digest = None
    return save_action(
        request, agent, action, agent.issue() if action == "rotate" else None
    )


@never_cache
@api_view(["GET"])
def host(request):
    """Only an operator-pinned enrollment can represent the application host."""
    from django.conf import settings

    agent = visible(request.user).filter(pk=settings.SIEM_HOST_AGENT_ID).first()
    if not agent:
        return Response({"agent": None})
    return Response({"agent": AgentInfo(agent, context=info(request)).data})
