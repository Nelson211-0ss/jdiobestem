"""The addresses Claude itself uses. Their places are fixed by the standards."""

from django.urls import path

from . import mcp, oauth

urlpatterns = [
    path("mcp", mcp.endpoint, name="mcp"),
    path(".well-known/oauth-protected-resource", oauth.protected_resource),
    path(".well-known/oauth-protected-resource/mcp", oauth.protected_resource),
    path(".well-known/oauth-authorization-server", oauth.authorization_server),
    path("oauth/register", oauth.register),
    path("oauth/authorize", oauth.authorize),
    path("oauth/token", oauth.token),
    path("oauth/revoke", oauth.revoke),
]
