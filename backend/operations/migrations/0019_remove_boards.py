"""Drop the operations boards. Their records were copied by 0018."""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("operations", "0018_move_board_records"),
    ]

    operations = [
        migrations.RemoveField(
            model_name="board",
            name="parent_board",
        ),
        migrations.RemoveField(
            model_name="record",
            name="board",
        ),
        migrations.RemoveField(
            model_name="boardgroup",
            name="board",
        ),
        migrations.RemoveField(
            model_name="record",
            name="created_by",
        ),
        migrations.RemoveField(
            model_name="record",
            name="office",
        ),
        migrations.RemoveField(
            model_name="record",
            name="parent_record",
        ),
        migrations.RemoveField(
            model_name="expenseline",
            name="record",
        ),
        migrations.AlterField(
            model_name="expenseline",
            name="expense",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name="lines",
                to="operations.expense",
            ),
        ),
        migrations.RemoveField(
            model_name="invoice",
            name="expense",
        ),
        migrations.RenameField(
            model_name="invoice",
            old_name="settled_by",
            new_name="expense",
        ),
        migrations.AlterField(
            model_name="invoice",
            name="expense",
            field=models.ForeignKey(
                blank=True,
                help_text="The expense that settled it, once it has been paid.",
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="invoices",
                to="operations.expense",
            ),
        ),
        migrations.DeleteModel(
            name="BoardColumn",
        ),
        migrations.DeleteModel(
            name="Board",
        ),
        migrations.DeleteModel(
            name="BoardGroup",
        ),
        migrations.DeleteModel(
            name="Record",
        ),
    ]
