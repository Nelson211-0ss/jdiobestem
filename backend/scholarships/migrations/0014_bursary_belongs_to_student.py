"""The student's details live on the student now; take the copies off the bursary."""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("scholarships", "0013_students_from_bursaries"),
    ]

    operations = [
        migrations.AlterField(
            model_name="scholarship",
            name="student",
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="scholarships", to="scholarships.student"),
        ),
        migrations.AlterModelOptions(
            name="scholarship",
            options={"ordering": ["student__name", "started_on"]},
        ),
        migrations.RemoveField(model_name="scholarship", name="student_name"),
        migrations.RemoveField(model_name="scholarship", name="photo"),
        migrations.RemoveField(model_name="scholarship", name="gender"),
        migrations.RemoveField(model_name="scholarship", name="date_of_birth"),
        migrations.RemoveField(model_name="scholarship", name="student_phone"),
        migrations.RemoveField(model_name="scholarship", name="guardian_name"),
        migrations.RemoveField(model_name="scholarship", name="guardian_relationship"),
        migrations.RemoveField(model_name="scholarship", name="guardian_phone"),
        migrations.RemoveField(model_name="scholarship", name="guardian_address"),
    ]
