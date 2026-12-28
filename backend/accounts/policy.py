"""
The access rules.

Two questions, answered separately:

  1. May this person perform this action on this kind of record?  -> `can()`
  2. Which rows of it may they see?                               -> `scope()`

Keeping them apart is what makes country scoping work. A mentorship coordinator
in Uganda and one in South Sudan both answer yes to question one for mentees;
they get different answers to question two.

A superuser bypasses both. That is the escape hatch, and it is the only one.
"""

from django.db.models import Q

from .models import Role

VIEW, ADD, CHANGE, DELETE = "view", "add", "change", "delete"
ALL_ACTIONS = (VIEW, ADD, CHANGE, DELETE)
READ_ONLY = (VIEW,)
NO_DELETE = (VIEW, ADD, CHANGE)

# Every resource the dashboard exposes. Names match the API's route segments.
RESOURCES = (
    "volunteers", "contact-messages", "proposals", "subscribers", "donations",
    "news", "team", "magazine", "stats", "newsletters", "programmes", "page-blocks",
    "documents", "document-editions", "activity",
    "job-postings", "job-applications", "project-awards",
    "cohorts", "mentors", "mentees", "pairings", "projects", "schools",
    "school-payment-details",
    "events", "event-tasks", "event-sessions", "event-attendees", "event-refunds",
    "event-feedback",
    "students", "scholarships", "scholarship-payments", "scholarship-terms",
    # Money that has gone out, and grants being pursued.
    "expenses",
    "grants",
    "scholarship-transfers",
    "countries",
    "exchange-rates",
    "offices",
    # Bills received from suppliers. Financial, so granted where the money is.
    "invoices",
    # What colleagues are paid. Granted narrowly below.
    "salaries",
    "users",
)

# Convenience bundles, so the matrix below reads as intent rather than lists.
INBOX = ("volunteers", "contact-messages", "proposals", "subscribers", "job-applications")
CONTENT = (
    "news", "team", "magazine", "stats", "newsletters", "programmes",
    "page-blocks", "job-postings",
)
PROGRAMMES = (
    "cohorts", "mentors", "mentees", "pairings", "projects", "project-awards",
    "students", "scholarships", "schools", "school-payment-details",
    # When a term runs and what it costs is a programme fact; what was
    # actually sent to the school stays Finance's, below.
    "scholarship-terms",
    # A student moving school is a programme fact, recorded by whoever
    # follows the student, like the bursary itself.
    "scholarship-transfers",
)
#: Money leaving the Foundation for a student. Programme staff record who is
#: on a bursary; what was actually paid to a school is Finance's to write,
#: which is why the payments are a separate resource from the bursary itself.
BURSARY_MONEY = ("scholarship-payments",)
#: Money owed to suppliers. Deliberately not part of OPERATIONS: a content
#: editor has no business recording what the Foundation has been billed, and
#: OPERATIONS is granted to nearly everyone.
SUPPLIER_MONEY = ("invoices",)
#: Running the Foundation day to day. Expenses and grants carry the access the
#: operations boards they replaced had, so nobody gains or loses anything when
#: the boards go; narrowing them is a separate decision.
OPERATIONS = (
    "expenses", "grants", "countries", "offices", "documents", "document-editions",
    # The rates used to convert the accounting figures: operational
    # settings, kept beside the countries whose currencies they are.
    "exchange-rates",
)
#: Events, and what is written down at one. Whoever runs an event also pays the
#: transport refunds on the day, so they can record them; the expense that puts
#: that money in the books is still an expense.
EVENTS = ("events", "event-refunds", "event-feedback")
#: The working sheets. A line typed twice has to be removable by whoever typed
#: it, or a headcount is wrong until a director notices.
EVENT_SHEETS = ("event-tasks", "event-sessions", "event-attendees")
MENTORSHIP = ("cohorts", "mentors", "mentees", "pairings")
SCIENCE_FAIR = ("cohorts", "projects", "proposals", "project-awards")

