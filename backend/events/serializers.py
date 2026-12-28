"""Events for the dashboard."""

from django.utils import timezone
from rest_framework import serializers

from accounts import policy
from api.admin_serializers import LabelledChoicesMixin
from scholarships.serializers import country_currency

from . import summary
from .models import (
    Event,
    EventAttendee,
    EventFeedback,
    EventRefund,
    EventSession,
    EventTask,
    add_usual_checklist,
)


def staff_name(user) -> str:
    return (user.get_full_name() or user.username) if user else ""


class EventSerializer(LabelledChoicesMixin, serializers.ModelSerializer):
    lead_name = serializers.SerializerMethodField()
    cohort_name = serializers.CharField(source="cohort.name", read_only=True, default="")
    office_name = serializers.CharField(source="office.name", read_only=True, default="")
    refunds_paid_by_name = serializers.SerializerMethodField()
    news_story_name = serializers.CharField(source="news_story.title", read_only=True, default="")
    checklist = serializers.SerializerMethodField()
    attended = serializers.SerializerMethodField()
    # Not a column. A new event starts with the usual checklist unless told
    # otherwise, e.g. when one that is already over is written up.
    usual_checklist = serializers.BooleanField(
        write_only=True, required=False, default=True,
        help_text="Start with the usual checklist. Only read when the event is created.",
    )

    class Meta:
        model = Event
        fields = "__all__"
        read_only_fields = ["closed_on", "created_at", "updated_at"]

    def get_lead_name(self, obj) -> str:
        return staff_name(obj.lead)

    def get_refunds_paid_by_name(self, obj) -> str:
        return staff_name(obj.refunds_paid_by)

    def get_checklist(self, obj) -> str:
        tasks = obj.tasks.all()
        done = sum(1 for task in tasks if task.is_done)
        return f"{done} of {len(tasks)}" if tasks else ""

    def get_attended(self, obj):
        came = sum(1 for a in obj.attendees.all() if a.status == EventAttendee.Status.ATTENDED)
        return came or None

    def validate(self, attrs):
        def value(name):
            return attrs[name] if name in attrs else getattr(self.instance, name, None)

        errors = {}
        first, last = value("starts_on"), value("ends_on")
        if last and not first:
            errors["starts_on"] = "Give the first day as well."
        elif last and last < first:
            errors["ends_on"] = "The last day is before the first."

        begins, ends = value("starts_at"), value("ends_at")
        if begins and ends and ends <= begins and (not last or last == first):
            errors["ends_at"] = "It ends before it starts."

        # Asked for only when the stage says so, so an idea can be one line.
        if value("stage") in Event.DATED and not first:
            errors.setdefault("starts_on", "An event needs a date before it can go to this stage.")
        if value("stage") == Event.Stage.CONFIRMED and not (value("venue") or "").strip():
            errors["venue"] = "An event needs a venue before it is confirmed."
        if errors:
            raise serializers.ValidationError(errors)
        return attrs

    def _dress(self, validated, instance=None):
        """What follows from the rest, so nobody has to type it."""
        stage = validated.get("stage", getattr(instance, "stage", ""))
        closed = getattr(instance, "closed_on", None)
        if stage == Event.Stage.CLOSED:
            validated["closed_on"] = closed or timezone.localdate()
        elif closed:
            validated["closed_on"] = None
        if not validated.get("currency", getattr(instance, "currency", "")):
            country = validated.get("country", getattr(instance, "country", ""))
            validated["currency"] = country_currency(country)
        return validated

    def create(self, validated_data):
        usual = validated_data.pop("usual_checklist", True)
        event = super().create(self._dress(validated_data))
        if usual:
            add_usual_checklist(event)
        return event

    def update(self, instance, validated_data):
        validated_data.pop("usual_checklist", None)
        return super().update(instance, self._dress(validated_data, instance))


class EventDetailSerializer(EventSerializer):
    """One event in full, with what its sheets add up to."""

    summary = serializers.SerializerMethodField()

    def get_summary(self, obj) -> dict:
        request = self.context.get("request")
        return summary.of(obj, getattr(request, "user", None))


