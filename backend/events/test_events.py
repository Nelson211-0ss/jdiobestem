"""An event from idea to closed. Every person and school here is made up."""

from datetime import date, timedelta
from decimal import Decimal
from io import StringIO

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import Role, StaffProfile
from activity.models import ActivityLog
from events.models import USUAL_CHECKLIST, Event, EventAttendee, EventRefund, EventTask
from operations.models import Expense, OperatingCountry
from programmes.models import School

EVENTS = "/api/admin/events/"
TASKS = "/api/admin/event-tasks/"
SESSIONS = "/api/admin/event-sessions/"
PEOPLE = "/api/admin/event-attendees/"
REFUNDS = "/api/admin/event-refunds/"
FEEDBACK = "/api/admin/event-feedback/"


class Base(TestCase):
    def setUp(self):
        self.boss = User.objects.create_superuser("boss", "boss@example.org", "x-Strong-Pass-1")
        self.c = APIClient()
        self.c.force_authenticate(self.boss)
        for code, name, currency in (("UG", "Uganda", "UGX"), ("KE", "Kenya", "KES")):
            OperatingCountry.objects.get_or_create(
                code=code, defaults={"name": name, "currency_code": currency}
            )

    def post(self, url, expect=201, **body):
        r = self.c.post(url, body, format="json")
        self.assertEqual(r.status_code, expect, r.data)
        return r.data

    def patch(self, url, pk, expect=200, **body):
        r = self.c.patch(f"{url}{pk}/", body, format="json")
        self.assertEqual(r.status_code, expect, r.data)
        return r.data

    def event(self, **extra):
        return self.post(EVENTS, **{
            "name": "Mentorship session", "country": "UG", "usual_checklist": False, **extra,
        })

    def held(self, **extra):
        return self.event(stage="wrap_up", starts_on="2026-11-20", venue="Example Hall", **extra)

    def summary(self, event):
        return self.c.get(f"{EVENTS}{event['id']}/").data["summary"]

    def staff(self, role, country=""):
        user = User.objects.create_user(f"{role}{country}", password="x-Strong-Pass-1", is_staff=True)
        StaffProfile.objects.update_or_create(user=user, defaults={"role": role, "country": country})
        c = APIClient()
        c.force_authenticate(User.objects.get(pk=user.pk))
        return c


class StageTests(Base):
    def test_an_idea_is_one_line(self):
        e = self.post(EVENTS, name="Robotics day")
        self.assertEqual((e["stage"], e["starts_on"]), ("idea", None))

    def test_the_whole_life_of_one(self):
        e = self.event()
        self.patch(EVENTS, e["id"], stage="planning")
        r = self.patch(EVENTS, e["id"], 400, stage="confirmed")
        self.assertEqual(set(r), {"starts_on", "venue"})
        self.patch(EVENTS, e["id"], stage="confirmed", starts_on="2026-11-20", venue="Example Hall")
        for stage in ("on_the_day", "wrap_up"):
            self.assertIsNone(self.patch(EVENTS, e["id"], stage=stage)["closed_on"])
        self.assertEqual(
            self.patch(EVENTS, e["id"], stage="closed")["closed_on"], timezone.localdate().isoformat()
        )
        # Editing a closed event keeps the day it closed; reopening clears it.
        Event.objects.filter(pk=e["id"]).update(closed_on=date(2026, 12, 1))
        self.assertEqual(self.patch(EVENTS, e["id"], outcome="Went well")["closed_on"], "2026-12-01")
        self.assertIsNone(self.patch(EVENTS, e["id"], stage="wrap_up")["closed_on"])

    def test_a_date_cannot_be_taken_off_a_confirmed_event(self):
        e = self.event(stage="confirmed", starts_on="2026-11-20", venue="Example Hall")
        self.assertIn("starts_on", self.patch(EVENTS, e["id"], 400, starts_on=None))
        self.patch(EVENTS, e["id"], stage="planning", starts_on=None)

    def test_impossible_dates_and_times(self):
        self.assertIn("ends_on", self.post(
            EVENTS, 400, name="x", starts_on="2026-11-20", ends_on="2026-11-19"))
        self.assertIn("starts_on", self.post(EVENTS, 400, name="x", ends_on="2026-11-19"))
        self.assertIn("ends_at", self.post(
            EVENTS, 400, name="x", starts_on="2026-11-20", starts_at="14:00", ends_at="09:30"))
        # Over two days, ending earlier in the day than it began is ordinary.
        self.event(starts_on="2026-11-20", ends_on="2026-11-21", starts_at="14:00", ends_at="09:30")

    def test_currency_follows_the_country(self):
        self.assertEqual(self.event()["currency"], "UGX")
        self.assertEqual(self.event(country="KE")["currency"], "KES")
        self.assertEqual(self.event(currency="USD")["currency"], "USD")
        self.assertEqual(self.event(country="GL")["currency"], "")

    def test_every_change_is_on_the_record(self):
        e = self.event()
        self.patch(EVENTS, e["id"], stage="planning")
        entry = ActivityLog.objects.filter(resource="events", action="update").get()
        self.assertEqual(entry.changes["stage"], {"from": "idea", "to": "planning"})
        self.post(PEOPLE, event=e["id"], name="Ada Example")
        self.assertEqual(ActivityLog.objects.get(resource="event-attendees").country, "UG")


