from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("school", "0013_seed_existing_academic_years"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="LearnerSubjectComment",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("academic_year", models.PositiveSmallIntegerField()),
                ("term", models.CharField(choices=[("TERM_1", "Term 1"), ("TERM_2", "Term 2"), ("TERM_3", "Term 3")], max_length=10)),
                ("comment", models.TextField(blank=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("recorded_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
                ("student", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="subject_report_comments", to="school.student")),
                ("subject", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="learner_report_comments", to="school.subject")),
                ("workspace", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="learner_subject_comments", to="school.workspace")),
            ],
            options={"ordering": ["subject__name"]},
        ),
        migrations.CreateModel(
            name="LearnerReportRemarks",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("academic_year", models.PositiveSmallIntegerField()),
                ("term", models.CharField(choices=[("TERM_1", "Term 1"), ("TERM_2", "Term 2"), ("TERM_3", "Term 3")], max_length=10)),
                ("class_teacher_remarks", models.TextField(blank=True)),
                ("principal_remarks", models.TextField(blank=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("student", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="report_remarks", to="school.student")),
                ("updated_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
                ("workspace", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="learner_report_remarks", to="school.workspace")),
            ],
            options={"ordering": ["-academic_year", "term"]},
        ),
        migrations.AddConstraint(
            model_name="learnersubjectcomment",
            constraint=models.UniqueConstraint(fields=("student", "subject", "academic_year", "term"), name="unique_learner_subject_term_comment"),
        ),
        migrations.AddConstraint(
            model_name="learnerreportremarks",
            constraint=models.UniqueConstraint(fields=("student", "academic_year", "term"), name="unique_learner_report_remarks_term"),
        ),
    ]
