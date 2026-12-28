"""Seed the two school-provided A–E grading scales."""

from decimal import Decimal
from django.db import migrations


def create_letter_scales(apps, schema_editor):
    GradingScale = apps.get_model("school", "GradingScale")
    GradeBand = apps.get_model("school", "GradeBand")
    db_alias = schema_editor.connection.alias

    definitions = {
        "Science and Mathematics (A–E)": [
            ("A", 75, 100), ("A-", 70, 74), ("B+", 65, 69),
            ("B", 60, 64), ("B-", 55, 59), ("C+", 50, 54),
            ("C", 45, 49), ("C-", 40, 44), ("D+", 35, 39),
            ("D", 30, 34), ("D-", 25, 29), ("E", 0, 24),
        ],
        "Languages (A–E)": [
            ("A", 80, 100), ("A-", 75, 79), ("B+", 70, 74),
            ("B", 65, 69), ("B-", 60, 64), ("C+", 55, 59),
            ("C", 50, 54), ("C-", 45, 49), ("D+", 40, 44),
            ("D", 35, 39), ("D-", 30, 34), ("E", 0, 29),
        ],
    }

    for name, bands in definitions.items():
        scale, _ = GradingScale.objects.using(db_alias).get_or_create(
            name=name,
            defaults={
                "scale_type": "LETTER_A_E",
                "description": (
                    "Grade boundaries supplied by the school. Select this scale "
                    "for the relevant subject when creating an assessment."
                ),
                "minimum_score": Decimal("0"),
                "maximum_score": Decimal("100"),
                "is_active": True,
            },
        )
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


def remove_letter_scales(apps, schema_editor):
    GradingScale = apps.get_model("school", "GradingScale")
    GradingScale.objects.using(schema_editor.connection.alias).filter(
        name__in=[
            "Science and Mathematics (A–E)",
            "Languages (A–E)",
        ]
    ).delete()


class Migration(migrations.Migration):
    dependencies = [("school", "0001_initial")]

    operations = [
        migrations.RunPython(create_letter_scales, remove_letter_scales),
    ]
