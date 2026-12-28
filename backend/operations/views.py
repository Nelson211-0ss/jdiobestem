"""Operations and finance endpoints for the dashboard."""

import django_filters
from django.db.models import Q
from django.utils import timezone
from activity.recorder import LoggedViewSetMixin
from core.exporting import ExportableMixin
from rest_framework import viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from django.contrib.auth.models import User

from documents.models import Document
from scholarships.models import Scholarship, ScholarshipTerm, Student
from content_cms.models import NewsStory, TeamMember
from events.models import Event, EventAttendee
from programmes.models import Cohort, Mentee, Mentor, School, ScienceFairProject

from accounts import policy
from api.permissions import IsStaff, ResourcePermission

from .models import (
    ExchangeRate,
    Expense,
    Grant,
    Invoice,
    Office,
    OperatingCountry,
    SalaryPayment,
)
from .serializers import (
    ExchangeRateSerializer,
    ExpenseSerializer,
    GrantSerializer,
    InvoiceSerializer,
    OfficeSerializer,
    OperatingCountrySerializer,
    SalaryPaymentSerializer,
)


class ExpenseFilter(django_filters.FilterSet):
    incurred_after = django_filters.DateFilter(field_name="incurred_on", lookup_expr="gte")
    incurred_before = django_filters.DateFilter(field_name="incurred_on", lookup_expr="lte")

    class Meta:
        model = Expense
        fields = [
            "kind", "category", "approval", "currency", "country", "office", "paid_by", "event",
        ]


class ExpenseViewSet(ExportableMixin, LoggedViewSetMixin, viewsets.ModelViewSet):
    """Money that has gone out. The accounting overview reads this table."""

    permission_classes = [ResourcePermission]
    resource = "expenses"
    queryset = Expense.objects.select_related(
        "office", "paid_by", "created_by", "event"
    ).prefetch_related("lines")
    serializer_class = ExpenseSerializer
    filterset_class = ExpenseFilter
    search_fields = ["name", "description", "programme", "category"]
    ordering_fields = ["incurred_on", "amount", "name", "created_at"]
    ordering = ["-incurred_on", "-id"]

    def get_queryset(self):
        from accounts import policy

        return policy.scope(self.request.user, super().get_queryset(), self.resource)

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    def export_detail_tables(self, obj):
        """What a compound expense was made of."""
        lines = list(obj.lines.all())
        if not lines:
            return []
        return [
            (
                "Entries",
                [("name", "What"), ("incurred_on", "Date"), ("amount", "Amount")],
                [
                    {
                        "name": line.name,
                        "incurred_on": line.incurred_on.strftime("%d %b %Y"),
                        "amount": line.amount,
                        "currency": obj.currency,
                    }
                    for line in lines
                ],
            )
        ]


class GrantViewSet(ExportableMixin, LoggedViewSetMixin, viewsets.ModelViewSet):
    """Grants the Foundation is pursuing, ordered by what closes next."""

    permission_classes = [ResourcePermission]
    resource = "grants"
    queryset = Grant.objects.select_related("lead")
    serializer_class = GrantSerializer
    filterset_fields = ["stage", "currency", "country", "lead"]
    search_fields = ["name", "funder", "what_it_funds", "notes", "contact"]
    ordering_fields = ["deadline", "name", "funder", "amount_requested", "amount_awarded", "created_at"]
    ordering = ["deadline", "-id"]

    def get_queryset(self):
        from accounts import policy

        return policy.scope(self.request.user, super().get_queryset(), self.resource)


class OperatingCountryViewSet(ExportableMixin, LoggedViewSetMixin, viewsets.ModelViewSet):
    """The countries the Foundation works in. Country and currency selects
    everywhere else are drawn from this table."""

    permission_classes = [ResourcePermission]
    resource = "countries"
    # Prefetched because the serializer summarises each country's offices.
    queryset = OperatingCountry.objects.prefetch_related("offices")
    serializer_class = OperatingCountrySerializer
    search_fields = ["name", "code", "currency_code", "offices__name"]
    ordering = ["order", "name"]


