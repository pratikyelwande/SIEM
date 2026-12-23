from datetime import timedelta

from django.db.models import Count, Exists, OuterRef, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.cache import never_cache
from incidents.views import Page, page_data
from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.exceptions import NotFound
from rest_framework.response import Response

from .feeds import CVE
from .models import Advisory, Citation, Feed, PackageStatus
from .reviews import STATUSES, latest_reviews
from .training import prepare

BANDS = {"critical": 9, "high": 7, "medium": 4, "low": 0.1, "none": 0}


class Filters(Page):
    q = serializers.CharField(max_length=100, required=False)
    kev = serializers.BooleanField(default=False)
    severity = serializers.ChoiceField(choices=[*BANDS, "unknown"], required=False)
    status = serializers.ChoiceField(choices=STATUSES, required=False)


def allowed(request, workspace):
    if workspace > 2**63 - 1:
        raise NotFound()
    return get_object_or_404(request.user.memberships, workspace_id=workspace)


def sources():
    now = timezone.now()
    results = []
    for feed in Feed.objects.order_by("source"):
        results.append(
            dict(
                source=feed.source,
                checked=feed.checked,
                published=feed.published,
                succeeded=feed.succeeded,
                stale=not feed.succeeded or feed.succeeded < now - timedelta(days=2),
                error=feed.error,
            )
        )
    return results


def citation(item):
    url = {
        "kev": "https://www.cisa.gov/known-exploited-vulnerabilities-catalog?search_api_fulltext=",
        "cve": "https://www.cve.org/CVERecord?id=",
        "osv": "https://osv.dev/vulnerability/",
        "nvd": "https://nvd.nist.gov/vuln/detail/",
    }[item.source]
    return dict(
        source=item.source,
        url=url + item.reference,
        updated=item.updated,
        summary=item.summary,
        action=item.action,
    )


def band(value):
    return (
        "unknown"
        if value is None
        else next(key for key, lower in BANDS.items() if value >= lower)
    )


def scoped_packages(workspace):
    return PackageStatus.objects.filter(review__in=latest_reviews(workspace))


@never_cache
@api_view(["GET"])
def catalog(request, workspace):
    allowed(request, workspace)
    params = Filters(data=request.query_params)
    params.is_valid(raise_exception=True)
    args = params.validated_data
    packages = scoped_packages(workspace)
    citations = Citation.objects.filter(advisory_id=OuterRef("pk"))
    rows = Advisory.objects.filter(Exists(citations)).annotate(
        kev=Exists(citations.filter(source="kev"))
    )
    if args["kev"]:
        rows = rows.filter(kev=True)
    if "q" in args:
        term = args["q"]
        rows = rows.filter(
            Q(cve__icontains=term)
            | Exists(
                citations.filter(
                    Q(summary__icontains=term) | Q(reference__icontains=term)
                )
            )
        )
    if "status" in args:
        rows = rows.filter(
            Exists(packages.filter(advisory_id=OuterRef("pk"), status=args["status"]))
        )
    if "severity" in args:
        rating = args["severity"]
        if rating == "unknown":
            rows = rows.filter(score__isnull=True)
        else:
            lower = BANDS[rating]
            upper = min((x for x in BANDS.values() if x > lower), default=11)
            rows = rows.filter(score__gte=lower, score__lt=upper)
    rows = rows.order_by("-kev", "-cve")
    page = page_data(
        request,
        rows,
        lambda item: dict(
            cve=item.pk,
            score=item.score,
            scale=item.scale,
            severity=band(item.score),
            withdrawn=item.withdrawn,
            kev=item.kev,
        ),
    )
    keys = [item["cve"] for item in page["results"]]
    counts = {
        (row["advisory_id"], row["status"]): row["total"]
        for row in packages.filter(advisory_id__in=keys)
        .values("advisory_id", "status")
        .annotate(total=Count("pk"))
    }
    # One representative per source for display, with fixed-origin citation links.
    refs = {}
    for item in (
        Citation.objects.filter(advisory_id__in=keys)
        .order_by("advisory_id", "source", "-updated", "reference")
        .distinct("advisory_id", "source")
    ):
        refs.setdefault(item.advisory_id, []).append(citation(item))
    for item in page["results"]:
        item["sources"] = refs.get(item["cve"], [])
        item["statuses"] = {
            status: counts.get((item["cve"], status), 0) for status in STATUSES
        }
    return Response(
        {
            **page,
            "feeds": sources(),
            "reviewed_agents": latest_reviews(workspace).count(),
        }
    )


@never_cache
@api_view(["GET"])
def details(request, workspace, cve):
    member = allowed(request, workspace)
    key = serializers.RegexField(r"\A" + CVE + r"\Z").run_validation(cve)
    item = get_object_or_404(Advisory, pk=key)
    rows = (
        scoped_packages(workspace)
        .filter(advisory=item)
        .select_related("review__agent")
        .order_by("-review__observed", "pk")
    )

    def render(row):
        admin = member.role == "admin"
        return dict(
            agent=row.review.agent.name if admin else None,
            agent_id=row.review.agent_id if admin else None,
            package=row.package,
            installed=row.installed if admin else None,
            fixed=row.fixed,
            observed=row.review.observed,
            status=row.status,
            reference=row.reference,
        )

    return Response(page_data(request, rows, render))


@never_cache
@api_view(["GET"])
def readiness(request, workspace):
    allowed(request, workspace)
    return Response(prepare(workspace)["manifest"])
