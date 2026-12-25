"""Bursaries for the dashboard."""

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework import serializers

from api.admin_serializers import LabelledChoicesMixin, ThumbnailMixin

from accounts import policy
from operations.models import OperatingCountry

from .models import (
    Level,
    Scholarship,
    ScholarshipBenefit,
    ScholarshipPayment,
    ScholarshipTerm,
    SchoolTransfer,
    Student,
    level_from,
)


def money(totals) -> str:
    """`UGX 1,450,000.00`, or `UGX 1,450,000.00 + KES 30,000.00`.

    Two currencies are written side by side and never added together.
    """
    return " + ".join(
        f"{currency} {amount:,.2f}".strip()
        for currency, amount in sorted(totals.items())
        if amount
    )


def country_currency(code: str) -> str:
    """What fees are charged in there, or "" where nobody has said."""
    return (
        OperatingCountry.objects.filter(code=code).values_list("currency_code", flat=True).first()
        or ""
    )


def describe_schools_attended(scholarship) -> str:
    """The schools a student has been at, oldest first, as one line."""
    parts = []
    for school, since, until in scholarship.schools_attended():
        if since and until:
            when = f" ({since:%b %Y} – {until:%b %Y})"
        elif since:
            when = f" (since {since:%b %Y})"
        elif until:
            when = f" (until {until:%b %Y})"
        else:
            when = ""
        parts.append(f"{school.name}{when}")
    return " → ".join(parts)


#: What the term select sends for a period the bursary has not been given yet.
#: A prefix rather than a separate field, because the person filling the form
#: is answering one question — which term is this for — and should not have to
#: know whether the answer already exists in the database.
NEW_TERM_PREFIX = "new:"


def teaches(school, level: str) -> bool:
    """Whether a student at this level could be at this school."""
    if school is None or not school.level:
        return True
    if school.level == "combined":
        return level in (Level.PRIMARY, Level.SECONDARY)
    return school.level == level


class ScholarshipBenefitSerializer(serializers.ModelSerializer):
    class Meta:
        model = ScholarshipBenefit
        fields = ["id", "label", "detail", "order"]


class StudentSerializer(ThumbnailMixin, LabelledChoicesMixin, serializers.ModelSerializer):
    thumbnail_fields = ("photo",)

    bursary_count = serializers.SerializerMethodField()
    levels = serializers.SerializerMethodField()
    # The whole story in one place: every bursary, the school it was at and
    # what was paid, oldest first.
    scholarship_history = serializers.SerializerMethodField()
    total_paid = serializers.SerializerMethodField()

    class Meta:
        model = Student
        fields = "__all__"
        read_only_fields = ["created_at", "updated_at"]

    def _bursaries(self, obj):
        """The bursaries this person may see, oldest first.

        The student may be visible because of a bursary in one country while
        another is not, so the same scope applies here as on the bursary list.
        """
        bursaries = sorted(
            obj.scholarships.all(), key=lambda b: (b.started_on is None, b.started_on or "", b.pk)
        )
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if user is None:
            return bursaries
        if not policy.can(user, "scholarships", "view"):
            return []
        country = policy.country_of(user)
        return [b for b in bursaries if not country or b.country in (country, "GL", "")]

    def get_bursary_count(self, obj) -> int:
        return len(self._bursaries(obj))

    def get_levels(self, obj) -> str:
        labels = [b.get_level_display() for b in self._bursaries(obj) if b.level]
        return ", ".join(dict.fromkeys(labels))

    def get_scholarship_history(self, obj) -> str:
        lines = []
        for b in self._bursaries(obj):
            until = b.ended_on
            if b.started_on:
                when = f"{b.started_on:%b %Y} – {f'{until:%b %Y}' if until else 'now'}"
            else:
                when = f"until {until:%b %Y}" if until else ""
            paid = money(b.total_paid)
            bits = [
                b.get_level_display() or "Level not recorded",
                " → ".join(school.name for school, _, _ in b.schools_attended()),
                when,
                b.get_status_display(),
                f"{paid} paid" if paid else "",
            ]
            lines.append(" · ".join(bit for bit in bits if bit))
        return "\n".join(lines)

    def get_total_paid(self, obj) -> str:
        totals = {}
        for b in self._bursaries(obj):
            for currency, amount in b.total_paid.items():
                totals[currency] = totals.get(currency, 0) + amount
        return money(totals)

    def validate(self, attrs):
        """Two records for one child is how their history gets split again."""
        name = attrs.get("name", getattr(self.instance, "name", ""))
        born = attrs.get("date_of_birth", getattr(self.instance, "date_of_birth", None))
        if name and born and ("name" in attrs or "date_of_birth" in attrs):
            same = Student.objects.filter(name__iexact=name.strip(), date_of_birth=born)
            if self.instance is not None:
                same = same.exclude(pk=self.instance.pk)
            if same.exists():
                raise serializers.ValidationError(
                    {"name": "A student with this name and date of birth is already recorded. "
                             "Add the new bursary to that student instead."}
                )
        return attrs


