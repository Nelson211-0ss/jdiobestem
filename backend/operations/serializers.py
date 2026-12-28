from decimal import Decimal, InvalidOperation

from rest_framework import serializers

from .models import (
    ExchangeRate,
    Expense,
    ExpenseLine,
    Grant,
    Invoice,
    Office,
    OperatingCountry,
    SalaryPayment,
)


def _to_decimal(value):
    """A value as a number, or None when it is not one."""
    if value in (None, ""):
        return None
    try:
        return Decimal(str(value).replace(",", "").strip())
    except (InvalidOperation, AttributeError, TypeError):
        return None


class ExpenseLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = ExpenseLine
        fields = ["id", "name", "incurred_on", "amount", "order"]


class ExpenseSerializer(serializers.ModelSerializer):
    kind_display = serializers.CharField(source="get_kind_display", read_only=True)
    approval_display = serializers.CharField(source="get_approval_display", read_only=True)
    priority_display = serializers.CharField(source="get_priority_display", read_only=True)
    paid_by_name = serializers.SerializerMethodField()
    office_name = serializers.CharField(source="office.name", read_only=True, default="")
    created_by_name = serializers.SerializerMethodField()
    event_name = serializers.CharField(source="event.name", read_only=True, default="")
    lines = ExpenseLineSerializer(many=True, required=False)

    class Meta:
        model = Expense
        fields = "__all__"

    def get_paid_by_name(self, obj) -> str:
        return (obj.paid_by.get_full_name() or obj.paid_by.username) if obj.paid_by_id else ""

    def get_created_by_name(self, obj) -> str:
        return (obj.created_by.get_full_name() or obj.created_by.username) if obj.created_by_id else ""

    def validate_receipts(self, value):
        """A single URL is accepted and kept as a one-item list."""
        if isinstance(value, str):
            return [value] if value.strip() else []
        return [str(v) for v in (value or []) if str(v).strip()]

    def validate(self, attrs):
        def value(name):
            if name in attrs:
                return attrs[name]
            return getattr(self.instance, name, None)

        kind = value("kind")
        lines = attrs.get("lines")
        if lines is None and self.instance is not None:
            lines = [
                {"amount": line.amount} for line in self.instance.lines.all()
            ]
        lines = lines or []

        if kind == Expense.Kind.COMPOUND:
            if not lines:
                raise serializers.ValidationError(
                    {"lines": "A compound expense needs at least one entry."}
                )
            # The amount is the expense; the entries say what it was made of.
            # They may cover less than all of it, never more.
            total = _to_decimal(value("amount"))
            itemised = sum(
                (_to_decimal(line.get("amount")) or Decimal("0") for line in lines),
                start=Decimal("0"),
            )
            if total is not None and total > 0 and itemised > total:
                code = f"{value('currency')} " if value("currency") else ""
                raise serializers.ValidationError(
                    {
                        "lines": (
                            f"The entries come to {code}{itemised:,.2f}, which is more than the "
                            f"{code}{total:,.2f} recorded for this expense. Raise the amount or "
                            "reduce an entry."
                        )
                    }
                )
        elif attrs.get("lines"):
            raise serializers.ValidationError(
                {"lines": "Only a compound expense has entries. Change the type first."}
            )
        return attrs

    def _apply_lines(self, expense, lines):
        expense.lines.all().delete()
        ExpenseLine.objects.bulk_create(
            [
                ExpenseLine(
                    expense=expense,
                    name=line["name"],
                    incurred_on=line["incurred_on"],
                    amount=line["amount"],
                    order=line.get("order", index),
                )
                for index, line in enumerate(lines)
            ]
        )

    def _render_previews(self, expense):
        """Wrapped: an attachment that will not render must never cost
        somebody the save that attached it."""
        try:
            from core.pdf_preview import previews_for

            previews_for({"receipts": expense.receipts or []})
        except Exception:  # noqa: BLE001
            pass

    def create(self, validated_data):
        lines = validated_data.pop("lines", [])
        expense = super().create(validated_data)
        if lines:
            self._apply_lines(expense, lines)
        self._render_previews(expense)
        return expense

    def update(self, instance, validated_data):
        lines = validated_data.pop("lines", None)
        expense = super().update(instance, validated_data)
        if lines is not None:
            self._apply_lines(expense, lines)
        elif expense.kind == Expense.Kind.SIMPLE:
            expense.lines.all().delete()
        self._render_previews(expense)
        return expense


class GrantSerializer(serializers.ModelSerializer):
    stage_display = serializers.CharField(source="get_stage_display", read_only=True)
    lead_name = serializers.SerializerMethodField()

    class Meta:
        model = Grant
        fields = "__all__"

    def get_lead_name(self, obj) -> str:
        return (obj.lead.get_full_name() or obj.lead.username) if obj.lead_id else ""


class InvoiceSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    office_name = serializers.CharField(source="office.name", read_only=True, default="")
    expense_name = serializers.CharField(source="expense.name", read_only=True, default="")
    # Derived on the model, not stored: see the note there on why "paid" is
    # not something anybody ticks.
    standing = serializers.CharField(read_only=True)
    outstanding = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    is_settled = serializers.BooleanField(read_only=True)
    days_overdue = serializers.IntegerField(read_only=True)

    class Meta:
        model = Invoice
        fields = "__all__"
        # DRF builds a unique-together validator from the model constraint, and
        # that validator makes every field in it required — which would force an
        # invoice number onto bills that arrive without one. The constraint is
        # still enforced by the database; the check below is the readable half.
        validators = []

    def validate(self, attrs):
        def value(name):
            if name in attrs:
                return attrs[name]
            return getattr(self.instance, name, None)

        issued, due, paid = value("issued_on"), value("due_on"), value("paid_on")
        if issued and due and due < issued:
            raise serializers.ValidationError(
                {"due_on": "An invoice cannot fall due before it was issued."}
            )
        if issued and paid and paid < issued:
            raise serializers.ValidationError(
                {"paid_on": "This is before the invoice was issued — check the date."}
            )
        amount = value("amount")
        if amount is not None and amount <= 0:
            raise serializers.ValidationError({"amount": "An invoice is for more than nothing."})

        # The same bill entered twice is how a supplier gets paid twice. Matched
        # without regard to case, because "Royal Park" and "royal park" are the
        # same supplier to everyone except a database.
        supplier, number = value("supplier"), value("number")
        if supplier and number:
            clash = Invoice.objects.filter(supplier__iexact=supplier, number__iexact=number)
            if self.instance is not None:
                clash = clash.exclude(pk=self.instance.pk)
            if clash.exists():
                raise serializers.ValidationError(
                    {"number": f"Invoice {number} from {supplier} is already recorded."}
                )
        return attrs


class SalaryPaymentSerializer(serializers.ModelSerializer):
    person_name = serializers.CharField(source="person.name", read_only=True)
    person_role = serializers.CharField(source="person.role", read_only=True)
    total = serializers.SerializerMethodField()

    class Meta:
        model = SalaryPayment
        fields = "__all__"

    def get_total(self, obj) -> str:
        return f"{obj.currency} {obj.total:,.2f}".strip()


class ExchangeRateSerializer(serializers.ModelSerializer):
    summary = serializers.CharField(source="__str__", read_only=True)

    class Meta:
        model = ExchangeRate
        fields = "__all__"

    def validate(self, attrs):
        base = (attrs.get("base") or getattr(self.instance, "base", "")).upper()
        quote = (attrs.get("quote") or getattr(self.instance, "quote", "")).upper()
        if base and quote and base == quote:
            raise serializers.ValidationError(
                {"quote": "A currency is worth one of itself; no rate is needed."}
            )
        attrs["base"], attrs["quote"] = base, quote
        return attrs


class OperatingCountrySerializer(serializers.ModelSerializer):
    # Offices are rows in their own right, with one-main-per-country enforced by
    # the database. These two are read-only summaries for the countries table;
    # offices are created and edited through the Offices resource.
    main_office = serializers.SerializerMethodField()
    office_count = serializers.SerializerMethodField()

    class Meta:
        model = OperatingCountry
        fields = [
            "id", "code", "name", "currency_code", "currency_symbol",
            "main_office", "office_count", "is_active", "order", "notes",
        ]

    def get_main_office(self, obj):
        office = next((o for o in obj.offices.all() if o.is_main), None)
        return office.name if office else ""

    def get_office_count(self, obj):
        return len(obj.offices.all())


class OfficeSerializer(serializers.ModelSerializer):
    country_name = serializers.CharField(source="country.name", read_only=True)
    lead_name = serializers.CharField(source="lead.get_full_name", read_only=True)

    class Meta:
        model = Office
        fields = [
            "id", "country", "country_name", "name", "is_main", "address", "city",
            "region", "phone", "email", "lead", "lead_name", "registration_number",
            "staff_headcount", "established_on", "is_active", "order", "notes",
        ]

    def validate(self, attrs):
        """One main office per country. The database enforces it too; this is
        so the dashboard says why rather than showing an integrity error."""
        country = attrs.get("country") or getattr(self.instance, "country", None)
        is_main = attrs.get("is_main", getattr(self.instance, "is_main", False))
        if is_main and country:
            clash = Office.objects.filter(country=country, is_main=True)
            if self.instance:
                clash = clash.exclude(pk=self.instance.pk)
            if clash.exists():
                raise serializers.ValidationError(
                    {"is_main": f"{country.name} already has a main office. Change that one first."}
                )
        return attrs
