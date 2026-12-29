"""School, learner, grading, workspace and subscription models."""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class EducationSection(models.TextChoices):
    PRIMARY = "PRIMARY", "Primary"
    JUNIOR_SECONDARY = "JUNIOR_SECONDARY", "Junior Secondary"
    SENIOR_SECONDARY = "SENIOR_SECONDARY", "Senior Secondary"


GRADE_CHOICES = [(grade, f"Grade {grade}") for grade in range(1, 13)]


class Workspace(models.Model):
    """A tenant boundary: either a school account or an independent teacher."""
    class WorkspaceType(models.TextChoices):
        SCHOOL = "SCHOOL", "School"
        TEACHER = "TEACHER", "Individual teacher"

    name = models.CharField(max_length=180)
    slug = models.SlugField(max_length=190, unique=True)
    workspace_type = models.CharField(max_length=10, choices=WorkspaceType.choices)
    email = models.EmailField(blank=True)
    phone_number = models.CharField(max_length=30, blank=True)
    sections = models.JSONField(default=list, blank=True)
    country = models.CharField(max_length=2, default="KE")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def clean(self):
        super().clean()
        allowed = {choice.value for choice in EducationSection}
        invalid = set(self.sections or []) - allowed
        if invalid:
            raise ValidationError({"sections": f"Unsupported education sections: {', '.join(sorted(invalid))}"})
        if self.workspace_type == self.WorkspaceType.SCHOOL and not self.sections:
            raise ValidationError({"sections": "Select at least one education section for a school."})
        if self.workspace_type == self.WorkspaceType.TEACHER and self.sections:
            raise ValidationError({"sections": "Individual teacher workspaces do not select school sections."})

    @property
    def monthly_fee_kes(self):
        if self.workspace_type != self.WorkspaceType.SCHOOL:
            return None
        count = len(set(self.sections or []))
        if count == 0:
            return 0
        code = "school-one-section-monthly" if count == 1 else "school-multi-section-monthly"
        plan = SubscriptionPlan.objects.filter(code=code, is_active=True).first()
        if plan:
            return int(plan.price_kes)
        return 300 if count == 1 else 500

    def __str__(self):
        return self.name


class WorkspaceMembership(models.Model):
    """Connects an authenticated user to a workspace with an explicit role."""
    class Role(models.TextChoices):
        OWNER = "OWNER", "Owner"
        ADMIN = "ADMIN", "Administrator"
        TEACHER = "TEACHER", "Teacher"

    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="workspace_memberships")
    role = models.CharField(max_length=10, choices=Role.choices, default="TEACHER")
    class Designation(models.TextChoices):
        CLASS_TEACHER = "CLASS_TEACHER", "Class Teacher"
        HEAD_OF_DEPARTMENT = "HEAD_OF_DEPARTMENT", "Head of Department"
        DEPUTY_HEAD = "DEPUTY_HEAD", "Deputy Head of Institution"
        HEAD_OF_INSTITUTION = "HEAD_OF_INSTITUTION", "Head of Institution"

    designation = models.CharField(max_length=30, choices=Designation.choices, blank=True)
    teaching_areas = models.ManyToManyField("Subject", blank=True, related_name="teacher_memberships")
    is_active = models.BooleanField(default=True)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["workspace", "user"], name="unique_workspace_membership")]
        ordering = ["workspace__name", "user__username"]

    def __str__(self):
        return f"{self.user} — {self.workspace} ({self.role})"