class ScholarshipSerializer(ThumbnailMixin, LabelledChoicesMixin, serializers.ModelSerializer):
    benefits = ScholarshipBenefitSerializer(many=True, required=False)
    # The person is a record of their own; their name is what every list shows.
    student_name = serializers.CharField(source="student.name", read_only=True)
    student_reference = serializers.CharField(source="student.reference", read_only=True)
    # The student's photograph is the record's picture in the table.
    thumbnail_fields = ("photo",)

    office_name = serializers.CharField(source="office.name", read_only=True, default="")
    payment_count = serializers.IntegerField(source="payments.count", read_only=True)
    total_paid = serializers.SerializerMethodField()
    # What is still owed is the number this table exists to answer.
    outstanding = serializers.SerializerMethodField()
    total_due = serializers.SerializerMethodField()
    term_count = serializers.IntegerField(source="terms.count", read_only=True)
    next_term_due = serializers.SerializerMethodField()
    school_name = serializers.CharField(source="school.name", read_only=True, default="")
    # The whole record of schools, which the current `school` alone cannot say.
    schools_attended = serializers.SerializerMethodField()
    transfer_count = serializers.IntegerField(source="transfers.count", read_only=True)

    class Meta:
        model = Scholarship
        fields = "__all__"
        read_only_fields = ["created_at", "updated_at"]

    def get_schools_attended(self, obj) -> str:
        return describe_schools_attended(obj)

    def validate_school(self, value):
        """Moving a student is a transfer, not an edit.

        Overwriting the school is how the history of where a student has been
        was lost. Changing it here is still allowed while nothing hangs off
        it — that is correcting a mistake on a new record — but once money has
        gone to the school or a transfer exists, it has to be a transfer.
        """
        inst = self.instance
        if inst is None or value is None or value.pk == inst.school_id:
            return value
        if inst.payments.exists() or inst.transfers.exists():
            raise serializers.ValidationError(
                "This student already has a school on record. To move them, "
                "record a school transfer so the old school stays in their history."
            )
        return value

    def get_total_paid(self, obj) -> str:
        """Grouped, because this is the number people scan the table for."""
        return money(obj.total_paid)

    def get_outstanding(self, obj) -> str:
        return money(obj.outstanding)

    def get_total_due(self, obj) -> str:
        return money(obj.total_due)

    def get_next_term_due(self, obj) -> str:
        """The soonest unsettled term, which is what a reminder is about."""
        # A term whose dates nobody has filled in yet cannot be the soonest
        # anything, so it is passed over rather than sorted against None.
        unsettled = [t for t in obj.terms.all() if not t.is_settled and t.starts_on]
        if not unsettled:
            return ""
        soonest = min(unsettled, key=lambda t: t.starts_on)
        return f"{soonest} — starts {soonest.starts_on:%d %b %Y}"

    def validate(self, attrs):
        # An award that ended should say why and when. Checked together because
        # neither field means anything without the other.
        merged = {**getattr(self.instance, "__dict__", {}), **attrs}
        status = merged.get("status")
        if status in {Scholarship.Status.TERMINATED, Scholarship.Status.COMPLETED}:
            if not merged.get("ended_on"):
                raise serializers.ValidationError(
                    {"ended_on": "Give the date it ended."}
                )
        if status == Scholarship.Status.TERMINATED and not merged.get("termination_reason"):
            raise serializers.ValidationError(
                {"termination_reason": "Say why the bursary was terminated."}
            )

        started, expected = merged.get("started_on"), merged.get("expected_end_on")
        if started and expected and expected < started:
            raise serializers.ValidationError(
                {"expected_end_on": "This is before the bursary started."}
            )

        self._validate_level(attrs)
        return attrs

    def _validate_level(self, attrs):
        """One bursary per level, at a school that teaches it."""

        def value(name, default=None):
            return attrs.get(name, getattr(self.instance, name, default))

        school, level = value("school"), value("level", "")
        if not level:
            level = level_from(school, value("current_class", "") or value("class_at_award", ""))
            if level:
                attrs["level"] = level
            elif self.instance is None:
                raise serializers.ValidationError(
                    {"level": "Say which level this bursary covers. The school does not settle it."}
                )

        # Only when one of them is being set, so an older record that disagrees
        # with its school can still have its other fields corrected.
        moved = self.instance is None or (
            level != self.instance.level or school.pk != self.instance.school_id
        )
        if moved and level and not teaches(school, level):
            raise serializers.ValidationError(
                {"level": f"{school.name} is recorded as {school.get_level_display()}, "
                          "which does not match this level."}
            )

        student, status = value("student"), value("status", Scholarship.Status.PENDING)
        changed = self.instance is None or (
            level != self.instance.level
            or student.pk != self.instance.student_id
            or status != self.instance.status
        )
        if not (changed and level and status in Scholarship.LIVE):
            return
        others = Scholarship.objects.filter(
            student=student, level=level, status__in=Scholarship.LIVE
        )
        if self.instance is not None:
            others = others.exclude(pk=self.instance.pk)
        other = others.first()
        if other:
            raise serializers.ValidationError(
                {"level": f"{student.name} already has a running {Level(level).label.lower()} "
                          f"bursary ({other.reference}). To move them to another school, record "
                          "a school transfer. If that bursary has finished, mark it completed first."}
            )

    def _write_benefits(self, scholarship, benefits):
        if benefits is None:
            return
        # Replaced wholesale, which is what keeps a removed benefit removed.
        scholarship.benefits.all().delete()
        for i, item in enumerate(benefits):
            ScholarshipBenefit.objects.create(
                scholarship=scholarship,
                order=item.get("order", i),
                label=item.get("label", ""),
                detail=item.get("detail", ""),
            )

    def create(self, validated_data):
        benefits = validated_data.pop("benefits", None)
        # Fees are charged in the school's own currency unless somebody says
        # otherwise. Only on a new bursary: an older one with no currency on it
        # is left saying so.
        if not validated_data.get("currency"):
            validated_data["currency"] = country_currency(validated_data["school"].country)
        scholarship = super().create(validated_data)
        self._write_benefits(scholarship, benefits)
        return scholarship

    def update(self, instance, validated_data):
        benefits = validated_data.pop("benefits", None)
        scholarship = super().update(instance, validated_data)
        self._write_benefits(scholarship, benefits)
        return scholarship


class ScholarshipTermSerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(source="scholarship.student.name", read_only=True)
    # The student's photograph, so a term is read as a child's term rather than
    # as a row of dates. Taken from the bursary rather than stored again here:
    # there is one picture of a student and it belongs on the bursary.
    thumbnail = serializers.CharField(source="scholarship.student.photo", read_only=True, default="")
    reference = serializers.CharField(source="scholarship.reference", read_only=True)
    school_name = serializers.CharField(source="scholarship.school.name", read_only=True, default="")
    level_display = serializers.CharField(
        source="scholarship.get_level_display", read_only=True, default=""
    )
    amount_due_effective = serializers.SerializerMethodField()
    paid = serializers.SerializerMethodField()
    outstanding = serializers.SerializerMethodField()
    is_settled = serializers.BooleanField(read_only=True)

    class Meta:
        model = ScholarshipTerm
        fields = "__all__"
        read_only_fields = ["created_at", "updated_at"]

    def _money(self, obj, total) -> str:
        return money({obj.money_currency: total})

    def to_representation(self, instance):
        # A term is normally billed in its bursary's currency. Sent resolved,
        # so the dashboard can label the term's figures with it.
        data = super().to_representation(instance)
        data["currency"] = instance.money_currency
        return data

    def get_amount_due_effective(self, obj) -> str:
        return self._money(obj, obj.due)

    def get_paid(self, obj) -> str:
        return self._money(obj, obj.paid)

    def get_outstanding(self, obj) -> str:
        return self._money(obj, obj.outstanding)

    def validate(self, attrs):
        starts = attrs.get("starts_on") or getattr(self.instance, "starts_on", None)
        ends = attrs.get("ends_on") or getattr(self.instance, "ends_on", None)
        if starts and ends and ends < starts:
            raise serializers.ValidationError({"ends_on": "A term cannot end before it begins."})
        return attrs


