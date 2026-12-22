from agents.auth import AgentKey, locked_agent
from agents.views import visible
from detection.queue import enqueue
from django.db import transaction
from django.db.models import Count
from django.utils import timezone
from django.views.decorators.cache import never_cache
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.response import Response

from .models import Delivery
from .search import Unavailable, find
from .serializers import Batch, Event, Search


@api_view(["POST"])
@authentication_classes([AgentKey])
@transaction.atomic
def heartbeat(request, pk):
    agent = locked_agent(request)
    if agent.pk != pk:
        raise PermissionDenied()
    agent.last_seen = timezone.now()
    agent.save(update_fields=["last_seen"])
    return Response({"agent_id": agent.pk, "last_seen": agent.last_seen})


@api_view(["POST"])
@authentication_classes([AgentKey])
def batch(request):
    form = Batch(data=request.data)
    form.is_valid(raise_exception=True)
    values = form.validated_data
    if values["agent_id"] != request.user.pk:
        raise PermissionDenied()
    documents = Event(values["events"], many=True).data
    with transaction.atomic():
        agent = locked_agent(request)
        accepted = 0
        for event in documents:
            doc = dict(
                event,
                workspace_id=agent.workspace_id,
                agent_id=str(agent.pk),
                ingested_at_utc=timezone.now().isoformat(),
            )
            item, created = Delivery.objects.get_or_create(
                agent=agent, event_id=event["event_id"], defaults={"document": doc}
            )
            if not created and any(item.document[k] != v for k, v in event.items()):
                transaction.set_rollback(True)
                return Response({"detail": "Conflicting event ID."}, status=409)
            if created:
                enqueue(item)
            accepted += int(created)
    return Response(
        {"accepted": accepted, "duplicates": len(documents) - accepted}, status=202
    )


@never_cache
@api_view(["GET"])
def events(request):
    form = Search(data=request.query_params)
    form.is_valid(raise_exception=True)
    params = form.validated_data
    scopes = list(request.user.memberships.values_list("workspace_id", flat=True))
    if (
        "agent_id" in params
        and not visible(request.user).filter(pk=params["agent_id"]).exists()
    ):
        raise NotFound()
    counts = {"pending": 0, "failed": 0}
    outstanding = Delivery.objects.filter(
        agent__workspace_id__in=scopes, state__in=counts
    )
    if "agent_id" in params:
        outstanding = outstanding.filter(agent_id=params["agent_id"])
    for row in outstanding.values("state").annotate(total=Count("pk")):
        counts[row["state"]] = row["total"]
    try:
        data = find(scopes, params) if scopes else {"results": [], "count": 0}
    except Unavailable:
        return Response(
            {"detail": "Event search unavailable.", "queue": counts}, status=503
        )
    return Response({**data, "queue": counts})