class SalaryPaymentViewSet(ExportableMixin, LoggedViewSetMixin, viewsets.ModelViewSet):
    """
    What colleagues were paid. Granted to the Executive and Finance only —
    see the access matrix, where it is deliberately absent from every other
    role including the read-only one.
    """

    permission_classes = [ResourcePermission]
    resource = "salaries"
    queryset = SalaryPayment.objects.select_related("person")
    serializer_class = SalaryPaymentSerializer
    filterset_fields = ["person", "status", "currency"]
    search_fields = ["person__name", "period", "reference"]
    ordering_fields = ["paid_on", "amount", "period"]
    ordering = ["-paid_on"]


class InvoiceFilter(django_filters.FilterSet):
    """
    The two questions anybody opens this screen to ask.

    Settled and overdue are derived from dates rather than stored, so they
    cannot be plain field filters — but they are the only filters that matter
    for chasing a bill, so they are spelled out here rather than left to
    whoever is reading the list to work out by eye.
    """

    settled = django_filters.BooleanFilter(method="filter_settled")
    overdue = django_filters.BooleanFilter(method="filter_overdue")
    supplier = django_filters.CharFilter(lookup_expr="icontains")

    class Meta:
        model = Invoice
        fields = ["status", "currency", "country", "office", "expense", "supplier"]

    def _settled(self):
        return Q(paid_on__isnull=False) | Q(expense__isnull=False)

    def filter_settled(self, queryset, name, value):
        return queryset.filter(self._settled()) if value else queryset.exclude(self._settled())

    def filter_overdue(self, queryset, name, value):
        late = (
            Q(due_on__isnull=False)
            & Q(due_on__lt=timezone.localdate())
            & ~Q(status=Invoice.Status.CANCELLED)
        ) & ~self._settled()
        return queryset.filter(late) if value else queryset.exclude(late)


class InvoiceViewSet(ExportableMixin, LoggedViewSetMixin, viewsets.ModelViewSet):
    """
    Bills received, and whether they have been settled.

    Ordered by due date rather than by when they were entered: the useful
    reading of this list is "what is late and what is next", and that is the
    order somebody chasing payments works in.
    """

    permission_classes = [ResourcePermission]
    resource = "invoices"
    queryset = Invoice.objects.select_related("office", "expense")
    serializer_class = InvoiceSerializer
    filterset_class = InvoiceFilter
    search_fields = ["supplier", "number", "description", "notes"]
    ordering_fields = ["issued_on", "due_on", "amount", "supplier"]
    ordering = ["-issued_on"]

    def export_detail_tables(self, obj):
        """What settled it, so a report of one invoice answers that too."""
        expense = obj.expense
        if expense is None:
            return []
        amount = expense.amount
        currency = expense.currency or obj.currency
        return [
            (
                "Settled by",
                [("expense", "Expense"), ("amount", "Amount"), ("paid", "Paid")],
                [
                    {
                        "expense": expense.name,
                        "amount": amount or "",
                        "currency": currency,
                        "paid": obj.paid_on.strftime("%d %b %Y") if obj.paid_on else "",
                    }
                ],
            )
        ]


class ExchangeRateViewSet(ExportableMixin, LoggedViewSetMixin, viewsets.ModelViewSet):
    """
    The rates the Foundation has decided to use.

    Entered rather than fetched: a figure converted at a rate nobody recorded
    cannot be checked a year later, and one fetched live at render time cannot
    be checked at all.
    """

    permission_classes = [ResourcePermission]
    resource = "exchange-rates"
    queryset = ExchangeRate.objects.all()
    serializer_class = ExchangeRateSerializer
    filterset_fields = ["base", "quote"]
    search_fields = ["base", "quote", "note"]
    ordering_fields = ["effective_from", "base", "quote"]
    ordering = ["-effective_from"]