class ScholarshipPaymentSerializer(LabelledChoicesMixin, serializers.ModelSerializer):
    """
    One transfer to a school.

    The term it settles can be chosen before anyone has set that term up. Most
    bursaries are entered long before the school publishes a calendar, and a
    payment that cannot say what it is for until somebody else does paperwork
    is a payment recorded against nothing. So the term select also offers the
    periods that school level runs — three terms, or two semesters at a
    university — and picking one here creates it.
    """

    student_name = serializers.CharField(source="scholarship.student.name", read_only=True)
    level_display = serializers.CharField(
        source="scholarship.get_level_display", read_only=True, default=""
    )
    # The school the money went to, which after a transfer is not necessarily
    # the student's school now.
    school_name = serializers.SerializerMethodField()
    # Whose fees this paid, as a face. Same source as the bursary's own
    # picture — there is one photograph of a student, on their bursary.
    thumbnail = serializers.CharField(source="scholarship.student.photo", read_only=True, default="")
    # A method field rather than `source="term.__str__"`: with no term, DRF
    # resolves that path on None — which has a `__str__` of its own — and the
    # list showed "<method-wrapper '__str__' of NoneType object …>" instead of
    # a blank. A payment with no term yet is normal (see above).
    term_label = serializers.SerializerMethodField()
    recorded_by_name = serializers.CharField(
        source="recorded_by.get_full_name", read_only=True, default=""
    )
    paid_by_name = serializers.CharField(
        source="paid_by.get_full_name", read_only=True, default=""
    )

    class Meta:
        model = ScholarshipPayment
        fields = "__all__"
        read_only_fields = ["created_at", "updated_at", "recorded_by"]

    def get_school_name(self, obj) -> str:
        school = obj.school if obj.school_id else obj.scholarship.school
        return school.name if school else ""

    def get_term_label(self, obj):
        return str(obj.term) if obj.term_id else ""

    def to_internal_value(self, data):
        """Resolve a term that does not exist yet.

        The select sends `new:Term 2` for a period the bursary has not been
        given. It is created against the year the money was sent, with its
        dates left for whoever has the school calendar — see the note on
        ScholarshipTerm about why those are optional.
        """
        raw = (data or {}).get("term")
        if isinstance(raw, str) and raw.startswith(NEW_TERM_PREFIX):
            data = data.copy() if hasattr(data, "copy") else dict(data)
            data["term"] = self._term_for(data, raw[len(NEW_TERM_PREFIX):].strip())
        return super().to_internal_value(data)

    def _term_for(self, data, label):
        bursary_id = data.get("scholarship") or getattr(self.instance, "scholarship_id", None)
        try:
            bursary = Scholarship.objects.get(pk=bursary_id)
        except (Scholarship.DoesNotExist, ValueError, TypeError):
            raise serializers.ValidationError(
                {"term": "Choose the bursary first — a term belongs to one student."}
            )
        if not label:
            raise serializers.ValidationError({"term": "That term has no name."})

        paid_on = parse_date(str(data.get("paid_on") or "")) or timezone.localdate()
        term, _ = ScholarshipTerm.objects.get_or_create(
            scholarship=bursary,
            academic_year=str(paid_on.year),
            label=label[:40],
        )
        return term.pk

    def create(self, validated_data):
        # Stamped when it is recorded: a bursary's currency can change with a
        # move to another country, and what was already sent does not.
        if not validated_data.get("currency"):
            term = validated_data.get("term")
            source = term if term is not None else validated_data["scholarship"]
            validated_data["currency"] = source.money_currency
        return super().create(validated_data)

    def validate(self, attrs):
        term = attrs.get("term", getattr(self.instance, "term", None))
        bursary = attrs.get("scholarship", getattr(self.instance, "scholarship", None))
        if term is not None and bursary is not None and term.scholarship_id != bursary.pk:
            raise serializers.ValidationError(
                {"term": "That term belongs to a different bursary. A student has one per level."}
            )
        return attrs

    def validate_amount(self, value):
        if value is not None and value <= 0:
            raise serializers.ValidationError("A payment has to be more than zero.")
        return value

    def validate_receipts(self, value):
        """Stored as a list of addresses, whatever shape it arrived in."""
        if value in (None, ""):
            return []
        if isinstance(value, str):
            return [value]
        if not isinstance(value, list) or any(not isinstance(v, str) for v in value):
            raise serializers.ValidationError("Receipts are a list of uploaded files.")
        return [v for v in value if v.strip()]


