"""The finance records that replace the operations boards: expenses and grants.

Added alongside the boards first, so 0018 can copy what the boards hold
before 0019 drops them."""

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("operations", "0016_alter_board_category"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Expense",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "name",
                    models.CharField(
                        help_text="What it was, in a few words.", max_length=300
                    ),
                ),
                (
                    "kind",
                    models.CharField(
                        choices=[("simple", "Simple"), ("compound", "Compound")],
                        default="simple",
                        max_length=10,
                    ),
                ),
                (
                    "category",
                    models.CharField(blank=True, db_index=True, max_length=60),
                ),
                ("amount", models.DecimalField(decimal_places=2, max_digits=14)),
                (
                    "currency",
                    models.CharField(blank=True, help_text="e.g. UGX.", max_length=3),
                ),
                ("incurred_on", models.DateField(db_index=True)),
                (
                    "approval",
                    models.CharField(
                        choices=[
                            ("pending", "Pending"),
                            ("approved", "Approved"),
                            ("rejected", "Rejected"),
                            ("paid", "Paid"),
                        ],
                        db_index=True,
                        default="pending",
                        max_length=10,
                    ),
                ),
                (
                    "priority",
                    models.CharField(
                        blank=True,
                        choices=[
                            ("low", "Low"),
                            ("medium", "Medium"),
                            ("high", "High"),
                            ("urgent", "Urgent"),
                        ],
                        max_length=10,
                    ),
                ),
                (
                    "programme",
                    models.CharField(
                        blank=True,
                        help_text="The project or programme it was spent on.",
                        max_length=200,
                    ),
                ),
                ("description", models.TextField(blank=True)),
                ("receipts", models.JSONField(blank=True, default=list)),
                (
                    "country",
                    models.CharField(
                        blank=True,
                        choices=[
                            ("GL", "Global — all countries"),
                            ("UG", "Uganda"),
                            ("SS", "South Sudan"),
                            ("US", "United States"),
                        ],
                        db_index=True,
                        default="GL",
                        help_text="Which office this belongs to. Choose Global when it belongs to the Foundation as a whole rather than one country.",
                        max_length=2,
                    ),
                ),
                (
                    "created_by",
                    models.ForeignKey(
                        blank=True,
                        editable=False,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="expenses_entered",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "office",
                    models.ForeignKey(
                        blank=True,
                        help_text="Which office it belongs to, where that is narrower than the country.",
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="expenses",
                        to="operations.office",
                    ),
                ),
                (
                    "paid_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="expenses_paid",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "ordering": ["-incurred_on", "-id"],
            },
        ),
        migrations.CreateModel(
            name="Grant",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "name",
                    models.CharField(
                        help_text="The grant, or the call it answers.", max_length=300
                    ),
                ),
                ("funder", models.CharField(blank=True, db_index=True, max_length=200)),
                (
                    "stage",
                    models.CharField(
                        choices=[
                            ("identified", "Identified"),
                            ("eligibility", "Checking eligibility"),
                            ("drafting", "Drafting"),
                            ("submitted", "Submitted"),
                            ("review", "Under review"),
                            ("awarded", "Awarded"),
                            ("declined", "Declined"),
                            ("reporting", "Reporting"),
                            ("closed", "Closed"),
                        ],
                        db_index=True,
                        default="identified",
                        max_length=20,
                    ),
                ),
                ("deadline", models.DateField(blank=True, db_index=True, null=True)),
                (
                    "amount_requested",
                    models.DecimalField(
                        blank=True, decimal_places=2, max_digits=14, null=True
                    ),
                ),
                (
                    "amount_awarded",
                    models.DecimalField(
                        blank=True, decimal_places=2, max_digits=14, null=True
                    ),
                ),
                (
                    "currency",
                    models.CharField(blank=True, help_text="e.g. USD.", max_length=3),
                ),
                ("submitted_on", models.DateField(blank=True, null=True)),
                ("decision_on", models.DateField(blank=True, null=True)),
                ("report_due", models.DateField(blank=True, null=True)),
                (
                    "programme",
                    models.CharField(
                        blank=True, help_text="What it would fund.", max_length=200
                    ),
                ),
                ("what_it_funds", models.CharField(blank=True, max_length=300)),
                ("typical_award", models.CharField(blank=True, max_length=120)),
                ("contact", models.CharField(blank=True, max_length=200)),
                ("email", models.EmailField(blank=True, max_length=254)),
                ("phone", models.CharField(blank=True, max_length=40)),
                ("website", models.URLField(blank=True, max_length=500)),
                (
                    "document",
                    models.URLField(
                        blank=True, help_text="The proposal itself.", max_length=500
                    ),
                ),
                ("document_link", models.URLField(blank=True, max_length=500)),
                ("notes", models.TextField(blank=True)),
                (
                    "country",
                    models.CharField(
                        blank=True,
                        choices=[
                            ("GL", "Global — all countries"),
                            ("UG", "Uganda"),
                            ("SS", "South Sudan"),
                            ("US", "United States"),
                        ],
                        db_index=True,
                        default="GL",
                        help_text="Which office this belongs to. Choose Global when it belongs to the Foundation as a whole rather than one country.",
                        max_length=2,
                    ),
                ),
                (
                    "lead",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="grants_led",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "ordering": ["deadline", "-id"],
            },
        ),
        migrations.AddField(
            model_name="expenseline",
            name="expense",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="lines",
                to="operations.expense",
            ),
        ),
        migrations.AddField(
            model_name="invoice",
            name="settled_by",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="+",
                to="operations.expense",
            ),
        ),
    ]
