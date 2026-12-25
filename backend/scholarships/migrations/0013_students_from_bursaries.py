"""Give every bursary its student, and its level."""

import re

from django.db import migrations

#: Student field -> the bursary column it came from.
MOVED = {
    "name": "student_name",
    "photo": "photo",
    "gender": "gender",
    "date_of_birth": "date_of_birth",
    "phone": "student_phone",
    "guardian_name": "guardian_name",
    "guardian_relationship": "guardian_relationship",
    "guardian_phone": "guardian_phone",
    "guardian_address": "guardian_address",
}


def level_of(bursary):
    school = bursary.school
    if school.level in ("primary", "secondary", "vocational", "tertiary"):
        return school.level
    # A combined school, or one with no level: only the class can say.
    name = (bursary.current_class or bursary.class_at_award or "").strip().upper()
    if re.fullmatch(r"P\d+", name):
        return "primary"
    if re.fullmatch(r"S\d+", name):
        return "secondary"
    return ""


def make_students(apps, schema_editor):
    Student = apps.get_model("scholarships", "Student")
    Scholarship = apps.get_model("scholarships", "Scholarship")

    # The same name and the same date of birth is one child. The same name
    # alone is not enough to say so, and joining two children would be far
    # worse than leaving one child as two records somebody can put right.
    known = {}
    n = 0
    for bursary in Scholarship.objects.select_related("school").order_by("created_at", "pk"):
        key = (
            (bursary.student_name.strip().lower(), bursary.date_of_birth)
            if bursary.date_of_birth
            else None
        )
        student = known.get(key) if key else None
        if student is None:
            n += 1
            student = Student.objects.create(
                reference=f"STU-{n:04d}",
                country=bursary.country,
                **{field: getattr(bursary, column) for field, column in MOVED.items()},
            )
            Student.objects.filter(pk=student.pk).update(created_at=bursary.created_at)
            if key:
                known[key] = student
        else:
            # A later bursary fills gaps and never overwrites what is there.
            for field, column in MOVED.items():
                if not getattr(student, field) and getattr(bursary, column):
                    setattr(student, field, getattr(bursary, column))
            student.save()
        Scholarship.objects.filter(pk=bursary.pk).update(
            student=student, level=level_of(bursary)
        )


def put_details_back(apps, schema_editor):
    Scholarship = apps.get_model("scholarships", "Scholarship")
    for bursary in Scholarship.objects.select_related("student"):
        Scholarship.objects.filter(pk=bursary.pk).update(
            **{column: getattr(bursary.student, field) for field, column in MOVED.items()}
        )


def copy_exceptions(apps, schema_editor):
    """Somebody denied bursaries must not now read the same names as students.

    An exception made for bursaries covered the student's details when they
    were part of the bursary, so it goes on covering them.
    """
    Override = apps.get_model("accounts", "PermissionOverride")
    for o in Override.objects.filter(resource="scholarships"):
        Override.objects.get_or_create(
            user_id=o.user_id,
            resource="students",
            action=o.action,
            defaults={"effect": o.effect, "reason": o.reason, "granted_by_id": o.granted_by_id},
        )


def drop_exceptions(apps, schema_editor):
    apps.get_model("accounts", "PermissionOverride").objects.filter(resource="students").delete()


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0004_staffprofile_team_member"),
        ("scholarships", "0012_student"),
    ]

    operations = [
        migrations.RunPython(make_students, put_details_back),
        migrations.RunPython(copy_exceptions, drop_exceptions),
    ]
