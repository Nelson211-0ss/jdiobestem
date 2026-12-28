"""
What Claude is offered.

Every tool is one route of the dashboard's own API, run in-process as the
person who connected (see `runner`), so their role, their country and each
form's own checks apply exactly as they do on screen. Nothing about the API is
written a second time here.

The record tools are built from the API's router. A new resource registered in
`api.urls` therefore gets its list, get, create, update and delete tools the
moment it exists; `RESOURCES` below only gives it a better name, a sentence
about what it is, and the care it needs. The care is of three kinds:

  * `confirm`: does nothing until called with confirm=true. Deleting, sending
    email, changing what the public website says, and the money records.
  * `approval`: never happens through Claude at all. It files a request that a
    person approves in the dashboard. Staff accounts and access, and where a
    school's fees are sent.
  * everything else simply runs, and is on the record as done through Claude.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from functools import lru_cache
from typing import Any

from rest_framework import serializers

from accounts import policy

DESTRUCTIVE = "DESTRUCTIVE"
MONEY = "MONEY RECORD"
PUBLIC = "PUBLIC WEBSITE"
SENDS_EMAIL = "SENDS EMAIL"
NEEDS_APPROVAL = "NEEDS APPROVAL"

APPROVAL_NOTE = (
    " Through Claude this does not take effect: it files a request that a person approves or "
    "rejects in the dashboard (Claude, then Approvals) within 48 hours. connector_approvals "
    "shows where it stands."
)

#: Setting one of these to true puts a record on the public website.
PUBLISH_FIELDS = frozenset({"is_published", "is_public", "is_open"})
#: These say where a school's money is sent, so changing one waits for a person.
ROUTING_FIELDS = frozenset({"school_pay_code", "new_school_pay_code"})


@dataclass(frozen=True)
class Tool:
    name: str
    title: str
    description: str
    kind: str  # "read" | "action" | "local"
    group: str
    #: The route, by name, so an address is never put together by hand.
    view: str = ""
    method: str = "GET"
    #: Which of the route's parameters the caller gives: {"id": "pk"}.
    params: dict[str, str] = field(default_factory=dict)
    #: The access rule this needs, for deciding what to offer.
    resource: str = ""
    verb: str = policy.VIEW
    superuser: bool = False
    #: A hint for the filters or the JSON body. None means it takes none.
    query: str | None = None
    body: str | None = None
    body_required: bool = False
    #: Sent whatever the caller says.
    fixed_body: dict[str, Any] = field(default_factory=dict)
    fixed_query: dict[str, str] = field(default_factory=dict)
    #: Why it needs confirm=true, or "".
    confirm: str = ""
    approval: bool = False
    #: The record's router prefix, where this is a record tool.
    prefix: str = ""
    #: Extra properties of the input, e.g. a choice of record type.
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def is_action(self) -> bool:
        return self.kind == "action"

    def offered_to(self, user) -> bool:
        """Whether this person's access lets them use it. A convenience: the
        API refuses regardless, as it does for a button that should not show."""
        if self.superuser:
            return user.is_superuser
        return not self.resource or policy.can(user, self.resource, self.verb)

    def needs_confirm(self, body: Any) -> bool:
        return bool(self.confirm) or (
            self.is_action
            and isinstance(body, dict)
            and any(body.get(name) not in (None, False, "", "false", 0) for name in PUBLISH_FIELDS)
        )

    def needs_approval(self, body: Any) -> bool:
        return self.approval or (
            self.is_action and isinstance(body, dict) and any(name in body for name in ROUTING_FIELDS)
        )

    def input_schema(self) -> dict[str, Any]:
        properties: dict[str, Any] = {}
        required: list[str] = []
        for name in self.params:
            properties[name] = {
                "type": ["integer", "string"],
                "description": "The record's id, from its list tool.",
            }
            required.append(name)
        if self.query is not None:
            properties["query"] = {
                "type": "object",
                "description": self.query,
                "additionalProperties": {"type": ["string", "number", "boolean"]},
            }
        if self.body is not None:
            properties["body"] = {"type": "object", "description": self.body}
            if self.body_required:
                required.append("body")
        may_confirm = self.confirm or (self.is_action and self.prefix and self.body is not None)
        if may_confirm:
            properties["confirm"] = {
                "type": "boolean",
                "description": "true only once the person has agreed to this exact action.",
            }
        for name, schema in self.extra.items():
            properties[name] = schema
            required.append(name)
        out: dict[str, Any] = {
            "type": "object", "properties": properties, "additionalProperties": False,
        }
        if required:
            out["required"] = required
        return out

    def definition(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "title": self.title,
            "description": self.description,
            "inputSchema": self.input_schema(),
            "annotations": {
                "readOnlyHint": not self.is_action,
                "destructiveHint": bool(self.is_action and (self.confirm or self.approval)),
                "idempotentHint": False,
                "openWorldHint": self.confirm in (PUBLIC, SENDS_EMAIL),
            },
        }


# ---------------------------------------------------------------- the records


@dataclass(frozen=True)
class About:
    """What a record type is called, and how careful to be with it."""

    one: str  # "volunteer application"
    many: str
    group: str
    what: str = ""
    #: Tool name stem for a single record, when the words would not make it.
    stem: str = ""
    #: Creating or changing one needs confirm=true, for this reason.
    writes: str = ""
    #: Any change to one waits for a person's approval.
    approval: bool = False
    #: False for what visitors send: the dashboard has no form to add one.
    add: bool = True


RESOURCES: dict[str, About] = {
    # What came in from the website.
    "volunteers": About("volunteer application", "volunteer applications", "Inbox", stem="volunteer"),
    "contact-messages": About("contact message", "contact messages", "Inbox",
                              "What a visitor sent is fixed; the status and staff notes can change.",
                              add=False),
    "proposals": About("Science Fair registration", "Science Fair registrations", "Inbox",
                       "Student projects put forward by schools.", stem="proposal", add=False),
    "subscribers": About("newsletter subscriber", "newsletter subscribers", "Inbox",
                         stem="subscriber"),
    "job-applications": About("job application", "job applications", "Inbox"),
    # Money.
    "donations": About("donation", "donations", "Giving",
                       "Gifts from Stripe are a copy of Stripe's record and cannot be changed; "
                       "gifts recorded by hand can.", writes=MONEY),
    "expenses": About("expense", "expenses", "Finance",
                      "Money that has gone out, with its approval state.", writes=MONEY),
    "invoices": About("supplier invoice", "supplier invoices", "Finance",
                      "Bills received. query settled=false or overdue=true finds what is owed.",
                      stem="invoice", writes=MONEY),
    "salaries": About("salary payment", "salary payments", "Finance",
                      "What colleagues were paid.", stem="salary", writes=MONEY),
    "exchange-rates": About("exchange rate", "exchange rates", "Finance",
                            "The rates the finance figures are converted at.", writes=MONEY),
    "grants": About("grant", "grants", "Finance",
                    "Grants the Foundation is pursuing, soonest deadline first."),
    # Students.
    "students": About("student", "students", "Programmes",
                      "One record per student, with a bursary for each level of school."),
    "scholarships": About("bursary", "bursaries", "Programmes",
                          "A student's bursary: school, class, fees and guardian.",
                          stem="scholarship"),
    "scholarship-terms": About("bursary term", "bursary terms", "Programmes",
                               "When a term runs and what it costs.", stem="scholarship_term"),
    "scholarship-payments": About("bursary payment", "bursary payments", "Programmes",
                                  "School fees recorded as paid. This records a payment; it does "
                                  "not send money.", stem="scholarship_payment", writes=MONEY),
    "scholarship-transfers": About("school transfer", "school transfers", "Programmes",
                                   "A student moving school. Recording one moves the bursary.",
                                   stem="scholarship_transfer"),
    "schools": About("school", "schools", "Programmes"),
    "school-payment-details": About("school payment detail", "school payment details", "Programmes",
                                    "Where a school's fees are sent.", approval=True),
    "cohorts": About("cohort", "cohorts", "Programmes"),
    "mentors": About("mentor", "mentors", "Programmes"),
    "mentees": About("mentee", "mentees", "Programmes"),
    "pairings": About("mentorship pairing", "mentorship pairings", "Programmes", stem="pairing"),
    "projects": About("student project", "student projects", "Programmes", stem="project"),
    "project-awards": About("project award", "project awards", "Programmes"),
    "events": About("event", "events", "Programmes",
                    "Mentorship sessions, fairs, visits and other events, from idea to closed. "
                    "Opening one gives what its attendance, refunds, feedback and costs add up to. "
                    "A new event gets the usual checklist unless usual_checklist is false."),
    "event-tasks": About("event checklist item", "event checklist items", "Programmes",
                         "query event=ID gives one event's list. due follows the event's date.",
                         stem="event_task"),
    "event-sessions": About("event programme item", "event programme items", "Programmes",
                            "The printed programme, line by line, and whether it went as planned.",
                            stem="event_session"),
    "event-attendees": About("event attendee", "event attendees", "Programmes",
                             "The invitation and attendance list. Many are children: show no more "
                             "than the question needs."),
    "event-refunds": About("event transport refund", "event transport refunds", "Programmes",
                           "One line of a refund sheet. It does not add an expense: the event's "
                           "refund_expense says which one records them.",
                           stem="event_refund", writes=MONEY),
    "event-feedback": About("event feedback form", "event feedback forms", "Programmes",
                            "Forms are anonymous unless somebody wrote their details in. Never "
                            "guess or add who one came from.", stem="event_feedback"),
    # The public website.
    "news": About("news story", "news stories", "Website", stem="news_story", writes=PUBLIC),
    "team": About("team member", "team members", "Website", writes=PUBLIC),
    "magazine": About("magazine issue", "magazine issues", "Website", writes=PUBLIC),
    "stats": About("home page figure", "home page figures", "Website", stem="site_stat",
                   writes=PUBLIC),
    "programmes": About("programme page", "programme pages", "Website", stem="programme",
                        writes=PUBLIC),
    "page-blocks": About("page wording", "page wordings", "Website",
                         "Words on the hand-built pages. query section=about narrows to one page.",
                         stem="page_block", writes=PUBLIC),
    "job-postings": About("open position", "open positions", "Website", stem="job_posting",
                          writes=PUBLIC),
    "newsletters": About("newsletter", "newsletters", "Website",
                         "Writing one sends nothing: newsletter_send does that."),
    # Running the Foundation.
    "documents": About("document", "documents", "Operations"),
    "document-editions": About("document edition", "document editions", "Operations"),
    "countries": About("operating country", "operating countries", "Operations", stem="country"),
    "offices": About("office", "offices", "Operations"),
    "users": About("staff account", "staff accounts", "Staff access"),
    "activity": About("activity log entry", "activity log entries", "Staff access",
                      "Who did what, and when. claude says whether it was done through Claude.",
                      stem="activity_entry"),
}

#: Changed only through the staff access tools below, never as plain records.
READ_ONLY_HERE = frozenset({"users"})


def about(prefix: str) -> About:
    words = prefix.replace("-", " ")
    return RESOURCES.get(prefix) or About(words, words, "Other")


def _stem(prefix: str) -> str:
    info = about(prefix)
    return (info.stem or info.one).replace(" ", "_").replace("-", "_").lower()


def _a(words: str) -> str:
    return f"an {words}" if words[0].lower() in "aeiou" else f"a {words}"


def _registry() -> list[tuple[str, type, str]]:
    from api.urls import router

    return list(router.registry)


@lru_cache(maxsize=None)
def _viewsets() -> dict[str, type]:
    return {prefix: viewset for prefix, viewset, _ in _registry()}


# ---------------------------------------------------------------- fields


@lru_cache(maxsize=None)
def writable_fields(prefix: str) -> dict[str, serializers.Field]:
    """What a create or update may set, read from the form's own serializer."""
    serializer = _viewsets()[prefix].serializer_class()
    return {name: f for name, f in serializer.fields.items() if not f.read_only}