class ChecklistTests(Base):
    def test_a_new_event_starts_with_the_usual_list(self):
        e = self.post(EVENTS, name="Session")
        self.assertEqual(EventTask.objects.filter(event=e["id"]).count(), len(USUAL_CHECKLIST))
        self.assertEqual(self.c.get(f"{EVENTS}{e['id']}/").data["checklist"], f"0 of {len(USUAL_CHECKLIST)}")

    def test_moving_the_event_moves_the_list(self):
        e = self.event(starts_on="2027-03-10", ends_on="2027-03-11")
        before = self.post(TASKS, event=e["id"], title="Book it", days_from_event=-14)
        after = self.post(TASKS, event=e["id"], title="Thank them", phase="after", days_from_event=2)
        fixed = self.post(TASKS, event=e["id"], title="Pay deposit", due_on="2027-02-01")
        self.assertEqual([t["due"] for t in (before, after, fixed)],
                         ["2027-02-24", "2027-03-13", "2027-02-01"])
        self.patch(EVENTS, e["id"], starts_on="2027-04-10", ends_on=None)
        due = {t["title"]: t["due"] for t in self.c.get(f"{TASKS}?event={e['id']}").data["results"]}
        self.assertEqual(due, {"Book it": "2027-03-27", "Thank them": "2027-04-12", "Pay deposit": "2027-02-01"})

    def test_overdue_stops_when_done_or_when_the_event_is_over(self):
        e = self.event()
        yesterday = (timezone.localdate() - timedelta(days=1)).isoformat()
        t = self.post(TASKS, event=e["id"], title="Late", due_on=yesterday)
        self.assertTrue(t["is_overdue"])
        done = self.patch(TASKS, t["id"], is_done=True)
        self.assertEqual((done["is_overdue"], done["done_on"]), (False, timezone.localdate().isoformat()))
        self.assertIsNone(self.patch(TASKS, t["id"], is_done=False)["done_on"])
        self.patch(EVENTS, e["id"], stage="cancelled")
        self.assertFalse(self.c.get(f"{TASKS}{t['id']}/").data["is_overdue"])


class PeopleTests(Base):
    def test_a_name_is_an_invitation_before_and_attendance_after(self):
        e = self.event()
        self.assertEqual(self.post(PEOPLE, event=e["id"], name="Ada Example")["status"], "invited")
        held = self.held()
        self.assertEqual(self.post(PEOPLE, event=held["id"], name="Ben Example")["status"], "attended")
        self.assertEqual(
            self.post(PEOPLE, event=held["id"], name="Cee Example", status="absent")["status"], "absent")

    def test_the_headcount(self):
        e = self.held()
        school = School.objects.create(name="Example High", country="UG")
        for name, role, extra in (
            ("Ada Example", "student", {"school": school.pk, "signed": True}),
            ("Ben Example", "student", {"school": school.pk, "signed": True}),
            ("Cee Example", "guardian", {"organisation": "Example Traders"}),
            ("Dan Example", "student", {"status": "absent"}),
        ):
            self.post(PEOPLE, event=e["id"], name=name, role=role, **extra)
        people = self.summary(e)["people"]
        self.assertEqual((people["listed"], people["attended"], people["absent"]), (4, 3, 1))
        self.assertEqual(people["unsigned"], 1)
        self.assertEqual(people["schools"], 2)
        self.assertEqual({r["role"]: r["count"] for r in people["by_role"]}, {"student": 2, "guardian": 1})

    def test_a_whole_sheet_can_be_read_at_once(self):
        e = self.held()
        EventAttendee.objects.bulk_create(
            EventAttendee(event_id=e["id"], name=f"Person {n}") for n in range(60))
        self.assertEqual(len(self.c.get(f"{PEOPLE}?event={e['id']}").data["results"]), 25)
        self.assertEqual(len(self.c.get(f"{PEOPLE}?event={e['id']}&page_size=500").data["results"]), 60)


