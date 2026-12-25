"""Bursaries and their payments, for the dashboard."""

from django.db import transaction
from rest_framework import serializers as drf_serializers
from rest_framework import viewsets

from accounts import policy
from activity.recorder import LoggedViewSetMixin
from api.permissions import ResourcePermission

from .models import Scholarship, ScholarshipPayment, ScholarshipTerm, SchoolTransfer, Student
from .serializers import (
    ScholarshipPaymentSerializer,
    ScholarshipSerializer,
    ScholarshipTermSerializer,
    SchoolTransferSerializer,
    StudentSerializer,
    money,
)
from core.exporting import ExportableMixin


class ScopedViewSet(ExportableMixin, LoggedViewSetMixin, viewsets.ModelViewSet):
    """The permission decides whether the action is allowed, the queryset
    decides which rows are in view — the same two layers as everything else."""

    permission_classes = [ResourcePermission]
    resource: str = ""

    def get_queryset(self):
        return policy.scope(self.request.user, super().get_queryset(), self.resource)


class StudentViewSet(ScopedViewSet):
    """The people bursaries are for. See Student for why they are rows."""

    queryset = Student.objects.prefetch_related(
        "scholarships__school",
        "scholarships__payments",
        "scholarships__transfers__from_school",
        "scholarships__transfers__to_school",
    )
    resource = "students"
    serializer_class = StudentSerializer
    # `scholarships` finds the student a bursary is for.
    filterset_fields = ["gender", "country", "scholarships", "scholarships__level"]
    search_fields = ["reference", "name", "guardian_name", "scholarships__school__name"]
    ordering_fields = ["name", "created_at"]
    ordering = ["name"]

    def filter_queryset(self, queryset):
        # Filtering or searching through bursaries joins them, and a student
        # with two that match would be listed twice.
        return super().filter_queryset(queryset).distinct()

    def perform_create(self, serializer):
        """A new student belongs to the office that added them until their
        first school says otherwise — not to every office."""
        super().perform_create(serializer)
        student = serializer.instance
        mine = policy.country_of(self.request.user)
        if mine and not student.country:
            student.country = mine
            student.save(update_fields=["country", "updated_at"])

    def perform_destroy(self, instance):
        if instance.scholarships.exists():
            raise drf_serializers.ValidationError(
                "This student has a bursary on record. Remove or reassign it first."
            )
        super().perform_destroy(instance)

    def export_portrait(self, obj) -> str:
        return obj.photo or ""

    def export_detail_tables(self, obj):
        """Every bursary, then every payment under all of them."""
        if not policy.can(self.request.user, "scholarships", "view"):
            return []
        bursaries = list(
            policy.scope(self.request.user, obj.scholarships.all(), "scholarships")
            .select_related("school").prefetch_related("payments").order_by("started_on", "pk")
        )
        tables = [
            (
                "Bursaries",
                [("reference", "Ref"), ("level", "Level"), ("school", "School"),
                 ("started", "Started"), ("ended", "Ended"), ("status", "Status"),
                 ("paid", "Paid")],
                [
                    {"reference": b.reference, "level": b.get_level_display(),
                     "school": b.school.name, "started": b.started_on or "",
                     "ended": b.ended_on or "", "status": b.get_status_display(),
                     "paid": money(b.total_paid)}
                    for b in bursaries
                ],
            )
        ]
        if policy.can(self.request.user, "scholarship-payments", "view"):
            payments = (
                ScholarshipPayment.objects.filter(scholarship__in=bursaries)
                .select_related("scholarship", "scholarship__school", "school", "term")
                .order_by("paid_on", "pk")
            )
            tables.append((
                "Payments",
                [("paid_on", "Date"), ("level", "Level"), ("school", "School"),
                 ("term", "Term"), ("amount", "Amount")],
                [
                    {"paid_on": p.paid_on, "level": p.scholarship.get_level_display(),
                     "school": (p.school or p.scholarship.school).name,
                     "term": str(p.term) if p.term_id else "",
                     "amount": money({p.currency or p.scholarship.money_currency: p.amount})}
                    for p in payments
                ],
            ))
        return tables


