from django.urls import path

from . import views

urlpatterns = [
    path("", views.history),
    path("actions/", views.control),
    path("score/", views.score),
]
