"""The dashboard's endpoints for the connector, under /api/connector/."""

from django.urls import path

from . import api

app_name = "connector"

urlpatterns = [
    path("", api.overview, name="overview"),
    path("authorize/", api.authorize, name="authorize"),
    path("actions/", api.switch_all, name="switch-all"),
    path("connections/<uuid:pk>/actions/", api.set_actions, name="set-actions"),
    path("connections/<uuid:pk>/disconnect/", api.disconnect, name="disconnect"),
    path("approvals/<uuid:pk>/approve/", api.approve, name="approve"),
    path("approvals/<uuid:pk>/reject/", api.reject, name="reject"),
]
