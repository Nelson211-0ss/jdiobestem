"""
Operations: where the Foundation works, and the money that moves through it.

Countries, offices and exchange rates are the vocabulary everything else uses.
Expenses, invoices, grants and salaries are the finance records. Each is a
table of its own with real columns, so a figure is a number the database can
add up rather than text somebody typed into a cell.
"""

from django.contrib.auth.models import User
from decimal import Decimal, InvalidOperation

from django.db import models

from core.countries import country_field
from core.models import TimeStampedModel


class Expense(TimeStampedModel):
    """
    Money that has gone out.

    A simple expense is one amount. A compound one (a trip: a fare, a night's
    lodging, a meal) also carries lines saying what it was made up of; see
    ExpenseLine. The amount is always what was spent; the lines may itemise
    less than all of it, never more.
    """

    class Kind(models.TextChoices):
        SIMPLE = "simple", "Simple"
        COMPOUND = "compound", "Compound"

    class Category(models.TextChoices):
        TRAVEL = "Travel and transport", "Travel and transport"
        EQUIPMENT = "Equipment and materials", "Equipment and materials"
        VENUE = "Venue and facilities", "Venue and facilities"
        PRINTING = "Printing and stationery", "Printing and stationery"
        REFRESHMENTS = "Refreshments", "Refreshments"
        STAFF = "Staff costs", "Staff costs"
        UTILITIES = "Utilities and communications", "Utilities and communications"
        OTHER = "Other", "Other"

    class Approval(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        PAID = "paid", "Paid"

    class Priority(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"
        URGENT = "urgent", "Urgent"

    name = models.CharField(max_length=300, help_text="What it was, in a few words.")
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.SIMPLE)
    category = models.CharField(max_length=60, blank=True, db_index=True)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    currency = models.CharField(max_length=3, blank=True, help_text="e.g. UGX.")
    incurred_on = models.DateField(db_index=True)
    paid_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="expenses_paid"
    )
    approval = models.CharField(
        max_length=10, choices=Approval.choices, default=Approval.PENDING, db_index=True
    )
    priority = models.CharField(max_length=10, choices=Priority.choices, blank=True)
    programme = models.CharField(
        max_length=200, blank=True, help_text="The project or programme it was spent on."
    )
    event = models.ForeignKey(
        "events.Event", null=True, blank=True, on_delete=models.SET_NULL, related_name="expenses",
        help_text="The event it was spent on, if there was one.",
    )
    description = models.TextField(blank=True)
    receipts = models.JSONField(default=list, blank=True)
    country = country_field()
    office = models.ForeignKey(
        "operations.Office",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="expenses",
        help_text="Which office it belongs to, where that is narrower than the country.",
    )
    # Who entered it. Set from the session and never editable: an attribution
    # somebody can type is not an attribution.
    created_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        editable=False,
        on_delete=models.SET_NULL,
        related_name="expenses_entered",
    )

    class Meta:
        ordering = ["-incurred_on", "-id"]

    def __str__(self):
        return self.name


class Grant(TimeStampedModel):
    """A grant the Foundation is pursuing, from first sight to the final report."""

    class Stage(models.TextChoices):
        IDENTIFIED = "identified", "Identified"
        ELIGIBILITY = "eligibility", "Checking eligibility"
        DRAFTING = "drafting", "Drafting"
        SUBMITTED = "submitted", "Submitted"
        REVIEW = "review", "Under review"
        AWARDED = "awarded", "Awarded"
        DECLINED = "declined", "Declined"
        REPORTING = "reporting", "Reporting"
        CLOSED = "closed", "Closed"

    name = models.CharField(max_length=300, help_text="The grant, or the call it answers.")
    funder = models.CharField(max_length=200, blank=True, db_index=True)
    stage = models.CharField(
        max_length=20, choices=Stage.choices, default=Stage.IDENTIFIED, db_index=True
    )
    deadline = models.DateField(null=True, blank=True, db_index=True)
    amount_requested = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    amount_awarded = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    currency = models.CharField(max_length=3, blank=True, help_text="e.g. USD.")
    submitted_on = models.DateField(null=True, blank=True)
    decision_on = models.DateField(null=True, blank=True)
    report_due = models.DateField(null=True, blank=True)
    lead = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="grants_led"
    )
    programme = models.CharField(max_length=200, blank=True, help_text="What it would fund.")
    what_it_funds = models.CharField(max_length=300, blank=True)
    typical_award = models.CharField(max_length=120, blank=True)
    contact = models.CharField(max_length=200, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=40, blank=True)
    website = models.URLField(max_length=500, blank=True)
    document = models.URLField(max_length=500, blank=True, help_text="The proposal itself.")
    document_link = models.URLField(max_length=500, blank=True)
    notes = models.TextField(blank=True)
    country = country_field()

    class Meta:
        ordering = ["deadline", "-id"]

    def __str__(self):
        return self.name


