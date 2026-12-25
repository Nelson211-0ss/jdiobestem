"""Kenya, in the table every country and currency select is drawn from.

A migration rather than only a line in `seed_countries`, so that deploying is
all it takes. Left alone if somebody has already added it by hand.
"""

from django.db import migrations


def add_kenya(apps, schema_editor):
    apps.get_model("operations", "OperatingCountry").objects.get_or_create(
        code="KE",
        defaults={
            "name": "Kenya",
            "currency_code": "KES",
            "currency_symbol": "KSh",
            "order": 3,
        },
    )


class Migration(migrations.Migration):

    dependencies = [
        ("operations", "0020_add_kenya"),
    ]

    operations = [
        # Not removed on the way back: offices may have been added under it.
        migrations.RunPython(add_kenya, migrations.RunPython.noop),
    ]
