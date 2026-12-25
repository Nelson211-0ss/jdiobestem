"""One student, a bursary per level, and money that is never mixed."""

import io
from datetime import date
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management import call_command
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase
from rest_framework.test import APIClient

from accounts.models import StaffProfile
from operations.models import OperatingCountry
from programmes.models import School
from scholarships.models import (
    Scholarship,
    ScholarshipPayment,
    ScholarshipTerm,
    SchoolTransfer,
    Student,
)

BURSARIES = "/api/admin/scholarships/"
STUDENTS = "/api/admin/students/"


class Base(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser("boss", "boss@example.org", "x-Strong-Pass-1")
        self.c = APIClient()
        self.c.force_authenticate(self.admin)
        OperatingCountry.objects.get_or_create(
            code="UG", defaults={"name": "Uganda", "currency_code": "UGX"}
        )
        self.primary = School.objects.create(name="Gulu PS", country="UG", level="primary")
        self.secondary = School.objects.create(name="Nairobi School", country="KE", level="secondary")
        self.university = School.objects.create(name="Makerere", country="UG", level="tertiary")
        self.combined = School.objects.create(name="Hill School", country="UG", level="combined")
        self.student = Student.objects.create(name="Akello Grace", date_of_birth=date(2008, 3, 1))

    def award(self, school, **extra):
        return self.c.post(
            BURSARIES, {"student": self.student.pk, "school": school.pk, **extra}, format="json"
        )

    def scoped(self, country, role="country_director"):
        user = User.objects.create_user(f"u-{country}", password="x-Strong-Pass-1", is_staff=True)
        StaffProfile.objects.create(user=user, role=role, country=country)
        c = APIClient()
        c.force_authenticate(user)
        return c


class LevelsTests(Base):
    def test_one_student_three_levels_three_schools(self):
        a = self.award(self.primary, status="completed", started_on="2015-02-01", ended_on="2021-11-30")
        b = self.award(self.secondary, status="completed", started_on="2022-02-01", ended_on="2025-11-30")
        c = self.award(self.university, status="active", started_on="2026-08-01")
        for r in (a, b, c):
            self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual([r.data["level"] for r in (a, b, c)], ["primary", "secondary", "tertiary"])
        self.assertEqual([r.data["currency"] for r in (a, b, c)], ["UGX", "KES", "UGX"])
        ScholarshipPayment.objects.create(
            scholarship_id=a.data["id"], paid_on=date(2015, 3, 1), amount=300000, currency="UGX")
        ScholarshipPayment.objects.create(
            scholarship_id=b.data["id"], paid_on=date(2022, 3, 1), amount=20000, currency="KES")

        r = self.c.get(f"{STUDENTS}{self.student.pk}/")
        self.assertEqual(r.data["bursary_count"], 3)
        self.assertEqual(r.data["levels"], "Primary, Secondary, University / Tertiary")
        self.assertEqual(r.data["total_paid"], "KES 20,000.00 + UGX 300,000.00")
        lines = r.data["scholarship_history"].split("\n")
        self.assertEqual(
            lines[0],
            "Primary · Gulu PS · Feb 2015 – Nov 2021 · Completed · UGX 300,000.00 paid",
        )
        self.assertEqual(lines[2], "University / Tertiary · Makerere · Aug 2026 – now · Active")

    def test_next_level_can_be_lined_up_while_this_one_runs(self):
        self.assertEqual(self.award(self.primary, status="active").status_code, 201)
        self.assertEqual(self.award(self.secondary, status="pending").status_code, 201)

    def test_overview_counts_the_student_once_per_country(self):
        self.award(self.primary, status="completed", ended_on="2020-11-30")
        self.award(self.secondary, status="active")
        self.award(self.university, status="pending")
        r = self.c.get("/api/stats/")
        self.assertEqual((r.data["totals"]["students"], r.data["totals"]["scholarships"]), (1, 3))
        figures = {c["code"]: c["scholarships"] for c in r.data["by_country"]}
        self.assertEqual((figures["UG"], figures["KE"], figures["SS"]), (1, 1, 0))

    def test_two_running_bursaries_at_one_level_are_refused(self):
        self.award(self.primary, status="active")
        other = School.objects.create(name="Lira PS", country="UG", level="primary")
        r = self.award(other, status="active")
        self.assertEqual(r.status_code, 400)
        self.assertIn("school transfer", str(r.data["level"]))
        # A second award at the same level after the first has ended is fine.
        Scholarship.objects.update(status="completed", ended_on=date(2026, 1, 1))
        self.assertEqual(self.award(other, status="active").status_code, 201)

    def test_combined_school_needs_the_class_or_the_level(self):
        r = self.award(self.combined)
        self.assertEqual(r.status_code, 400)
        self.assertIn("level", r.data)
        self.assertEqual(self.award(self.combined, current_class="S2").data["level"], "secondary")
        self.assertEqual(self.award(self.combined, level="primary").status_code, 201)

    def test_level_has_to_fit_the_school(self):
        self.assertEqual(self.award(self.primary, level="tertiary").status_code, 400)

    def test_moving_up_a_level_is_not_a_transfer(self):
        bursary = self.award(self.primary, status="active").data["id"]
        r = self.c.post("/api/admin/scholarship-transfers/", {
            "scholarship": bursary, "to_school": self.secondary.pk, "transferred_on": "2026-01-10",
        }, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("add a new one", str(r.data["to_school"]))

    def test_payment_term_must_be_from_the_same_bursary(self):
        a = self.award(self.primary).data["id"]
        b = self.award(self.secondary).data["id"]
        term = ScholarshipTerm.objects.create(scholarship_id=a, label="Term 1")
        r = self.c.post("/api/admin/scholarship-payments/", {
            "scholarship": b, "term": term.pk, "paid_on": "2026-02-01", "amount": "5",
        }, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("term", r.data)

    def test_duplicate_student_is_refused(self):
        r = self.c.post(STUDENTS, {"name": "akello grace", "date_of_birth": "2008-03-01"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_student_with_a_bursary_cannot_be_deleted(self):
        self.award(self.primary)
        self.assertEqual(self.c.delete(f"{STUDENTS}{self.student.pk}/").status_code, 400)

    def test_student_listed_once_when_filtered_through_bursaries(self):
        self.award(self.primary)
        self.award(self.combined, level="secondary")
        r = self.c.get(f"{STUDENTS}?search=u")
        self.assertEqual(r.data["count"], len({s["id"] for s in r.data["results"]}))
        bursary = Scholarship.objects.first()
        self.assertEqual(self.c.get(f"{STUDENTS}?scholarships={bursary.pk}").data["count"], 1)

    def test_exports(self):
        self.award(self.primary)
        self.assertEqual(self.c.get(f"{STUDENTS}{self.student.pk}/export/?fmt=csv").status_code, 200)
        self.assertEqual(self.c.get(f"{STUDENTS}{self.student.pk}/export/?fmt=pdf").status_code, 200)
        bursary = Scholarship.objects.get()
        self.assertEqual(self.c.get(f"{BURSARIES}{bursary.pk}/export/?fmt=csv").status_code, 200)


class ScopeTests(Base):
    def test_each_office_sees_the_student_and_only_its_own_bursary(self):
        self.award(self.primary)
        self.award(self.secondary)
        self.student.refresh_from_db()
        self.assertEqual(self.student.country, "UG")
        kenya = self.scoped("KE").get(STUDENTS).data["results"]
        self.assertEqual(len(kenya), 1)
        self.assertEqual(kenya[0]["bursary_count"], 1)
        self.assertNotIn("Gulu PS", kenya[0]["scholarship_history"])
        self.assertEqual(self.scoped("SS").get(STUDENTS).data["count"], 0)

    def test_student_added_by_an_office_belongs_to_it(self):
        kenya = self.scoped("KE")
        r = kenya.post(STUDENTS, {"name": "Wanjiru"}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(Student.objects.get(name="Wanjiru").country, "KE")
        options = self.scoped("UG").get("/api/admin/options/?only=students").data["students"]
        self.assertFalse([o for o in options if "Wanjiru" in o["label"]])


class MoneyTests(Base):
    def setUp(self):
        super().setUp()
        self.old = School.objects.create(name="Gulu High", country="UG", level="secondary")
        self.bursary = Scholarship.objects.get(pk=self.award(
            self.old, status="active", amount_per_term="500000", total_committed="6000000",
            started_on="2025-02-01",
        ).data["id"])
        ScholarshipTerm.objects.create(
            scholarship=self.bursary, academic_year="2026", label="Term 1", starts_on=date(2026, 2, 1))

    def move(self, **extra):
        return self.c.post("/api/admin/scholarship-transfers/", {
            "scholarship": self.bursary.pk, "to_school": self.secondary.pk,
            "transferred_on": "2026-05-01", **extra,
        }, format="json")

    def test_moving_to_kenya_keeps_the_old_terms_in_shillings_they_were_in(self):
        r = self.move(new_currency="KES")
        self.assertEqual(r.status_code, 400)
        self.assertIn("new_amount_per_term", r.data)
        r = self.move(new_currency="KES", new_amount_per_term="20000")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(
            r.data["fees_before"], "UGX 500,000.00 a term, UGX 6,000,000.00 committed in all")
        ScholarshipTerm.objects.create(
            scholarship=self.bursary, academic_year="2026", label="Term 2", starts_on=date(2026, 5, 4))
        self.c.post("/api/admin/scholarship-payments/", {
            "scholarship": self.bursary.pk, "paid_on": "2026-05-05", "amount": "5000",
        }, format="json")
        data = self.c.get(f"{BURSARIES}{self.bursary.pk}/").data
        self.assertEqual(data["country"], "KE")
        self.assertEqual(data["total_due"], "KES 20,000.00 + UGX 500,000.00")
        self.assertEqual(data["outstanding"], "KES 15,000.00 + UGX 500,000.00")
        self.assertEqual(ScholarshipPayment.objects.get().currency, "KES")

        out = io.StringIO()
        call_command("send_fee_reminders", "--dry-run", "--to", "x@example.org", stdout=out)
        # That payment named no term, so Term 2 itself is still open.
        self.assertIn("Total outstanding: KES 20,000 + UGX 500,000", out.getvalue())

    def test_undoing_the_move_restores_the_fees(self):
        self.move(new_currency="KES", new_amount_per_term="20000")
        t = SchoolTransfer.objects.get()
        self.assertEqual(self.c.delete(f"/api/admin/scholarship-transfers/{t.pk}/").status_code, 204)
        self.bursary.refresh_from_db()
        self.assertEqual(self.bursary.currency, "UGX")
        self.assertEqual(self.bursary.amount_per_term, Decimal("500000"))
        self.assertEqual(self.bursary.total_committed, Decimal("6000000"))

    def test_editing_the_reason_leaves_later_fees_alone(self):
        self.move(new_currency="KES", new_amount_per_term="20000")
        Scholarship.objects.update(amount_per_term=25000)
        t = SchoolTransfer.objects.get()
        r = self.c.patch(f"/api/admin/scholarship-transfers/{t.pk}/", {"reason": "Moved"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.bursary.refresh_from_db()
        self.assertEqual(self.bursary.amount_per_term, Decimal("25000"))

    def test_fees_added_to_a_transfer_afterwards(self):
        t = self.move().data["id"]
        r = self.c.patch(f"/api/admin/scholarship-transfers/{t}/",
                         {"new_currency": "KES", "new_amount_per_term": "20000"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.bursary.refresh_from_db()
        self.assertEqual(self.bursary.currency, "KES")
        self.assertEqual(self.bursary.terms.get().currency, "UGX")
        self.assertEqual(self.bursary.terms.get().amount_due, Decimal("500000"))

    def test_a_payment_in_another_currency_does_not_settle_the_term(self):
        term = self.bursary.terms.get()
        ScholarshipPayment.objects.create(
            scholarship=self.bursary, term=term, paid_on=date(2026, 2, 2), amount=100, currency="USD")
        data = self.c.get(f"{BURSARIES}{self.bursary.pk}/").data
        self.assertEqual(data["total_paid"], "USD 100.00")
        self.assertEqual(data["outstanding"], "UGX 500,000.00")


class KenyaTests(Base):
    def classes(self, school):
        rows = self.c.get("/api/admin/options/?only=classes").data["classes"]
        return [r["value"] for r in rows if r["school"] == str(school.pk)]

    def test_kenya_is_offered_with_its_currency(self):
        r = self.c.get("/api/admin/options/?only=countries,currencies,staff_scopes")
        self.assertIn({"value": "KE", "label": "Kenya"}, r.data["countries"])
        self.assertIn({"value": "KE", "label": "Kenya"}, r.data["staff_scopes"])
        self.assertIn("KES", [c["value"] for c in r.data["currencies"]])

    def test_class_lists(self):
        primary = School.objects.create(name="Kisumu PS", country="KE", level="primary")
        self.assertEqual(self.classes(primary)[:3], ["PP1", "PP2", "Grade 1"])
        self.assertEqual(self.classes(primary)[-1], "Grade 9")
        names = self.classes(self.secondary)
        for name in ("Grade 7", "Grade 10", "Grade 12", "Form 4"):
            self.assertIn(name, names)
        self.assertNotIn("S1", names)
        both = School.objects.create(name="Mombasa Academy", country="KE", level="combined")
        self.assertEqual(len(self.classes(both)), len(set(self.classes(both))))
        # Uganda is as it was.
        self.assertEqual(self.classes(self.primary), [f"P{n}" for n in range(1, 8)])

    def test_region_has_to_be_in_the_country(self):
        def add(name, **kw):
            return self.c.post("/api/admin/schools/", {"name": name, **kw}, format="json").status_code

        self.assertEqual(add("A", country="KE", region="rift_valley"), 201)
        self.assertEqual(add("B", country="KE", region="equatoria"), 400)
        self.assertEqual(add("C", country="UG", region="central"), 201)


class MigrationTests(TransactionTestCase):
    """Production bursaries go through this once, so it is worth proving."""

    BEFORE = [("scholarships", "0011_school_transfers"), ("accounts", "0004_staffprofile_team_member")]
    AFTER = [("scholarships", "0015_add_kenya")]

    def migrate(self, targets):
        executor = MigrationExecutor(connection)
        executor.migrate(targets)
        return MigrationExecutor(connection).loader.project_state(targets).apps

    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())

    def test_there_and_back(self):
        old = self.migrate(self.BEFORE)
        OldSchool = old.get_model("programmes", "School")
        Old = old.get_model("scholarships", "Scholarship")
        ps = OldSchool.objects.create(name="PS", country="UG", level="primary")
        both = OldSchool.objects.create(name="Both", country="SS", level="combined")
        born = date(2010, 1, 1)
        Old.objects.create(reference="BUR-0001", student_name="Okot", date_of_birth=born, school=ps,
                           country="UG", currency="UGX", guardian_name="Mary")
        Old.objects.create(reference="BUR-0002", student_name="okot ", date_of_birth=born, school=both,
                           country="SS", currency="SSP", current_class="S1", student_phone="+256700000001")
        # The same name with no date of birth is not enough to join them.
        Old.objects.create(reference="BUR-0003", student_name="Okot", school=ps, country="UG")
        user = User.objects.create(username="denied")
        old.get_model("accounts", "PermissionOverride").objects.create(
            user_id=user.pk, resource="scholarships", action="view", effect="deny")

        new = self.migrate(self.AFTER)
        New = new.get_model("scholarships", "Scholarship")
        self.assertEqual(new.get_model("scholarships", "Student").objects.count(), 2)
        first, second = New.objects.get(reference="BUR-0001"), New.objects.get(reference="BUR-0002")
        self.assertEqual(first.student_id, second.student_id)
        self.assertEqual((first.level, second.level), ("primary", "secondary"))
        self.assertEqual((first.currency, second.currency), ("UGX", "SSP"))
        self.assertEqual((first.student.guardian_name, first.student.phone), ("Mary", "+256700000001"))
        self.assertTrue(new.get_model("accounts", "PermissionOverride").objects.filter(
            resource="students", action="view", effect="deny").exists())

        back = self.migrate(self.BEFORE).get_model("scholarships", "Scholarship")
        self.assertEqual(back.objects.get(reference="BUR-0003").student_name, "Okot")
        self.assertEqual(back.objects.get(reference="BUR-0001").guardian_name, "Mary")
