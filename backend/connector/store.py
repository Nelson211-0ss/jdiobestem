"""Codes, tokens and connections: making them, checking them, ending them."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from datetime import timedelta

from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import Approval, AuthorizationCode, Client, Connection, Token

ACCESS_TTL = timedelta(hours=1)
REFRESH_TTL = timedelta(days=30)
#: Then the person connects again, however often it was refreshed.
CONNECTION_TTL = timedelta(days=90)
CODE_TTL = timedelta(minutes=5)
UNUSED_CLIENT_TTL = timedelta(hours=24)
APPROVAL_TTL = timedelta(hours=48)


def sha256(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def new_secret(prefix: str) -> str:
    return f"{prefix}_{secrets.token_urlsafe(32)}"


def pkce_s256(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode()).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode()


def may_connect(user: User) -> bool:
    return bool(user.is_active and user.is_staff)


# ---------------------------------------------------------------- clients


def register_client(name: str, redirect_uris: list[str]) -> Client:
    # Registration is open, so apps that never went on to connect are cleared.
    Client.objects.filter(
        created_at__lt=timezone.now() - UNUSED_CLIENT_TTL, connections__isnull=True
    ).delete()
    return Client.objects.create(
        client_id=new_secret("jdiobe_client"), name=name, redirect_uris=redirect_uris
    )


# ---------------------------------------------------------------- codes


def create_code(client: Client, user: User, *, redirect_uri: str, code_challenge: str,
                allow_actions: bool, resource: str) -> str:
    AuthorizationCode.objects.filter(expires_at__lt=timezone.now() - timedelta(days=1)).delete()
    code = new_secret("jdiobe_code")
    AuthorizationCode.objects.create(
        code_hash=sha256(code),
        client=client,
        user=user,
        redirect_uri=redirect_uri,
        code_challenge=code_challenge,
        allow_actions=allow_actions,
        resource=resource,
        auth_hash=user.get_session_auth_hash(),
        expires_at=timezone.now() + CODE_TTL,
    )
    return code


def redeem_code(code: str) -> AuthorizationCode | None:
    """The code, marked used. None when it is unknown, used or too old.

    A used code turning up again means it leaked, so the connection it made is
    ended (RFC 6749, section 4.1.2).
    """
    now = timezone.now()
    found = AuthorizationCode.objects.select_related("client", "user", "connection").filter(
        code_hash=sha256(code)
    )
    # One UPDATE decides who gets it, so two at once cannot both succeed.
    if found.filter(used_at__isnull=True, expires_at__gt=now).update(used_at=now):
        return found.get()
    replayed = found.first()
    if replayed and replayed.used_at and replayed.connection:
        end_connection(replayed.connection)
    return None


# ---------------------------------------------------------------- connections and tokens


@transaction.atomic
def open_connection(code: AuthorizationCode) -> Connection:
    connection = Connection.objects.create(
        user=code.user,
        client=code.client,
        allow_actions=code.allow_actions,
        auth_hash=code.auth_hash,
        expires_at=timezone.now() + CONNECTION_TTL,
    )
    code.connection = connection
    code.save(update_fields=["connection"])
    return connection


def issue_tokens(connection: Connection) -> dict:
    now = timezone.now()
    Token.objects.filter(expires_at__lt=now).delete()
    access, refresh = new_secret("jdiobe_at"), new_secret("jdiobe_rt")
    access_until = min(now + ACCESS_TTL, connection.expires_at)
    Token.objects.bulk_create([
        Token(token_hash=sha256(access), kind=Token.Kind.ACCESS, connection=connection,
              expires_at=access_until),
        Token(token_hash=sha256(refresh), kind=Token.Kind.REFRESH, connection=connection,
              expires_at=min(now + REFRESH_TTL, connection.expires_at)),
    ])
    return {
        "access_token": access,
        "refresh_token": refresh,
        "expires_in": max(0, int((access_until - now).total_seconds())),
    }


def still_valid(connection: Connection) -> bool:
    """Whether the account behind a connection may still use it. Read fresh on
    every call, so taking somebody's access away stops Claude at once."""
    return (
        connection.is_open
        and may_connect(connection.user)
        and hmac.compare_digest(connection.auth_hash, connection.user.get_session_auth_hash())
    )


def refresh_tokens(refresh: str, client: Client) -> tuple[Connection, dict] | None:
    """New tokens for a refresh token, which is spent by using it.

    A spent one presented again means it leaked, so the whole connection is
    ended and both holders have to sign in (OAuth 2.1, section 4.3.1).
    """
    now = timezone.now()
    found = Token.objects.select_related("connection__user").filter(
        token_hash=sha256(refresh), kind=Token.Kind.REFRESH
    )
    token = found.first()
    if token is None or token.connection.client_id != client.pk:
        return None
    connection = token.connection
    if not found.filter(used_at__isnull=True, expires_at__gt=now).update(used_at=now):
        if Token.objects.filter(pk=token.pk, used_at__isnull=False).exists():
            end_connection(connection)
        return None
    if not still_valid(connection):
        end_connection(connection)
        return None
    return connection, issue_tokens(connection)


def connection_for(access: str) -> Connection | None:
    now = timezone.now()
    token = (
        Token.objects.select_related("connection__user__staff_profile", "connection__client")
        .filter(token_hash=sha256(access), kind=Token.Kind.ACCESS, expires_at__gt=now)
        .first()
    )
    if token is None:
        return None
    connection = token.connection
    if not still_valid(connection):
        end_connection(connection)
        return None
    # Once a minute is often enough to say when it was last used.
    Connection.objects.filter(
        Q(last_used_at__isnull=True) | Q(last_used_at__lt=now - timedelta(minutes=1)),
        pk=connection.pk,
    ).update(last_used_at=now)
    return connection


@transaction.atomic
def end_connection(connection: Connection) -> None:
    Connection.objects.filter(pk=connection.pk, ended_at__isnull=True).update(
        ended_at=timezone.now()
    )
    Token.objects.filter(connection=connection).delete()


def end_all_for(user: User) -> int:
    """Disconnect every Claude this person connected. Returns how many."""
    still_open = list(
        Connection.objects.filter(user=user, ended_at__isnull=True, expires_at__gt=timezone.now())
    )
    for connection in still_open:
        end_connection(connection)
    return len(still_open)


def end_for_token(value: str) -> None:
    """RFC 7009: giving back either token ends the connection."""
    token = Token.objects.select_related("connection").filter(token_hash=sha256(value)).first()
    if token:
        end_connection(token.connection)


# ---------------------------------------------------------------- approvals


def claim_approval(approval: Approval, user: User, note: str) -> bool:
    """Waiting to running, in one UPDATE: the only way a request starts, so
    approving it twice at the same moment still runs it once."""
    now = timezone.now()
    return bool(
        Approval.objects.filter(
            pk=approval.pk,
            status=Approval.Status.PENDING,
            expires_at__gt=now,
            connection__ended_at__isnull=True,
            connection__expires_at__gt=now,
        ).update(
            status=Approval.Status.RUNNING, decided_by=user, decided_at=now, note=note[:500]
        )
    )


def reject_approval(approval: Approval, user: User, note: str) -> bool:
    return bool(
        Approval.objects.filter(pk=approval.pk, status=Approval.Status.PENDING).update(
            status=Approval.Status.REJECTED,
            decided_by=user,
            decided_at=timezone.now(),
            note=note[:500],
        )
    )
