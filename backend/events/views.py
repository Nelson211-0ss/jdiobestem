"""Events and the calendar, for the dashboard."""

from datetime import timedelta

import django_filters
from django.db.models import ProtectedError
from django.db.models.functions import Coalesce
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from accounts import policy
from activity.recorder import LoggedViewSetMixin
from api.permissions import ResourcePermission
from core.exporting import ExportableMixin

from . import summary
from .models import (
    Event,
    EventAttendee,
    EventFeedback,
    EventRefund,
    EventSession,
    EventTask,
)
from .serializers import (
    EventAttendeeSerializer,
    EventDetailSerializer,
    EventFeedbackSerializer,
    EventRefundSerializer,
    EventSerializer,
    EventSessionSerializer,
    EventTaskSerializer,
)

#: The most a calendar will draw at once. A month view asks for six weeks.
CALENDAR_DAYS = 400


class SheetPagination(PageNumberPagination):
    """25 to a page like everything else, unless a whole sheet is asked for:
    an attendance list is read in one go."""

    page_size = 25
    page_size_query_param = "page_size"
    max_page_size = 500


class ScopedViewSet(ExportableMixin, LoggedViewSetMixin, viewsets.ModelViewSet):
    """Whether the action is allowed, then which rows are in view."""

    permission_classes = [ResourcePermission]
    resource: str = ""

    def get_queryset(self):
        return policy.scope(self.request.user, super().get_queryset(), self.resource)


def clock(value) -> str:
    return value.strftime("%H:%M") if value else ""


def hours(row) -> str:
    return " to ".join(t for t in (clock(row.starts_at), clock(row.ends_at)) if t)


class EventFilter(django_filters.FilterSet):
    when = django_filters.ChoiceFilter(
        method="filter_when",
        choices=[("upcoming", "Coming up"), ("past", "Past"), ("undated", "No date yet")],
    )

    class Meta:
        model = Event
        fields = ["stage", "kind", "country", "cohort", "lead"]

    def filter_when(self, queryset, name, value):
        if value == "undated":
            return queryset.filter(starts_on=None).exclude(stage__in=Event.FINISHED)
        queryset = queryset.annotate(last=Coalesce("ends_on", "starts_on"))
        today = timezone.localdate()
        if value == "past":
            return queryset.filter(last__lt=today)
        # Soonest first: the only list of events read forwards.
        return (
            queryset.filter(last__gte=today)
            .exclude(stage__in=Event.FINISHED)
            .order_by("starts_on", "starts_at", "id")
        )


