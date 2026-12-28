"""Seed the project's agreed eight-level CBE grading scale."""

from decimal import Decimal
from django.db import migrations


def create_cbe_scale(apps, schema_editor):
    GradingScale = apps.get_model("school", "GradingScale")
    GradeBand = apps.get_model("school", "GradeBand")
    db_alias = schema_editor.connection.alias

    scale, _ = GradingScale.objects.using(db_alias).get_or_create(
        name="CBE Eight-Level",
        defaults={
            "scale_type": "CBE_8",
            "description": "Eight-level CBE scale confirmed for ShulePulse.",
            "minimum_score": Decimal("0"),
            "maximum_score": Decimal("100"),
            "is_active": True,
        },
    )

    bands = [
        ("EE1", 90, 100),
        ("EE2", 75, 89),
        ("ME1", 58, 74),
        ("ME2", 41, 57),
        ("AE1", 31, 40),
        ("AE2", 21, 30),
        ("BE1", 11, 20),
        ("BE2", 0, 10),
    ]
    for order, (label, lower, upper) in enumerate(bands):
        GradeBand.objects.using(db_alias).get_or_create(
            grading_scale=scale,
            label=label,
            defaults={
                "minimum_score": Decimal(str(lower)),
                "maximum_score": Decimal(str(upper)),
                "order": order,
            },
        )


def remove_cbe_scale(apps, schema_editor):
    GradingScale = apps.get_model("school", "GradingScale")
    GradingScale.objects.using(schema_editor.connection.alias).filter(
        name="CBE Eight-Level"
    ).delete()


class Migration(migrations.Migration):
    dependencies = [("school", "0002_seed_subject_letter_scales")]

    operations = [
        migrations.RunPython(create_cbe_scale, remove_cbe_scale),
    ]
