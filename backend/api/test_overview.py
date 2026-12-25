"""The overview figures and the header's waiting counts."""

from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import StaffProfile
from programmes.models import Mentee, School
from submissions.models import ContactMessage, VolunteerApplication


class OverviewTests(TestCase):
    def setUp(self):
        VolunteerApplication.objects.create(name="A", status="new", country="UG")
        VolunteerApplication.objects.create(name="B", status="new", country="SS")
        VolunteerApplication.objects.create(name="C", status="approved", country="UG")
        ContactMessage.objects.create(name="D", email="d@example.org", message="Hi", status="new")
        Mentee.objects.create(name="E", country="UG", is_active=True)
        Mentee.objects.create(name="F", country="SS", is_active=True)
        Mentee.objects.create(name="G", country="UG", is_active=False)
        School.objects.create(name="H", country="UG")

        self.admin = User.objects.create_superuser("boss", "boss@example.org", "x-Strong-Pass-1")
        self.c = APIClient()

    def test_inbox_counts_what_is_waiting(self):
        self.c.force_authenticate(self.admin)
        r = self.c.get("/api/inbox/")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data, {"volunteers": 2, "contact": 1, "proposals": 0, "total": 3})

    def test_stats_totals_and_countries(self):
        self.c.force_authenticate(self.admin)
        r = self.c.get("/api/stats/")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["inbox"]["total"], 3)
        self.assertEqual(r.data["totals"]["volunteers"], 3)
        self.assertEqual(r.data["totals"]["mentees"], 2)
        self.assertEqual(r.data["schools_by_country"], {"UG": 1, "SS": 0, "KE": 0, "US": 0})
        uganda = next(c for c in r.data["by_country"] if c["code"] == "UG")
        self.assertEqual((uganda["mentees"], uganda["volunteers"]), (1, 2))

    def test_country_scope_applies(self):
        person = User.objects.create_user("ug", "ug@example.org", "x-Strong-Pass-1", is_staff=True)
        StaffProfile.objects.create(user=person, role="country_director", country="SS")
        self.c.force_authenticate(person)
        r = self.c.get("/api/stats/")
        self.assertEqual(r.status_code, 200, r.data)
        uganda = next(c for c in r.data["by_country"] if c["code"] == "UG")
        self.assertEqual(uganda["volunteers"], 0)
        self.assertEqual(self.c.get("/api/inbox/").data["volunteers"], 1)


class OptionListTests(TestCase):
    def setUp(self):
        self.c = APIClient()
        self.c.force_authenticate(User.objects.create_superuser("boss", "boss@example.org", "x-Strong-Pass-1"))
        School.objects.create(name="Hill School", district="Kampala")

    def test_only_builds_the_lists_asked_for(self):
        r = self.c.get("/api/admin/options/?only=schools,currencies")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(set(r.data), {"schools", "currencies"})
        self.assertEqual(r.data["schools"][0]["label"], "Hill School — Kampala")

    def test_without_only_every_list_comes_back(self):
        r = self.c.get("/api/admin/options/")
        self.assertIn("staff", r.data)
        self.assertIn("terms", r.data)

    def test_mentorship_lists(self):
        from programmes.models import Cohort, Mentor

        Mentor.objects.create(name="Grace", profession="Engineer")
        Cohort.objects.create(name="2026/27")
        r = self.c.get("/api/admin/options/?only=mentors,mentees,cohorts")
        self.assertEqual(r.data["mentors"][0]["label"], "Grace — Engineer")
        self.assertEqual(r.data["cohorts"][0]["label"], "2026/27")
        self.assertEqual(r.data["mentees"], [])