def _choices(f: serializers.Field) -> list[str]:
    # A relation also has `choices`, but reading them loads every record.
    if isinstance(f, serializers.ChoiceField):
        return [str(value) for value in f.choices if value != ""]
    return []


def _type(f: serializers.Field) -> str:
    if isinstance(f, serializers.ListSerializer):
        return "list of objects"
    if isinstance(f, serializers.ManyRelatedField):
        return "list of ids"
    if isinstance(f, serializers.RelatedField):
        return "id"
    names = {
        serializers.BooleanField: "true or false", serializers.IntegerField: "whole number",
        serializers.DecimalField: "decimal", serializers.FloatField: "number",
        serializers.DateTimeField: "date and time (ISO 8601)", serializers.DateField: "date (YYYY-MM-DD)",
        serializers.FileField: "file (upload it in the dashboard)", serializers.JSONField: "JSON",
        serializers.ListField: "list", serializers.ChoiceField: "choice",
    }
    return next((label for cls, label in names.items() if isinstance(f, cls)), "text")


def describe(prefix: str) -> dict[str, Any]:
    """Everything needed to fill in or search one kind of record."""
    viewset = _viewsets()[prefix]
    fields = []
    for name, f in writable_fields(prefix).items():
        entry: dict[str, Any] = {"name": name, "type": _type(f), "required": bool(f.required)}
        if _choices(f):
            entry["choices"] = {str(k): str(v) for k, v in f.choices.items()}
        if f.help_text:
            entry["help"] = str(f.help_text)
        if isinstance(f, serializers.ListSerializer):
            entry["fields"] = [n for n, inner in f.child.fields.items() if not inner.read_only]
        if name in ROUTING_FIELDS:
            entry["note"] = "Setting this sends the whole change for approval."
        if name in PUBLISH_FIELDS:
            entry["note"] = "Setting this to true publishes it, and needs confirm=true."
        fields.append(entry)
    return {
        "record": about(prefix).one,
        "about": about(prefix).what,
        "fields": [] if prefix in READ_ONLY_HERE or not hasattr(viewset, "create") else fields,
        "filters": _filters(viewset),
        "searches": list(getattr(viewset, "search_fields", [])),
        "order_by": list(getattr(viewset, "ordering_fields", []) or []),
    }


