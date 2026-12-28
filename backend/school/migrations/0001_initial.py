# Generated for the initial ShulePulse academic data model.
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = []

    operations = [
        migrations.CreateModel(
            name="GradingScale",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=100, unique=True)),
                ("scale_type", models.CharField(choices=[("CBE_8", "CBE eight-level"), ("LETTER_A_E", "Traditional A–E"), ("CUSTOM", "Custom")], default="CUSTOM", max_length=20)),
                ("description", models.TextField(blank=True)),
                ("minimum_score", models.DecimalField(decimal_places=2, default=0, max_digits=5)),
                ("maximum_score", models.DecimalField(decimal_places=2, default=100, max_digits=5)),
                ("is_active", models.BooleanField(default=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={"ordering": ["name"]},
        ),
        migrations.CreateModel(
            name="SchoolClass",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=80)),
                ("academic_year", models.PositiveSmallIntegerField()),
                ("stream", models.CharField(blank=True, max_length=30)),
            ],
            options={"ordering": ["academic_year", "name"], "verbose_name_plural": "classes"},
        ),
        migrations.CreateModel(
            name="Subject",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("code", models.CharField(max_length=20, unique=True)),
                ("name", models.CharField(max_length=100, unique=True)),
                ("is_active", models.BooleanField(default=True)),
            ],
            options={"ordering": ["name"]},
        ),
        migrations.CreateModel(
            name="GradeBand",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("label", models.CharField(help_text="Example: EE1, A, or Excellent", max_length=30)),
                ("minimum_score", models.DecimalField(decimal_places=2, max_digits=5)),
                ("maximum_score", models.DecimalField(decimal_places=2, max_digits=5)),
                ("description", models.CharField(blank=True, max_length=180)),
                ("points", models.DecimalField(blank=True, decimal_places=2, max_digits=5, null=True)),
                ("order", models.PositiveSmallIntegerField(default=0)),
                ("grading_scale", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="bands", to="school.gradingscale")),
            ],
            options={"ordering": ["-minimum_score", "order"]},
        ),
        migrations.CreateModel(
            name="Student",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("admission_number", models.CharField(max_length=30, unique=True)),
                ("first_name", models.CharField(max_length=80)),
                ("last_name", models.CharField(max_length=80)),
                ("is_active", models.BooleanField(default=True)),
                ("date_admitted", models.DateField()),
                ("school_class", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="students", to="school.schoolclass")),
            ],
            options={"ordering": ["last_name", "first_name"]},
        ),
        migrations.CreateModel(
            name="Assessment",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=120)),
                ("academic_year", models.PositiveSmallIntegerField()),
                ("term", models.CharField(choices=[("TERM_1", "Term 1"), ("TERM_2", "Term 2"), ("TERM_3", "Term 3")], max_length=10)),
                ("assessment_date", models.DateField()),
                ("maximum_score", models.DecimalField(decimal_places=2, default=100, max_digits=7)),
                ("grading_scale", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="assessments", to="school.gradingscale")),
                ("school_class", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="assessments", to="school.schoolclass")),
                ("subject", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="assessments", to="school.subject")),
            ],
            options={"ordering": ["-assessment_date", "title"]},
        ),
        migrations.CreateModel(
            name="AssessmentResult",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("score", models.DecimalField(decimal_places=2, max_digits=7)),
                ("assessment", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="results", to="school.assessment")),
                ("student", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="assessment_results", to="school.student")),
            ],
        ),
        migrations.AddConstraint(
            model_name="gradingscale",
            constraint=models.CheckConstraint(condition=models.Q(("minimum_score__gte", 0), ("maximum_score__lte", 100), ("minimum_score__lt", models.F("maximum_score"))), name="valid_grading_scale_limits"),
        ),
        migrations.AddConstraint(
            model_name="schoolclass",
            constraint=models.UniqueConstraint(fields=("name", "academic_year", "stream"), name="unique_class_year_stream"),
        ),
        migrations.AddConstraint(
            model_name="gradeband",
            constraint=models.UniqueConstraint(fields=("grading_scale", "label"), name="unique_grade_label_per_scale"),
        ),
        migrations.AddConstraint(
            model_name="gradeband",
            constraint=models.CheckConstraint(condition=models.Q(("minimum_score__gte", 0), ("maximum_score__lte", 100), ("minimum_score__lte", models.F("maximum_score"))), name="valid_grade_band_limits"),
        ),
        migrations.AddConstraint(
            model_name="assessmentresult",
            constraint=models.UniqueConstraint(fields=("assessment", "student"), name="one_result_per_student_assessment"),
        ),
        migrations.AddConstraint(
            model_name="assessmentresult",
            constraint=models.CheckConstraint(condition=models.Q(("score__gte", 0)), name="assessment_score_nonnegative"),
        ),
    ]
