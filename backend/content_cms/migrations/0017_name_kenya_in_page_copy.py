"""
Name Kenya in the editable copy that lists the countries.

The site renders these rows in place of the text built into each page, so
changing the page alone would show nothing. Only the phrase naming the
countries is replaced: a row somebody has reworded no longer contains it and is
left as they wrote it.
"""

from django.db import migrations

CHANGES = [
    (
        "mentorship",
        "facts.where2",
        "Uganda and South Sudan",
        "Uganda and South Sudan, with Kenya next",
    ),
    (
        "mentorship",
        "why.p1",
        "A student in Uganda or South Sudan can",
        "A student in Uganda, South Sudan or Kenya can",
    ),
    (
        "volunteers",
        "p.across-uganda-and-south-sudan",
        "Across Uganda and South Sudan, students",
        "Across Uganda, South Sudan and Kenya, students",
    ),
]


def swap(apps, page, key, old, new):
    PageBlock = apps.get_model("content_cms", "PageBlock")
    for block in PageBlock.objects.filter(page=page, key=key):
        if old in block.value and new not in block.value:
            block.value = block.value.replace(old, new, 1)
            block.save(update_fields=["value"])


def add_kenya(apps, schema_editor):
    for page, key, old, new in CHANGES:
        swap(apps, page, key, old, new)


def remove_kenya(apps, schema_editor):
    PageBlock = apps.get_model("content_cms", "PageBlock")
    for page, key, old, new in CHANGES:
        for block in PageBlock.objects.filter(page=page, key=key, value__contains=new):
            block.value = block.value.replace(new, old, 1)
            block.save(update_fields=["value"])


class Migration(migrations.Migration):
    dependencies = [("content_cms", "0016_add_kenya")]
    operations = [migrations.RunPython(add_kenya, remove_kenya)]
