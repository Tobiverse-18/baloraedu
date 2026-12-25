
from django.db import migrations, models


def copy_subject_names(apps, schema_editor):
    TimetableEntry = apps.get_model("timetables", "TimetableEntry")
    database = schema_editor.connection.alias

    entries = (
        TimetableEntry.objects.using(database)
        .select_related("teacher_assignment__subject")
        .all()
    )

    for entry in entries.iterator():
        subject = entry.teacher_assignment.subject
        entry.subject_name = (
            subject.name.strip()
            if subject and subject.name
            else "Unknown subject"
        )
        entry.save(update_fields=["subject_name"])


class Migration(migrations.Migration):

    dependencies = [
        ("timetables", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="timetableentry",
            name="subject_name",
            field=models.CharField(
                max_length=150,
                null=True,
                blank=True,
            ),
        ),
        migrations.RunPython(
            copy_subject_names,
            migrations.RunPython.noop,
        ),
        migrations.RemoveIndex(
            model_name="timetableentry",
            name="tt_entry_teacher_day_idx",
        ),
        migrations.RemoveField(
            model_name="timetableentry",
            name="teacher_assignment",
        ),
        migrations.AlterField(
            model_name="timetableentry",
            name="subject_name",
            field=models.CharField(max_length=150),
        ),
    ]