class SchoolTransferSerializer(LabelledChoicesMixin, serializers.ModelSerializer):
    """A student moving school. Recording one moves the bursary with it."""

    student_name = serializers.CharField(source="scholarship.student.name", read_only=True)
    reference = serializers.CharField(source="scholarship.reference", read_only=True)
    thumbnail = serializers.CharField(source="scholarship.student.photo", read_only=True, default="")
    from_school_name = serializers.CharField(source="from_school.name", read_only=True, default="")
    to_school_name = serializers.CharField(source="to_school.name", read_only=True, default="")
    fees_before = serializers.SerializerMethodField()
    recorded_by_name = serializers.CharField(
        source="recorded_by.get_full_name", read_only=True, default=""
    )

    class Meta:
        model = SchoolTransfer
        fields = "__all__"
        # Where they came from is read off the bursary, never typed: it is the
        # school they were actually recorded at.
        read_only_fields = ["created_at", "updated_at", "recorded_by", "from_school"]

    def get_fees_before(self, obj) -> str:
        """What the bursary covered before a move that changed it."""
        if not obj.new_currency and obj.new_amount_per_term is None:
            return ""
        parts = []
        if obj.previous_amount_per_term:
            parts.append(money({obj.previous_currency: obj.previous_amount_per_term}) + " a term")
        if obj.previous_total_committed and obj.scholarship.total_committed is None:
            parts.append(money({obj.previous_currency: obj.previous_total_committed}) + " committed in all")
        return ", ".join(parts)

    def validate_scholarship(self, value):
        if self.instance is not None and value.pk != self.instance.scholarship_id:
            raise serializers.ValidationError(
                "A transfer belongs to one student. Record a new one for another student."
            )
        return value

    def validate_documents(self, value):
        if value in (None, ""):
            return []
        if isinstance(value, str):
            return [value]
        if not isinstance(value, list) or any(not isinstance(v, str) for v in value):
            raise serializers.ValidationError("Documents are a list of uploaded files.")
        return [v for v in value if v.strip()]

    def validate(self, attrs):
        bursary = attrs.get("scholarship") or getattr(self.instance, "scholarship", None)
        to_school = attrs.get("to_school") or getattr(self.instance, "to_school", None)
        moved_on = attrs.get("transferred_on") or getattr(self.instance, "transferred_on", None)
        if bursary is None:
            return attrs

        from_school = self.instance.from_school if self.instance else bursary.school
        if to_school and from_school and to_school.pk == from_school.pk:
            raise serializers.ValidationError(
                {"to_school": "That is the school they are moving from. Choose the new school."}
            )

        # Going on to the next level is a new bursary, not a move: this one
        # keeps the school, the fees and the dates it was for.
        choosing = self.instance is None or (
            to_school is not None and to_school.pk != self.instance.to_school_id
        )
        if choosing and to_school and bursary.level and not teaches(to_school, bursary.level):
            raise serializers.ValidationError(
                {"to_school": (
                    f"This bursary covers {bursary.get_level_display().lower()} and "
                    f"{to_school.name} is recorded as {to_school.get_level_display()}. If they "
                    "have moved up a level, complete this bursary and add a new one for the student."
                )}
            )

        new_currency = attrs.get("new_currency", getattr(self.instance, "new_currency", ""))
        new_amount = attrs.get(
            "new_amount_per_term", getattr(self.instance, "new_amount_per_term", None)
        )
        # What it was charged in before this move.
        was = self.instance if self.instance is not None and self.instance.new_currency else None
        old_currency = was.previous_currency if was else bursary.currency
        old_amount = was.previous_amount_per_term if was else bursary.amount_per_term
        if new_currency and new_currency != old_currency and old_amount and new_amount is None:
            raise serializers.ValidationError(
                {"new_amount_per_term": (
                    f"The bursary covers {old_currency} {old_amount:,.0f} a term. "
                    f"Give the new amount in {new_currency}."
                )}
            )

        others = bursary.transfers.all()
        if self.instance is not None:
            others = others.exclude(pk=self.instance.pk)
        latest = others.order_by("-transferred_on", "-pk").first()
        if self.instance is None and latest and moved_on and moved_on < latest.transferred_on:
            raise serializers.ValidationError(
                {"transferred_on": (
                    f"This student already moved to {latest.to_school.name} on "
                    f"{latest.transferred_on:%d %b %Y}. A new transfer has to come after it."
                )}
            )
        if bursary.started_on and moved_on and moved_on < bursary.started_on:
            raise serializers.ValidationError(
                {"transferred_on": "This is before the bursary started."}
            )
        return attrs

    @staticmethod
    def _is_latest(transfer) -> bool:
        latest = transfer.scholarship.transfers.order_by("-transferred_on", "-pk").first()
        return latest is not None and latest.pk == transfer.pk

    @staticmethod
    def _move_bursary(transfer):
        """Point the bursary at the school this transfer moved them to."""
        bursary = transfer.scholarship
        bursary.school = transfer.to_school
        bursary.school_pay_code = transfer.new_school_pay_code
        if transfer.class_on_arrival:
            bursary.current_class = transfer.class_on_arrival
        # save() re-derives the country from the new school.
        bursary.save()

    @staticmethod
    def _keep_old_fees(bursary, moved_on):
        """Write the current terms onto what came before the move.

        A term or payment with nothing of its own reads the bursary's currency
        and amount. Both are about to change, and what was billed and paid at
        the old school was not.
        """
        before = bursary.terms.filter(Q(starts_on__isnull=True) | Q(starts_on__lt=moved_on))
        if bursary.amount_per_term is not None:
            before.filter(amount_due__isnull=True).update(amount_due=bursary.amount_per_term)
        currency = bursary.money_currency
        if currency:
            before.filter(currency="").update(currency=currency)
            bursary.payments.filter(currency="").update(currency=currency)

    @staticmethod
    def _apply_new_fees(transfer):
        """What the bursary covers from here on, where the move changed it."""
        bursary = transfer.scholarship
        bursary.currency = transfer.new_currency or transfer.previous_currency
        bursary.total_committed = (
            None if bursary.currency != transfer.previous_currency
            else transfer.previous_total_committed
        )
        bursary.amount_per_term = (
            transfer.previous_amount_per_term
            if transfer.new_amount_per_term is None
            else transfer.new_amount_per_term
        )

    @transaction.atomic
    def create(self, validated_data):
        bursary = Scholarship.objects.select_for_update().get(pk=validated_data["scholarship"].pk)
        validated_data["scholarship"] = bursary
        validated_data["from_school"] = bursary.school
        transfer = SchoolTransfer(**validated_data)
        transfer.previous_school_pay_code = bursary.school_pay_code
        transfer.previous_currency = bursary.currency
        transfer.previous_amount_per_term = bursary.amount_per_term
        transfer.previous_total_committed = bursary.total_committed
        # Who recorded it comes from the session, never from the client.
        request = self.context.get("request")
        if request is not None and request.user.is_authenticated:
            transfer.recorded_by = request.user
        transfer.save()
        if transfer.new_currency or transfer.new_amount_per_term is not None:
            self._keep_old_fees(bursary, transfer.transferred_on)
            self._apply_new_fees(transfer)
        self._move_bursary(transfer)
        return transfer

    @transaction.atomic
    def update(self, instance, validated_data):
        old_to = instance.to_school_id
        old_fees = (instance.new_currency, instance.new_amount_per_term)
        transfer = super().update(instance, validated_data)
        # A corrected destination is corrected everywhere it was copied: the
        # next move started from it, and if this is the latest move the
        # bursary is paying it.
        if transfer.to_school_id != old_to:
            transfer.scholarship.transfers.filter(
                from_school_id=old_to, transferred_on__gte=transfer.transferred_on
            ).exclude(pk=transfer.pk).update(from_school=transfer.to_school)
        if self._is_latest(transfer):
            # Only when the fees on the transfer were what changed: correcting
            # its reason must not undo an amount since agreed on the bursary.
            if (transfer.new_currency, transfer.new_amount_per_term) != old_fees:
                if old_fees == ("", None):
                    # Recorded without new fees, so what it was before the
                    # move is what the bursary says now.
                    transfer.previous_currency = transfer.scholarship.currency
                    transfer.previous_amount_per_term = transfer.scholarship.amount_per_term
                    transfer.previous_total_committed = transfer.scholarship.total_committed
                    transfer.save()
                    self._keep_old_fees(transfer.scholarship, transfer.transferred_on)
                self._apply_new_fees(transfer)
            self._move_bursary(transfer)
        return transfer