class SubscriptionPlan(models.Model):
    """Legacy pricing catalogue retained temporarily for database compatibility."""
    class BillingInterval(models.TextChoices):
        MONTHLY = "MONTHLY", "Monthly"
        ANNUAL = "ANNUAL", "Annual"

    code = models.SlugField(max_length=40, unique=True)
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    billing_interval = models.CharField(max_length=10, choices=BillingInterval.choices, default=BillingInterval.MONTHLY)
    price_kes = models.DecimalField(max_digits=10, decimal_places=2)
    max_learners = models.PositiveIntegerField(null=True, blank=True)
    features = models.JSONField(default=dict, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["price_kes", "name"]

    def __str__(self):
        return f"{self.name} — KES {self.price_kes} / {self.billing_interval.lower()}"


class Subscription(models.Model):
    """Legacy subscription records retained; subscription checkout is not part of v1."""
    class Status(models.TextChoices):
        TRIALING = "TRIALING", "Trial"
        ACTIVE = "ACTIVE", "Active"
        PAST_DUE = "PAST_DUE", "Past due"
        CANCELED = "CANCELED", "Canceled"
        EXPIRED = "EXPIRED", "Expired"

    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="subscriptions")
    plan = models.ForeignKey(SubscriptionPlan, on_delete=models.PROTECT, related_name="subscriptions")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.TRIALING)
    starts_at = models.DateTimeField()
    current_period_start = models.DateTimeField()
    current_period_end = models.DateTimeField()
    canceled_at = models.DateTimeField(null=True, blank=True)
    provider = models.CharField(max_length=30, blank=True)
    provider_reference = models.CharField(max_length=120, blank=True, unique=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.workspace} — {self.plan} ({self.status})"


class SchoolClass(models.Model):
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="classes")
    name = models.CharField(max_length=80)
    grade = models.PositiveSmallIntegerField(choices=GRADE_CHOICES, null=True, blank=True)
    academic_year = models.PositiveSmallIntegerField()
    stream = models.CharField(max_length=30, blank=True)

    class Meta:
        ordering = ["academic_year", "name"]
        constraints = [models.UniqueConstraint(fields=["workspace", "name", "academic_year", "stream"], name="unique_class_year_stream")]
        verbose_name_plural = "classes"

    @property
    def education_section(self):
        if self.grade is None:
            return None
        if 1 <= self.grade <= 6:
            return EducationSection.PRIMARY
        if 7 <= self.grade <= 9:
            return EducationSection.JUNIOR_SECONDARY
        if 10 <= self.grade <= 12:
            return EducationSection.SENIOR_SECONDARY
        return None

    def __str__(self):
        suffix = f" {self.stream}" if self.stream else ""
        return f"{self.name}{suffix} ({self.academic_year})"


class Student(models.Model):
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="learners")
    assessment_number = models.CharField(max_length=30)
    first_name = models.CharField(max_length=80)
    last_name = models.CharField(max_length=80)
    school_class = models.ForeignKey(SchoolClass, on_delete=models.PROTECT, related_name="students")
    is_active = models.BooleanField(default=True)
    date_admitted = models.DateField()

    class Meta:
        ordering = ["last_name", "first_name"]
        constraints = [models.UniqueConstraint(fields=["workspace", "assessment_number"], name="unique_assessment_number_per_workspace")]

    def __str__(self):
        return f"{self.assessment_number} — {self.first_name} {self.last_name}"


class Subject(models.Model):
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="subjects")
    code = models.CharField(max_length=20)
    name = models.CharField(max_length=100)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["workspace", "code"], name="unique_subject_code_per_workspace"),
            models.UniqueConstraint(fields=["workspace", "name"], name="unique_subject_name_per_workspace"),
        ]

    def __str__(self):
        return f"{self.name} ({self.code})"


class GradingScale(models.Model):
    """CBE-first grading scheme. Legacy A–E scales remain inactive for history only."""
    class ScaleType(models.TextChoices):
        CBE = "CBE_8", "CBE eight-level"
        CUSTOM = "CUSTOM", "Custom"

    name = models.CharField(max_length=100, unique=True)
    scale_type = models.CharField(max_length=20, choices=ScaleType.choices, default=ScaleType.CUSTOM)
    description = models.TextField(blank=True)
    minimum_score = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    maximum_score = models.DecimalField(max_digits=5, decimal_places=2, default=100)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        constraints = [models.CheckConstraint(condition=Q(minimum_score__gte=0) & Q(maximum_score__lte=100) & Q(minimum_score__lt=models.F("maximum_score")), name="valid_grading_scale_limits")]

    def __str__(self):
        return self.name


