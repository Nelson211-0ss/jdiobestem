"""
How Claude signs in: OAuth 2.1 with PKCE.

  1. Claude calls /mcp, is told 401, and finds the addresses below.
  2. It registers itself. Only Claude's own return addresses are accepted.
  3. The person is sent to /oauth/authorize, which checks the request and
     passes them to the dashboard, where they are already signed in or sign in
     as usual. There they see what is being asked and enter their password
     (`api.authorize`). No password is ever typed on this host.
  4. Claude swaps the code it gets back for a one-hour access token and a
     refresh token that works once.
"""

from __future__ import annotations

import base64
import hmac
import json
from functools import wraps
from urllib.parse import urlencode, urlsplit

from django.conf import settings
from django.core import signing
from django.http import HttpResponse, HttpResponseRedirect, JsonResponse
from django.utils.html import escape
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from . import store
from .limits import client_ip, limited
from .models import Client

SCOPE_READ, SCOPE_ACT = "admin:read", "admin:act"
CLAUDE_REDIRECT_URIS = (
    "https://claude.ai/api/mcp/auth_callback",
    "https://claude.com/api/mcp/auth_callback",
)
NO_STORE = {"Cache-Control": "no-store", "Pragma": "no-cache"}
#: How long somebody has to sign in and agree.
REQUEST_TTL = 15 * 60
SALT = "connector.authorize"


# ---------------------------------------------------------------- addresses


def base_url(request) -> str:
    """This server's public origin, which goes into the addresses Claude trusts.

    `get_host` only ever returns a name listed in DJANGO_ALLOWED_HOSTS, so a
    caller cannot choose it. That holds unless the list allows anything, in
    which case there is no answer until CONNECTOR_BASE_URL gives one.
    """
    if settings.CONNECTOR_BASE_URL:
        return settings.CONNECTOR_BASE_URL
    if settings.DEBUG:
        return f"{request.scheme}://{request.get_host()}"
    return "" if "*" in settings.ALLOWED_HOSTS else f"https://{request.get_host()}"