def _filters(viewset) -> list[str]:
    filterset = getattr(viewset, "filterset_class", None)
    if filterset is not None:
        return list(filterset.base_filters)
    return list(getattr(viewset, "filterset_fields", []))


def _body_hint(prefix: str, creating: bool) -> str:
    if not creating:
        return "Only the fields to change. describe_record lists them, with types and choices."
    bits = []
    for name, f in writable_fields(prefix).items():
        choices = _choices(f)
        bit = name + ("*" if f.required else "")
        if choices and len(choices) <= 8:
            bit += f" ({'|'.join(choices)})"
        bits.append(bit)
    return f"The new record. * is required. Fields: {', '.join(bits)}. describe_record gives types and help."


# ---------------------------------------------------------------- building them


def _record_tools(prefix: str, viewset: type, basename: str) -> list[Tool]:
    info = about(prefix)
    stem, resource = _stem(prefix), viewset.resource
    listed = prefix.replace("-", "_")
    base = {"group": info.group, "resource": resource, "prefix": prefix}
    what = f" {info.what}" if info.what else ""
    listing, one = f"api:{basename}-list", f"api:{basename}-detail"
    by_id = {"id": "pk"}

    filters = ", ".join(_filters(viewset)) or "none"
    tools = [
        Tool(f"{listed}_list", f"List {info.many}", f"List or search {info.many}, 25 to a page.{what}",
             "read", view=listing,
             query=f"Optional. search=words, page=2, ordering=field (or -field). Filters: {filters}.",
             **base),
        Tool(f"{stem}_get", f"Open {_a(info.one)}", f"One {info.one} in full.{what}", "read",
             view=one, params=by_id, **base),
    ]
    if prefix in READ_ONLY_HERE or not hasattr(viewset, "create"):
        return tools

    def careful(text: str) -> str:
        if info.approval:
            return f"{NEEDS_APPROVAL}: {text}{what}{APPROVAL_NOTE}"
        return f"{info.writes}: {text}{what}" if info.writes else f"{text}{what}"

    changes = [
        Tool(f"{stem}_create", f"Add {_a(info.one)}", careful(f"Add {_a(info.one)}."), "action",
             view=listing, method="POST", verb=policy.ADD, body=_body_hint(prefix, True),
             body_required=True, confirm=NEEDS_APPROVAL if info.approval else info.writes,
             approval=info.approval, **base),
        Tool(f"{stem}_update", f"Change {_a(info.one)}",
             careful(f"Change {_a(info.one)}. Fields left out stay as they are."), "action",
             view=one, method="PATCH", params=by_id, verb=policy.CHANGE,
             body=_body_hint(prefix, False), body_required=True,
             confirm=NEEDS_APPROVAL if info.approval else info.writes, approval=info.approval, **base),
        Tool(f"{stem}_delete", f"Delete {_a(info.one)}",
             f"{NEEDS_APPROVAL if info.approval else DESTRUCTIVE}: Delete {_a(info.one)} for good. It "
             "cannot be brought back." + (APPROVAL_NOTE if info.approval else ""),
             "action", view=one, method="DELETE", params=by_id, verb=policy.DELETE,
             confirm=NEEDS_APPROVAL if info.approval else DESTRUCTIVE, approval=info.approval,
             **base),
    ]
    return tools + (changes if info.add else changes[1:])


