from django.conf import settings
from django.db import models
from django.db.models import Q


class LearnerSubjectComment(models.Model):
    """A teacher's term comment for one learner in one learning area."""
    workspace = models.ForeignKey("school.Workspace", on_delete=models.CASCADE, related_name="learner_subject_comments")
    student = models.ForeignKey("school.Student", on_delete=models.CASCADE, related_name="subject_report_comments")
    subject = models.ForeignKey("school.Subject", on_delete=models.PROTECT, related_name="learner_report_comments")
    academic_year = models.PositiveSmallIntegerField()
    term = models.CharField(max_length=10, choices=[
        ("TERM_1", "Term 1"), ("TERM_2", "Term 2"), ("TERM_3", "Term 3")
    ])
    comment = models.TextField(blank=True)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["subject__name"]
        constraints = [
            models.UniqueConstraint(
                fields=["student", "subject", "academic_year", "term"],
                name="unique_learner_subject_term_comment",
            ),
        ]


class LearnerReportRemarks(models.Model):
    """Class teacher and principal remarks for a learner's term report."""
    workspace = models.ForeignKey("school.Workspace", on_delete=models.CASCADE, related_name="learner_report_remarks")
    student = models.ForeignKey("school.Student", on_delete=models.CASCADE, related_name="report_remarks")
    academic_year = models.PositiveSmallIntegerField()
    term = models.CharField(max_length=10, choices=[
        ("TERM_1", "Term 1"), ("TERM_2", "Term 2"), ("TERM_3", "Term 3")
    ])
    class_teacher_remarks = models.TextField(blank=True)
    principal_remarks = models.TextField(blank=True)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-academic_year", "term"]
        constraints = [
            models.UniqueConstraint(
                fields=["student", "academic_year", "term"],
                name="unique_learner_report_remarks_term",
            ),
        ]
