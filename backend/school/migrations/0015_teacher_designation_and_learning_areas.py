from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("school", "0014_learner_transcript_comments"),
    ]

    operations = [
        migrations.AddField(
            model_name="workspacemembership",
            name="designation",
            field=models.CharField(
                blank=True,
                choices=[
                    ("CLASS_TEACHER", "Class Teacher"),
                    ("HEAD_OF_DEPARTMENT", "Head of Department"),
                    ("DEPUTY_HEAD", "Deputy Head of Institution"),
                    ("HEAD_OF_INSTITUTION", "Head of Institution"),
                ],
                max_length=30,
            ),
        ),
        migrations.AddField(
            model_name="workspacemembership",
            name="teaching_areas",
            field=models.ManyToManyField(
                blank=True,
                related_name="teacher_memberships",
                to="school.subject",
            ),
        ),
    ]
)