class OfficeViewSet(ExportableMixin, LoggedViewSetMixin, viewsets.ModelViewSet):
    def export_detail_tables(self, obj):
        """What this branch actually carries, for a per-office report."""
        from programmes.models import Mentee
        from scholarships.models import Scholarship

        return [
            (
                "Bursaries run from here",
                [("reference", "Ref"), ("student", "Student"), ("school", "School"),
                 ("status", "Status")],
                [
                    {"reference": s.reference, "student": s.student_name,
                     "school": s.school.name, "status": s.get_status_display()}
                    for s in Scholarship.objects.filter(office=obj)
                    .select_related("school", "student").order_by("student__name")
                ],
            ),
            (
                "Mentees",
                [("name", "Name"), ("school", "School"), ("district", "District")],
                [
                    {"name": m.name, "school": m.school.name if m.school_id else "",
                     "district": m.district}
                    for m in Mentee.objects.filter(office=obj).select_related("school").order_by("name")
                ],
            ),
        ]

    """Offices, one main per country."""

    permission_classes = [ResourcePermission]
    resource = "offices"
    queryset = Office.objects.select_related("country")
    serializer_class = OfficeSerializer
    filterset_fields = ["country", "is_main", "is_active"]
    search_fields = ["name", "city", "region", "email"]
    ordering = ["country__order", "-is_main", "order", "name"]


#: What a school year is divided into, by the level the school teaches. A
#: university student sits semesters and a secondary student sits terms, and
#: offering "Term 3" against a degree is how a record ends up meaning nothing.
TERM_PERIODS = {
    "tertiary": ["Semester 1", "Semester 2"],
}
DEFAULT_PERIODS = ["Term 1", "Term 2", "Term 3"]


def _term_options():
    """
    Every term a payment could settle, per bursary.

    Two kinds of entry. The terms that exist carry their id. The periods the
    bursary has not been given yet carry `new:` and their name — choosing one
    creates it, so a payment can say what it is for on the day it goes out
    rather than waiting on somebody to set the year up first.
    """
    from scholarships.models import Scholarship

    rows = []
    bursaries = Scholarship.objects.select_related("school").prefetch_related("terms")
    for bursary in bursaries:
        who = str(bursary.pk)
        named = set()
        for term in sorted(
            bursary.terms.all(), key=lambda t: (t.starts_on is None, t.starts_on or "", t.label)
        ):
            named.add(term.label.strip().lower())
            rows.append({"value": str(term.pk), "label": str(term)[:140], "scholarship": who})
        for period in TERM_PERIODS.get(bursary.level or bursary.school.level, DEFAULT_PERIODS):
            if period.strip().lower() in named:
                continue
            rows.append(
                {
                    "value": f"new:{period}",
                    "label": f"{period} — not set up yet",
                    "scholarship": who,
                }
            )
    return rows


#: How far each stage runs, by country. Uganda takes seven years of primary
#: and six of secondary; South Sudan takes eight and four. A single list would
#: be wrong in one country or the other, and P8 quietly missing is a South
#: Sudanese pupil who cannot be recorded in the class they are actually in.
STAGES = {
    "UG": {"primary": 7, "secondary": 6},
    "SS": {"primary": 8, "secondary": 4},
}
DEFAULT_STAGES = {"primary": 7, "secondary": 6}

#: Kenya names its classes rather than numbering two stages, and has two
#: systems running at once. Under Competency Based Education (2-6-3-3) a child
#: does PP1 and PP2, Grades 1 to 6, junior school in Grades 7 to 9 and senior
#: school in Grades 10 to 12. Junior school is mostly taught at primary schools
#: and also at some secondary ones, so both offer it. The Forms are the older
#: 8-4-4 system: its last class sits KCSE in Form 4 in 2027, and the earlier
#: Forms stay so that the class a student started in can still be recorded.
_JUNIOR = [f"Grade {n}" for n in range(7, 10)]
KENYA_CLASSES = {
    "primary": ["PP1", "PP2", *[f"Grade {n}" for n in range(1, 7)], *_JUNIOR],
    "secondary": [
        *_JUNIOR, *[f"Grade {n}" for n in range(10, 13)], *[f"Form {n}" for n in range(1, 5)],
    ],
}


def _classes_for(level: str, country: str) -> list[str]:
    stages = STAGES.get(country, DEFAULT_STAGES)
    if level == "tertiary":
        # Medicine runs to six years in Kenya.
        return [f"Year {n}" for n in range(1, 7 if country == "KE" else 6)]
    if level == "vocational":
        return [f"Year {n}" for n in range(1, 4)]
    if country == "KE":
        if level in KENYA_CLASSES:
            return list(KENYA_CLASSES[level])
        return list(dict.fromkeys(KENYA_CLASSES["primary"] + KENYA_CLASSES["secondary"]))
    primary = [f"P{n}" for n in range(1, stages["primary"] + 1)]
    secondary = [f"S{n}" for n in range(1, stages["secondary"] + 1)]
    if level == "primary":
        return primary
    if level == "secondary":
        return secondary
    # Combined, or a school whose level nobody has filled in: offer both rather
    # than nothing, because an empty select is worse than a long one.
    return primary + secondary