def _overview_tools() -> list[Tool]:
    return [
        Tool("whoami", "Who am I",
             "The connected staff account: name, role, country and what it may do.", "read",
             "Overview", view="api:me"),
        Tool("overview", "Overview",
             "The dashboard's front page: what is waiting, totals, giving, and figures by country.",
             "read", "Overview", view="api:stats"),
        Tool("inbox", "What is waiting", "How many new volunteers, messages and registrations wait.",
             "read", "Overview", view="api:inbox"),
        Tool("search", "Search everything", "Search every kind of record this account may open.",
             "read", "Overview", view="api:search", query='Required: {"q": "at least two letters"}.'),
        Tool("finances", "Money in and out",
             "Twelve months of expenses and donations, by month, category and financial year.", "read",
             "Finance", view="api:accounting", resource="expenses",
             query='Optional: {"display": "UGX"} converts at the recorded rates.'),
        Tool("choices", "Choice lists",
             "The ids and names a form chooses from: schools, bursaries, terms, classes, offices, "
             "staff, currencies and so on.", "read", "Overview", view="api:options",
             query='Say which, or it is very long: {"only": "schools,currencies"}. Lists: countries, '
                   "staff_scopes, offices, currencies, documents, students, scholarships, schools, "
                   "terms, periods, classes, expenses, team, mentors, mentees, cohorts, projects, "
                   "events, attendees, stories, staff."),
        Tool("events_calendar", "Events calendar",
             "Events and checklist items due between two dates, and events with no date yet.", "read",
             "Programmes", view="api:event-calendar", resource="events",
             query='Optional: {"from": "2026-12-01", "to": "2026-12-31"}. Left out, the next 90 days.'),
    ]


