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

    def get_active(self, obj):
        return bool(obj.key_digest)

    class Meta:
        model = Agent
        fields = ("id", "name", "workspace_id", "registered_at", "last_seen", "active")


class Registration(serializers.Serializer):
    workspace_id = serializers.IntegerField(min_value=1, max_value=2**63 - 1)
    name = serializers.CharField(max_length=100)
    id = serializers.UUIDField(required=False)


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
    return pages.get_paginated_response(AgentInfo(agents, many=True).data)


@never_cache
@api_view(["GET"])
def detail(request, pk):
    return Response(AgentInfo(get_object_or_404(visible(request.user), pk=pk)).data)


def save_action(request, agent, action, token=None):
    agent.save(force_insert=action == "register")
    Audit.objects.create(
        actor=request.user,
        workspace_id=agent.workspace_id,
        target=str(agent.pk),
        action="agent." + action,
    )
    data = {"agent": AgentInfo(agent).data}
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
