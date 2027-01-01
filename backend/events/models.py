"""
Events, from the first idea to the closing note.

A mentorship session, a school visit, a fair: each starts as somebody's idea,
is planned, happens on a day, and leaves papers behind. Those papers are what
is modelled here, one table per sheet the Foundation already uses:

  * the planning checklist        -> EventTask
  * the printed programme         -> EventSession
  * the attendance list           -> EventAttendee
  * the transport refund sheet    -> EventRefund
  * the feedback form             -> EventFeedback

What already has a home stays there. A school is a `School`, a cost is an
`Expense`, a write-up is a `NewsStory`; an event points at them.

No table here has a file field, on purpose. Uploads go to a bucket anyone with
the link can read, and these sheets carry children's names, phone numbers and
signatures. `papers_location` says where the signed originals are kept instead.
"""

from datetime import timedelta

from django.contrib.auth.models import User
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from core.countries import country_field
from core.models import TimeStampedModel
from core.validators import phone_validator


class Event(TimeStampedModel):
    class Kind(models.TextChoices):
        MENTORSHIP = "mentorship", "Mentorship session"
        SCIENCE_FAIR = "science_fair", "Science fair"
        WORKSHOP = "workshop", "Workshop or training"
        SCHOOL_VISIT = "school_visit", "School visit"
        OUTREACH = "outreach", "Community outreach"
        MEETING = "meeting", "Meeting"
        FUNDRAISER = "fundraiser", "Fundraiser"
        OTHER = "other", "Other"

    class Stage(models.TextChoices):
        """In order. An event can move back as well as forward."""

        IDEA = "idea", "Idea"
        PLANNING = "planning", "Planning"
        CONFIRMED = "confirmed", "Confirmed"
        ON_THE_DAY = "on_the_day", "On the day"
        WRAP_UP = "wrap_up", "Wrap-up"
        CLOSED = "closed", "Closed"
        CANCELLED = "cancelled", "Cancelled"

    #: Stages that make no sense for an event nobody has put a date to.
    DATED = (Stage.CONFIRMED, Stage.ON_THE_DAY, Stage.WRAP_UP, Stage.CLOSED)
    #: From here on, somebody written on the list was in the room.
    HAPPENED = (Stage.ON_THE_DAY, Stage.WRAP_UP, Stage.CLOSED)
    #: Nothing further is expected of these.
    FINISHED = (Stage.CLOSED, Stage.CANCELLED)

    name = models.CharField(max_length=200, help_text="e.g. Mentorship session, March 2027.")
    kind = models.CharField(
        max_length=20, choices=Kind.choices, default=Kind.MENTORSHIP, db_index=True
    )
    stage = models.CharField(
        max_length=20, choices=Stage.choices, default=Stage.IDEA, db_index=True
    )

    # The idea.
    theme = models.CharField(max_length=300, blank=True)
    aim = models.TextField(blank=True, help_text="What it is for, and who it is for.")
    lead = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="events_led",
        help_text="Who is running it.",
    )
    cohort = models.ForeignKey(
        "programmes.Cohort", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="events",
    )

    # When and where. All blank while it is only an idea.
    starts_on = models.DateField(null=True, blank=True, db_index=True)
    ends_on = models.DateField(
        null=True, blank=True, help_text="Only if it runs over more than one day."
    )
    starts_at = models.TimeField(null=True, blank=True)
    ends_at = models.TimeField(null=True, blank=True)
    venue = models.CharField(max_length=200, blank=True)
    town = models.CharField(max_length=120, blank=True)
    country = country_field()
    office = models.ForeignKey(
        "operations.Office", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    expected_people = models.PositiveIntegerField(null=True, blank=True)
    budget = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0)],
    )
    currency = models.CharField(
        max_length=3, blank=True,
        help_text="Left blank, it is the currency of the event's country.",
    )

    # The foot of the refund sheet: who handed the money over, and that they
    # signed for it. Then the expense that puts the same money in the books.
    refunds_paid_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="event_refunds_paid",
        help_text="Who paid the refunds out.",
    )
    refunds_paid_on = models.DateField(null=True, blank=True)
    refunds_signed_off = models.BooleanField(
        default=False, help_text="Whether they have signed and dated the refund sheet."
    )
    refund_expense = models.ForeignKey(
        "operations.Expense", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="refunds_for_events",
        help_text="The expense that records these refunds.",
    )

    # The wrap-up.
    outcome = models.TextField(blank=True, help_text="What came of it.")
    do_differently = models.TextField(blank=True, help_text="What to do differently next time.")
    papers_location = models.CharField(
        max_length=300, blank=True,
        help_text="Where the signed sheets are kept, e.g. Jinja office, 2026 events file.",
    )
    photos_link = models.URLField(
        max_length=500, blank=True, help_text="A link to the photo folder, not to one photo."
    )
    news_story = models.ForeignKey(
        "content_cms.NewsStory", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="events", help_text="The story about it on the website.",
    )
    closed_on = models.DateField(null=True, blank=True, editable=False)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = [models.F("starts_on").desc(nulls_first=True), "-id"]

    def __str__(self):
        return self.name

    @property
    def last_day(self):
        return self.ends_on or self.starts_on


