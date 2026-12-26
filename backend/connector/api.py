"""
The dashboard's side of the connector: agreeing to connect, the switches, the
connections and the approvals.

Everybody manages their own. A superuser also sees everybody's, and holds the
switch that makes every connection read-only.
"""

from __future__ import annotations

import logging

from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from activity.models import ActivityLog
from activity.recorder import record
from api.permissions import IsStaff

from . import oauth, store
from .limits import limited
from .models import Approval, Connection, ConnectorSettings, ToolCall
from .runner import BadArguments, InProcessCall, redact
from .tools import all_tools

logger = logging.getLogger(__name__)


def _name(user) -> str:
    return (user.get_full_name() or user.username) if user else ""


def _flag(request, name: str) -> bool:
    value = request.data.get(name)
    if not isinstance(value, bool):
        raise ValidationError({name: ["Send true or false."]})
    return value


def _log(request, detail: str, action: str = ActivityLog.Action.ACCESS_CHANGE) -> None:
    record(request, action=action, resource="users", object_id=str(request.user.pk),
           object_label=_name(request.user), detail=detail)


# ---------------------------------------------------------------- agreeing to connect


GONE = "This request has expired or was changed. Start again from Claude."


@api_view(["GET", "POST"])
@permission_classes([IsStaff])
def authorize(request):
    """
    GET: who is asking, for the page to show.
    POST: `{"request", "allow", "allow_actions", "password"}`. Answers where to
    send the browser next.

    The password is asked for again because this grants up to 90 days of access,
    and a dashboard left open on a shared computer should not be enough to do
    that.
    """
    sealed = (request.query_params if request.method == "GET" else request.data).get("request", "")
    found = oauth.opened(str(sealed))
    if found is None:
        return Response({"detail": GONE}, status=400)
    client, asked = found
    back, state = asked["redirect_uri"], asked["state"]

    if request.method == "GET":
        return Response({
            "client": client.name,
            "returns_to": oauth.host_of(back),
            "days": store.CONNECTION_TTL.days,
            "actions_enabled": ConnectorSettings.load().actions_enabled,
        })

    if not _flag(request, "allow"):
        return Response({"redirect_to": oauth.with_query(back, {"error": "access_denied", "state": state})})

    if limited(f"password:{request.user.pk}", 10, 300):
        return Response({"detail": "Too many tries. Wait five minutes."}, status=429)
    if not request.user.check_password(str(request.data.get("password", ""))):
        _log(request, "Wrong password when connecting Claude", ActivityLog.Action.LOGIN_FAILED)
        return Response({"password": ["That is not your password."]}, status=400)

    allow_actions = _flag(request, "allow_actions")
    code = store.create_code(
        client, request.user, redirect_uri=back, code_challenge=asked["code_challenge"],
        allow_actions=allow_actions, resource=asked["resource"],
    )
    _log(request, f"Connected {client.name}, "
                  + ("allowed to take actions" if allow_actions else "read-only"))
    return Response({"redirect_to": oauth.with_query(back, {"code": code, "state": state})})


# ---------------------------------------------------------------- the Claude page


def _connection(c: Connection, user) -> dict:
    return {
        "id": str(c.id), "person": _name(c.user), "email": c.user.email, "mine": c.user_id == user.pk,
        "client": c.client.name, "allow_actions": c.allow_actions, "created_at": c.created_at,
        "last_used_at": c.last_used_at, "expires_at": c.expires_at,
    }


def _title(name: str) -> str:
    tool = all_tools().get(name)
    return tool.title if tool else name


def _approval(a: Approval) -> dict:
    return {
        "id": str(a.id), "tool": a.tool, "title": _title(a.tool), "context": a.context,
        "arguments": redact(a.arguments), "status": a.shown_status,
        "requested_by": _name(a.requested_by), "created_at": a.created_at,
        "expires_at": a.expires_at, "decided_by": _name(a.decided_by), "decided_at": a.decided_at,
        "note": a.note, "result_error": a.result_error,
    }


@api_view(["GET"])
@permission_classes([IsStaff])
def overview(request):
    """Everything the Claude page shows, in one request."""
    user = request.user
    own = Q() if user.is_superuser else Q(user=user)
    asked = Q() if user.is_superuser else Q(requested_by=user)
    base = oauth.base_url(request._request)
    connections = Connection.objects.filter(
        own, ended_at__isnull=True, expires_at__gt=timezone.now()
    ).select_related("user", "client")
    approvals = Approval.objects.filter(asked).select_related(
        "requested_by", "decided_by", "connection"
    )
    calls = ToolCall.objects.filter(own).select_related("user")[:25]
    return Response({
        "url": f"{base}/mcp" if base else "",
        "actions_enabled": ConnectorSettings.load().actions_enabled,
        "can_switch_all": user.is_superuser,
        "connections": [_connection(c, user) for c in connections],
        "approvals": [_approval(a) for a in approvals[:50]],
        "calls": [
            {"id": str(c.id), "title": _title(c.tool), "person": c.user_name, "outcome": c.outcome,
             "outcome_display": c.get_outcome_display(), "error": c.error, "created_at": c.created_at}
            for c in calls
        ],
    })