class _OfEventSerializer(LabelledChoicesMixin, serializers.ModelSerializer):
    """A row on an event's sheet."""

    event_name = serializers.CharField(source="event.name", read_only=True)

    def validate_event(self, event):
        # The list is country-scoped; without this a row could still be written
        # onto another office's event by guessing its id.
        user = getattr(self.context.get("request"), "user", None)
        if user is not None and not policy.scope(
            user, Event.objects.filter(pk=event.pk), "events"
        ).exists():
            raise serializers.ValidationError("That event is not one you can open.")
        return event

    def value(self, attrs, name):
        return attrs[name] if name in attrs else getattr(self.instance, name, None)


class EventTaskSerializer(_OfEventSerializer):
    owner_name = serializers.SerializerMethodField()
    due = serializers.DateField(read_only=True)
    is_overdue = serializers.BooleanField(read_only=True)

    class Meta:
        model = EventTask
        fields = "__all__"
        read_only_fields = ["done_on", "created_at", "updated_at"]

    def get_owner_name(self, obj) -> str:
        return staff_name(obj.owner)

    def _stamp(self, validated, was_done=False):
        if "is_done" in validated and validated["is_done"] != was_done:
            validated["done_on"] = timezone.localdate() if validated["is_done"] else None
        return validated

    def create(self, validated_data):
        return super().create(self._stamp(validated_data))

    def update(self, instance, validated_data):
        return super().update(instance, self._stamp(validated_data, instance.is_done))


class EventSessionSerializer(_OfEventSerializer):
    class Meta:
        model = EventSession
        fields = "__all__"
        read_only_fields = ["created_at", "updated_at"]

    def validate(self, attrs):
        begins, ends = self.value(attrs, "starts_at"), self.value(attrs, "ends_at")
        if begins and ends and ends <= begins:
            raise serializers.ValidationError({"ends_at": "It ends before it starts."})
        return attrs


class EventAttendeeSerializer(_OfEventSerializer):
    school_name = serializers.CharField(source="school.name", read_only=True, default="")
    # The one column a list has room for: the school, or whatever was written.
    came_from = serializers.SerializerMethodField()

    class Meta:
        model = EventAttendee
        fields = "__all__"
        read_only_fields = ["created_at", "updated_at"]

    def get_came_from(self, obj) -> str:
        return obj.school.name if obj.school_id else obj.organisation

    def create(self, validated_data):
        # A name added while planning is an invitation. One added on the day or
        # afterwards is being copied off the attendance list.
        if "status" not in validated_data and validated_data["event"].stage in Event.HAPPENED:
            validated_data["status"] = EventAttendee.Status.ATTENDED
        return super().create(validated_data)


class EventRefundSerializer(_OfEventSerializer):
    class Meta:
        model = EventRefund
        fields = "__all__"
        read_only_fields = ["created_at", "updated_at"]

    def validate(self, attrs):
        event, attendee = self.value(attrs, "event"), self.value(attrs, "attendee")
        if attendee and event and attendee.event_id != event.pk:
            raise serializers.ValidationError(
                {"attendee": "That person is on another event's attendance list."}
            )
        if not (self.value(attrs, "name") or "").strip():
            if not attendee:
                raise serializers.ValidationError({"name": "Say who was paid."})
            attrs["name"] = attendee.name
        if not self.value(attrs, "currency"):
            attrs["currency"] = event.currency
            if not attrs["currency"]:
                raise serializers.ValidationError(
                    {"currency": "Say which currency this amount is in."}
                )
        return attrs


class EventFeedbackSerializer(_OfEventSerializer):
    class Meta:
        model = EventFeedback
        fields = "__all__"
        read_only_fields = ["created_at", "updated_at"]

    def validate(self, attrs):
        answers = [name for name, _ in EventFeedback.RATINGS] + [
            "most_useful", "do_better", "problem_to_solve", "come_again", "mentoring",
        ]
        if not any(self.value(attrs, name) not in (None, "") for name in answers):
            raise serializers.ValidationError(
                {"overall": "This form is empty. Enter at least one answer."}
            )
        return attrs
