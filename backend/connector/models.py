"""
What the Claude connector remembers.

Codes and tokens are random strings, kept only as SHA-256 hashes: a copy of
this database does not let anybody act as a member of staff.
"""

import uuid

from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone


class ConnectorSettings(models.Model):
    """One row: the switch that makes every connection read-only."""

    actions_enabled = models.BooleanField(default=True)
    updated_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    updated_at = models.DateTimeField(auto_now=True)

    @classmethod
    def load(cls) -> "ConnectorSettings":
        return cls.objects.get_or_create(pk=1)[0]


class Client(models.Model):
    """An app that registered itself to connect (RFC 7591). In practice, Claude."""

    client_id = models.CharField(max_length=80, unique=True)
    name = models.CharField(max_length=100)
    redirect_uris = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)


class Connection(models.Model):
    """One member of staff's Claude, connected once.

    Ended rather than deleted, so what was done through it can still be traced
    to it.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="claude_connections")
    client = models.ForeignKey(Client, on_delete=models.PROTECT, related_name="connections")
    #: Off means this connection can only read.
    allow_actions = models.BooleanField(default=False)
    #: Django's own session hash for the account when it connected. It is made
    #: from the password, so changing the password by any route ends this.
    auth_hash = models.CharField(max_length=128)
    created_at = models.DateTimeField(auto_now_add=True)
    last_used_at = models.DateTimeField(null=True, blank=True)
    #: However often it is refreshed, it never outlives this.
    expires_at = models.DateTimeField()
    ended_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    @property
    def is_open(self) -> bool:
        return self.ended_at is None and self.expires_at > timezone.now()


class AuthorizationCode(models.Model):
    """Handed to Claude after somebody agrees, and swapped once for tokens."""

    code_hash = models.CharField(max_length=64, unique=True)
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name="+")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="+")
    redirect_uri = models.CharField(max_length=500)
    code_challenge = models.CharField(max_length=128)
    allow_actions = models.BooleanField(default=False)
    resource = models.CharField(max_length=500, blank=True)
    auth_hash = models.CharField(max_length=128)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    connection = models.ForeignKey(
        Connection, null=True, blank=True, on_delete=models.CASCADE, related_name="+"
    )


class Token(models.Model):
    """An access or refresh token. A spent refresh token stays until it expires,
    so that somebody presenting it again is noticed."""

    class Kind(models.TextChoices):
        ACCESS = "access", "Access"
        REFRESH = "refresh", "Refresh"

    token_hash = models.CharField(max_length=64, unique=True)
    kind = models.CharField(max_length=10, choices=Kind.choices)
    connection = models.ForeignKey(Connection, on_delete=models.CASCADE, related_name="tokens")
    expires_at = models.DateTimeField(db_index=True)
    used_at = models.DateTimeField(null=True, blank=True)


class ToolCall(models.Model):
    """One action Claude asked for: written before it runs, finished afterwards."""

    class Outcome(models.TextChoices):
        STARTED = "started", "Started"
        DONE = "done", "Done"
        FAILED = "failed", "Failed"
        REFUSED = "refused", "Refused"
        PENDING = "pending_approval", "Sent for approval"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    connection = models.ForeignKey(
        Connection, null=True, on_delete=models.SET_NULL, related_name="calls"
    )
    user = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="+")
    user_name = models.CharField(max_length=150, blank=True)
    tool = models.CharField(max_length=80)
    #: Secrets are blanked before this is stored.
    arguments = models.JSONField(default=dict, blank=True)
    outcome = models.CharField(max_length=20, choices=Outcome.choices, default=Outcome.STARTED)
    status = models.PositiveSmallIntegerField(null=True, blank=True)
    error = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]


class CallActivity(models.Model):
    """Ties an activity log entry to the Claude call that caused it.

    Kept here rather than as a column on the log, so the log's own table is
    left alone.
    """

    activity = models.OneToOneField(
        "activity.ActivityLog", on_delete=models.CASCADE, related_name="claude_link"
    )
    call = models.ForeignKey(ToolCall, on_delete=models.CASCADE, related_name="activity")


class Approval(models.Model):
    """A change Claude may only ask for: it waits here for a person."""

    class Status(models.TextChoices):
        PENDING = "pending", "Waiting"
        RUNNING = "running", "Running"
        DONE = "done", "Approved and done"
        FAILED = "failed", "Approved, but it failed"
        REJECTED = "rejected", "Rejected"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    connection = models.ForeignKey(
        Connection, null=True, on_delete=models.SET_NULL, related_name="approvals"
    )
    call = models.ForeignKey(ToolCall, null=True, on_delete=models.SET_NULL, related_name="+")
    requested_by = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="claude_approvals"
    )
    tool = models.CharField(max_length=80)
    arguments = models.JSONField(default=dict)
    #: What the record was and what it said when Claude asked, for the person
    #: deciding: {"record": "Jane Doe", "now": {"role": "viewer"}}.
    context = models.JSONField(default=dict, blank=True)
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    decided_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    note = models.CharField(max_length=500, blank=True)
    result_status = models.PositiveSmallIntegerField(null=True, blank=True)
    result_error = models.CharField(max_length=500, blank=True)

    class Meta:
        ordering = ["-created_at"]

    @property
    def shown_status(self) -> str:
        """The status as a person should read it. A request nobody answered in
        time has expired; one whose connection has ended is cancelled."""
        if self.status == self.Status.PENDING:
            if self.expires_at <= timezone.now():
                return "expired"
            if self.connection is None or not self.connection.is_open:
                return "cancelled"
        return self.status
