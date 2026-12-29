from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APITestCase

from .models import (
    Assessment, AssessmentResult, GradeBand, GradingScale, SchoolClass,
    Student, Subject, Workspace, WorkspaceMembership,
)
from .extended_models import TeacherAssignment
from .transcript_models import LearnerSubjectComment, LearnerReportRemarks


class LearnerTranscriptReportTests(APITestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username="report-owner", password="test-password-123")
        self.workspace = Workspace.objects.create(
            name="Green Valley School", slug="green-valley-report",
            workspace_type="SCHOOL", sections=["PRIMARY", "JUNIOR_SECONDARY"],
        )
        WorkspaceMembership.objects.create(
            workspace=self.workspace, user=self.owner, role="OWNER"
        )
        self.client.force_authenticate(self.owner)
        self.school_class = SchoolClass.objects.create(
            workspace=self.workspace, name="Grade 8", academic_year=2026,
        )
        self.student = Student.objects.create(
            workspace=self.workspace, assessment_number="GV008",
            first_name="Amina", last_name="Otieno",
            school_class=self.school_class, date_admitted=date(2024, 1, 8),
        )
        self.subject = Subject.objects.create(
            workspace=self.workspace, code="MAT", name="Mathematics",
        )
        self.scale = GradingScale.objects.create(
            name="Transcript CBE", scale_type="CBE_8",
            minimum_score=Decimal("0"), maximum_score=Decimal("100"),
        )
        GradeBand.objects.create(
            grading_scale=self.scale, label="EE1",
            minimum_score=Decimal("90"), maximum_score=Decimal("100"), order=0,
        )
        GradeBand.objects.create(
            grading_scale=self.scale, label="ME1",
            minimum_score=Decimal("58"), maximum_score=Decimal("74"), order=2,
        )
        self.assessment = Assessment.objects.create(
            title="Term 1 Mathematics Assessment", school_class=self.school_class,
            subject=self.subject, grading_scale=self.scale, academic_year=2026,
            term="TERM_1", assessment_date=date(2026, 3, 20),
            maximum_score=Decimal("100"),
        )
        AssessmentResult.objects.create(
            assessment=self.assessment, student=self.student, score=Decimal("92"),
        )

    def test_transcript_has_subject_comment_and_both_remarks_sections(self):
        comments_url = reverse("assessment-learner-comments", args=[self.assessment.id])
        saved_comments = self.client.post(comments_url, {
            "comments": [{"student": self.student.id, "comment": "Excellent progress. Keep it up."}],
        }, format="json")
        self.assertEqual(saved_comments.status_code, 200, saved_comments.data)
        remarks_url = reverse("learner-report-remarks", args=[self.student.id])
        saved_remarks = self.client.post(
            remarks_url + "?academic_year=2026&term=TERM_1",
            {
                "academic_year": 2026, "term": "TERM_1",
                "class_teacher_remarks": "A hardworking learner.",
                "principal_remarks": "Maintain this excellent performance.",
            },
            format="json",
        )
        self.assertEqual(saved_remarks.status_code, 200, saved_remarks.data)
        self.assertEqual(
            LearnerSubjectComment.objects.get(student=self.student).comment,
            "Excellent progress. Keep it up.",
        )
        self.assertEqual(
            LearnerReportRemarks.objects.get(student=self.student).principal_remarks,
            "Maintain this excellent performance.",
        )

        response = self.client.get(
            reverse("learner-report", args=[self.student.id])
            + "?academic_year=2026&term=TERM_1"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertIn("shulepulse-transcript-GV008.pdf", response["Content-Disposition"])
        self.assertTrue(response.content.startswith(b"%PDF"))
        self.assertGreater(len(response.content), 1000)

    def test_teacher_can_save_subject_and_class_teacher_comments_but_not_principal_remarks(self):
        User = get_user_model()
        teacher = User.objects.create_user(username="report-teacher", password="test-password-123")
        membership = WorkspaceMembership.objects.create(
            workspace=self.workspace, user=teacher, role="TEACHER"
        )
        TeacherAssignment.objects.create(
            membership=membership, school_class=self.school_class,
            subject=self.subject, assigned_by=self.owner,
        )
        self.client.force_authenticate(teacher)
        comments_url = reverse("assessment-learner-comments", args=[self.assessment.id])
        response = self.client.post(comments_url, {
            "comments": [{"student": self.student.id, "comment": "Good effort."}],
        }, format="json")
        self.assertEqual(response.status_code, 200, response.data)

        remarks_url = reverse("learner-report-remarks", args=[self.student.id])
        response = self.client.post(
            remarks_url + "?academic_year=2026&term=TERM_1",
            {"academic_year": 2026, "term": "TERM_1",
             "class_teacher_remarks": "Good effort.", "principal_remarks": "Not permitted."},
            format="json",
        )
        self.assertEqual(response.status_code, 403)
        response = self.client.post(
            remarks_url + "?academic_year=2026&term=TERM_1",
            {"academic_year": 2026, "term": "TERM_1",
             "class_teacher_remarks": "Good effort."},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(
            LearnerReportRemarks.objects.get(student=self.student).principal_remarks, ""
        )

    def test_teacher_cannot_comment_on_unassigned_learning_area(self):
        User = get_user_model()
        other = Subject.objects.create(
            workspace=self.workspace, code="ENG", name="English",
        )
        teacher = User.objects.create_user(username="unassigned-report-teacher", password="test-password-123")
        membership = WorkspaceMembership.objects.create(
            workspace=self.workspace, user=teacher, role="TEACHER"
        )
        TeacherAssignment.objects.create(
            membership=membership, school_class=self.school_class,
            subject=other, assigned_by=self.owner,
        )
        self.client.force_authenticate(teacher)
        response = self.client.post(
            reverse("assessment-learner-comments", args=[self.assessment.id]),
            {"comments": [{"student": self.student.id, "comment": "Should not save."}]},
            format="json",
        )
        self.assertEqual(response.status_code, 403)


class AutomaticSubjectCommentTests(APITestCase):
    def test_cbe_levels_generate_progress_comments_automatically(self):
        from .transcript_views import _automatic_subject_comment

        expected_levels = {"EE1", "EE2", "ME1", "ME2", "AE1", "AE2", "BE1", "BE2"}
        for level in expected_levels:
            with self.subTest(level=level):
                self.assertTrue(_automatic_subject_comment(level, "Mathematics"))\n                self.assertLessEqual(len(_automatic_subject_comment(level, "Mathematics")), 36)

    def test_kiswahili_subject_uses_swahili_comment(self):
        from .transcript_views import _automatic_subject_comment

        comment = _automatic_subject_comment("EE1", "Kiswahili")
        self.assertIn("Hongera", comment)
        self.assertEqual(comment, "Hongera sana.")

    def test_no_mark_does_not_generate_a_performance_comment(self):
        from .transcript_views import _automatic_subject_comment

        self.assertEqual(_automatic_subject_comment(None, "English"), "")