def _class_options():
    """The classes a bursary can name, per school.

    Tagged with the school rather than the bursary because the bursary form
    asks for the school first and the class after it, so that is the answer
    already on the screen when this list is needed.
    """
    from programmes.models import School
    from scholarships.models import Scholarship

    in_use: dict[int, set[str]] = {}
    for school_id, at_award, now in Scholarship.objects.values_list(
        "school_id", "class_at_award", "current_class"
    ):
        for value in (at_award, now):
            if value:
                in_use.setdefault(school_id, set()).add(value)

    rows = []
    for school in School.objects.all():
        names = _classes_for(school.level, school.country)
        # Whatever is already recorded stays offered, so editing a bursary
        # cannot silently drop a class this school actually uses.
        names += sorted(n for n in in_use.get(school.pk, set()) if n not in names)
        rows.extend({"value": n, "label": n, "school": str(school.pk)} for n in names)
    return rows


def _period_options():
    """What a term can be called, per bursary.

    The periods that student's school runs, plus anything already in use on
    that bursary — a school with an unusual calendar has its wording kept
    rather than replaced the next time somebody edits the term.
    """
    from scholarships.models import Scholarship

    rows = []
    for bursary in Scholarship.objects.select_related("school").prefetch_related("terms"):
        who = str(bursary.pk)
        names = list(TERM_PERIODS.get(bursary.level or bursary.school.level, DEFAULT_PERIODS))
        for term in bursary.terms.all():
            if term.label and term.label not in names:
                names.append(term.label)
        rows.extend({"value": n, "label": n, "scholarship": who} for n in names)
    return rows


def _expense_options():
    """Recent expenses, labelled the way somebody holding the bill would read
    them — what it was, when, and for how much."""
    rows = []
    for expense in Expense.objects.order_by("-incurred_on", "-id")[:300]:
        figure = f"{expense.amount:,.2f}"
        bits = [
            expense.name,
            expense.incurred_on.isoformat(),
            f"{expense.currency} {figure}" if expense.currency else figure,
        ]
        rows.append({"value": str(expense.pk), "label": " — ".join(bits)[:140]})
    return rows


