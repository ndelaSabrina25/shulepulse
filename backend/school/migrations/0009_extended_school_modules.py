# Generated for the ShulePulse extended school-management modules.
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("school", "0008_workspace_scope_academic_records"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.CreateModel(name="Strand", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("code", models.CharField(max_length=30)), ("name", models.CharField(max_length=160)),
            ("subject", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="strands", to="school.subject")),
            ("workspace", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="strands", to="school.workspace")),
        ], options={"ordering": ["subject__name", "name"]}),
        migrations.AddConstraint(model_name="strand", constraint=models.UniqueConstraint(fields=("workspace","subject","code"), name="unique_strand_code_workspace")),
        migrations.CreateModel(name="SubStrand", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("code", models.CharField(max_length=30)), ("name", models.CharField(max_length=160)),
            ("strand", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="sub_strands", to="school.strand")),
            ("workspace", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="sub_strands", to="school.workspace")),
        ], options={"ordering": ["strand__name", "name"]}),
        migrations.AddConstraint(model_name="substrand", constraint=models.UniqueConstraint(fields=("workspace","strand","code"), name="unique_substrand_code_workspace")),
        migrations.CreateModel(name="LearnerProgress", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("level", models.CharField(choices=[("EE","Exceeding Expectation"),("ME","Meeting Expectation"),("AE","Approaching Expectation"),("BE","Below Expectation")], max_length=2)),
            ("teacher_comment", models.TextField(blank=True)), ("recorded_at", models.DateTimeField(auto_now_add=True)),
            ("assessment", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="cbe_evidence", to="school.assessment")),
            ("recorded_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
            ("student", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="cbe_progress", to="school.student")),
            ("sub_strand", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="learner_progress", to="school.substrand")),
            ("workspace", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="learner_progress", to="school.workspace")),
        ], options={"ordering": ["-recorded_at"]}),
        migrations.AddConstraint(model_name="learnerprogress", constraint=models.UniqueConstraint(fields=("student","sub_strand","assessment"), name="unique_learner_substrand_assessment")),
        migrations.CreateModel(name="Guardian", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("full_name", models.CharField(max_length=180)), ("phone_number", models.CharField(max_length=30)),
            ("email", models.EmailField(blank=True, max_length=254)), ("relationship", models.CharField(blank=True, max_length=60)),
            ("is_active", models.BooleanField(default=True)), ("created_at", models.DateTimeField(auto_now_add=True)),
            ("user", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="guardian_profiles", to=settings.AUTH_USER_MODEL)),
            ("workspace", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="guardians", to="school.workspace")),
        ], options={"ordering": ["full_name"]}),
        migrations.AddConstraint(model_name="guardian", constraint=models.UniqueConstraint(condition=models.Q(("user__isnull", False)), fields=("workspace","user"), name="unique_guardian_user_workspace")),
        migrations.CreateModel(name="LearnerGuardian", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("is_primary", models.BooleanField(default=False)), ("receives_notifications", models.BooleanField(default=True)),
            ("guardian", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="learner_links", to="school.guardian")),
            ("student", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="guardian_links", to="school.student")),
        ]),
        migrations.AddConstraint(model_name="learnerguardian", constraint=models.UniqueConstraint(fields=("student","guardian"), name="unique_learner_guardian")),
        migrations.CreateModel(name="TeacherAssignment", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("assigned_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="created_teacher_assignments", to=settings.AUTH_USER_MODEL)),
            ("membership", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="teaching_assignments", to="school.workspacemembership")),
            ("school_class", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="teacher_assignments", to="school.schoolclass")),
            ("subject", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="teacher_assignments", to="school.subject")),
        ]),
        migrations.AddConstraint(model_name="teacherassignment", constraint=models.UniqueConstraint(fields=("membership","school_class","subject"), name="unique_teacher_class_subject")),
        migrations.CreateModel(name="AttendanceRecord", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("attendance_date", models.DateField()), ("status", models.CharField(choices=[("PRESENT","Present"),("ABSENT","Absent"),("LATE","Late"),("EXCUSED","Excused")], max_length=10)),
            ("note", models.CharField(blank=True, max_length=240)), ("updated_at", models.DateTimeField(auto_now=True)),
            ("marked_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
            ("school_class", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="attendance_records", to="school.schoolclass")),
            ("student", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="attendance_records", to="school.student")),
            ("workspace", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="attendance_records", to="school.workspace")),
        ], options={"ordering": ["-attendance_date","student__last_name"]}),
        migrations.AddConstraint(model_name="attendancerecord", constraint=models.UniqueConstraint(fields=("student","attendance_date"), name="unique_student_attendance_day")),
        migrations.CreateModel(name="FeeAccount", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("academic_year", models.PositiveSmallIntegerField()),
            ("student", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="fee_accounts", to="school.student")),
            ("workspace", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="fee_accounts", to="school.workspace")),
        ]),
        migrations.AddConstraint(model_name="feeaccount", constraint=models.UniqueConstraint(fields=("student","academic_year"), name="unique_student_fee_year")),
        migrations.CreateModel(name="FeeTransaction", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("kind", models.CharField(choices=[("CHARGE","Charge"),("PAYMENT","Payment"),("CREDIT","Credit")], max_length=10)),
            ("amount", models.DecimalField(decimal_places=2, max_digits=12)), ("description", models.CharField(max_length=180)),
            ("reference", models.CharField(blank=True, max_length=100)), ("transaction_date", models.DateField()),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("account", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="transactions", to="school.feeaccount")),
            ("recorded_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
        ], options={"ordering": ["-transaction_date","-id"]}),
        migrations.AddConstraint(model_name="feetransaction", constraint=models.CheckConstraint(condition=models.Q(("amount__gt", 0)), name="fee_transaction_positive_amount")),
        migrations.CreateModel(name="Announcement", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("title", models.CharField(max_length=180)), ("body", models.TextField()), ("target_section", models.CharField(blank=True, max_length=30)),
            ("published", models.BooleanField(default=False)), ("created_at", models.DateTimeField(auto_now_add=True)),
            ("published_at", models.DateTimeField(blank=True, null=True)),
            ("created_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
            ("workspace", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="announcements", to="school.workspace")),
        ], options={"ordering": ["-created_at"]}),
        migrations.CreateModel(name="MessageDelivery", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("channel", models.CharField(choices=[("SMS","SMS"),("EMAIL","Email"),("IN_APP","In-app")], max_length=10)),
            ("recipient", models.CharField(max_length=180)), ("message", models.TextField()),
            ("status", models.CharField(choices=[("QUEUED","Queued"),("SENT","Sent"),("FAILED","Failed")], default="QUEUED", max_length=10)),
            ("provider_reference", models.CharField(blank=True, max_length=120)), ("failure_reason", models.CharField(blank=True, max_length=240)),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("created_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
            ("guardian", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="message_deliveries", to="school.guardian")),
            ("workspace", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="message_deliveries", to="school.workspace")),
        ], options={"ordering": ["-created_at"]}),
    ]
