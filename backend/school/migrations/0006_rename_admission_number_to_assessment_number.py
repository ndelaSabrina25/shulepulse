from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("school", "0005_education_sections_and_pricing"),
    ]

    operations = [
        migrations.RenameField(
            model_name="student",
            old_name="admission_number",
            new_name="assessment_number",
        ),
    ]
