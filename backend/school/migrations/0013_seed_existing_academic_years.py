from django.db import migrations


def seed_existing_academic_years(apps, schema_editor):
    Workspace = apps.get_model("school", "Workspace")
    SchoolClass = apps.get_model("school", "SchoolClass")
    Assessment = apps.get_model("school", "Assessment")
    FeeAccount = apps.get_model("school", "FeeAccount")
    AcademicYear = apps.get_model("school", "AcademicYear")
    AcademicTerm = apps.get_model("school", "AcademicTerm")
    database = schema_editor.connection.alias

    for workspace in Workspace.objects.using(database).all().iterator():
        years = set(SchoolClass.objects.using(database).filter(workspace_id=workspace.pk).values_list("academic_year", flat=True))
        years.update(Assessment.objects.using(database).filter(school_class__workspace_id=workspace.pk).values_list("academic_year", flat=True))
        years.update(FeeAccount.objects.using(database).filter(workspace_id=workspace.pk).values_list("academic_year", flat=True))
        if not years:
            continue
        latest_year = max(years)
        for year_number in sorted(years):
            year, _ = AcademicYear.objects.using(database).get_or_create(
                workspace_id=workspace.pk,
                year=year_number,
                defaults={"is_active": year_number == latest_year},
            )
            for term_name, _label in [("TERM_1", "Term 1"), ("TERM_2", "Term 2"), ("TERM_3", "Term 3")]:
                AcademicTerm.objects.using(database).get_or_create(
                    academic_year_id=year.pk,
                    name=term_name,
                )


class Migration(migrations.Migration):
    dependencies = [
        ("school", "0012_academic_years_and_terms"),
    ]

    operations = [
        migrations.RunPython(seed_existing_academic_years, migrations.RunPython.noop),
    ]