def configured(view):
    """Answer 503 when the public address cannot be known, leaving the rest of
    the API running."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not base_url(request):
            return JsonResponse(
                {"error": "not_configured", "error_description": "CONNECTOR_BASE_URL is not set."},
                status=503,
            )
        return view(request, *args, **kwargs)

    return wrapper


def rate_limited(name: str, limit: int):
    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if limited(f"{name}:{client_ip(request)}", limit):
                return oauth_error("temporarily_unavailable", "Too many requests. Wait a minute.", 429)
            return view(request, *args, **kwargs)

        return wrapper

    return decorator


def allowed_redirects() -> tuple[str, ...]:
    return (*CLAUDE_REDIRECT_URIS, *settings.CONNECTOR_REDIRECT_URIS)


def with_query(uri: str, params: dict[str, str]) -> str:
    return f"{uri}{'&' if '?' in uri else '?'}{urlencode({k: v for k, v in params.items() if v})}"


def oauth_error(code: str, description: str, status: int = 400) -> JsonResponse:
    return JsonResponse(
        {"error": code, "error_description": description}, status=status, headers=NO_STORE
    )


# ---------------------------------------------------------------- discovery


@require_GET
@configured
def protected_resource(request):
    base = base_url(request)
    return JsonResponse({
        "resource": f"{base}/mcp",
        "authorization_servers": [base],
        "scopes_supported": [SCOPE_READ, SCOPE_ACT],
        "bearer_methods_supported": ["header"],
        "resource_name": "Jdiobe STEM admin",
    })


@require_GET
@configured
def authorization_server(request):
    base = base_url(request)
    return JsonResponse({
        "issuer": base,
        "authorization_endpoint": f"{base}/oauth/authorize",
        "token_endpoint": f"{base}/oauth/token",
        "registration_endpoint": f"{base}/oauth/register",
        "revocation_endpoint": f"{base}/oauth/revoke",
        "response_types_supported": ["code"],
        "grant_types_supported": ["authorization_code", "refresh_token"],
        "code_challenge_methods_supported": ["S256"],
        "token_endpoint_auth_methods_supported": ["none"],
        "revocation_endpoint_auth_methods_supported": ["none"],
        "scopes_supported": [SCOPE_READ, SCOPE_ACT],
    })


# ---------------------------------------------------------------- registration


@csrf_exempt
@require_POST
@configured
@rate_limited("register", 30)
def register(request):
    try:
        meta = json.loads(request.body)
    except ValueError:
        meta = None
    if not isinstance(meta, dict):
        return oauth_error("invalid_client_metadata", "The body must be a JSON object.")
    uris = meta.get("redirect_uris")
    if not isinstance(uris, list) or not uris or not all(isinstance(u, str) for u in uris):
        return oauth_error("invalid_redirect_uri", "redirect_uris must be a list of addresses.")
    if any(u not in allowed_redirects() for u in uris):
        return oauth_error("invalid_redirect_uri", "That return address is not allowed.")

    # The name is only the caller's claim. Anything returning to Claude is
    # called Claude, so the page people agree on cannot be made to say otherwise.
    claimed = meta.get("client_name")
    name = "Claude"
    if not all(u in CLAUDE_REDIRECT_URIS for u in uris) and isinstance(claimed, str):
        name = claimed.strip()[:100] or "Unnamed app"
    client = store.register_client(name, uris)
    return JsonResponse({
        "client_id": client.client_id,
        "client_id_issued_at": int(client.created_at.timestamp()),
        "client_name": name,
        "redirect_uris": uris,
        "grant_types": ["authorization_code", "refresh_token"],
        "response_types": ["code"],
        "token_endpoint_auth_method": "none",
        "scope": f"{SCOPE_READ} {SCOPE_ACT}",
    }, status=201, headers=NO_STORE)


# ---------------------------------------------------------------- agreeing


def _stop(message: str) -> HttpResponse:
    """For a request that cannot be trusted enough to send anywhere."""
    return HttpResponse(
        "<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'>"
        "<title>Cannot connect Claude</title>"
        "<body style='font-family:Arial,sans-serif;max-width:32rem;margin:15vh auto;padding:0 1rem'>"
        f"<h1 style='font-size:1.4rem'>Cannot connect Claude</h1><p>{escape(message)}</p>",
        status=400,
        headers={**NO_STORE, "X-Frame-Options": "DENY",
                 "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; "
                                            "frame-ancestors 'none'"},
    )


@require_GET
@configured
def authorize(request):
    """Check what Claude asks for, then hand over to the dashboard."""
    if not settings.DEBUG and not settings.CONNECTOR_DASHBOARD_URL.startswith("https://"):
        return _stop("This server has not been told where the dashboard is (SITE_ORIGIN).")
    asked = request.GET
    client = Client.objects.filter(client_id=asked.get("client_id", "")).first()
    if client is None:
        return _stop("This request comes from an app that is not known here. Start again from Claude.")
    redirect_uri = asked.get("redirect_uri", "")
    if redirect_uri not in client.redirect_uris or redirect_uri not in allowed_redirects():
        return _stop("This request would return to an address that is not allowed.")

    # The return address is Claude's from here on, so mistakes go back there.
    state = asked.get("state", "")
    problem = ""
    if asked.get("response_type") != "code":
        problem = "unsupported_response_type"
    elif not asked.get("code_challenge") or asked.get("code_challenge_method") != "S256":
        problem = "invalid_request"
    elif len(asked["code_challenge"]) > 128:
        problem = "invalid_request"
    elif asked.get("resource") and asked["resource"].rstrip("/") not in (
        base_url(request), f"{base_url(request)}/mcp"
    ):
        problem = "invalid_target"
    if problem:
        return HttpResponseRedirect(with_query(redirect_uri, {"error": problem, "state": state}))

    # Signed, so the dashboard can carry it through sign-in without anybody
    # being able to change what is being agreed to.
    sealed = signing.dumps({
        "client": client.client_id,
        "redirect_uri": redirect_uri,
        "state": state,
        "code_challenge": asked["code_challenge"],
        "resource": asked.get("resource", "").rstrip("/"),
    }, salt=SALT, compress=True)
    return HttpResponseRedirect(
        f"{settings.CONNECTOR_DASHBOARD_URL}/admin/connect-claude?{urlencode({'request': sealed})}"
    )


def opened(sealed: str) -> tuple[Client, dict] | None:
    """The request a person is looking at, or None when it is not genuine or
    has waited too long."""
    try:
        asked = signing.loads(sealed, salt=SALT, max_age=REQUEST_TTL)
    except signing.BadSignature:
        return None
    client = Client.objects.filter(client_id=asked["client"]).first()
    if client is None or asked["redirect_uri"] not in allowed_redirects():
        return None
    return client, asked


def host_of(uri: str) -> str:
    return urlsplit(uri).netloc


# ---------------------------------------------------------------- tokens


def _client(request) -> Client | None:
    client_id = request.POST.get("client_id", "")
    scheme, _, value = request.headers.get("Authorization", "").partition(" ")
    if not client_id and scheme.lower() == "basic":
        try:
            client_id = base64.b64decode(value).decode().split(":", 1)[0]
        except ValueError:
            return None
    return Client.objects.filter(client_id=client_id).first() if client_id else None


def _tokens(connection, tokens: dict) -> JsonResponse:
    return JsonResponse({
        "access_token": tokens["access_token"],
        "token_type": "Bearer",
        "expires_in": tokens["expires_in"],
        "refresh_token": tokens["refresh_token"],
        "scope": f"{SCOPE_READ} {SCOPE_ACT}" if connection.allow_actions else SCOPE_READ,
    }, headers=NO_STORE)


@csrf_exempt
@require_POST
@configured
@rate_limited("token", 60)
def token(request):
    client = _client(request)
    if client is None:
        return oauth_error("invalid_client", "That app is not known here.", 401)
    grant = request.POST.get("grant_type")

    if grant == "authorization_code":
        code, verifier = request.POST.get("code", ""), request.POST.get("code_verifier", "")
        if not code or not verifier:
            return oauth_error("invalid_request", "code and code_verifier are required.")
        row = store.redeem_code(code)
        if (
            row is None
            or row.client_id != client.pk
            or row.redirect_uri != request.POST.get("redirect_uri", row.redirect_uri)
            or not hmac.compare_digest(store.pkce_s256(verifier), row.code_challenge)
        ):
            return oauth_error("invalid_grant", "That code is used, too old or not yours.")
        resource = request.POST.get("resource", "").rstrip("/")
        if resource and row.resource and resource != row.resource:
            return oauth_error("invalid_target", "That is not what was agreed to.")
        if not store.may_connect(row.user) or row.auth_hash != row.user.get_session_auth_hash():
            return oauth_error("invalid_grant", "That account can no longer sign in.")
        connection = store.open_connection(row)
        return _tokens(connection, store.issue_tokens(connection))

    if grant == "refresh_token":
        refreshed = store.refresh_tokens(request.POST.get("refresh_token", ""), client)
        if refreshed is None:
            return oauth_error("invalid_grant", "That refresh token is used, too old or not yours.")
        return _tokens(*refreshed)

    return oauth_error("unsupported_grant_type", "Use authorization_code or refresh_token.")


@csrf_exempt
@require_POST
@configured
@rate_limited("revoke", 30)
def revoke(request):
    value = request.POST.get("token", "")
    if value:
        store.end_for_token(value)
    return HttpResponse(status=200, headers=NO_STORE)