class OperatingCountry(TimeStampedModel):
    """
    The countries the Foundation works in, and what each one spends.

    Country and currency are picked from here rather than typed, so the Uganda
    office cannot become "Uganda ", "UG" and "uganda" in three different tables.
    Adding a country is a row, not a deployment.

    The two-letter code matches what every other model stores in its `country`
    column, so this table is the vocabulary those columns are drawn from.
    """

    code = models.CharField(
        max_length=2,
        unique=True,
        help_text="Two-letter code, matching the country stored on other records. 'GL' is reserved for Global.",
    )
    name = models.CharField(max_length=120)
    currency_code = models.CharField(max_length=3, help_text="ISO 4217, e.g. UGX.")
    currency_symbol = models.CharField(max_length=8, blank=True)

    is_active = models.BooleanField(default=True, db_index=True)
    order = models.PositiveSmallIntegerField(default=0)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["order", "name"]
        verbose_name = "operating country"
        verbose_name_plural = "operating countries"

    def __str__(self):
        return f"{self.name} ({self.currency_code})"


class Office(TimeStampedModel):
    """
    A place the Foundation works from.

    A country has one main office and may have others — a country office plus
    field or programme offices. "Main" is enforced rather than trusted: the
    database refuses a second main office for the same country, so nothing can
    quietly end up with two or none through an edit made in a hurry.
    """

    country = models.ForeignKey(
        OperatingCountry, on_delete=models.CASCADE, related_name="offices"
    )
    name = models.CharField(max_length=200)
    is_main = models.BooleanField(
        default=False, db_index=True, help_text="The country's principal office. Only one per country."
    )

    address = models.TextField(blank=True)
    city = models.CharField(max_length=120, blank=True)
    region = models.CharField(max_length=120, blank=True)
    phone = models.CharField(max_length=50, blank=True)
    email = models.EmailField(blank=True)

    # Carried over from the "Country Office Profiles" board, which held these
    # four and nothing else the office record did not already have. One place
    # for an office rather than two that disagree.
    lead = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="offices_led",
        help_text="Who runs this office.",
    )
    registration_number = models.CharField(
        max_length=120, blank=True, help_text="As registered with the authorities in this country."
    )
    staff_headcount = models.PositiveSmallIntegerField(
        null=True, blank=True, help_text="People based here."
    )
    established_on = models.DateField(
        null=True, blank=True, help_text="When the office opened."
    )

    is_active = models.BooleanField(default=True, db_index=True)
    order = models.PositiveSmallIntegerField(default=0)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["country__order", "-is_main", "order", "name"]
        constraints = [
            models.UniqueConstraint(
                fields=["country"],
                condition=models.Q(is_main=True),
                name="one_main_office_per_country",
            )
        ]

    def __str__(self):
        return f"{self.name}{' — main' if self.is_main else ''}"