@api_view(["GET"])
@permission_classes([IsStaff])
def option_lists(request):
    """
    Every choice list the dashboard needs that comes from data rather than code.

    One request, so a form does not have to make three. GLOBAL is offered
    alongside the real countries because records can belong to the Foundation
    as a whole; staff scopes are a different list and do not include it.
    """
    countries = OperatingCountry.objects.filter(is_active=True)
    lists = {
        "countries": lambda: (
            [{"value": "GL", "label": "Global — all countries"}]
            + [{"value": c.code, "label": c.name} for c in countries]
        ),
        "staff_scopes": lambda: (
            [{"value": "", "label": "All countries"}]
            + [{"value": c.code, "label": c.name} for c in countries]
        ),
        "offices": lambda: [
            {
                "value": str(o.pk),
                "label": o.name,
                "country": o.country.code,
                "is_main": o.is_main,
            }
            for o in Office.objects.select_related("country").filter(is_active=True)
        ],
        "currencies": lambda: [
            {"value": c.currency_code, "label": f"{c.currency_code} — {c.name}"}
            for c in countries
        ],
        # Editions belong to a document, so the form needs the list to
        # choose from. Archived ones are left out: a new edition of a
        # retired document is almost always a mistake.
        "documents": lambda: [
            {"value": str(d.pk), "label": d.title}
            for d in Document.objects.filter(is_archived=False).order_by("title")
        ],
        # A payment belongs to a bursary, so the form needs the list.
        # Ended awards are included: a final payment often lands after
        # the student has already finished.
        "scholarships": lambda: [
            {
                "value": str(s.pk),
                # The level as well, because one student can have several.
                "label": " — ".join(
                    bit for bit in (
                        s.reference,
                        f"{s.student_name} ({s.school.name})",
                        s.get_level_display(),
                    ) if bit
                )[:140],
            }
            for s in Scholarship.objects.select_related("school", "student")
            .order_by("student__name", "started_on")
        ],
        # Who a bursary is for. Scoped like the students page, since it names
        # children and is new enough to have no form that relies on more.
        "students": lambda: [
            {"value": str(st.pk), "label": f"{st.name} — {st.reference}"[:140]}
            for st in (
                policy.scope(request.user, Student.objects.order_by("name"), "students")
                if policy.can(request.user, "students", "view")
                else []
            )
        ],
        # Every programme records the school a student is at, so the
        # list is shared rather than retyped per form.
        "schools": lambda: [
            {"value": str(sc.pk), "label": f"{sc.name}{f' — {sc.district}' if sc.district else ''}"[:140]}
            for sc in School.objects.order_by("name")
        ],
        # A payment settles a term, so the form needs the list — narrowed
        # to the bursary it belongs to, which is what `scholarship` is for.
        # The periods a bursary has not been given yet are offered too; see
        # _term_options.
        "terms": lambda: _term_options(),
        # What to call a term, for the form that sets one up. Same
        # vocabulary as the payment select and drawn from the same place,
        # so the two can never start offering different words.
        "periods": lambda: _period_options(),
        # What class a student can be in, which depends on the school they
        # are at — see _class_options.
        "classes": lambda: _class_options(),
        # The expenses an invoice can be settled by. Only the expenses
        # page, and only the most recent few hundred: a select listing
        # every expense the Foundation has ever recorded is a select
        # nobody can find anything in.
        "expenses": lambda: _expense_options(),
        # People, for a field that names one — "reports to" is another
        # team member, not a login account.
        "team": lambda: [
            {"value": str(t.pk), "label": f"{t.name} — {t.role}"[:140]}
            for t in TeamMember.objects.order_by("name")
        ],
        # The three sides of a mentorship pairing.
        "mentors": lambda: [
            {"value": str(m.pk), "label": f"{m.name}{f' — {m.profession}' if m.profession else ''}"[:140]}
            for m in Mentor.objects.order_by("name")
        ],
        "mentees": lambda: [
            {"value": str(m.pk), "label": f"{m.name}{f' ({m.school.name})' if m.school_id else ''}"[:140]}
            for m in Mentee.objects.select_related("school").order_by("name")
        ],
        "cohorts": lambda: [
            {"value": str(c.pk), "label": c.name} for c in Cohort.objects.order_by("-starts_on", "name")
        ],
        "projects": lambda: [
            {"value": str(p.pk), "label": f"{p.title} — {p.school.name}"[:120]}
            for p in ScienceFairProject.objects.select_related("school").order_by("title")
        ],
        # Events, for the expense or the form that belongs to one. Scoped like
        # the events page.
        "events": lambda: [
            {
                "value": str(e.pk),
                "label": f"{e.name}{f' — {e.starts_on:%d %b %Y}' if e.starts_on else ''}"[:140],
            }
            for e in (
                policy.scope(request.user, Event.objects.all(), "events")
                if policy.can(request.user, "events", "view")
                else []
            )
        ],
        # Who was at each event, for the refund that was paid to one of them.
        "attendees": lambda: [
            {"value": str(a.pk), "label": a.name[:140], "event": str(a.event_id)}
            for a in (
                policy.scope(request.user, EventAttendee.objects.all(), "event-attendees")
                if policy.can(request.user, "event-attendees", "view")
                else []
            )
        ],
        "stories": lambda: [
            {"value": str(n.pk), "label": n.title[:140]}
            for n in NewsStory.objects.order_by("-date", "title")
        ],
        # Every staff account, not only the ones that can currently sign in.
        # "Inactive" here means "no password set yet" as often as it means
        # "left" — and an expense was paid by a colleague whether or not
        # that colleague has a working login.
        "staff": lambda: [
            {"value": str(u.pk), "label": u.get_full_name() or u.username}
            for u in User.objects.filter(is_staff=True).order_by(
                "first_name", "last_name", "username"
            )
        ],
    }
    # `?only=schools,staff` builds just those lists. A page that needs two of
    # them should not pay for reading every school, bursary and staff account.
    only = {k for k in request.query_params.get("only", "").split(",") if k}
    return Response({key: build() for key, build in lists.items() if not only or key in only})
