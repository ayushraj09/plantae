from django.db import migrations


def create_schedule(apps, schema_editor):
    apps.get_model("django_q", "Schedule").objects.update_or_create(
        name="delete_old_visitors",
        defaults={"func": "accounts.tasks.delete_old_visitors", "schedule_type": "D", "repeats": -1},
    )


def remove_schedule(apps, schema_editor):
    apps.get_model("django_q", "Schedule").objects.filter(name="delete_old_visitors").delete()


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0008_visitor"),
        ("django_q", "0018_task_success_index"),
    ]
    operations = [migrations.RunPython(create_schedule, remove_schedule)]
