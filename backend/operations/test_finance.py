"""Expenses and grants: the typed tables that replaced the operations boards."""

from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import StaffProfile
from operations.models import Expense, Grant


class ExpenseApiTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser("boss", "boss@example.org", "x-Strong-Pass-1")
        self.c = APIClient()
        self.c.force_authenticate(self.admin)

    def test_create_simple_expense_records_who_entered_it(self):
        r = self.c.post(
            "/api/admin/expenses/",
            {"name": "Airtime", "amount": "50", "currency": "USD", "incurred_on": "2026-11-07"},
            format="json",
        )
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(Expense.objects.get().created_by, self.admin)
        self.assertEqual(r.data["approval_display"], "Pending")

    def test_compound_expense_needs_lines_that_fit_the_amount(self):
        base = {"name": "Trip", "kind": "compound", "amount": "100", "incurred_on": "2026-10-02"}
        r = self.c.post("/api/admin/expenses/", base, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("lines", r.data)

        too_much = [{"name": "Bus", "incurred_on": "2026-10-02", "amount": "150"}]
        r = self.c.post("/api/admin/expenses/", {**base, "lines": too_much}, format="json")
        self.assertEqual(r.status_code, 400)

        fits = [{"name": "Bus", "incurred_on": "2026-10-02", "amount": "60"},
                {"name": "Lunch", "incurred_on": "2026-10-02", "amount": "40"}]
        r = self.c.post("/api/admin/expenses/", {**base, "lines": fits}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(len(r.data["lines"]), 2)

    def test_accounting_reads_expenses(self):
        Expense.objects.create(name="Airtime", amount=50, currency="USD", incurred_on="2026-11-07")
        r = self.c.get("/api/accounting/")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertTrue(r.data["has_any"])
        self.assertIn("USD", r.data["currencies"])

    def test_country_scope(self):
        Expense.objects.create(name="Kampala", amount=1, incurred_on="2026-11-07", country="UG")
        Expense.objects.create(name="Juba", amount=1, incurred_on="2026-11-07", country="SS")
        person = User.objects.create_user("cd", "cd@example.org", "x-Strong-Pass-1", is_staff=True)
        StaffProfile.objects.create(user=person, role="country_director", country="UG")
        self.c.force_authenticate(person)
        names = [row["name"] for row in self.c.get("/api/admin/expenses/").data["results"]]
        self.assertEqual(names, ["Kampala"])


class GrantApiTests(TestCase):
    def test_create_and_search(self):
        c = APIClient()
        c.force_authenticate(User.objects.create_superuser("boss", "boss@example.org", "x-Strong-Pass-1"))
        r = c.post("/api/admin/grants/", {"name": "STEM fund", "funder": "Acme Trust", "stage": "drafting"}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["stage_display"], "Drafting")
        self.assertEqual(Grant.objects.count(), 1)
        found = c.get("/api/admin/search/?q=Acme").data["results"]
        self.assertTrue(any(row["resource"] == "grants" for row in found))
