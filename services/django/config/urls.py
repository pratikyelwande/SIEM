from accounts import views as accounts
from advisories import views as advisory
from agents import health, monitor
from agents import views as agents
from detection import findings as unified_findings
from django.urls import include, path
from incidents import brief, overview
from incidents import views as review
from knowledge.views import investigations
from telemetry import views as telemetry

routes = [
    path("workspaces/<int:workspace>/overview/", overview.overview),
    path("workspaces/<int:workspace>/audit/", overview.audit),
    path("workspaces/<int:workspace>/learning/<str:family>/", include("learning.urls")),
    path("agents/<uuid:pk>/monitor/", monitor.monitor),
    path("agents/<uuid:pk>/health/", health.history),
    path("agents/<uuid:pk>/health/samples/", health.receive),
    path("workspaces/<int:workspace>/advisories/", advisory.catalog),
    path("workspaces/<int:workspace>/advisories/<str:cve>/packages/", advisory.details),
    path("workspaces/<int:workspace>/training-readiness/", advisory.readiness),
    path("network/", include("network.urls")),
    path("incidents/<uuid:pk>/investigations/", investigations),
    path("scoring-jobs/", review.jobs),
    path("findings/", unified_findings.findings),
    path("alerts/", review.alerts),
    path("alerts/<uuid:pk>/", review.alert),
    path("incidents/", review.incidents),
    path("incidents/<uuid:pk>/", review.incident),
    path("incidents/<uuid:pk>/evidence/", brief.brief),
    path("incidents/<uuid:pk>/actions/", review.review),
    path("agents/<uuid:pk>/heartbeat/", telemetry.heartbeat),
    path("events/batch/", telemetry.batch),
    path("events/", telemetry.events),
    path("auth/csrf/", accounts.csrf),
    path("auth/signup/", accounts.signup),
    path("auth/login/", accounts.login),
    path("auth/me/", accounts.me),
    path("auth/logout/", accounts.logout),
    path("agents/", agents.listing),
    path("agents/host/", agents.host),
    path("agents/register/", agents.register),
    path("agents/<uuid:pk>/", agents.detail),
    path("agents/<uuid:pk>/rotate/", agents.credential, {"action": "rotate"}),
    path("agents/<uuid:pk>/revoke/", agents.credential, {"action": "revoke"}),
]
urlpatterns = [path("api/v1/", include(routes))]
