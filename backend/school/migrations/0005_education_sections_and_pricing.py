import re

from django.db import migrations, models


def backfill_class_grades(apps, schema_editor):
    SchoolClass = apps.get_model("school", "SchoolClass")
    for school_class in SchoolClass.objects.all().iterator():
        match = re.search(r"\bgrade\s*(1[0-2]|[1-9])\b", school_class.name, re.IGNORECASE)
        if match:
            school_class.grade = int(match.group(1))
            school_class.save(update_fields=["grade"])


def seed_school_plans(apps, schema_editor):
    SubscriptionPlan = apps.get_model("school", "SubscriptionPlan")
    SubscriptionPlan.objects.update_or_create(
        code="school-one-section-monthly",
        defaults={
            "name": "School — One Section",
            "description": "Monthly access for one education section.",
            "billing_interval": "MONTHLY",
            "price_kes": 300,
            "features": {"section_count": [1]},
            "is_active": True,
        },
    )
    SubscriptionPlan.objects.update_or_create(
        code="school-multi-section-monthly",
        defaults={
            "name": "School — Multiple Sections",
            "description": "Monthly access for two or all three education sections.",
            "billing_interval": "MONTHLY",
            "price_kes": 500,
            "features": {"section_count": [2, 3]},
            "is_active": True,
        },
    )


class Migration(migrations.Migration):
    dependencies = [
        ("school", "0004_workspace_subscriptions"),
    ]

    operations = [
        migrations.AddField(
            model_name="workspace",
            name="sections",
            field=models.JSONField(blank=True, default=list),
        ),
        migrations.AddField(
            model_name="schoolclass",
            name="grade",
            field=models.PositiveSmallIntegerField(
                blank=True,
                choices=[(grade, f"Grade {grade}") for grade in range(1, 13)],
                null=True,
            ),
        ),
        migrations.RunPython(backfill_class_grades, migrations.RunPython.noop),
        migrations.RunPython(seed_school_plans, migrations.RunPython.noop),
    ]