class EventViewSet(ScopedViewSet):
    queryset = Event.objects.select_related(
        "lead", "cohort", "office", "news_story", "refunds_paid_by", "refund_expense"
    ).prefetch_related("tasks", "attendees")
    resource = "events"
    serializer_class = EventSerializer
    filterset_class = EventFilter
    search_fields = ["name", "theme", "aim", "venue", "town"]
    ordering_fields = ["starts_on", "name", "created_at"]
    # No default here: the model's order puts ideas first and then the latest,
    # and `when=upcoming` reads forwards. A default would override both.
    ordering = None

    def get_serializer_class(self):
        return EventDetailSerializer if self.action == "retrieve" else EventSerializer

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return Response(
                {"detail": (
                    "This event has refunds recorded, which are evidence of money paid. "
                    "Cancel the event instead, or remove the refunds first."
                )},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=False, methods=["get"])
    def calendar(self, request):
        """
        What falls between two dates: events, and checklist items due.

        `?from=2026-12-01&to=2027-01-05`, both included. Without them, the next
        ninety days. Ideas nobody has dated come back separately, because a
        calendar that leaves them out is where they get forgotten.
        """
        today = timezone.localdate()
        try:
            start = parse_date(request.query_params.get("from", "")) or today
            end = parse_date(request.query_params.get("to", "")) or start + timedelta(days=90)
        except ValueError:
            return Response({"detail": "Dates are written 2026-12-28."}, status=400)
        if end < start or (end - start).days > CALENDAR_DAYS:
            return Response(
                {"detail": f"Ask for up to {CALENDAR_DAYS} days, first date first."}, status=400
            )

        events = self.get_queryset().prefetch_related(None)
        dated = events.annotate(last=Coalesce("ends_on", "starts_on")).filter(
            starts_on__lte=end, last__gte=start
        )
        data = {
            "from": start.isoformat(),
            "to": end.isoformat(),
            # The office's today, not the web server's.
            "today": today.isoformat(),
            "events": [self._on_calendar(e) for e in dated.order_by("starts_on", "starts_at", "id")],
            "undated": [
                self._on_calendar(e)
                for e in events.filter(starts_on=None).exclude(stage__in=Event.FINISHED).order_by("id")
            ],
            "tasks": [],
        }
        if policy.can(request.user, "event-tasks", "view"):
            # `due` follows the event's date, so it is worked out here rather
            # than by the database. Open items of live events only.
            tasks = (
                EventTask.objects.filter(event__in=events.exclude(stage__in=Event.FINISHED))
                .filter(is_done=False)
                .select_related("event", "owner")
            )
            due = sorted(
                (t for t in tasks if t.due and start <= t.due <= end),
                key=lambda t: (t.due, t.event_id, t.order, t.pk),
            )
            data["tasks"] = [
                {
                    "id": t.pk,
                    "title": t.title,
                    "due": t.due.isoformat(),
                    "is_overdue": t.is_overdue,
                    "owner": (t.owner.get_full_name() or t.owner.username) if t.owner_id else "",
                    "event": t.event_id,
                    "event_name": t.event.name,
                }
                for t in due
            ]
        return Response(data)

    @staticmethod
    def _on_calendar(event):
        return {
            "id": event.pk,
            "name": event.name,
            "kind": event.kind,
            "kind_display": event.get_kind_display(),
            "stage": event.stage,
            "stage_display": event.get_stage_display(),
            "starts_on": event.starts_on.isoformat() if event.starts_on else None,
            "ends_on": event.last_day.isoformat() if event.last_day else None,
            "starts_at": clock(event.starts_at),
            "ends_at": clock(event.ends_at),
            "venue": ", ".join(bit for bit in (event.venue, event.town) if bit),
            "country": event.country,
        }

    def export_detail_tables(self, obj):
        """
        The event as a report: the programme, who came, what it cost and what
        people said.

        Phone numbers, addresses and whoever gave their contact details on a
        feedback form are left off. A report gets passed on.
        """
        user = self.request.user
        sums = summary.of(obj, user)
        tables = []
        if policy.can(user, "event-sessions", "view"):
            tables.append((
                "Programme",
                [("time", "Time"), ("title", "What"), ("speaker", "Led by"),
                 ("status", "How it went"), ("note", "Note")],
                [
                    {"time": hours(s), "title": s.title, "speaker": s.speaker,
                     "status": s.get_status_display(), "note": s.note}
                    for s in obj.sessions.all()
                ],
            ))
        if policy.can(user, "event-attendees", "view"):
            tables.append((
                f"Attendance ({sums['people']['attended']})",
                [("name", "Name"), ("role", "As"), ("from", "School or organisation"),
                 ("time_in", "Time in")],
                [
                    {"name": a.name, "role": a.get_role_display(),
                     "from": a.school.name if a.school_id else a.organisation,
                     "time_in": clock(a.time_in)}
                    for a in obj.attendees.select_related("school")
                    if a.status == EventAttendee.Status.ATTENDED
                ],
            ))
        if sums["refunds"] and sums["refunds"]["count"]:
            tables.append((
                f"Transport refunds ({sums['refunds']['total']})",
                [("name", "Paid to"), ("amount", "Amount"), ("signed", "Signed")],
                [
                    {"name": r.name, "amount": r.amount, "currency": r.currency,
                     "signed": "Yes" if r.signed else "No"}
                    for r in obj.refunds.all()
                ],
            ))
        if sums["costs"] and sums["costs"]["rows"]:
            tables.append((
                f"Costs ({sums['costs']['total']})",
                [("date", "Date"), ("name", "What"), ("amount", "Amount"), ("approval", "Approval")],
                sums["costs"]["rows"],
            ))
        if sums["feedback"]["count"] and policy.can(user, "event-feedback", "view"):
            forms = sums["feedback"]["count"]
            tables.append((
                f"Feedback ({forms} {'form' if forms == 1 else 'forms'}, out of 5)",
                [("label", "About"), ("average", "Average"), ("answers", "Answers")],
                sums["feedback"]["ratings"],
            ))
            said = [
                {"about": about, "said": text}
                for about, field in (("Most useful", "most_useful"), ("Do better", "do_better"),
                                     ("Problem to solve", "problem_to_solve"))
                for f in obj.feedback.all()
                if (text := getattr(f, field).strip())
            ]
            if said:
                tables.append(("In their words", [("about", "Question"), ("said", "Answer")], said))
        return [table for table in tables if table[2]]


class SheetViewSet(ScopedViewSet):
    """A sheet belonging to one event. `?event=12` is how it is always read."""

    pagination_class = SheetPagination


class EventTaskViewSet(SheetViewSet):
    queryset = EventTask.objects.select_related("event", "owner")
    resource = "event-tasks"
    serializer_class = EventTaskSerializer
    filterset_fields = ["event", "phase", "is_done", "owner"]
    search_fields = ["title", "notes", "event__name"]
    ordering_fields = ["order", "created_at"]
    ordering = ["order", "id"]


class EventSessionViewSet(SheetViewSet):
    queryset = EventSession.objects.select_related("event")
    resource = "event-sessions"
    serializer_class = EventSessionSerializer
    filterset_fields = ["event", "status"]
    search_fields = ["title", "speaker", "note", "event__name"]
    ordering_fields = ["starts_at", "order"]
    ordering = None


class EventAttendeeViewSet(SheetViewSet):
    queryset = EventAttendee.objects.select_related("event", "school")
    resource = "event-attendees"
    serializer_class = EventAttendeeSerializer
    filterset_fields = [
        "event", "role", "status", "school", "for_interview", "student", "mentee", "mentor",
    ]
    search_fields = ["name", "organisation", "school__name", "event__name"]
    ordering_fields = ["name", "time_in", "created_at"]
    ordering = ["id"]


class EventRefundViewSet(SheetViewSet):
    queryset = EventRefund.objects.select_related("event", "attendee")
    resource = "event-refunds"
    serializer_class = EventRefundSerializer
    filterset_fields = ["event", "attendee", "signed"]
    search_fields = ["name", "notes", "event__name"]
    ordering_fields = ["name", "amount", "created_at"]
    ordering = ["id"]


class EventFeedbackViewSet(SheetViewSet):
    queryset = EventFeedback.objects.select_related("event")
    resource = "event-feedback"
    serializer_class = EventFeedbackSerializer
    filterset_fields = ["event", "role", "come_again", "mentoring"]
    search_fields = ["most_useful", "do_better", "problem_to_solve", "event__name"]
    ordering_fields = ["created_at", "overall"]
    ordering = ["id"]