class _OfEvent(TimeStampedModel):
    """A row on one of an event's sheets. Its country is the event's, so the
    activity log files it with the right office."""

    class Meta:
        abstract = True

    @property
    def country(self):
        return self.event.country


class EventTask(_OfEvent):
    """One line of the checklist."""

    class Phase(models.TextChoices):
        BEFORE = "before", "Before"
        ON_THE_DAY = "on_the_day", "On the day"
        AFTER = "after", "After"

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="tasks")
    title = models.CharField(max_length=200)
    phase = models.CharField(max_length=20, choices=Phase.choices, default=Phase.BEFORE)
    owner = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="event_tasks"
    )
    due_on = models.DateField(
        null=True, blank=True, help_text="Left blank, it follows the event's own date."
    )
    # Kept as a distance rather than a date, so moving the event moves the
    # whole checklist with it.
    days_from_event = models.SmallIntegerField(
        null=True, blank=True, help_text="-14 is two weeks before, 3 is three days after."
    )
    is_done = models.BooleanField(default=False, db_index=True)
    done_on = models.DateField(null=True, blank=True, editable=False)
    notes = models.TextField(blank=True)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return self.title

    @property
    def due(self):
        """The date it is wanted by, or None while nobody can say."""
        if self.due_on:
            return self.due_on
        if self.days_from_event is None or not self.event.starts_on:
            return None
        # Days before count from the first day, days after from the last.
        anchor = self.event.starts_on if self.days_from_event <= 0 else self.event.last_day
        return anchor + timedelta(days=self.days_from_event)

    @property
    def is_overdue(self):
        return bool(
            not self.is_done
            and self.event.stage not in Event.FINISHED
            and self.due
            and self.due < timezone.localdate()
        )


class EventSession(_OfEvent):
    """One line of the printed programme, and whether it went as printed."""

    class Status(models.TextChoices):
        PLANNED = "planned", "Planned"
        DONE = "done", "Done"
        CHANGED = "changed", "Done, with changes"
        SKIPPED = "skipped", "Did not happen"

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="sessions")
    # Which day, for an event that runs over several.
    day = models.DateField(null=True, blank=True, help_text="Only for an event of several days.")
    starts_at = models.TimeField(null=True, blank=True)
    ends_at = models.TimeField(null=True, blank=True)
    title = models.CharField(max_length=200)
    speaker = models.CharField(max_length=200, blank=True, help_text="Who leads it.")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PLANNED)
    note = models.CharField(
        max_length=300, blank=True, help_text="What changed on the day, e.g. who spoke instead."
    )
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = [
            models.F("day").asc(nulls_first=True),
            models.F("starts_at").asc(nulls_last=True), "order", "id",
        ]

    def __str__(self):
        return self.title


class PersonRole(models.TextChoices):
    """Who somebody was there as. Shared by the attendance list and refunds."""

    STUDENT = "student", "Student"
    GUARDIAN = "guardian", "Parent or guardian"
    TEACHER = "teacher", "Teacher"
    MENTOR = "mentor", "Mentor"
    STAFF = "staff", "Staff or volunteer"
    GUEST = "guest", "Guest"
    MEDIA = "media", "Media"


class EventAttendee(_OfEvent):
    """One line of the attendance list, or of the invitation list before it."""

    class Status(models.TextChoices):
        INVITED = "invited", "Invited"
        CONFIRMED = "confirmed", "Coming"
        ATTENDED = "attended", "Attended"
        ABSENT = "absent", "Did not come"

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="attendees")
    name = models.CharField(max_length=200)
    role = models.CharField(
        max_length=20, choices=PersonRole.choices, default=PersonRole.STUDENT, db_index=True
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.INVITED, db_index=True
    )
    school = models.ForeignKey(
        "programmes.School", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="event_attendees",
    )
    organisation = models.CharField(
        max_length=200, blank=True, help_text="If it is not one of the schools on record."
    )
    address = models.CharField(max_length=200, blank=True, help_text="As written on the sheet.")
    phone = models.CharField(max_length=50, blank=True, validators=[phone_validator])
    time_in = models.TimeField(null=True, blank=True)
    signed = models.BooleanField(default=False, help_text="Whether they signed the sheet.")
    for_interview = models.BooleanField(
        default=False, help_text="Whether they are down to speak to the press."
    )

    # The same person elsewhere in the dashboard, where there is one.
    student = models.ForeignKey(
        "scholarships.Student", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="events_attended", help_text="If they are on a bursary.",
    )
    mentee = models.ForeignKey(
        "programmes.Mentee", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="events_attended",
    )
    mentor = models.ForeignKey(
        "programmes.Mentor", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="events_attended",
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.name


class EventRefund(_OfEvent):
    """
    One line of the transport refund sheet: who was paid what, and that they
    signed for it.

    The sheet, not the books. The Foundation's money is counted from expenses,
    and `Event.refund_expense` says which expense carries these, so the same
    shillings are never added up twice.
    """

    # Not CASCADE: this is the evidence for money that went out.
    event = models.ForeignKey(Event, on_delete=models.PROTECT, related_name="refunds")
    attendee = models.ForeignKey(
        EventAttendee, null=True, blank=True, on_delete=models.SET_NULL, related_name="refunds",
        help_text="Their line on the attendance list.",
    )
    # Kept even when it is linked, so the line still says who was paid if the
    # attendance list is corrected later.
    name = models.CharField(max_length=200, blank=True, help_text="As written on the sheet.")
    amount = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(1)]
    )
    currency = models.CharField(max_length=3, blank=True)
    signed = models.BooleanField(
        default=False, help_text="Whether they signed to say they received it."
    )
    notes = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.name}: {self.currency} {self.amount:,.2f}".replace(":  ", ": ")


