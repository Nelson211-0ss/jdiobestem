"""
Copy what the operations boards hold into the typed tables, before 0019 drops
the boards.

On the live database, the only boards with any records are Expenses (with its
expense lines) and Grants. Everything else is empty. Each value is moved by its
column title. Anything that has no column of its own is kept as text, at the
end of the description (expenses) or notes (grants), so nothing typed is lost.

If any other board has records by the time this runs, it stops rather than
dropping them. Somebody then has to decide where they go.

People were stored on the boards as names. They are matched to staff accounts
by full name or username; a name that matches nobody is kept as text.
"""

from decimal import Decimal, InvalidOperation

from django.db import migrations

CARRIED = "Carried over from the old board:"


def text(value) -> str:
    """A board value as plain text, whatever shape it was stored in."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, dict):
        return str(value.get("text") or "").strip()
    if isinstance(value, (list, tuple)):
        return ", ".join(t for t in (text(v) for v in value) if t)
    return str(value).strip()


def files(value) -> list[str]:
    if isinstance(value, (list, tuple)):
        return [str(v).strip() for v in value if str(v).strip()]
    single = text(value)
    return [single] if single else []


def number(value):
    raw = text(value).replace(",", "")
    if not raw:
        return None
    try:
        return Decimal(raw)
    except InvalidOperation:
        return None


def day(value):
    from datetime import date

    raw = text(value)[:10]
    try:
        return date.fromisoformat(raw)
    except ValueError:
        return None


def currency(value) -> str:
    code = text(value).split("—")[0].strip().upper()
    return code if len(code) == 3 and code.isalpha() else ""


def choice(value, choices: dict[str, str], default=""):
    """A stored label matched to a choice key, case-insensitively."""
    label = text(value).lower()
    for key, name in choices.items():
        if label in (key.lower(), name.lower()):
            return key
    return default


def move(apps, schema_editor):
    Board = apps.get_model("operations", "Board")
    Record = apps.get_model("operations", "Record")
    Expense = apps.get_model("operations", "Expense")
    ExpenseLine = apps.get_model("operations", "ExpenseLine")
    Grant = apps.get_model("operations", "Grant")
    Invoice = apps.get_model("operations", "Invoice")
    User = apps.get_model("auth", "User")

    other = [
        b.name
        for b in Board.objects.exclude(slug__in=("expenses", "grants"))
        if Record.objects.filter(board=b).exists()
    ]
    if other:
        raise RuntimeError(
            "These boards still hold records, and nothing would receive them: "
            + ", ".join(sorted(other))
            + ". Move or delete them before running this migration."
        )

    people = {}
    for user in User.objects.all():
        full = f"{user.first_name} {user.last_name}".strip().lower()
        for key in (full, user.username.lower()):
            if key:
                people.setdefault(key, user)

    def person(value):
        return people.get(text(value).lower())

    def values_by_title(record):
        titles = {c.monday_id: c.title for c in record.board.columns.all()}
        out = {}
        for column_id, value in (record.values or {}).items():
            out[titles.get(column_id, column_id)] = value
        return out

    def leftovers(values, used):
        lines = []
        for title, value in values.items():
            if title in used:
                continue
            shown = text(value)
            if shown:
                lines.append(f"{title}: {shown}")
        return lines

    # --- expenses -----------------------------------------------------------
    approval = {"pending": "Pending", "approved": "Approved", "rejected": "Rejected", "paid": "Paid"}
    priority = {"low": "Low", "medium": "Medium", "high": "High", "urgent": "Urgent"}
    new_for_record = {}
    for record in Record.objects.filter(board__slug="expenses").select_related("board"):
        values = values_by_title(record)
        notes = []
        used = {
            "Name", "Expense type", "Paid By", "Priority", "Amount", "Description",
            "Category", "Date Incurred", "Approval Status", "Subitems",
            "Project / Program", "Currency", "Receipts",
        }

        paid_by = person(values.get("Paid By"))
        if values.get("Paid By") and paid_by is None:
            notes.append(f"Paid by: {text(values.get('Paid By'))}")
        amount = number(values.get("Amount"))
        if amount is None:
            amount = Decimal("0")
            if text(values.get("Amount")):
                notes.append(f"Amount: {text(values.get('Amount'))}")
        incurred = day(values.get("Date Incurred"))
        if incurred is None:
            incurred = record.created_at.date()
            if text(values.get("Date Incurred")):
                notes.append(f"Date incurred: {text(values.get('Date Incurred'))}")
        status = choice(values.get("Approval Status"), approval, default="pending")
        if text(values.get("Approval Status")) and status == "pending" and text(values.get("Approval Status")).lower() != "pending":
            notes.append(f"Approval status: {text(values.get('Approval Status'))}")
        notes += leftovers(values, used)

        description = text(values.get("Description"))
        if notes:
            description = "\n\n".join(filter(None, [description, CARRIED + "\n" + "\n".join(notes)]))

        expense = Expense.objects.create(
            name=(record.name or "Expense")[:300],
            kind="compound" if text(values.get("Expense type")).lower() == "compound" else "simple",
            category=text(values.get("Category"))[:60],
            amount=amount,
            currency=currency(values.get("Currency")),
            incurred_on=incurred,
            paid_by=paid_by,
            approval=status,
            priority=choice(values.get("Priority"), priority),
            programme=text(values.get("Project / Program"))[:200],
            description=description,
            receipts=files(values.get("Receipts")),
            country=record.country or "GL",
            office_id=record.office_id,
            created_by_id=record.created_by_id,
        )
        # Keep when it was entered, not when it was moved.
        Expense.objects.filter(pk=expense.pk).update(created_at=record.created_at)
        new_for_record[record.pk] = expense.pk

    for line in ExpenseLine.objects.all():
        target = new_for_record.get(line.record_id)
        if target is None:
            line.delete()
        else:
            line.expense_id = target
            line.save(update_fields=["expense"])

    for invoice in Invoice.objects.exclude(expense=None):
        invoice.settled_by_id = new_for_record.get(invoice.expense_id)
        invoice.save(update_fields=["settled_by"])

    # --- grants -------------------------------------------------------------
    stages = {
        "identified": "Identified", "eligibility": "Checking eligibility",
        "drafting": "Drafting", "submitted": "Submitted", "review": "Under review",
        "awarded": "Awarded", "declined": "Declined", "reporting": "Reporting",
        "closed": "Closed",
    }
    for record in Record.objects.filter(board__slug="grants").select_related("board"):
        values = values_by_title(record)
        notes = []
        used = {
            "Name", "Funder", "Website", "Stage", "Contact", "Deadline", "Phone",
            "Amount requested", "Email", "Grant amount", "Grant / Programme",
            "Currency", "Submitted on", "Decision on", "Report due", "Lead",
            "Proposal document", "Document link", "What it funds", "Typical award",
            "Notes",
        }
        lead = person(values.get("Lead"))
        if values.get("Lead") and lead is None:
            notes.append(f"Lead: {text(values.get('Lead'))}")
        stage = choice(values.get("Stage"), stages, default="identified")
        if text(values.get("Stage")) and not choice(values.get("Stage"), stages):
            notes.append(f"Stage: {text(values.get('Stage'))}")
        documents = files(values.get("Proposal document"))
        if len(documents) > 1:
            notes.append("Other proposal documents: " + ", ".join(documents[1:]))
        for title in ("Amount requested", "Grant amount"):
            if text(values.get(title)) and number(values.get(title)) is None:
                notes.append(f"{title}: {text(values.get(title))}")
        for title in ("Deadline", "Submitted on", "Decision on", "Report due"):
            if text(values.get(title)) and day(values.get(title)) is None:
                notes.append(f"{title}: {text(values.get(title))}")
        notes += leftovers(values, used)

        body = text(values.get("Notes"))
        if notes:
            body = "\n\n".join(filter(None, [body, CARRIED + "\n" + "\n".join(notes)]))

        grant = Grant.objects.create(
            name=(record.name or "Grant")[:300],
            funder=text(values.get("Funder"))[:200],
            stage=stage,
            deadline=day(values.get("Deadline")),
            amount_requested=number(values.get("Amount requested")),
            amount_awarded=number(values.get("Grant amount")),
            currency=currency(values.get("Currency")),
            submitted_on=day(values.get("Submitted on")),
            decision_on=day(values.get("Decision on")),
            report_due=day(values.get("Report due")),
            lead=lead,
            programme=text(values.get("Grant / Programme"))[:200],
            what_it_funds=text(values.get("What it funds"))[:300],
            typical_award=text(values.get("Typical award"))[:120],
            contact=text(values.get("Contact"))[:200],
            email=text(values.get("Email"))[:254],
            phone=text(values.get("Phone"))[:40],
            website=text(values.get("Website"))[:500],
            document=(documents[0] if documents else "")[:500],
            document_link=text(values.get("Document link"))[:500],
            notes=body,
            country=record.country or "GL",
        )
        Grant.objects.filter(pk=grant.pk).update(created_at=record.created_at)

    # --- access -------------------------------------------------------------
    # A person given or refused the boards keeps that, on what replaced them.
    Override = apps.get_model("accounts", "PermissionOverride")
    for override in Override.objects.filter(resource="boards"):
        for resource in ("expenses", "grants"):
            Override.objects.get_or_create(
                user_id=override.user_id,
                resource=resource,
                action=override.action,
                defaults={
                    "effect": override.effect,
                    "reason": override.reason,
                    "granted_by_id": override.granted_by_id,
                },
            )
        override.delete()


class Migration(migrations.Migration):

    dependencies = [
        ("operations", "0017_expense_grant"),
        ("accounts", "0004_staffprofile_team_member"),
    ]

    operations = [
        # One way only: the boards are gone after 0019.
        migrations.RunPython(move, migrations.RunPython.noop),
    ]
