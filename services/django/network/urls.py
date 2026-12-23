from django.urls import path

from . import analyst, changes, ingest, planning, reports, topology, views

urlpatterns = [
    path("workspaces/<int:workspace>/analysis/<str:kind>/<uuid:pk>/", analyst.analyze),
    path("workspaces/<int:workspace>/findings/", reports.findings),
    path("workspaces/<int:workspace>/findings/<uuid:pk>/", reports.finding),
    path("workspaces/<int:workspace>/windows/", planning.windows),
    path("workspaces/<int:workspace>/schedules/", planning.schedules),
    path("workspaces/<int:workspace>/schedules/<uuid:pk>/cancel/", planning.cancel),
    path("schedules/<uuid:pk>/local/", planning.local),
    path("workspaces/<int:workspace>/runs/", topology.runs),
    path("workspaces/<int:workspace>/topology/", topology.topology),
    path("workspaces/<int:workspace>/assets/", reports.assets),
    path("workspaces/<int:workspace>/assets/lookup/", reports.lookup),
    path("workspaces/<int:workspace>/assets/<uuid:pk>/retire/", reports.retire),
    path("workspaces/<int:workspace>/assets/<uuid:pk>/reports/", reports.history),
    path("workspaces/<int:workspace>/reports/", reports.upload),
    path("workspaces/<int:workspace>/reports/<uuid:pk>/", reports.detail),
    path("agents/<uuid:pk>/changes/", changes.changes),
    path("changes/<uuid:pk>/cancel/", changes.cancel),
    path("changes/<uuid:pk>/local/", changes.local),
    path("observations/", ingest.observe),
    path("interfaces/", views.inventory),
    path("interfaces/<uuid:pk>/history/", views.history),
    path("interfaces/<uuid:pk>/baseline/", views.baseline),
    path("captures/<uuid:pk>/flows/", views.flows),
]