class RefundTests(Base):
    def setUp(self):
        super().setUp()
        self.e = self.held()
        self.ada = self.post(PEOPLE, event=self.e["id"], name="Ada Example")

    def refund(self, expect=201, **body):
        return self.post(REFUNDS, expect, event=self.e["id"], **body)

    def test_the_sheet_against_the_books(self):
        first = self.refund(attendee=self.ada["id"], amount="15000", signed=True)
        self.assertEqual((first["name"], first["currency"]), ("Ada Example", "UGX"))
        self.refund(name="Ben Example", amount="60000")
        sums = self.summary(self.e)["refunds"]
        self.assertEqual((sums["count"], sums["total"], sums["unsigned"]), (2, "UGX 75,000.00", 1))
        self.assertEqual((sums["recorded"], sums["agrees"]), (False, None))
        self.assertIn("The refunds (UGX 75,000.00) are not in the expenses.", self.summary(self.e)["left_to_do"])

        spent = Expense.objects.create(
            name="Refunds", amount=Decimal("70000"), currency="UGX", incurred_on=date(2026, 11, 20))
        self.patch(EVENTS, self.e["id"], refund_expense=spent.pk)
        self.assertIs(self.summary(self.e)["refunds"]["agrees"], False)
        Expense.objects.filter(pk=spent.pk).update(amount=Decimal("75000"))
        sums = self.summary(self.e)
        self.assertIs(sums["refunds"]["agrees"], True)
        # Counted once, although it is both the refunds' expense and the event's.
        Expense.objects.filter(pk=spent.pk).update(event=self.e["id"])
        self.assertEqual(self.summary(self.e)["costs"]["total"], "UGX 75,000.00")

    def test_what_a_line_needs(self):
        self.assertIn("name", self.refund(400, amount="15000"))
        self.assertIn("amount", self.refund(400, name="Ben Example", amount="0"))
        self.assertIn("amount", self.refund(400, name="Ben Example", amount="-5000"))
        other = self.post(PEOPLE, event=self.held()["id"], name="Eve Example")
        self.assertIn("attendee", self.refund(400, attendee=other["id"], amount="15000"))
        nowhere = self.event(country="GL")
        self.assertIn("currency", self.post(REFUNDS, 400, event=nowhere["id"], name="Ben", amount="1000"))

    def test_two_currencies_are_never_added(self):
        self.refund(name="Ben Example", amount="60000")
        self.refund(name="Cee Example", amount="500", currency="KES")
        self.assertEqual(self.summary(self.e)["refunds"]["total"], "KES 500.00 + UGX 60,000.00")

    def test_evidence_of_money_outlives_the_lists(self):
        line = self.refund(attendee=self.ada["id"], amount="15000")
        self.assertEqual(self.c.delete(f"{PEOPLE}{self.ada['id']}/").status_code, 204)
        self.assertEqual(EventRefund.objects.get(pk=line["id"]).name, "Ada Example")
        r = self.c.delete(f"{EVENTS}{self.e['id']}/")
        self.assertEqual(r.status_code, 400)
        self.assertIn("refunds", r.data["detail"])
        self.assertTrue(Event.objects.filter(pk=self.e["id"]).exists())
        self.assertFalse(ActivityLog.objects.filter(resource="events", action="delete").exists())
        self.c.delete(f"{REFUNDS}{line['id']}/")
        self.assertEqual(self.c.delete(f"{EVENTS}{self.e['id']}/").status_code, 204)