#: role -> {resource: allowed actions}
MATRIX: dict[str, dict[str, tuple[str, ...]]] = {
    Role.SUPERADMIN: {r: ALL_ACTIONS for r in RESOURCES},
    Role.DIRECTOR: {
        "salaries": ALL_ACTIONS,
        **{r: ALL_ACTIONS for r in SUPPLIER_MONEY},
        **{r: NO_DELETE for r in INBOX},
        **{r: ALL_ACTIONS for r in CONTENT},
        **{r: ALL_ACTIONS for r in PROGRAMMES},
        **{r: ALL_ACTIONS for r in EVENTS + EVENT_SHEETS},
        "donations": NO_DELETE,
        **{r: ALL_ACTIONS for r in BURSARY_MONEY},
        **{r: ALL_ACTIONS for r in OPERATIONS},
        "users": READ_ONLY,  # can see who has access, cannot grant it
    },
    Role.COUNTRY_DIRECTOR: {
        **{r: NO_DELETE for r in SUPPLIER_MONEY},
        **{r: NO_DELETE for r in INBOX},
        **{r: NO_DELETE for r in PROGRAMMES},
        **{r: NO_DELETE for r in EVENTS},
        **{r: ALL_ACTIONS for r in EVENT_SHEETS},
        **{r: READ_ONLY for r in CONTENT},
        "donations": NO_DELETE,
        **{r: NO_DELETE for r in BURSARY_MONEY},
        **{r: NO_DELETE for r in OPERATIONS},
        "users": READ_ONLY,
    },
    Role.PROGRAMME_MANAGER: {
        # Read-only: a programme manager needs to know whether the supplier
        # for their activity has been paid, not to record the bill.
        **{r: READ_ONLY for r in SUPPLIER_MONEY},
        **{r: NO_DELETE for r in INBOX},
        **{r: NO_DELETE for r in PROGRAMMES},
        **{r: NO_DELETE for r in EVENTS},
        **{r: ALL_ACTIONS for r in EVENT_SHEETS},
        **{r: READ_ONLY for r in BURSARY_MONEY},
        **{r: READ_ONLY for r in CONTENT},
        **{r: NO_DELETE for r in OPERATIONS},
    },
    Role.MENTORSHIP_COORDINATOR: {
        **{r: NO_DELETE for r in MENTORSHIP},
        **{r: NO_DELETE for r in EVENTS},
        **{r: ALL_ACTIONS for r in EVENT_SHEETS},
        "volunteers": NO_DELETE,  # mentors arrive as volunteer applications
        "proposals": READ_ONLY,
        "projects": READ_ONLY,
        **{r: NO_DELETE for r in OPERATIONS},
    },
    Role.SCIENCE_FAIR_COORDINATOR: {
        **{r: NO_DELETE for r in SCIENCE_FAIR},
        **{r: NO_DELETE for r in EVENTS},
        **{r: ALL_ACTIONS for r in EVENT_SHEETS},
        "mentors": READ_ONLY,
        "mentees": NO_DELETE,
        **{r: NO_DELETE for r in OPERATIONS},
    },
    Role.CONTENT_EDITOR: {
        **{r: ALL_ACTIONS for r in CONTENT},
        "subscribers": READ_ONLY,
        # What is on and what happened there, to write about. Not who came.
        "events": READ_ONLY,
        "event-sessions": READ_ONLY,
        **{r: NO_DELETE for r in OPERATIONS},
    },
    Role.FINANCE: {
        "salaries": NO_DELETE,
        **{r: NO_DELETE for r in SUPPLIER_MONEY},
        "donations": NO_DELETE,
        "subscribers": READ_ONLY,
        "students": READ_ONLY,
        "scholarships": READ_ONLY,
        # The refund sheet, against the expense that records it.
        "events": READ_ONLY,
        "event-refunds": NO_DELETE,
        **{r: NO_DELETE for r in BURSARY_MONEY},
        **{r: NO_DELETE for r in OPERATIONS},
    },
    # Read-only everywhere except who may sign in — and except pay. A
    # blanket read role is exactly how salaries end up in front of people
    # who were never meant to see them.
    Role.VIEWER: {r: READ_ONLY for r in RESOURCES if r not in ("users", "salaries")},
}

# The activity log is append-only for everyone, superusers included. It is
# written by the application as things happen and read by people afterwards;
# nobody edits it through the dashboard, because a trail that can be corrected
# from the inside is not evidence of anything. The API backs this up by
# exposing no write routes at all — this is the second of the two locks, not
# the only one.
# Who may read it: the roles accountable for how the organisation is run. A
# country director sees their own country's activity and not another office's,
# which is what the `country` column on each entry is for.
_MAY_READ_ACTIVITY = (
    Role.SUPERADMIN,
    Role.DIRECTOR,
    Role.COUNTRY_DIRECTOR,
)
for _role in MATRIX:
    if _role in _MAY_READ_ACTIVITY:
        MATRIX[_role]["activity"] = READ_ONLY
    else:
        MATRIX[_role].pop("activity", None)