class ExchangeRate(models.Model):
    """
    A rate the Foundation has decided to use, for a date.

    The accounting figures are grouped by their own currency and always will be:
    an expense in UGX and a gift in USD are different facts. But somebody does
    eventually have to ask "what did we spend in total", and answering it needs
    a rate.

    So the rate is a record rather than a constant or a live lookup. It is
    entered by whoever reconciles the books, it carries the date it applies
    from, and every converted figure says which rate produced it. A number
    fetched from an API at render time cannot be audited a year later; this can.
    """

    base = models.CharField(max_length=8, help_text="The currency being converted from, e.g. UGX.")
    quote = models.CharField(max_length=8, help_text="The currency being converted to, e.g. USD.")
    rate = models.DecimalField(
        max_digits=18,
        decimal_places=6,
        help_text="One unit of the base currency in the quote currency.",
    )
    effective_from = models.DateField(
        db_index=True, help_text="The rate applies to money dated on or after this."
    )
    note = models.CharField(
        max_length=200, blank=True, help_text="Where the rate came from, e.g. Bank of Uganda mid-rate."
    )

    class Meta:
        ordering = ["-effective_from", "base", "quote"]
        constraints = [
            models.UniqueConstraint(
                fields=["base", "quote", "effective_from"], name="unique_rate_per_day"
            )
        ]

    def __str__(self):
        # Coerced rather than formatted directly: an unsaved instance still
        # holds whatever was handed to it, and a __str__ that raises takes the
        # admin, the serializer and any report down with it.
        try:
            rate = Decimal(str(self.rate))
        except (InvalidOperation, TypeError):
            return f"{self.base} to {self.quote}"
        when = f" from {self.effective_from:%d %b %Y}" if self.effective_from else ""
        return f"1 {self.base} = {rate:,.6f} {self.quote}{when}"


class ExpenseLine(models.Model):
    """
    One line of a compound expense.

    A trip is not an amount, it is a fare, a night's lodging and a meal, each on
    its own day. Recorded as one figure, the only question it can answer is how
    much was spent; recorded as lines, it answers what on, and when — which is
    what anybody checking the books actually asks.

    So a compound expense carries no typed total at all: its amount is the sum
    of these, and is written back onto the record whenever they change. A total
    somebody can edit independently of the lines beneath it starts disagreeing
    with them, and the disagreement is always found late.
    """

    expense = models.ForeignKey(Expense, on_delete=models.CASCADE, related_name="lines")
    name = models.CharField(max_length=200)
    incurred_on = models.DateField()
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["incurred_on", "order", "id"]

    def __str__(self):
        return f"{self.name} — {self.amount:,.2f}"


