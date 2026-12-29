"""Additional tenant-scoped modules for the ShulePulse platform."""
from django.conf import settings
from django.db import models
from django.db.models import Q


class Strand(models.Model):
    workspace = models.ForeignKey("school.Workspace", on_delete=models.CASCADE, related_name="strands")
    subject = models.ForeignKey("school.Subject", on_delete=models.CASCADE, related_name="strands")
    code = models.CharField(max_length=30)
    name = models.CharField(max_length=160)
    class Meta:
        ordering = ["subject__name", "name"]
        constraints = [models.UniqueConstraint(fields=["workspace", "subject", "code"], name="unique_strand_code_workspace")]
    def __str__(self): return f"{self.subject.name}: {self.name}"


class SubStrand(models.Model):
    workspace = models.ForeignKey("school.Workspace", on_delete=models.CASCADE, related_name="sub_strands")
    strand = models.ForeignKey(Strand, on_delete=models.CASCADE, related_name="sub_strands")
    code = models.CharField(max_length=30)
    name = models.CharField(max_length=160)
    class Meta:
        ordering = ["strand__name", "name"]
        constraints = [models.UniqueConstraint(fields=["workspace", "strand", "code"], name="unique_substrand_code_workspace")]
    def __str__(self): return self.name


class LearnerProgress(models.Model):
    class Level(models.TextChoices):
        EE = "EE", "Exceeding Expectation"
        ME = "ME", "Meeting Expectation"
        AE = "AE", "Approaching Expectation"
        BE = "BE", "Below Expectation"
    workspace = models.ForeignKey("school.Workspace", on_delete=models.CASCADE, related_name="learner_progress")
    student = models.ForeignKey("school.Student", on_delete=models.CASCADE, related_name="cbe_progress")
    sub_strand = models.ForeignKey(SubStrand, on_delete=models.PROTECT, related_name="learner_progress")
    assessment = models.ForeignKey("school.Assessment", on_delete=models.CASCADE, related_name="cbe_evidence")
    level = models.CharField(max_length=2, choices=Level.choices)
    teacher_comment = models.TextField(blank=True)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    recorded_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["-recorded_at"]
        constraints = [models.UniqueConstraint(fields=["student", "sub_strand", "assessment"], name="unique_learner_substrand_assessment")]


class Guardian(models.Model):
    workspace = models.ForeignKey("school.Workspace", on_delete=models.CASCADE, related_name="guardians")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="guardian_profiles")
    full_name = models.CharField(max_length=180)
    phone_number = models.CharField(max_length=30)
    email = models.EmailField(blank=True)
    relationship = models.CharField(max_length=60, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["full_name"]
        constraints = [models.UniqueConstraint(fields=["workspace", "user"], condition=Q(user__isnull=False), name="unique_guardian_user_workspace")]


class LearnerGuardian(models.Model):
    student = models.ForeignKey("school.Student", on_delete=models.CASCADE, related_name="guardian_links")
    guardian = models.ForeignKey(Guardian, on_delete=models.CASCADE, related_name="learner_links")
    is_primary = models.BooleanField(default=False)
    receives_notifications = models.BooleanField(default=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["student", "guardian"], name="unique_learner_guardian")]


class TeacherAssignment(models.Model):
    membership = models.ForeignKey("school.WorkspaceMembership", on_delete=models.CASCADE, related_name="teaching_assignments")
    school_class = models.ForeignKey("school.SchoolClass", on_delete=models.CASCADE, related_name="teacher_assignments")
    subject = models.ForeignKey("school.Subject", on_delete=models.CASCADE, related_name="teacher_assignments")
    assigned_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_teacher_assignments")
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["membership", "school_class", "subject"], name="unique_teacher_class_subject")]


class AttendanceRecord(models.Model):
    class Status(models.TextChoices):
        PRESENT = "PRESENT", "Present"
        ABSENT = "ABSENT", "Absent"
        LATE = "LATE", "Late"
        EXCUSED = "EXCUSED", "Excused"
    workspace = models.ForeignKey("school.Workspace", on_delete=models.CASCADE, related_name="attendance_records")
    student = models.ForeignKey("school.Student", on_delete=models.CASCADE, related_name="attendance_records")
    school_class = models.ForeignKey("school.SchoolClass", on_delete=models.CASCADE, related_name="attendance_records")
    attendance_date = models.DateField()
    status = models.CharField(max_length=10, choices=Status.choices)
    note = models.CharField(max_length=240, blank=True)
    marked_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        ordering = ["-attendance_date", "student__last_name"]
        constraints = [models.UniqueConstraint(fields=["student", "attendance_date"], name="unique_student_attendance_day")]


class FeeAccount(models.Model):
    workspace = models.ForeignKey("school.Workspace", on_delete=models.CASCADE, related_name="fee_accounts")
    student = models.ForeignKey("school.Student", on_delete=models.PROTECT, related_name="fee_accounts")
    academic_year = models.PositiveSmallIntegerField()
    class Meta:
        constraints = [models.UniqueConstraint(fields=["student", "academic_year"], name="unique_student_fee_year")]


