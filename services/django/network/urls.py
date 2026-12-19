from django.urls import path

from . import ingest, views

urlpatterns = [
    path("observations/", ingest.observe),
    path("interfaces/", views.inventory),
    path("interfaces/<uuid:pk>/history/", views.history),
    path("interfaces/<uuid:pk>/baseline/", views.baseline),
    path("captures/<uuid:pk>/flows/", views.flows),
]
