"""Add the student as a record of their own.

In three steps so that nothing is lost on the way and all of it can be undone:
the table and an empty link here, the copying in 0013, and only then the old
columns removed in 0014.
"""

import django.db.models.deletion
from django.db import migrations, models

import core.validators

LEVELS = [
    ("primary", "Primary"),
    ("secondary", "Secondary"),
    ("vocational", "Vocational / Technical"),
    ("tertiary", "University / Tertiary"),
]


class Migration(migrations.Migration):

    dependencies = [
        ("scholarships", "0011_school_transfers"),
    ]

    operations = [
        migrations.CreateModel(
            name="Student",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("reference", models.CharField(blank=True, editable=False, help_text="Issued automatically when the student is added.", max_length=20, unique=True)),
                ("name", models.CharField(db_index=True, max_length=200)),
                ("photo", models.CharField(blank=True, help_text="A photograph of the student.", max_length=500)),
                ("gender", models.CharField(blank=True, choices=[("female", "Female"), ("male", "Male"), ("other", "Prefer not to say")], max_length=10)),
                ("date_of_birth", models.DateField(blank=True, null=True)),
                ("phone", models.CharField(blank=True, max_length=50, validators=[core.validators.phone_validator])),
                ("guardian_name", models.CharField(blank=True, max_length=200)),
                ("guardian_relationship", models.CharField(blank=True, help_text="Mother, father, aunt, grandparent…", max_length=60)),
                ("guardian_phone", models.CharField(blank=True, max_length=50, validators=[core.validators.phone_validator])),
                ("guardian_address", models.CharField(blank=True, max_length=300)),
                ("country", models.CharField(blank=True, choices=[("GL", "Global — all countries"), ("UG", "Uganda"), ("SS", "South Sudan"), ("KE", "Kenya"), ("US", "United States")], db_index=True, help_text="Where the student is from. Left empty, their first school's country is used.", max_length=2)),
                ("notes", models.TextField(blank=True)),
            ],
            options={"ordering": ["name"]},
        ),
        migrations.AddField(
            model_name="scholarship",
            name="student",
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.PROTECT, related_name="scholarships", to="scholarships.student"),
        ),
        migrations.AddField(
            model_name="scholarship",
            name="level",
            field=models.CharField(blank=True, choices=LEVELS, db_index=True, help_text="Which stage of education this bursary pays for. Left empty, it is read from the school.", max_length=20),
        ),
        # Given a default only so that 0014 can be undone: putting a required
        # column back on a table with rows in it needs a value to start from.
        migrations.AlterField(
            model_name="scholarship",
            name="student_name",
            field=models.CharField(db_index=True, default="", max_length=200),
        ),
    ]