class FeeTransaction(models.Model):
    class Kind(models.TextChoices):
        CHARGE = "CHARGE", "Charge"
        PAYMENT = "PAYMENT", "Payment"
        CREDIT = "CREDIT", "Credit"
    account = models.ForeignKey(FeeAccount, on_delete=models.CASCADE, related_name="transactions")
    kind = models.CharField(max_length=10, choices=Kind.choices)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    description = models.CharField(max_length=180)
    reference = models.CharField(max_length=100, blank=True)
    transaction_date = models.DateField()
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["-transaction_date", "-id"]
        constraints = [models.CheckConstraint(condition=Q(amount__gt=0), name="fee_transaction_positive_amount")]


class Announcement(models.Model):
    workspace = models.ForeignKey("school.Workspace", on_delete=models.CASCADE, related_name="announcements")
    title = models.CharField(max_length=180)
    body = models.TextField()
    target_section = models.CharField(max_length=30, blank=True)
    published = models.BooleanField(default=False)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    published_at = models.DateTimeField(null=True, blank=True)
    class Meta: ordering = ["-created_at"]


class MessageDelivery(models.Model):
    class Channel(models.TextChoices):
        SMS = "SMS", "SMS"
        EMAIL = "EMAIL", "Email"
        IN_APP = "IN_APP", "In-app"
    class Status(models.TextChoices):
        QUEUED = "QUEUED", "Queued"
        SENT = "SENT", "Sent"
        FAILED = "FAILED", "Failed"
    workspace = models.ForeignKey("school.Workspace", on_delete=models.CASCADE, related_name="message_deliveries")
    guardian = models.ForeignKey(Guardian, null=True, blank=True, on_delete=models.SET_NULL, related_name="message_deliveries")
    channel = models.CharField(max_length=10, choices=Channel.choices)
    recipient = models.CharField(max_length=180)
    message = models.TextField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.QUEUED)
    provider_reference = models.CharField(max_length=120, blank=True)
    failure_reason = models.CharField(max_length=240, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

class MarkSubmission(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        SUBMITTED = "SUBMITTED", "Submitted"
        APPROVED = "APPROVED", "Approved"
        REOPENED = "REOPENED", "Reopened"

    assessment = models.OneToOneField(
        "school.Assessment", on_delete=models.CASCADE, related_name="mark_submission"
    )
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="mark_submissions"
    )
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    submitted_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="reviewed_mark_submissions"
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    administrator_note = models.TextField(blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]


class AcademicYear(models.Model):
    """A school's academic year, with one active year per workspace."""
    workspace = models.ForeignKey("school.Workspace", on_delete=models.CASCADE, related_name="academic_years")
    year = models.PositiveSmallIntegerField()
    starts_on = models.DateField(null=True, blank=True)
    ends_on = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-year"]
        constraints = [
            models.UniqueConstraint(fields=["workspace", "year"], name="unique_academic_year_workspace"),
            models.UniqueConstraint(fields=["workspace"], condition=Q(is_active=True), name="one_active_academic_year_workspace"),
            models.CheckConstraint(
                condition=Q(ends_on__isnull=True) | Q(starts_on__isnull=True) | Q(ends_on__gte=models.F("starts_on")),
                name="academic_year_dates_in_order",
            ),
        ]

    def __str__(self):
        return str(self.year)


class AcademicTerm(models.Model):
    class TermName(models.TextChoices):
        TERM_1 = "TERM_1", "Term 1"
        TERM_2 = "TERM_2", "Term 2"
        TERM_3 = "TERM_3", "Term 3"

    academic_year = models.ForeignKey(AcademicYear, on_delete=models.CASCADE, related_name="terms")
    name = models.CharField(max_length=10, choices=TermName.choices)
    starts_on = models.DateField(null=True, blank=True)
    ends_on = models.DateField(null=True, blank=True)
    is_current = models.BooleanField(default=False)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["academic_year", "name"], name="unique_term_per_academic_year"),
            models.UniqueConstraint(fields=["academic_year"], condition=Q(is_current=True), name="one_current_term_per_academic_year"),
            models.CheckConstraint(
                condition=Q(ends_on__isnull=True) | Q(starts_on__isnull=True) | Q(ends_on__gte=models.F("starts_on")),
                name="academic_term_dates_in_order",
            ),
        ]

    def clean(self):
        super().clean()
        if self.starts_on and self.ends_on and self.ends_on < self.starts_on:
            from django.core.exceptions import ValidationError
            raise ValidationError({"ends_on": "Term end date must be on or after its start date."})
        year = self.academic_year
        if year and self.starts_on and year.starts_on and self.starts_on < year.starts_on:
            from django.core.exceptions import ValidationError
            raise ValidationError({"starts_on": "A term cannot start before its academic year."})
        if year and self.ends_on and year.ends_on and self.ends_on > year.ends_on:
            from django.core.exceptions import ValidationError
            raise ValidationError({"ends_on": "A term cannot end after its academic year."})

    def __str__(self):
        return f"{self.get_name_display()} {self.academic_year.year}"