class ScholarshipViewSet(ScopedViewSet):
    queryset = (
        Scholarship.objects.select_related("office", "school", "student")
        .prefetch_related(
            "benefits", "payments", "terms__payments",
            "transfers__from_school", "transfers__to_school",
        )
    )
    resource = "scholarships"
    serializer_class = ScholarshipSerializer
    filterset_fields = ["student", "level", "status", "school", "school__level", "country", "office"]
    search_fields = [
        "reference", "student__name", "student__reference", "school__name",
        "student__guardian_name",
    ]
    ordering_fields = ["student__name", "level", "school__name", "started_on", "status", "created_at"]
    ordering = ["student__name", "started_on"]

    def export_portrait(self, obj) -> str:
        return obj.photo or ""

    def export_detail_tables(self, obj):
        """A bursary report is only useful with the money on the same sheet."""
        payments = obj.payments.select_related("recorded_by", "paid_by", "term").order_by("-paid_on")
        return [
            (
                "Terms and what is owed",
                [("term", "Term"), ("starts", "Begins"), ("ends", "Ends"),
                 ("due", "Fees due"), ("paid", "Paid"), ("outstanding", "Outstanding")],
                [
                    {
                        "term": str(t), "starts": t.starts_on, "ends": t.ends_on,
                        "due": f"{t.due:,.0f}", "paid": f"{t.paid:,.0f}",
                        "outstanding": f"{t.outstanding:,.0f}" if t.outstanding else "Settled",
                        "currency": t.money_currency,
                    }
                    for t in obj.terms.all()
                ],
            ),
            (
                "Payments to the school",
                [("paid_on", "Date"), ("term", "Term"), ("amount", "Amount"),
                 ("method", "Method"), ("by", "Paid by"), ("reference", "Reference"),
                 ("receipts", "Receipts")],
                [
                    {
                        "paid_on": p.paid_on, "term": str(p.term) if p.term_id else "",
                        "amount": f"{p.amount:,.0f}", "method": p.get_method_display(),
                        "by": p.paid_by.get_full_name() if p.paid_by_id else "",
                        "reference": p.reference, "receipts": p.receipts,
                        "currency": p.currency or obj.money_currency,
                    }
                    for p in payments
                ],
            ),
            (
                "Schools attended",
                [("school", "School"), ("since", "From"), ("until", "Until")],
                [
                    {"school": school.name, "since": since or "", "until": until or "Now"}
                    for school, since, until in obj.schools_attended()
                ],
            ),
            (
                "What else the bursary covers",
                [("label", "Benefit"), ("detail", "Detail")],
                [{"label": b.label, "detail": b.detail} for b in obj.benefits.all()],
            ),
        ]


class ScholarshipTermViewSet(ScopedViewSet):
    queryset = ScholarshipTerm.objects.select_related(
        "scholarship", "scholarship__school", "scholarship__student"
    ).prefetch_related("payments", "scholarship__payments")
    resource = "scholarship-terms"
    serializer_class = ScholarshipTermSerializer

    def export_portrait(self, obj) -> str:
        """Whose term this is. Same picture as the bursary's."""
        return obj.scholarship.photo or ""
    filterset_fields = ["scholarship", "scholarship__student", "academic_year"]
    search_fields = ["label", "academic_year", "scholarship__student__name"]
    ordering_fields = ["starts_on", "ends_on", "label"]
    ordering = ["-starts_on"]


class ScholarshipPaymentViewSet(ScopedViewSet):
    queryset = ScholarshipPayment.objects.select_related(
        "scholarship", "scholarship__school", "scholarship__student", "school", "term",
        "recorded_by", "paid_by",
    )
    resource = "scholarship-payments"
    serializer_class = ScholarshipPaymentSerializer

    def export_portrait(self, obj) -> str:
        """Whose fees this paid."""
        return obj.scholarship.photo or ""
    filterset_fields = [
        "scholarship", "scholarship__student", "scholarship__level", "method", "term", "paid_by",
        "school",
    ]
    search_fields = [
        "reference", "notes", "term__label", "scholarship__student__name",
        "scholarship__school__name", "school__name",
    ]
    ordering_fields = ["paid_on", "amount", "created_at"]
    ordering = ["-paid_on"]

    def perform_create(self, serializer):
        # Who recorded it comes from the session, never from the client.
        serializer.save(recorded_by=self.request.user)


class SchoolTransferViewSet(ScopedViewSet):
    """Students moving school. See SchoolTransfer for why these are rows."""

    queryset = SchoolTransfer.objects.select_related(
        "scholarship", "scholarship__student", "from_school", "to_school", "recorded_by"
    )
    resource = "scholarship-transfers"
    serializer_class = SchoolTransferSerializer
    filterset_fields = ["scholarship", "scholarship__student", "from_school", "to_school"]
    search_fields = [
        "scholarship__student__name", "scholarship__reference",
        "from_school__name", "to_school__name", "reason",
    ]
    ordering_fields = ["transferred_on", "created_at"]
    ordering = ["-transferred_on"]

    def export_portrait(self, obj) -> str:
        return obj.scholarship.photo or ""

    @transaction.atomic
    def perform_destroy(self, instance):
        """Undo the latest move; refuse to cut one out of the middle.

        Deleting the latest transfer puts the student back where it says they
        came from. Deleting an earlier one would leave the next move starting
        from a school they were never recorded at, so that is refused.
        """
        latest = instance.scholarship.transfers.order_by("-transferred_on", "-pk").first()
        if latest is None or latest.pk != instance.pk:
            raise drf_serializers.ValidationError(
                "Only the student's most recent transfer can be removed. "
                "Correct this one instead, or remove the later ones first."
            )
        bursary = instance.scholarship
        bursary.school = instance.from_school
        bursary.school_pay_code = instance.previous_school_pay_code
        # Fees too, where the move changed them. Terms billed before it keep
        # the figures written onto them, which are the same ones.
        if instance.new_currency:
            bursary.currency = instance.previous_currency
            bursary.total_committed = instance.previous_total_committed
        if instance.new_amount_per_term is not None:
            bursary.amount_per_term = instance.previous_amount_per_term
        bursary.save()
        super().perform_destroy(instance)