#: Resources carrying a country, and the field to filter on. Anything absent
#: here is global — content and the mailing list belong to the whole Foundation,
#: not to one office.
COUNTRY_FIELD = {
    "volunteers": "country",
    "contact-messages": "country",
    "proposals": "country",
    "subscribers": "country",
    "newsletters": "country",
    "programmes": "country",
    "page-blocks": "country",
    "documents": "country",
    "document-editions": "document__country",
    "activity": "country",
    "job-postings": "country",
    "job-applications": "country",
    "donations": "country",
    "news": "country",
    "team": "country",
    "magazine": "country",
    "expenses": "country",
    "grants": "country",
    "mentors": "country",
    "mentees": "country",
    "schools": "country",
    "school-payment-details": "school__country",
    "projects": "country",
    "project-awards": "project__country",
    "students": "country",
    "scholarships": "country",
    "scholarship-payments": "scholarship__country",
    "scholarship-terms": "scholarship__country",
    "scholarship-transfers": "scholarship__country",
    "invoices": "country",
    "events": "country",
    "event-tasks": "event__country",
    "event-sessions": "event__country",
    "event-attendees": "event__country",
    "event-refunds": "event__country",
    "event-feedback": "event__country",
    "pairings": "mentee__country",
}

#: A second way for a row to belong to a country. A student from Uganda on a
#: bursary in Kenya is both offices' student.
ALSO_COUNTRY_FIELD = {"students": "scholarships__country"}


def profile_of(user):
    return getattr(user, "staff_profile", None)


def role_of(user) -> str:
    if user.is_superuser:
        return Role.SUPERADMIN
    profile = profile_of(user)
    return profile.role if profile else Role.VIEWER


def country_of(user) -> str:
    """Empty string means every country."""
    if user.is_superuser:
        return ""
    profile = profile_of(user)
    return profile.country if profile else ""


def role_actions(user, resource: str) -> tuple[str, ...]:
    """What the role alone grants, before any per-user exception."""
    if user.is_superuser:
        return ALL_ACTIONS
    return MATRIX.get(role_of(user), {}).get(resource, ())


def overrides_for(user) -> dict[tuple[str, str], str]:
    """{(resource, action): effect} for one person, in one query."""
    if not user or not user.is_authenticated:
        return {}
    cached = getattr(user, "_override_cache", None)
    if cached is None:
        cached = {
            (o.resource, o.action): o.effect
            for o in user.permission_overrides.all()
        }
        user._override_cache = cached
    return cached


def allowed_actions(user, resource: str) -> tuple[str, ...]:
    """
    The effective permissions: the role, then the exceptions.

    Resolution order is deliberate — deny is checked last and wins outright.
    An explicit denial is usually there because somebody must not see
    something, and a later grant quietly overturning it would be the wrong
    failure.
    """
    if user.is_superuser:
        return ALL_ACTIONS

    granted = set(role_actions(user, resource))
    exceptions = overrides_for(user)

    for action in ALL_ACTIONS:
        effect = exceptions.get((resource, action))
        if effect == "allow":
            granted.add(action)
        elif effect == "deny":
            granted.discard(action)

    # Anything beyond view implies being able to see it at all.
    if granted and "view" not in granted and exceptions.get((resource, "view")) != "deny":
        granted.add("view")

    return tuple(a for a in ALL_ACTIONS if a in granted)


def can(user, resource: str, action: str) -> bool:
    return action in allowed_actions(user, resource)


def explain(user, resource: str) -> dict[str, dict]:
    """
    Per-action detail for the access screen: what the role gives, what
    exception applies, and what the person can actually do.
    """
    exceptions = overrides_for(user)
    from_role = set(role_actions(user, resource))
    effective = set(allowed_actions(user, resource))
    return {
        action: {
            "role": action in from_role,
            "override": exceptions.get((resource, action)),
            "effective": action in effective,
        }
        for action in ALL_ACTIONS
    }


def scope(user, queryset, resource: str):
    """
    Narrow a queryset to the rows this person may see.

    A country-scoped user gets their own country plus anything not yet assigned
    to one. Unassigned rows have to stay visible — a new volunteer application
    arrives with no country on it, and a coordinator who could not see it could
    never act on it. Assigning the country is how it leaves their view.
    """
    country = country_of(user)
    if not country:
        return queryset

    field = COUNTRY_FIELD.get(resource)
    if not field:
        return queryset

    # Their office, plus what belongs to everyone, plus what nobody has claimed.
    mine = Q(**{field: country}) | Q(**{field: "GL"}) | Q(**{field: ""})
    also = ALSO_COUNTRY_FIELD.get(resource)
    if also:
        # By id rather than a join, which would repeat a row per match.
        mine |= Q(pk__in=queryset.model.objects.filter(**{also: country}).values("pk"))
    return queryset.filter(mine)


def permissions_for(user) -> dict[str, list[str]]:
    """The whole matrix for one person, for the dashboard to render from.

    The UI hides what it is told to hide; the API refuses regardless. This is
    for the interface, never the enforcement.
    """
    return {resource: list(allowed_actions(user, resource)) for resource in RESOURCES}