class FeedbackTests(Base):
    def test_a_form_needs_no_name_and_may_skip_a_line(self):
        e = self.held()
        one = self.post(FEEDBACK, event=e["id"], role="mentee", topics=3, mentor_time=2,
                        clarity=4, venue=5, come_again="maybe", mentoring="not_now")
        self.assertIsNone(one["overall"])
        self.assertEqual(one["contact_name"], "")
        self.post(FEEDBACK, event=e["id"], role="guardian", overall=5, topics=4, mentoring="be",
                  come_again="yes", contact_name="Cee Example")
        sums = self.summary(e)["feedback"]
        self.assertEqual(sums["count"], 2)
        ratings = {r["name"]: (r["average"], r["answers"]) for r in sums["ratings"]}
        self.assertEqual(ratings["overall"], (5.0, 1))
        self.assertEqual(ratings["topics"], (3.5, 2))
        self.assertEqual({c["value"]: c["count"] for c in sums["mentoring"]}, {"have": 0, "be": 1, "not_now": 1})

    def test_ratings_run_from_one_to_five(self):
        e = self.held()
        for bad in (0, 6):
            self.assertIn("overall", self.post(FEEDBACK, 400, event=e["id"], overall=bad))

    def test_an_empty_form_is_refused(self):
        self.post(FEEDBACK, 400, event=self.held()["id"], role="guest")

    def test_nothing_on_it_points_at_a_person(self):
        fields = set(self.post(FEEDBACK, event=self.held()["id"], overall=4))
        self.assertFalse(fields & {"attendee", "student", "mentee", "name", "phone"})


class CalendarTests(Base):
    def calendar(self, client=None, **query):
        r = (client or self.c).get(f"{EVENTS}calendar/", query)
        self.assertEqual(r.status_code, 200, r.data)
        return r.data

    def test_what_falls_in_a_month(self):
        self.event(name="Nov", starts_on="2026-11-30")
        spans = self.event(name="Spans", starts_on="2026-11-29", ends_on="2026-12-02")
        inside = self.event(name="Inside", starts_on="2026-12-15", starts_at="09:30")
        self.event(name="Jan", starts_on="2027-01-01")
        self.event(name="Someday")
        self.event(name="Dropped", stage="cancelled")
        self.post(TASKS, event=inside["id"], title="Print", days_from_event=-2)
        self.post(TASKS, event=inside["id"], title="Too early", days_from_event=-40)
        self.post(TASKS, event=inside["id"], title="Finished", days_from_event=-1, is_done=True)
        data = self.calendar(**{"from": "2026-12-01", "to": "2026-12-31"})
        self.assertEqual([e["name"] for e in data["events"]], ["Spans", "Inside"])
        self.assertEqual(data["events"][0]["id"], spans["id"])
        self.assertEqual(data["events"][1]["starts_at"], "09:30")
        self.assertEqual([e["name"] for e in data["undated"]], ["Someday"])
        self.assertEqual([(t["title"], t["due"]) for t in data["tasks"]], [("Print", "2026-12-13")])

    def test_bad_ranges(self):
        for query in ({"from": "2026-13-01"}, {"from": "2026-12-02", "to": "2026-12-01"},
                      {"from": "2026-01-01", "to": "2028-01-01"}):
            self.assertEqual(self.c.get(f"{EVENTS}calendar/", query).status_code, 400, query)

    def test_coming_up_is_soonest_first_and_past_is_not_in_it(self):
        today = timezone.localdate()
        for name, days in (("Later", 30), ("Soon", 3), ("Today", 0), ("Gone", -3)):
            self.event(name=name, starts_on=(today + timedelta(days=days)).isoformat())
        self.event(name="Idea")

        def names(when):
            return [e["name"] for e in self.c.get(EVENTS, {"when": when}).data["results"]]

        self.assertEqual(names("upcoming"), ["Today", "Soon", "Later"])
        self.assertEqual(names("past"), ["Gone"])
        self.assertEqual(names("undated"), ["Idea"])
        # Unfiltered: ideas on top, then the latest.
        self.assertEqual([e["name"] for e in self.c.get(EVENTS).data["results"]],
                         ["Idea", "Later", "Soon", "Today", "Gone"])