@api_view(["POST"])
@permission_classes([IsStaff])
def switch_all(request):
    """Superusers: `{"enabled": false}` makes every connection read-only."""
    if not request.user.is_superuser:
        return Response({"detail": "Only a superuser can switch this for everybody."}, status=403)
    enabled = _flag(request, "enabled")
    row = ConnectorSettings.load()
    row.actions_enabled, row.updated_by = enabled, request.user
    row.save()
    _log(request, f"Switched actions through Claude {'on' if enabled else 'off'} for everybody")
    return Response({"actions_enabled": enabled})


def _mine_or_superuser(request, pk) -> Connection:
    rows = Connection.objects.select_related("user", "client").filter(ended_at__isnull=True)
    if not request.user.is_superuser:
        rows = rows.filter(user=request.user)
    return get_object_or_404(rows, pk=pk)


@api_view(["POST"])
@permission_classes([IsStaff])
def set_actions(request, pk):
    """`{"enabled": true}` lets one connection take actions."""
    connection = _mine_or_superuser(request, pk)
    enabled = _flag(request, "enabled")
    # Allowing is for the person it acts as. A superuser can only take it away.
    if enabled and connection.user_id != request.user.pk:
        return Response(
            {"detail": "Only the person who connected Claude can let it act as them."}, status=403
        )
    connection.allow_actions = enabled
    connection.save(update_fields=["allow_actions"])
    _log(request, f"{'Allowed' if enabled else 'Stopped'} actions through "
                  f"{_name(connection.user)}'s Claude")
    return Response(_connection(connection, request.user))


@api_view(["POST"])
@permission_classes([IsStaff])
def disconnect(request, pk):
    connection = _mine_or_superuser(request, pk)
    store.end_connection(connection)
    _log(request, f"Disconnected {_name(connection.user)}'s Claude")
    return Response({"ok": True})


# ---------------------------------------------------------------- approvals


def _to_decide(request, pk) -> Approval:
    rows = Approval.objects.select_related("requested_by", "decided_by", "connection", "call")
    if not request.user.is_superuser:
        rows = rows.filter(requested_by=request.user)
    return get_object_or_404(rows, pk=pk)


def _too_late(pk) -> Response:
    status = Approval.objects.select_related("connection").get(pk=pk).shown_status
    why = {
        "expired": "This request has expired. Ask Claude again if it is still needed.",
        "cancelled": "The Claude connection that asked for this has ended.",
    }.get(status, "This request has already been decided.")
    return Response({"detail": why}, status=409)


@api_view(["POST"])
@permission_classes([IsStaff])
def approve(request, pk):
    """Run it once, now, as the person approving: their own role applies."""
    from .mcp import check, run_action  # that module imports the tools, which import the API

    approval = _to_decide(request, pk)
    note = str(request.data.get("note") or "").strip()
    if not store.claim_approval(approval, request.user, note):
        return _too_late(pk)

    tool = all_tools().get(approval.tool)
    call = ToolCall.objects.create(
        connection=approval.connection, user=request.user, user_name=_name(request.user)[:150],
        tool=approval.tool, arguments=redact(approval.arguments),
    )
    status, error = None, ""
    try:
        if tool is None:
            raise BadArguments("Claude no longer has this tool.")
        problem = check(tool, approval.arguments)
        if problem:
            raise BadArguments(problem)
        answer = run_action(
            request._request, tool, approval.arguments,
            InProcessCall(user=request.user, record=call, approved=True),
        )
        status, error = answer.status, answer.error
        ok = answer.ok
    except BadArguments as exc:
        ok, error = False, str(exc)
    except Exception:
        logger.exception("Approved request %s failed", pk)
        ok, error = False, "It could not be done. The server log says why."
    Approval.objects.filter(pk=pk).update(
        status=Approval.Status.DONE if ok else Approval.Status.FAILED,
        call=call, result_status=status, result_error=error[:500],
    )
    if not ok and call.outcome == ToolCall.Outcome.STARTED:
        ToolCall.objects.filter(pk=call.pk).update(
            outcome=ToolCall.Outcome.FAILED, error=error[:500], finished_at=timezone.now()
        )
    _log(request, f"Approved Claude's request: {_title(approval.tool)}"
                  f" ({approval.context.get('record') or 'new record'})")
    approval = _to_decide(request, pk)
    return Response(_approval(approval))


@api_view(["POST"])
@permission_classes([IsStaff])
def reject(request, pk):
    approval = _to_decide(request, pk)
    if not store.reject_approval(approval, request.user, str(request.data.get("note") or "").strip()):
        return _too_late(pk)
    _log(request, f"Rejected Claude's request: {_title(approval.tool)}"
                  f" ({approval.context.get('record') or 'new record'})")
    return Response(_approval(_to_decide(request, pk)))
