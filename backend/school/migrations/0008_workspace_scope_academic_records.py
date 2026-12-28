import uuid
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


def attach_existing_records_to_workspace(apps, schema_editor):
    Workspace = apps.get_model("school", "Workspace")
    Membership = apps.get_model("school", "WorkspaceMembership")
    SchoolClass = apps.get_model("school", "SchoolClass")
    Student = apps.get_model("school", "Student")
    Subject = apps.get_model("school", "Subject")
    User = apps.get_model(*settings.AUTH_USER_MODEL.split("."))
    db = schema_editor.connection.alias

    existing_workspaces = Workspace.objects.using(db).order_by("id")
    workspace_count = existing_workspaces.count()
    has_unassigned_records = (
        SchoolClass.objects.using(db).filter(workspace__isnull=True).exists()
        or Student.objects.using(db).filter(workspace__isnull=True).exists()
        or Subject.objects.using(db).filter(workspace__isnull=True).exists()
    )
    if workspace_count > 1 and has_unassigned_records:
        raise RuntimeError(
            "More than one workspace exists alongside unassigned academic records. "
            "Assign those records to their correct workspace before applying this migration."
        )

    workspace = existing_workspaces.first()
    if workspace is None:
        workspace = Workspace.objects.using(db).create(
            name="My School",
            slug=f"legacy-school-{uuid.uuid4().hex[:8]}",
            workspace_type="SCHOOL",
            sections=["PRIMARY", "JUNIOR_SECONDARY", "SENIOR_SECONDARY"],
        )

    SchoolClass.objects.using(db).filter(workspace__isnull=True).update(workspace_id=workspace.id)
    Student.objects.using(db).filter(workspace__isnull=True).update(workspace_id=workspace.id)
    Subject.objects.using(db).filter(workspace__isnull=True).update(workspace_id=workspace.id)

    users = User.objects.using(db).filter(is_active=True).order_by("-is_superuser", "-is_staff", "id")
    owner_assigned = Membership.objects.using(db).filter(
        workspace_id=workspace.id, role="OWNER"
    ).exists()
    for index, user in enumerate(users):
        if Membership.objects.using(db).filter(workspace_id=workspace.id, user_id=user.id).exists():
            continue
        role = "OWNER" if not owner_assigned and index == 0 else ("ADMIN" if user.is_staff else "TEACHER")
        Membership.objects.using(db).get_or_create(
            workspace_id=workspace.id, user_id=user.id,
            defaults={"role": role, "is_active": True},
        )
        if role == "OWNER":
            owner_assigned = True


class Migration(migrations.Migration):
    dependencies = [
        ("school", "0007_disable_legacy_letter_grading"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="schoolclass", name="workspace",
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.CASCADE, related_name="classes", to="school.workspace"),
        ),
        migrations.AddField(
            model_name="student", name="workspace",
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.CASCADE, related_name="learners", to="school.workspace"),
        ),
        migrations.AddField(
            model_name="subject", name="workspace",
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.CASCADE, related_name="subjects", to="school.workspace"),
        ),
        migrations.RunPython(attach_existing_records_to_workspace, migrations.RunPython.noop),
        migrations.RemoveConstraint(model_name="schoolclass", name="unique_class_year_stream"),
        migrations.AlterField(
            model_name="student", name="assessment_number",
            field=models.CharField(max_length=30),
        ),
        migrations.AlterField(
            model_name="subject", name="code",
            field=models.CharField(max_length=20),
        ),
        migrations.AlterField(
            model_name="subject", name="name",
            field=models.CharField(max_length=100),
        ),
        migrations.AlterField(
            model_name="schoolclass", name="workspace",
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="classes", to="school.workspace"),
        ),
        migrations.AlterField(
            model_name="student", name="workspace",
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="learners", to="school.workspace"),
        ),
        migrations.AlterField(
            model_name="subject", name="workspace",
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="subjects", to="school.workspace"),
        ),
        migrations.AddConstraint(
            model_name="schoolclass",
            constraint=models.UniqueConstraint(fields=("workspace", "name", "academic_year", "stream"), name="unique_class_year_stream"),
        ),
        migrations.AddConstraint(
            model_name="student",
            constraint=models.UniqueConstraint(fields=("workspace", "assessment_number"), name="unique_assessment_number_per_workspace"),
        ),
        migrations.AddConstraint(
            model_name="subject",
            constraint=models.UniqueConstraint(fields=("workspace", "code"), name="unique_subject_code_per_workspace"),
        ),
        migrations.AddConstraint(
            model_name="subject",
            constraint=models.UniqueConstraint(fields=("workspace", "name"), name="unique_subject_name_per_workspace"),
        ),
    ]
