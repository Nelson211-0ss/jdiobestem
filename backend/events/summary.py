"""
What an event's sheets add up to.

Worked out from the rows each time rather than stored, so a corrected
attendance line or refund can never leave an old total behind. Anything this
person may not see on its own page is left out here too.
"""

from collections import defaultdict

from django.db.models import Q

from accounts import policy
from operations.models import Expense
from scholarships.serializers import money

from .models import Event, EventAttendee, EventFeedback, PersonRole


def _people(event):
    rows = list(event.attendees.all())
    came = [a for a in rows if a.status == EventAttendee.Status.ATTENDED]
    return {
        "listed": len(rows),
        "attended": len(came),
        "absent": sum(1 for a in rows if a.status == EventAttendee.Status.ABSENT),
        "unsigned": sum(1 for a in came if not a.signed),
        "by_role": [
            {"role": value, "label": label, "count": count}
            for value, label in PersonRole.choices
            if (count := sum(1 for a in came if a.role == value))
        ],
        "schools": len({a.school_id or a.organisation.strip().lower() for a in came}
                       - {None, ""}),
    }


def _refunds(event, may_see_expenses):
    rows = list(event.refunds.all())
    totals = defaultdict(int)
    for row in rows:
        totals[row.currency] += row.amount
    expense = event.refund_expense
    return {
        "count": len(rows),
        "total": money(totals),
        "totals": [{"currency": c, "amount": f"{a:.2f}"} for c, a in sorted(totals.items())],
        "unsigned": sum(1 for r in rows if not r.signed),
        "recorded": bool(expense),
        "expense": (
            {"id": expense.pk, "name": expense.name, "amount": money({expense.currency: expense.amount})}
            if expense and may_see_expenses else None
        ),
        # Only a question when both are there: do the sheet and the books agree?
        "agrees": (
            dict(totals) == {expense.currency: expense.amount} if expense and rows else None
        ),
    }


def _feedback(event):
    rows = list(event.feedback.all())

    def count(name, choices):
        return [
            {"value": value, "label": label, "count": sum(1 for r in rows if getattr(r, name) == value)}
            for value, label in choices
        ]

    ratings = []
    for name, label in EventFeedback.RATINGS:
        given = [v for r in rows if (v := getattr(r, name)) is not None]
        ratings.append({
            "name": name,
            "label": label,
            "answers": len(given),
            "average": round(sum(given) / len(given), 1) if given else None,
        })
    return {
        "count": len(rows),
        "ratings": ratings,
        "come_again": count("come_again", EventFeedback.ComeAgain.choices),
        "mentoring": count("mentoring", EventFeedback.Mentoring.choices),
    }


def expenses_of(event, user=None):
    """Everything an event cost: what is marked with it, and its refunds."""
    rows = Expense.objects.filter(Q(event=event) | Q(pk=event.refund_expense_id))
    return policy.scope(user, rows, "expenses") if user is not None else rows


def _costs(event, user):
    totals = defaultdict(int)
    rows = []
    for expense in expenses_of(event, user).order_by("incurred_on", "id"):
        # A refused claim is not money that went out.
        if expense.approval != Expense.Approval.REJECTED:
            totals[expense.currency] += expense.amount
        rows.append({
            "id": expense.pk,
            "name": expense.name,
            "category": expense.category,
            "date": expense.incurred_on.isoformat(),
            "amount": money({expense.currency: expense.amount}),
            "approval": expense.get_approval_display(),
        })
    budget, spent = event.budget, totals.get(event.currency, 0)
    return {
        "total": money(totals),
        "rows": rows,
        # Only where it can be said without converting anything.
        "over_budget": bool(budget is not None and event.currency and spent > budget),
    }


def _left_to_do(event, people, refunds, feedback):
    """What a finished event is still missing. Advice, never a barrier: some
    events have no refunds and some have no forms."""
    left = []
    open_tasks = sum(1 for t in event.tasks.all() if not t.is_done)
    if open_tasks:
        left.append(f"{open_tasks} checklist {'item is' if open_tasks == 1 else 'items are'} still open.")
    if not people["attended"]:
        left.append("Nobody is marked as having attended.")
    if refunds and refunds["count"]:
        if refunds["unsigned"]:
            n = refunds["unsigned"]
            left.append(f"{n} {'refund has' if n == 1 else 'refunds have'} no signature.")
        if not event.refunds_signed_off:
            left.append("Whoever paid the refunds has not signed the sheet off.")
        if not refunds["recorded"]:
            left.append(f"The refunds ({refunds['total']}) are not in the expenses.")
        elif refunds["agrees"] is False:
            left.append("The refunds and the expense that records them do not match.")
    if not feedback["count"]:
        left.append("No feedback has been entered.")
    if not event.outcome.strip():
        left.append("What came of it has not been written down.")
    if (people["attended"] or feedback["count"]) and not event.papers_location.strip():
        left.append("Nobody has said where the signed sheets are kept.")
    return left


def of(event: Event, user) -> dict:
    def may(resource):
        return user is not None and policy.can(user, resource, "view")

    people = _people(event)
    refunds = _refunds(event, may("expenses")) if may("event-refunds") else None
    feedback = _feedback(event)
    return {
        "people": people,
        "refunds": refunds,
        "feedback": feedback,
        "costs": _costs(event, user) if may("expenses") else None,
        "left_to_do": _left_to_do(event, people, refunds, feedback),
    }
