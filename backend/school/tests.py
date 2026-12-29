from datetime import date
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APITestCase
from .models import EducationSection, GradeBand, GradingScale, SchoolClass, Student, Subject, Workspace, WorkspaceMembership
from .extended_models import TeacherAssignment, AcademicYear


class AssessmentMarksAPITests(APITestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username="teacher", password="test-password-123")
        self.workspace = Workspace.objects.create(
            name="Test School", slug="test-school", workspace_type="SCHOOL",
            sections=["PRIMARY", "JUNIOR_SECONDARY", "SENIOR_SECONDARY"],
        )
        self.membership = WorkspaceMembership.objects.create(
            workspace=self.workspace, user=self.user, role="OWNER"
        )
        self.client.force_authenticate(self.user)
        self.school_class = SchoolClass.objects.create(
            workspace=self.workspace, name="Grade 10", academic_year=2026, stream="East"
        )
        self.other_class = SchoolClass.objects.create(
            workspace=self.workspace, name="Grade 10", academic_year=2026, stream="West"
        )
        self.student = Student.objects.create(
            workspace=self.workspace, assessment_number="SP001", first_name="Amina",
            last_name="Otieno", school_class=self.school_class, date_admitted=date(2026, 1, 10),
        )
        self.other_student = Student.objects.create(
            workspace=self.workspace, assessment_number="SP002", first_name="Brian",
            last_name="Ouma", school_class=self.other_class, date_admitted=date(2026, 1, 10),
        )
        self.subject = Subject.objects.create(
            workspace=self.workspace, code="MAT", name="Mathematics"
        )
        TeacherAssignment.objects.create(
            membership=self.membership, school_class=self.school_class,
            subject=self.subject, assigned_by=self.user,
        )
        self.scale = GradingScale.objects.create(
            name="Test CBE", scale_type="CBE_8",
            minimum_score=Decimal("0"), maximum_score=Decimal("100"),
        )
        GradeBand.objects.create(
            grading_scale=self.scale, label="EE1",
            minimum_score=Decimal("90"), maximum_score=Decimal("100"), order=0,
        )
        GradeBand.objects.create(
            grading_scale=self.scale, label="BE2",
            minimum_score=Decimal("0"), maximum_score=Decimal("10"), order=1,
        )
        payload = {
            "title": "Term 1 Mathematics Test",
            "school_class": self.school_class.id,
            "subject": self.subject.id,
            "grading_scale": self.scale.id,
            "academic_year": 2026,
            "term": "TERM_1",
            "assessment_date": "2026-03-20",
            "maximum_score": "20",
        }
        response = self.client.post(reverse("assessment-list"), payload, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assessment_id = response.data["id"]
        self.results_url = reverse("assessment-results", args=[self.assessment_id])

    def test_marks_are_converted_to_percentage_and_graded(self):
        response = self.client.post(
            self.results_url,
            {"results": [{"student": self.student.id, "score": "18"}]},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(Decimal(str(response.data[0]["percentage"])), Decimal("90.00"))
        self.assertEqual(response.data[0]["grade"], "EE1")

    def test_rejects_learner_from_another_class(self):
        response = self.client.post(
            self.results_url,
            {"results": [{"student": self.other_student.id, "score": "12"}]},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_rejects_score_above_assessment_maximum(self):
        response = self.client.post(
            self.results_url,
            {"results": [{"student": self.student.id, "score": "21"}]},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_other_school_cannot_read_this_schools_learners_or_assessment(self):
        User = get_user_model()
        other_user = User.objects.create_user(username="other-school", password="test-password-123")
        other_workspace = Workspace.objects.create(
            name="Other School", slug="other-school", workspace_type="SCHOOL",
            sections=["PRIMARY"],
        )
        WorkspaceMembership.objects.create(
            workspace=other_workspace, user=other_user, role="OWNER"
        )
        self.client.force_authenticate(other_user)
        self.assertEqual(self.client.get(reverse("learner-list")).data, [])
        self.assertEqual(
            self.client.get(reverse("assessment-detail", args=[self.assessment_id])).status_code,
            404,
        )

    def test_user_with_multiple_schools_must_select_workspace(self):
        second = Workspace.objects.create(
            name="Second School", slug="second-school", workspace_type="SCHOOL",
            sections=["PRIMARY"],
        )
        WorkspaceMembership.objects.create(workspace=second, user=self.user, role="ADMIN")
        missing = self.client.get(reverse("learner-list"))
        self.assertEqual(missing.status_code, 400)
        selected = self.client.get(
            reverse("learner-list"), HTTP_X_WORKSPACE_ID=str(self.workspace.id)
        )
        self.assertEqual(selected.status_code, 200)
        self.assertEqual(len(selected.data), 2)

    def test_teacher_cannot_create_teacher_accounts(self):
        User = get_user_model()
        teacher = User.objects.create_user(username="limited-teacher", password="test-password-123")
        WorkspaceMembership.objects.create(workspace=self.workspace, user=teacher, role="TEACHER")
        self.client.force_authenticate(teacher)
        response = self.client.post(
            reverse("workspace-teachers", args=[self.workspace.id]),
            {"username": "new-teacher", "email": "teacher@example.com", "first_name": "Jane", "last_name": "Doe"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_teacher_cannot_create_assessments(self):
        User = get_user_model()
        teacher = User.objects.create_user(username="assessment-teacher", password="test-password-123")
        WorkspaceMembership.objects.create(workspace=self.workspace, user=teacher, role="TEACHER")
        self.client.force_authenticate(teacher)
        response = self.client.post(reverse("assessment-list"), {
            "title": "Teacher-created exam", "school_class": self.school_class.id,
            "subject": self.subject.id, "grading_scale": self.scale.id,
            "academic_year": 2026, "term": "TERM_1",
            "assessment_date": "2026-03-20", "maximum_score": "100",
        }, format="json")
        self.assertEqual(response.status_code, 403)

    def test_archiving_learner_preserves_the_database_record(self):
        response = self.client.delete(reverse("learner-detail", args=[self.student.id]))
        self.assertEqual(response.status_code, 204)
        self.student.refresh_from_db()
        self.assertFalse(self.student.is_active)
        self.assertEqual(Student.objects.filter(pk=self.student.pk).count(), 1)

    def test_teacher_can_view_school_registers_but_cannot_change_them(self):
        User = get_user_model()
        teacher = User.objects.create_user(username="class-teacher", password="test-password-123")
        membership = WorkspaceMembership.objects.create(workspace=self.workspace, user=teacher, role="TEACHER")
        TeacherAssignment.objects.create(membership=membership, school_class=self.school_class, subject=self.subject, assigned_by=self.user)
        self.client.force_authenticate(teacher)

        learners = self.client.get(reverse("learner-list"))
        classes = self.client.get(reverse("school-class-list"))
        subjects = self.client.get(reverse("subject-list"))
        self.assertEqual(learners.status_code, 200, learners.data)
        self.assertEqual(classes.status_code, 200, classes.data)
        self.assertEqual(subjects.status_code, 200, subjects.data)
        self.assertEqual(len(learners.data), 2)
        self.assertEqual(len(classes.data), 2)

        response = self.client.post(reverse("learner-list"), {
            "assessment_number": "SP003", "first_name": "Grace", "last_name": "Achieng",
            "school_class": self.school_class.id, "date_admitted": "2026-02-01", "is_active": True,
        }, format="json")
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Student.objects.filter(assessment_number="SP003", workspace=self.workspace).exists())

    def test_learner_transcript_download_returns_pdf(self):
        response = self.client.get(reverse("learner-report", args=[self.student.id]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertTrue(response.content.startswith(b"%PDF"))

    def test_teacher_must_submit_marks_and_admin_can_reopen_them(self):
        User = get_user_model()
        teacher = User.objects.create_user(username="marks-teacher", password="test-password-123")
        membership = WorkspaceMembership.objects.create(
            workspace=self.workspace, user=teacher, role="TEACHER"
        )
        TeacherAssignment.objects.create(
            membership=membership, school_class=self.school_class,
            subject=self.subject, assigned_by=self.user,
        )
        self.client.force_authenticate(teacher)
        save_url = self.results_url
        response = self.client.post(save_url, {
            "results": [{"student": self.student.id, "score": "15"}]
        }, format="json")
        self.assertEqual(response.status_code, 200, response.data)

        submission_url = reverse("assessment-submission", args=[self.assessment_id])
        submitted = self.client.post(submission_url, {}, format="json")
        self.assertEqual(submitted.status_code, 200, submitted.data)
        self.assertEqual(submitted.data["status"], "SUBMITTED")

        # Teachers may still correct marks while the administrator has not approved them.
        editable_pending = self.client.post(save_url, {
            "results": [{"student": self.student.id, "score": "17"}]
        }, format="json")
        self.assertEqual(editable_pending.status_code, 200, editable_pending.data)
        self.assertEqual(Decimal(str(editable_pending.data[0]["score"])), Decimal("17"))

        self.client.force_authenticate(self.user)
        review_url = reverse("assessment-review", args=[self.assessment_id])
        approved = self.client.post(review_url, {"decision": "APPROVE"}, format="json")
        self.assertEqual(approved.status_code, 200, approved.data)
        self.assertEqual(approved.data["status"], "APPROVED")

        self.client.force_authenticate(teacher)
        locked = self.client.post(save_url, {
            "results": [{"student": self.student.id, "score": "16"}]
        }, format="json")
        self.assertEqual(locked.status_code, 403)

        # Administrators must also explicitly reopen approved marks before editing.
        self.client.force_authenticate(self.user)
        admin_locked = self.client.post(save_url, {
            "results": [{"student": self.student.id, "score": "19"}]
        }, format="json")
        self.assertEqual(admin_locked.status_code, 403)
        from .models import AssessmentResult
        unchanged = AssessmentResult.objects.get(
            assessment_id=self.assessment_id, student=self.student
        )
        self.assertEqual(unchanged.score, Decimal("17"))

        reopened = self.client.post(review_url, {
            "decision": "REOPEN", "note": "Correction approved"
        }, format="json")
        self.assertEqual(reopened.status_code, 200, reopened.data)
        self.assertEqual(reopened.data["status"], "REOPENED")

        self.client.force_authenticate(teacher)
        editable = self.client.post(save_url, {
            "results": [{"student": self.student.id, "score": "16"}]
        }, format="json")
        self.assertEqual(editable.status_code, 200, editable.data)

    def test_teacher_analytics_only_includes_assigned_classes(self):
        from .models import Assessment
        Assessment.objects.create(
            title="West stream Mathematics test", school_class=self.other_class,
            subject=self.subject, grading_scale=self.scale, academic_year=2026,
            term="TERM_1", assessment_date=date(2026, 3, 22),
            maximum_score=Decimal("20"),
        )
        User = get_user_model()
        teacher = User.objects.create_user(
            username="analytics-teacher", password="test-password-123"
        )
        membership = WorkspaceMembership.objects.create(
            workspace=self.workspace, user=teacher, role="TEACHER"
        )
        TeacherAssignment.objects.create(
            membership=membership, school_class=self.school_class,
            subject=self.subject, assigned_by=self.user,
        )
        self.client.force_authenticate(teacher)
        response = self.client.get(reverse("analytics"))
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["overall"]["learners"], 1)
        self.assertEqual(response.data["overall"]["assessments"], 1)

    def test_analytics_reports_cbe_distribution_and_missing_marks(self):
        additional = Student.objects.create(
            workspace=self.workspace, assessment_number="SP004",
            first_name="Lydia", last_name="Akinyi",
            school_class=self.school_class, date_admitted=date(2026, 1, 12),
        )
        self.client.post(self.results_url, {
            "results": [{"student": self.student.id, "score": "18"}]
        }, format="json")
        response = self.client.get(
            reverse("analytics") + "?academic_year=2026&term=TERM_1"
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["cbe_assessment_distribution"]["EE1"], 1)
        self.assertEqual(response.data["cbe_assessment_distribution"]["BE2"], 0)
        missing = response.data["missing_marks"]
        self.assertEqual(len(missing), 1)
        self.assertEqual(missing[0]["expected_learners"], 2)
        self.assertEqual(missing[0]["marks_recorded"], 1)
        self.assertEqual(missing[0]["missing_marks"], 1)

    def test_analytics_normalizes_averages_across_different_maximum_marks(self):
        from .models import Assessment
        self.client.post(self.results_url, {
            "results": [{"student": self.student.id, "score": "18"}]
        }, format="json")
        second = Assessment.objects.create(
            title="Mathematics extended test", school_class=self.school_class,
            subject=self.subject, grading_scale=self.scale, academic_year=2026,
            term="TERM_1", assessment_date=date(2026, 3, 23),
            maximum_score=Decimal("40"),
        )
        self.client.post(
            reverse("assessment-results", args=[second.id]),
            {"results": [{"student": self.student.id, "score": "20"}]},
            format="json",
        )
        response = self.client.get(reverse("analytics"))
        self.assertEqual(response.status_code, 200, response.data)
        area = response.data["by_learning_area"][0]
        self.assertEqual(area["average_raw_score"], 19.0)
        self.assertEqual(area["average_percentage"], 70.0)
        self.assertEqual(response.data["overall"]["average_percentage"], 70.0)

    def test_learner_transcript_lists_assessments_without_a_recorded_mark(self):
        from .models import Assessment
        Assessment.objects.create(
            title="Mathematics second assessment", school_class=self.school_class,
            subject=self.subject, grading_scale=self.scale, academic_year=2026,
            term="TERM_1", assessment_date=date(2026, 3, 25),
            maximum_score=Decimal("40"),
        )
        response = self.client.get(
            reverse("learner-report", args=[self.student.id]) + "?academic_year=2026&term=TERM_1"
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.content.startswith(b"%PDF"))
        self.assertIn("shulepulse-transcript-SP001.pdf", response["Content-Disposition"])
        self.assertGreater(len(response.content), 500)

    def test_class_report_rejects_invalid_term_filter(self):
        response = self.client.get(
            reverse("class-report", args=[self.school_class.id]) + "?term=TERM_4"
        )
        self.assertEqual(response.status_code, 400)

    def test_class_report_is_a_wide_broadsheet(self):
        self.client.post(self.results_url, {
            "results": [{"student": self.student.id, "score": "18"}]
        }, format="json")
        response = self.client.get(reverse("class-report", args=[self.school_class.id]))
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/csv", response["Content-Type"])
        content = response.content.decode("utf-8")
        self.assertIn("Mathematics", content.splitlines()[0])
        self.assertIn("SP001", content)

    def test_class_report_can_be_downloaded_as_printable_pdf(self):
        self.client.post(self.results_url, {
            "results": [{"student": self.student.id, "score": "18"}]
        }, format="json")
        response = self.client.get(
            reverse("class-report", args=[self.school_class.id]) + "?output=pdf"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertIn(".pdf", response["Content-Disposition"])
        self.assertTrue(response.content.startswith(b"%PDF"))
        self.assertGreater(len(response.content), 500)

    def test_broadsheet_shows_recorded_and_expected_marks(self):
        from .models import Assessment
        import csv
        from io import StringIO

        Assessment.objects.create(
            title="Mathematics second assessment", school_class=self.school_class,
            subject=self.subject, grading_scale=self.scale, academic_year=2026,
            term="TERM_1", assessment_date=date(2026, 3, 25),
            maximum_score=Decimal("40"),
        )
        unmarked = Student.objects.create(
            workspace=self.workspace, assessment_number="SP003", first_name="Grace",
            last_name="Achieng", school_class=self.school_class,
            date_admitted=date(2026, 1, 10),
        )
        self.client.post(self.results_url, {
            "results": [{"student": self.student.id, "score": "18"}]
        }, format="json")

        response = self.client.get(reverse("class-report", args=[self.school_class.id]))
        self.assertEqual(response.status_code, 200)
        rows = list(csv.reader(StringIO(response.content.decode("utf-8"))))
        self.assertIn("Mathematics (average %; recorded/expected)", rows[0])
        by_number = {row[0]: row for row in rows[1:]}
        self.assertEqual(by_number["SP001"][2], "90.00% (1/2)")
        self.assertEqual(by_number["SP003"][2], "— (0/2)")
        self.assertEqual(by_number["SP003"][3:7], ["0", "1", "", ""])

    def test_broadsheet_gives_equal_positions_to_tied_averages(self):
        import csv
        from io import StringIO

        tied = Student.objects.create(
            workspace=self.workspace, assessment_number="SP003", first_name="Grace",
            last_name="Achieng", school_class=self.school_class,
            date_admitted=date(2026, 1, 10),
        )
        lower = Student.objects.create(
            workspace=self.workspace, assessment_number="SP004", first_name="David",
            last_name="Otieno", school_class=self.school_class,
            date_admitted=date(2026, 1, 10),
        )
        self.client.post(self.results_url, {
            "results": [
                {"student": self.student.id, "score": "18"},
                {"student": tied.id, "score": "18"},
                {"student": lower.id, "score": "10"},
            ]
        }, format="json")

        response = self.client.get(reverse("class-report", args=[self.school_class.id]))
        rows = list(csv.reader(StringIO(response.content.decode("utf-8"))))
        by_number = {row[0]: row for row in rows[1:]}
        self.assertEqual(by_number["SP001"][-1], "1")
        self.assertEqual(by_number["SP003"][-1], "1")
        self.assertEqual(by_number["SP004"][-1], "3")

    def test_teacher_broadsheet_only_includes_assigned_learning_areas(self):
        science = Subject.objects.create(
            workspace=self.workspace, code="SCI", name="Integrated Science"
        )
        from .models import Assessment
        Assessment.objects.create(
            title="Science test", school_class=self.school_class, subject=science,
            grading_scale=self.scale, academic_year=2026, term="TERM_1",
            assessment_date=date(2026, 3, 21), maximum_score=Decimal("20"),
        )
        User = get_user_model()
        teacher = User.objects.create_user(username="maths-only", password="test-password-123")
        membership = WorkspaceMembership.objects.create(
            workspace=self.workspace, user=teacher, role="TEACHER"
        )
        TeacherAssignment.objects.create(
            membership=membership, school_class=self.school_class,
            subject=self.subject, assigned_by=self.user,
        )
        self.client.force_authenticate(teacher)
        response = self.client.get(reverse("class-report", args=[self.school_class.id]))
        self.assertEqual(response.status_code, 200)
        header = response.content.decode("utf-8").splitlines()[0]
        self.assertIn("Mathematics", header)
        self.assertNotIn("Integrated Science", header)

    def test_non_staff_member_cannot_enter_marks(self):
        User = get_user_model()
        parent = User.objects.create_user(username="school-parent", password="test-password-123")
        WorkspaceMembership.objects.create(
            workspace=self.workspace, user=parent, role="PARENT"
        )
        self.client.force_authenticate(parent)
        response = self.client.post(self.results_url, {
            "results": [{"student": self.student.id, "score": "10"}]
        }, format="json")
        self.assertEqual(response.status_code, 403)


class EducationSectionsTests(APITestCase):
    def test_class_grade_maps_to_the_correct_section(self):
        expected = {
            1: EducationSection.PRIMARY,
            6: EducationSection.PRIMARY,
            7: EducationSection.JUNIOR_SECONDARY,
            9: EducationSection.JUNIOR_SECONDARY,
            10: EducationSection.SENIOR_SECONDARY,
            12: EducationSection.SENIOR_SECONDARY,
        }
        for grade, section in expected.items():
            school_class = SchoolClass(name=f"Grade {grade}", grade=grade, academic_year=2026)
            self.assertEqual(school_class.education_section, section)

    def test_public_school_registration_creates_owner_and_workspace(self):
        response = self.client.post(reverse("register-school"), {
            "school_name": "Bright Future Academy",
            "first_name": "Mary", "last_name": "Otieno",
            "username": "mary-owner", "email": "mary.owner@example.com",
            "password": "StrongSchoolPass!2026", "confirm_password": "StrongSchoolPass!2026",
            "sections": ["PRIMARY", "JUNIOR_SECONDARY"],
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        owner = get_user_model().objects.get(username="mary-owner")
        workspace = Workspace.objects.get(pk=response.data["workspace"]["id"])
        self.assertTrue(owner.check_password("StrongSchoolPass!2026"))
        self.assertTrue(WorkspaceMembership.objects.filter(
            workspace=workspace, user=owner, role="OWNER", is_active=True
        ).exists())

    def test_school_registration_rejects_mismatched_passwords(self):
        response = self.client.post(reverse("register-school"), {
            "school_name": "Bright Future Academy",
            "first_name": "Mary", "last_name": "Otieno",
            "username": "mary-owner2", "email": "mary2.owner@example.com",
            "password": "StrongSchoolPass!2026", "confirm_password": "DifferentPass!2026",
            "sections": ["PRIMARY"],
        }, format="json")
        self.assertEqual(response.status_code, 400)

    def test_school_owner_can_create_teacher_account(self):
        User = get_user_model()
        owner = User.objects.create_user(username="owner", password="test-password-123")
        workspace = Workspace.objects.create(
            name="Owner School", slug="owner-school", workspace_type="SCHOOL",
            sections=["PRIMARY"],
        )
        WorkspaceMembership.objects.create(
            workspace=workspace, user=owner, role="OWNER"
        )
        self.client.force_authenticate(owner)
        response = self.client.post(
            reverse("workspace-teachers", args=[workspace.id]),
            {"username": "new-teacher", "email": "teacher@example.com", "first_name": "Jane", "last_name": "Doe"},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertTrue(response.data["temporary_password"])
        teacher = User.objects.get(username="new-teacher")
        self.assertTrue(
            WorkspaceMembership.objects.filter(
                workspace=workspace, user=teacher, role="TEACHER"
            ).exists()
        )


from urllib.parse import urlparse, parse_qs
from django.core import mail
from django.test import override_settings


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    DEFAULT_FROM_EMAIL="ShulePulse <no-reply@example.com>",
    SHULEPULSE_OWNER_EMAIL="platform-owner@example.com",
    FRONTEND_URL="http://localhost:5173",
    PASSWORD_RESET_TIMEOUT=3600,
)
class AccountEmailAndPasswordResetTests(APITestCase):
    def test_school_registration_sends_owner_alert_and_school_confirmation(self):
        response = self.client.post(reverse("register-school"), {
            "school_name": "Sunrise Academy",
            "first_name": "Jane",
            "last_name": "Wanjiku",
            "username": "sunrise-admin",
            "email": "jane@sunrise.example",
            "password": "Secure!SchoolPass2026",
            "confirm_password": "Secure!SchoolPass2026",
            "sections": ["PRIMARY", "JUNIOR_SECONDARY"],
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual(mail.outbox[0].to, ["platform-owner@example.com"])
        self.assertIn("Sunrise Academy", mail.outbox[0].body)
        self.assertEqual(mail.outbox[1].to, ["jane@sunrise.example"])
        self.assertIn("Welcome to ShulePulse", mail.outbox[1].subject)

    def test_password_reset_link_is_sent_to_the_registered_school_email(self):
        user = get_user_model().objects.create_user(
            username="school-admin", email="admin@school.example",
            password="Old!SecurePassword2026",
        )
        response = self.client.post(reverse("password-reset"), {
            "email": "ADMIN@school.example",
        }, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["admin@school.example"])
        reset_url = mail.outbox[0].body.splitlines()
        link = next(line for line in reset_url if "localhost:5173" in line)
        query = parse_qs(urlparse(link).query)
        confirm = self.client.post(reverse("password-reset-confirm"), {
            "uid": query["uid"][0],
            "token": query["token"][0],
            "password": "New!SecurePassword2027",
            "confirm_password": "New!SecurePassword2027",
        }, format="json")
        self.assertEqual(confirm.status_code, 200, confirm.data)
        user.refresh_from_db()
        self.assertTrue(user.check_password("New!SecurePassword2027"))
        self.assertFalse(user.check_password("Old!SecurePassword2026"))

    def test_unknown_email_gets_same_generic_reset_response(self):
        response = self.client.post(reverse("password-reset"), {
            "email": "nobody@example.com",
        }, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertIn("If an account matches", response.data["message"])
        self.assertEqual(len(mail.outbox), 0)

    def test_invalid_password_reset_token_is_rejected(self):
        user = get_user_model().objects.create_user(
            username="invalid-reset-user", email="reset@school.example",
            password="Old!SecurePassword2026",
        )
        from django.utils.http import urlsafe_base64_encode
        from django.utils.encoding import force_bytes
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        response = self.client.post(reverse("password-reset-confirm"), {
            "uid": uid,
            "token": "invalid-token",
            "password": "New!SecurePassword2027",
            "confirm_password": "New!SecurePassword2027",
        }, format="json")
        self.assertEqual(response.status_code, 400)
        user.refresh_from_db()
        self.assertTrue(user.check_password("Old!SecurePassword2026"))


class AcademicCalendarAPITests(APITestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username="calendar-owner", password="test-password-123")
        self.workspace = Workspace.objects.create(
            name="Calendar School", slug="calendar-school", workspace_type="SCHOOL",
            sections=["PRIMARY"],
        )
        WorkspaceMembership.objects.create(workspace=self.workspace, user=self.owner, role="OWNER")
        self.client.force_authenticate(self.owner)

    def test_creating_academic_year_creates_exactly_three_terms(self):
        response = self.client.post(reverse("academic-calendar"), {
            "year": 2027, "starts_on": "2027-01-04", "ends_on": "2027-11-20",
            "is_active": True,
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual([term["name"] for term in response.data["terms"]], ["TERM_1", "TERM_2", "TERM_3"])
        self.assertTrue(response.data["is_active"])

    def test_only_one_academic_year_can_be_active(self):
        first = self.client.post(reverse("academic-calendar"), {"year": 2026, "is_active": True}, format="json")
        second = self.client.post(reverse("academic-calendar"), {"year": 2027}, format="json")
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 201)
        activated = self.client.post(reverse("academic-year-activate", args=[second.data["id"]]), {}, format="json")
        self.assertEqual(activated.status_code, 200)
        self.assertFalse(AcademicYear.objects.get(pk=first.data["id"]).is_active)
        self.assertTrue(AcademicYear.objects.get(pk=second.data["id"]).is_active)

    def test_admin_can_set_one_current_term_and_edit_dates(self):
        year = self.client.post(reverse("academic-calendar"), {"year": 2027}, format="json")
        term = year.data["terms"][1]
        updated = self.client.patch(reverse("academic-term", args=[term["id"]]), {
            "starts_on": "2027-05-01", "ends_on": "2027-08-10",
        }, format="json")
        self.assertEqual(updated.status_code, 200, updated.data)
        current = self.client.post(reverse("academic-term", args=[term["id"]]), {}, format="json")
        self.assertEqual(current.status_code, 200, current.data)
        self.assertTrue(current.data["is_current"])

    def test_teacher_cannot_create_academic_year(self):
        teacher = get_user_model().objects.create_user(username="calendar-teacher", password="test-password-123")
        WorkspaceMembership.objects.create(workspace=self.workspace, user=teacher, role="TEACHER")
        self.client.force_authenticate(teacher)
        response = self.client.post(reverse("academic-calendar"), {"year": 2027}, format="json")
        self.assertEqual(response.status_code, 403)