def _newsletter_tools() -> list[Tool]:
    base = {"group": "Website", "resource": "newsletters", "params": {"id": "pk"},
            "prefix": "newsletters"}
    return [
        Tool("newsletter_preview", "Preview a newsletter", "The exact email a subscriber would get.",
             "read", view="api:newsletter-preview", **base),
        Tool("newsletter_audience", "Who a newsletter would reach",
             "How many people pressing send would email. Look here before newsletter_send.", "read",
             view="api:newsletter-audience", **base),
        Tool("newsletter_deliveries", "Who a newsletter reached",
             "Each address it was sent to and whether it arrived, failures first.", "read",
             view="api:newsletter-deliveries", **base),
        Tool("newsletter_send_test", "Send a test newsletter",
             f"{SENDS_EMAIL}: Send one copy to one address, without touching the mailing list.",
             "action", view="api:newsletter-test", method="POST", verb=policy.ADD,
             body='{"email": "where to send it"}. Left out, it goes to the connected account.',
             confirm=SENDS_EMAIL, **base),
        Tool("newsletter_send", "Send a newsletter",
             f"{SENDS_EMAIL}: Send it to every subscriber it is for. This cannot be undone. Tell the "
             "person how many people it reaches (newsletter_audience) before asking them to agree.",
             "action", view="api:newsletter-send", method="POST", verb=policy.ADD,
             fixed_body={"confirm": True}, confirm=SENDS_EMAIL, **base),
    ]