def _rating(label):
    return models.PositiveSmallIntegerField(
        label, null=True, blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        help_text="1 is poor, 5 is excellent. Blank if they left it out.",
    )


class EventFeedback(_OfEvent):
    """
    One feedback form.

    The form tells people they need not give a name, so nothing here points at
    the attendance list and nothing asks who it was. The contact fields are
    only for somebody who wrote their details in themselves.
    """

    class Role(models.TextChoices):
        MENTOR = "mentor", "Mentor"
        MENTEE = "mentee", "Mentee"
        TEACHER = "teacher", "Teacher"
        GUARDIAN = "guardian", "Parent or guardian"
        GUEST = "guest", "Guest"

    class ComeAgain(models.TextChoices):
        YES = "yes", "Yes"
        MAYBE = "maybe", "Maybe"
        NO = "no", "No"

    class Mentoring(models.TextChoices):
        HAVE = "have", "Have a mentor"
        BE = "be", "Be a mentor"
        NOT_NOW = "not_now", "Not now"

    #: The five lines of the form, in its order.
    RATINGS = (
        ("overall", "The session overall"),
        ("topics", "The topics covered"),
        ("mentor_time", "Time to talk with a mentor or mentee"),
        ("clarity", "How clearly things were explained"),
        ("venue", "The venue and organisation"),
    )

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="feedback")
    role = models.CharField(max_length=20, choices=Role.choices, blank=True)
    overall = _rating("the session overall")
    topics = _rating("the topics covered")
    mentor_time = _rating("time to talk with a mentor or mentee")
    clarity = _rating("how clearly things were explained")
    venue = _rating("the venue and organisation")
    most_useful = models.TextField(blank=True)
    do_better = models.TextField(blank=True)
    problem_to_solve = models.TextField(blank=True)
    come_again = models.CharField(max_length=10, choices=ComeAgain.choices, blank=True)
    mentoring = models.CharField(max_length=10, choices=Mentoring.choices, blank=True)
    contact_name = models.CharField(
        max_length=200, blank=True, help_text="Only if they wrote it on the form."
    )
    contact_details = models.CharField(
        max_length=200, blank=True, help_text="Phone or email, only if they wrote it on the form."
    )

    class Meta:
        ordering = ["id"]
        verbose_name_plural = "event feedback"

    def __str__(self):
        who = self.get_role_display().lower()
        return f"Feedback from a {who}" if who else "Feedback form"


#: The usual checklist: what a session has needed, phrased so that it fits any
#: event. A starting point to edit, not a rule about how events are run.
#: (phase, days from the event, what to do)
USUAL_CHECKLIST = (
    ("before", -28, "Agree the aim, the theme and who it is for"),
    ("before", -21, "Set the budget"),
    ("before", -21, "Book the venue"),
    ("before", -14, "Confirm the mentors or speakers"),
    ("before", -14, "Invite the students, guardians and schools"),
    ("before", -7, "Settle the programme and who leads each part"),
    ("before", -5, "Arrange meals, refreshments and transport"),
    ("before", -2, "Print the programme, sign-in list, refund sheet and forms"),
    ("on_the_day", 0, "Sign everyone in as they arrive"),
    ("on_the_day", 0, "Get a signature for every refund paid"),
    ("on_the_day", 0, "Collect the feedback forms"),
    ("on_the_day", 0, "Have whoever paid the refunds sign and date the sheet"),
    ("after", 2, "Enter the attendance, refunds and feedback"),
    ("after", 3, "Record the costs as expenses"),
    ("after", 5, "Thank the mentors, the schools and the venue"),
    ("after", 7, "Write the news story"),
    ("after", 14, "Note what to do differently, then close the event"),
)


def add_usual_checklist(event) -> int:
    """Give an event the usual checklist. Does nothing if it has one already."""
    if event.tasks.exists():
        return 0
    rows = [
        EventTask(event=event, phase=phase, days_from_event=days, title=title, order=order)
        for order, (phase, days, title) in enumerate(USUAL_CHECKLIST, start=1)
    ]
    return len(EventTask.objects.bulk_create(rows))
