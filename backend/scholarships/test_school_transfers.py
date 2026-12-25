"""Students who change school keep the record of every school they were at."""

from datetime import date
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient

from programmes.models import School
from scholarships.models import Scholarship, ScholarshipPayment, SchoolTransfer, Student

URL = "/api/admin/scholarship-transfers/"


class SchoolTransferTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser("boss", "boss@example.org", "x-Strong-Pass-1")
        self.c = APIClient()
        self.c.force_authenticate(self.admin)
        self.first = School.objects.create(name="Gulu High", district="Gulu", country="UG")
        self.second = School.objects.create(name="Juba Day", district="Juba", country="SS")
        self.third = School.objects.create(name="Kitgum Secondary", district="Kitgum", country="UG")
        self.bursary = Scholarship.objects.create(
            student=Student.objects.create(name="Akello Grace"), school=self.first, current_class="S2",
            school_pay_code="GH-123", started_on=date(2025, 2, 1), currency="UGX",
        )

    def move(self, to, on, **extra):
        return self.c.post(URL, {
            "scholarship": self.bursary.pk, "to_school": to.pk,
            "transferred_on": on, **extra,
        }, format="json")

    def test_transfer_moves_the_bursary_and_keeps_the_old_school(self):
        r = self.move(self.second, "2026-01-15", class_on_arrival="S3",
                      new_school_pay_code="JD-9", reason="Family moved to Juba")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["from_school_name"], "Gulu High")
        self.assertEqual(r.data["recorded_by"], self.admin.pk)

        self.bursary.refresh_from_db()
        self.assertEqual(self.bursary.school, self.second)
        self.assertEqual(self.bursary.current_class, "S3")
        self.assertEqual(self.bursary.school_pay_code, "JD-9")
        self.assertEqual(self.bursary.country, "SS")
        t = SchoolTransfer.objects.get()
        self.assertEqual(t.previous_school_pay_code, "GH-123")

    def test_schools_attended_reads_in_order(self):
        self.move(self.second, "2026-01-15")
        self.move(self.third, "2026-09-01")
        r = self.c.get(f"/api/admin/scholarships/{self.bursary.pk}/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(
            r.data["schools_attended"],
            "Gulu High (Feb 2025 – Jan 2026) → Juba Day (Jan 2026 – Sep 2026) "
            "→ Kitgum Secondary (since Sep 2026)",
        )
        self.assertEqual(r.data["transfer_count"], 2)
        # A second move starts from where the first one ended.
        self.assertEqual(SchoolTransfer.objects.get(to_school=self.third).from_school, self.second)

    def test_cannot_move_to_the_same_school(self):
        r = self.move(self.first, "2026-01-15")
        self.assertEqual(r.status_code, 400)
        self.assertIn("to_school", r.data)

    def test_new_transfer_cannot_predate_the_last(self):
        self.move(self.second, "2026-05-01")
        r = self.move(self.third, "2026-03-01")
        self.assertEqual(r.status_code, 400)
        self.assertIn("transferred_on", r.data)

    def test_cannot_predate_the_bursary(self):
        r = self.move(self.second, "2024-12-01")
        self.assertEqual(r.status_code, 400)

    def test_old_payments_stay_with_the_old_school(self):
        ScholarshipPayment.objects.create(
            scholarship=self.bursary, paid_on=date(2025, 3, 1), amount=Decimal("500000")
        )
        self.move(self.second, "2026-01-15")
        p = self.c.get("/api/admin/scholarship-payments/").data["results"][0]
        self.assertEqual(p["school_name"], "Gulu High")
        self.bursary.refresh_from_db()
        new = ScholarshipPayment.objects.create(
            scholarship=self.bursary, paid_on=date(2026, 2, 1), amount=Decimal("1")
        )
        self.assertEqual(new.school, self.second)

    def test_editing_school_directly_is_refused_once_there_is_history(self):
        ScholarshipPayment.objects.create(
            scholarship=self.bursary, paid_on=date(2025, 3, 1), amount=Decimal("5")
        )
        r = self.c.patch(f"/api/admin/scholarships/{self.bursary.pk}/",
                         {"school": self.second.pk}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("school", r.data)

    def test_correcting_a_new_record_is_still_allowed(self):
        r = self.c.patch(f"/api/admin/scholarships/{self.bursary.pk}/",
                         {"school": self.second.pk}, format="json")
        self.assertEqual(r.status_code, 200, r.data)

    def test_correcting_the_destination_follows_through(self):
        fourth = School.objects.create(name="Lira Town College", district="Lira", country="UG")
        first_move = self.move(self.second, "2026-01-15").data["id"]
        self.move(self.third, "2026-09-01")
        # They actually went to Lira first, not Juba.
        r = self.c.patch(f"{URL}{first_move}/", {"to_school": fourth.pk}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        later = SchoolTransfer.objects.exclude(pk=first_move).get()
        self.assertEqual(later.from_school, fourth)
        self.bursary.refresh_from_db()
        self.assertEqual(self.bursary.school, self.third)

    def test_deleting_the_latest_move_puts_the_student_back(self):
        self.move(self.second, "2026-01-15", new_school_pay_code="JD-9")
        t = SchoolTransfer.objects.get()
        r = self.c.delete(f"{URL}{t.pk}/")
        self.assertEqual(r.status_code, 204)
        self.bursary.refresh_from_db()
        self.assertEqual(self.bursary.school, self.first)
        self.assertEqual(self.bursary.school_pay_code, "GH-123")
        self.assertEqual(self.bursary.country, "UG")

    def test_an_earlier_move_cannot_be_cut_out(self):
        first_move = self.move(self.second, "2026-01-15").data["id"]
        self.move(self.third, "2026-09-01")
        r = self.c.delete(f"{URL}{first_move}/")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(SchoolTransfer.objects.count(), 2)
