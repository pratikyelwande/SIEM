from django.urls import path

from . import changes, ingest, views

urlpatterns = [
    path("agents/<uuid:pk>/changes/", changes.changes),
    path("changes/<uuid:pk>/cancel/", changes.cancel),
    path("changes/<uuid:pk>/local/", changes.local),
    path("observations/", ingest.observe),
    path("interfaces/", views.inventory),
    path("interfaces/<uuid:pk>/history/", views.history),
    path("interfaces/<uuid:pk>/baseline/", views.baseline),
    path("captures/<uuid:pk>/flows/", views.flows),
]