class AccessTests(Base):
    def setUp(self):
        super().setUp()
        self.ug, self.ke = self.held(), self.held(country="KE", name="Nairobi session")
        self.post(PEOPLE, event=self.ke["id"], name="Ada Example")
        self.post(REFUNDS, event=self.ug["id"], name="Ben Example", amount="15000")

    def test_another_countrys_event_is_out_of_reach(self):
        c = self.staff(Role.COUNTRY_DIRECTOR, "UG")
        self.assertEqual([e["id"] for e in c.get(EVENTS).data["results"]], [self.ug["id"]])
        self.assertEqual(c.get(f"{EVENTS}{self.ke['id']}/").status_code, 404)
        self.assertEqual(c.get(PEOPLE).data["count"], 0)
        r = c.post(PEOPLE, {"event": self.ke["id"], "name": "Eve Example"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("event", r.data)
        self.assertEqual([e["id"] for e in c.get(f"{EVENTS}calendar/", {
            "from": "2026-11-01", "to": "2026-11-30"}).data["events"]], [self.ug["id"]])
        options = c.get("/api/admin/options/?only=events,attendees").data
        self.assertEqual([o["value"] for o in options["events"]], [str(self.ug["id"])])
        self.assertEqual(options["attendees"], [])

    def test_a_coordinator_runs_an_event_but_cannot_delete_it(self):
        c = self.staff(Role.MENTORSHIP_COORDINATOR)
        row = c.post(PEOPLE, {"event": self.ug["id"], "name": "Typo"}, format="json").data
        self.assertEqual(c.delete(f"{PEOPLE}{row['id']}/").status_code, 204)
        self.assertEqual(c.delete(f"{EVENTS}{self.ug['id']}/").status_code, 403)
        refund = EventRefund.objects.get()
        self.assertEqual(c.delete(f"{REFUNDS}{refund.pk}/").status_code, 403)

    def test_an_editor_sees_what_is_on_and_not_who_came_or_was_paid(self):
        c = self.staff(Role.CONTENT_EDITOR)
        self.assertIsNone(c.get(f"{EVENTS}{self.ug['id']}/").data["summary"]["refunds"])
        for url in (PEOPLE, REFUNDS, FEEDBACK, TASKS):
            self.assertEqual(c.get(url).status_code, 403, url)
        self.assertEqual(c.get(f"{EVENTS}calendar/").data["tasks"], [])
        self.assertEqual(c.patch(f"{EVENTS}{self.ug['id']}/", {"name": "x"}, format="json").status_code, 403)

    def test_the_website_key_opens_nothing(self):
        c = APIClient(HTTP_X_API_KEY="dev-service-key-change-me")
        for url in (EVENTS, f"{EVENTS}calendar/", PEOPLE, FEEDBACK):
            self.assertIn(c.get(url).status_code, (401, 403), url)


class ReportTests(Base):
    def test_the_report_leaves_contact_details_off(self):
        e = self.held(outcome="A good day")
        self.post(SESSIONS, event=e["id"], title="Opening", starts_at="09:30", ends_at="09:45",
                  speaker="Ada Example", status="changed", note="Started late")
        self.post(PEOPLE, event=e["id"], name="Ben Example", phone="0700 000 001", address="Plot 9")
        self.post(REFUNDS, event=e["id"], name="Ben Example", amount="15000")
        self.post(FEEDBACK, event=e["id"], overall=4, most_useful="Asking questions",
                  contact_name="Cee Example", contact_details="0700 000 002")
        r = self.c.get(f"{EVENTS}{e['id']}/export/", {"fmt": "csv", "fields": "name:Event,outcome:Outcome"})
        text = r.content.decode("utf-8-sig")
        for shown in ("Opening", "09:30 to 09:45", "Started late", "Ben Example", "UGX 15,000.00",
                      "Asking questions", "A good day"):
            self.assertIn(shown, text)
        for hidden in ("0700", "Plot 9", "Cee Example"):
            self.assertNotIn(hidden, text)
        pdf = self.c.get(f"{EVENTS}{e['id']}/export/", {"fmt": "pdf"})
        self.assertEqual(pdf.content[:4], b"%PDF")

    def test_programme_order(self):
        e = self.held()
        for title, at in (("Lunch", "13:40"), ("Unscheduled", None), ("Opening", "09:30")):
            self.post(SESSIONS, event=e["id"], title=title, starts_at=at)
        rows = self.c.get(f"{SESSIONS}?event={e['id']}").data["results"]
        self.assertEqual([r["title"] for r in rows], ["Opening", "Lunch", "Unscheduled"])
        self.assertIn("ends_at", self.post(
            SESSIONS, 400, event=e["id"], title="x", starts_at="10:00", ends_at="09:00"))


class SchemaTests(TestCase):
    def test_no_migration_is_missing(self):
        call_command("makemigrations", check=True, dry_run=True, stdout=StringIO())