class GradeBand(models.Model):
    grading_scale = models.ForeignKey(GradingScale, on_delete=models.CASCADE, related_name="bands")
    label = models.CharField(max_length=30, help_text="Example: EE1, or Excellent")
    minimum_score = models.DecimalField(max_digits=5, decimal_places=2)
    maximum_score = models.DecimalField(max_digits=5, decimal_places=2)
    description = models.CharField(max_length=180, blank=True)
    points = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["-minimum_score", "order"]
        constraints = [
            models.UniqueConstraint(fields=["grading_scale", "label"], name="unique_grade_label_per_scale"),
            models.CheckConstraint(condition=Q(minimum_score__gte=0) & Q(maximum_score__lte=100) & Q(minimum_score__lte=models.F("maximum_score")), name="valid_grade_band_limits"),
        ]

    def clean(self):
        super().clean()
        if self.minimum_score > self.maximum_score:
            raise ValidationError("Minimum score cannot exceed maximum score.")
        if self.grading_scale_id:
            overlaps = GradeBand.objects.filter(grading_scale_id=self.grading_scale_id, minimum_score__lte=self.maximum_score, maximum_score__gte=self.minimum_score).exclude(pk=self.pk)
            if overlaps.exists():
                raise ValidationError("This score interval overlaps another band in the same scale.")

    def __str__(self):
        return f"{self.label}: {self.minimum_score}–{self.maximum_score}% ({self.grading_scale.name})"


class Assessment(models.Model):
    class Term(models.TextChoices):
        TERM_1 = "TERM_1", "Term 1"
        TERM_2 = "TERM_2", "Term 2"
        TERM_3 = "TERM_3", "Term 3"

    title = models.CharField(max_length=120)
    school_class = models.ForeignKey(SchoolClass, on_delete=models.PROTECT, related_name="assessments")
    subject = models.ForeignKey(Subject, on_delete=models.PROTECT, related_name="assessments")
    grading_scale = models.ForeignKey(GradingScale, on_delete=models.PROTECT, related_name="assessments")
    academic_year = models.PositiveSmallIntegerField()
    term = models.CharField(max_length=10, choices=Term.choices)
    assessment_date = models.DateField()
    maximum_score = models.DecimalField(max_digits=7, decimal_places=2, default=100)

    class Meta:
        ordering = ["-assessment_date", "title"]

    def clean(self):
        super().clean()
        if self.maximum_score <= 0:
            raise ValidationError({"maximum_score": "Maximum score must be greater than zero."})

    def __str__(self):
        return f"{self.title} — {self.subject.name} — {self.school_class}"


class AssessmentResult(models.Model):
    assessment = models.ForeignKey(Assessment, on_delete=models.CASCADE, related_name="results")
    student = models.ForeignKey(Student, on_delete=models.PROTECT, related_name="assessment_results")
    score = models.DecimalField(max_digits=7, decimal_places=2)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["assessment", "student"], name="one_result_per_student_assessment"),
            models.CheckConstraint(condition=Q(score__gte=0), name="assessment_score_nonnegative"),
        ]

    def clean(self):
        super().clean()
        if self.assessment_id and self.score > self.assessment.maximum_score:
            raise ValidationError({"score": "Score cannot exceed the assessment maximum."})
        if self.assessment_id and self.student_id and self.student.school_class_id != self.assessment.school_class_id:
            raise ValidationError({"student": "Learner must belong to the assessment class."})

    @property
    def percentage(self):
        if not self.assessment_id or not self.assessment.maximum_score:
            return None
        return (self.score / self.assessment.maximum_score) * 100

    def __str__(self):
        return f"{self.student} — {self.assessment}: {self.score}"


# Register additional CBE and school-management models with Django.
from . import extended_models as _extended_models  # noqa: E402,F401
from . import transcript_models as _transcript_models  # noqa: E402,F401