def _staff_tools() -> list[Tool]:
    base = {"group": "Staff access", "superuser": True}
    by_id = {"id": "pk"}
    return [
        Tool("staff_access_get", "See a person's access",
             "One account's role, country, exceptions and what they add up to.", "read",
             "Staff access", view="api:user-access", params=by_id, resource="users"),
        Tool("staff_account_choices", "Choices for a new account",
             "The roles, countries and unlinked team members a new account can be given.", "read",
             view="api:staff-accounts", **base),
        Tool("staff_account_create", "Add a staff account",
             f"{NEEDS_APPROVAL}: Give a colleague a dashboard account." + APPROVAL_NOTE + " A password is never set "
             "through Claude: it is set on the account's page afterwards.", "action",
             view="api:staff-accounts", method="POST", body_required=True, approval=True,
             confirm=NEEDS_APPROVAL,
             body="Fields: first_name*, last_name, email* (their work address), role*, country, "
                  "position, team_member (id). staff_account_choices lists the choices.", **base),
        Tool("staff_access_update", "Change a person's access",
             f"{NEEDS_APPROVAL}: Change an account's role, country, exceptions or details." + APPROVAL_NOTE, "action",
             view="api:user-access-update", method="PATCH", params=by_id, body_required=True,
             approval=True, confirm=NEEDS_APPROVAL,
             body='{"user": {email, first_name, last_name, is_active, is_staff, is_superuser}, '
                  '"profile": {role, country, position, department, phone, team_member}, '
                  '"overrides": [{resource, action, effect: allow|deny, reason}]}. Leave out any part '
                  "that stays. overrides replaces the whole set: start from staff_access_get.", **base),
        Tool("staff_access_restore", "Restore a person's access",
             f"{NEEDS_APPROVAL}: Switch a revoked account back on." + APPROVAL_NOTE, "action",
             view="api:user-set-active", method="POST", params=by_id, fixed_body={"active": True},
             approval=True, confirm=NEEDS_APPROVAL, **base),
        Tool("staff_access_revoke", "Revoke a person's access",
             f"{DESTRUCTIVE}: Switch an account off and sign it out everywhere. Nothing they recorded "
             "is deleted, and a person can restore it.", "action", view="api:user-set-active",
             method="POST", params=by_id, fixed_body={"active": False}, confirm=DESTRUCTIVE, **base),
        Tool("staff_sign_out", "Sign a person out everywhere",
             f"{DESTRUCTIVE}: End every session of an account, and any Claude it connected. Their "
             "access stays.", "action", view="api:user-sign-out", method="POST", params=by_id,
             confirm=DESTRUCTIVE, **base),
    ]


def _local_tools(prefixes: list[str]) -> list[Tool]:
    kind = {"type": "string", "enum": prefixes, "description": "The kind of record."}
    return [
        Tool("describe_record", "What a record holds",
             "The fields, types, choices, filters and search of one kind of record. Look here before "
             "creating or changing one you have not worked with.", "local", "Overview",
             extra={"record": kind}),
        Tool("connector_status", "Connector status",
             "Whether this Claude connection may take actions, and why not if it cannot.", "local",
             "Connector"),
        Tool("connector_approvals", "My approval requests",
             "What this connection asked a person to approve, newest first, and where each stands.",
             "local", "Connector"),
        Tool("connector_go_read_only", "Make this connection read-only",
             "Give up the action tools for this connection. Only a person can switch them back on, "
             "in the dashboard.", "local", "Connector"),
    ]


@lru_cache(maxsize=1)
def all_tools() -> dict[str, Tool]:
    """Every tool, by name. Built once: the routes do not change while running."""
    tools = [*_overview_tools(), *_newsletter_tools(), *_staff_tools()]
    prefixes = []
    for prefix, viewset, basename in _registry():
        prefixes.append(prefix)
        tools += _record_tools(prefix, viewset, basename)
    export = Tool(
        "export_csv", "Export a list", "Any list of records as CSV text, with every row that matches "
        "rather than one page.", "read", "Overview", view="", fixed_query={"fmt": "csv"},
        query="Optional. The same filters, search and ordering as that record's list tool, and "
              "columns=name:Heading,other:Heading to choose the columns.",
        extra={"record": {"type": "string", "enum": prefixes, "description": "Which list."}},
    )
    tools += [export, *_local_tools(prefixes)]
    by_name = {tool.name: tool for tool in tools}
    if len(by_name) != len(tools):
        raise RuntimeError("Two Claude tools have the same name.")
    return by_name


def for_export(prefix: str) -> Tool:
    """The export tool, pointed at one kind of record."""
    basename = next(b for p, _, b in _registry() if p == prefix)
    return replace(
        all_tools()["export_csv"], view=f"api:{basename}-export", extra={},
        resource=_viewsets()[prefix].resource, prefix=prefix,
    )