class Invoice(TimeStampedModel):
    """
    A bill the Foundation has received, and whether it has been settled.

    An expense is money that has already gone out. An invoice is the part
    before that: somebody has billed us, it falls due on a date, and until it
    is paid it is a commitment nobody can see by reading the expenses — because
    an unpaid bill has no expense to read. Tracking them is how "what do we owe,
    and what is late" stops being a question for whoever remembers.

    Settled is derived rather than typed. An invoice is paid when a payment
    date is on it or when the expense that paid it is linked; a status field
    somebody ticks separately from the expense is a status field that ends up
    disagreeing with the books. What `status` carries is only the part a person
    decides — whether it has been approved, queried or withdrawn — and it
    deliberately has no "paid" option for that reason.
    """

    class Status(models.TextChoices):
        RECEIVED = "received", "Received"
        APPROVED = "approved", "Approved for payment"
        QUERIED = "queried", "Queried"
        CANCELLED = "cancelled", "Cancelled"

    supplier = models.CharField(max_length=200, db_index=True, help_text="Who billed us.")
    number = models.CharField(
        max_length=80, blank=True, db_index=True, help_text="The supplier's own invoice number."
    )
    description = models.CharField(max_length=300, blank=True, help_text="What it is for.")
    issued_on = models.DateField(db_index=True, help_text="The date on the invoice.")
    due_on = models.DateField(
        null=True, blank=True, db_index=True, help_text="When it has to be paid by."
    )
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    currency = models.CharField(max_length=8, blank=True, help_text="e.g. UGX.")
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.RECEIVED, db_index=True
    )
    paid_on = models.DateField(
        null=True, blank=True, help_text="Left empty, the invoice counts as outstanding."
    )
    # SET_NULL rather than CASCADE: deleting an expense that was entered by
    # mistake must not also delete the bill it was entered against. The
    # invoice goes back to outstanding, which is the truth at that point.
    expense = models.ForeignKey(
        Expense,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="invoices",
        help_text="The expense that settled it, once it has been paid.",
    )
    document = models.URLField(max_length=500, blank=True, help_text="The invoice itself.")
    country = country_field()
    office = models.ForeignKey(
        "operations.Office",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="invoices",
        help_text="Which office it belongs to, where that is narrower than the country.",
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-issued_on", "-id"]
        constraints = [
            # The same number from the same supplier twice is nearly always the
            # same bill entered twice, which is how a supplier gets paid twice.
            # Conditional, because not every invoice arrives with a number on it.
            models.UniqueConstraint(
                fields=["supplier", "number"],
                condition=models.Q(number__gt=""),
                name="unique_invoice_per_supplier",
            )
        ]

    def __str__(self):
        number = f" {self.number}" if self.number else ""
        return f"{self.supplier}{number}"

    @property
    def is_cancelled(self) -> bool:
        return self.status == self.Status.CANCELLED

    @property
    def is_settled(self) -> bool:
        """Paid, or pointed at the expense that paid it."""
        return self.paid_on is not None or self.expense_id is not None

    @property
    def outstanding(self):
        if self.is_settled or self.is_cancelled:
            return Decimal("0")
        return self.amount or Decimal("0")

    @property
    def days_overdue(self) -> int:
        """How late it is, in days. Zero when it is settled or not yet due."""
        from django.utils import timezone

        if self.is_settled or self.is_cancelled or not self.due_on:
            return 0
        late = (timezone.localdate() - self.due_on).days
        return late if late > 0 else 0

    @property
    def standing(self) -> str:
        """Where it stands today, in the words somebody chasing it would use."""
        from django.utils import timezone

        if self.is_cancelled:
            return "Cancelled"
        if self.is_settled:
            return f"Paid {self.paid_on:%d %b %Y}" if self.paid_on else "Paid"
        if not self.due_on:
            return "Outstanding"
        days = (self.due_on - timezone.localdate()).days
        if days < 0:
            return f"Overdue by {-days} day{'' if days == -1 else 's'}"
        if days == 0:
            return "Due today"
        return f"Due in {days} day{'' if days == 1 else 's'}"


class SalaryPayment(models.Model):
    """
    What a colleague was paid, for a period.

    Kept as its own row per period rather than a salary figure on the person:
    what somebody earns changes, and a record that is overwritten each month
    cannot answer what was paid in March.

    Sensitive in a way the rest of the dashboard is not — see the access
    matrix, where it is granted to the Executive and Finance and to nobody
    else, not even read-only.
    """

    class Status(models.TextChoices):
        UNPAID = "unpaid", "Unpaid"
        PART_PAID = "part_paid", "Part paid"
        PAID = "paid", "Paid"

    person = models.ForeignKey(
        "content_cms.TeamMember", on_delete=models.PROTECT, related_name="salary_payments"
    )
    period = models.CharField(max_length=60, help_text="What it covers, e.g. July 2026.")
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    bonus = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    currency = models.CharField(max_length=8, blank=True, help_text="e.g. UGX.")
    paid_on = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.UNPAID, db_index=True
    )
    reference = models.CharField(
        max_length=120, blank=True, help_text="Bank or mobile money reference."
    )

    class Meta:
        ordering = ["-paid_on", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["person", "period"], name="unique_salary_per_period"
            )
        ]

    def __str__(self):
        return f"{self.person.name} — {self.period}"

    @property
    def total(self):
        return (self.amount or Decimal("0")) + (self.bonus or Decimal("0"))
