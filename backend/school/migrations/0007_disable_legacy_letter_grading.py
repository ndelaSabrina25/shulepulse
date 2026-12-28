"""Disable legacy A–E grading while preserving historical assessment records."""
from django.db import migrations, models


def deactivate_legacy_letter_scales(apps, schema_editor):
    GradingScale = apps.get_model("school", "GradingScale")
    GradingScale.objects.using(schema_editor.connection.alias).filter(
        scale_type="LETTER_A_E"
    ).update(is_active=False)


def reactivate_legacy_letter_scales(apps, schema_editor):
    GradingScale = apps.get_model("school", "GradingScale")
    GradingScale.objects.using(schema_editor.connection.alias).filter(
        scale_type="LETTER_A_E"
    ).update(is_active=True)


class Migration(migrations.Migration):
    dependencies = [
        ("school", "0006_rename_admission_number_to_assessment_number"),
    ]

    operations = [
        migrations.RunPython(deactivate_legacy_letter_scales, reactivate_legacy_letter_scales),
        migrations.AlterField(
            model_name="gradingscale",
            name="scale_type",
            field=models.CharField(
                choices=[("CBE_8", "CBE eight-level"), ("CUSTOM", "Custom")],
                default="CUSTOM",
                max_length=20,
            ),
        ),
    ]
