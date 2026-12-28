from datetime import date
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APITestCase
from .models import EducationSection, GradeBand, GradingScale, SchoolClass, Student, Subject, Workspace, WorkspaceMembership


class AssessmentMarksAPITests(APITestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="teacher", password="test-password-123"
        )
        self.client.force_authenticate(self.user)
        self.school_class = SchoolClass.objects.create(
            name="Grade 10", academic_year=2026, stream="East"
        )
        self.other_class = SchoolClass.objects.create(
            name="Grade 10", academic_year=2026, stream="West"
        )
        self.student = Student.objects.create(
            assessment_number="SP001", first_name="Amina", last_name="Otieno",
            school_class=self.school_class, date_admitted=date(2026, 1, 10),
        )
        self.other_student = Student.objects.create(
            assessment_number="SP002", first_name="Brian", last_name="Ouma",
            school_class=self.other_class, date_admitted=date(2026, 1, 10),
        )
        self.subject = Subject.objects.create(code="MAT", name="Mathematics")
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



class EducationSectionsAndPricingTests(APITestCase):
    def test_public_pricing_lists_the_three_cbe_sections(self):
        response = self.client.get(reverse("subscription-pricing"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [(item["code"], item["grades"]) for item in response.data["sections"]],
            [
                ("PRIMARY", list(range(1, 7))),
                ("JUNIOR_SECONDARY", list(range(7, 10))),
                ("SENIOR_SECONDARY", list(range(10, 13))),
            ],
        )
        self.assertEqual(
            [item["monthly_fee_kes"] for item in response.data["school_pricing"]],
            [300, 500, 500],
        )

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

    def test_school_workspace_fee_depends_on_selected_section_count(self):
        one = Workspace(
            name="One Section School", slug="one-section-school",
            workspace_type="SCHOOL", sections=["PRIMARY"],
        )
        two = Workspace(
            name="Two Section School", slug="two-section-school",
            workspace_type="SCHOOL", sections=["PRIMARY", "JUNIOR_SECONDARY"],
        )
        three = Workspace(
            name="Three Section School", slug="three-section-school",
            workspace_type="SCHOOL",
            sections=["PRIMARY", "JUNIOR_SECONDARY", "SENIOR_SECONDARY"],
        )
        self.assertEqual(one.monthly_fee_kes, 300)
        self.assertEqual(two.monthly_fee_kes, 500)
        self.assertEqual(three.monthly_fee_kes, 500)

    def test_owner_can_create_workspace_and_select_two_sections(self):
        user = get_user_model().objects.create_user(
            username="school-owner", password="test-password-123"
        )
        self.client.force_authenticate(user)
        response = self.client.post(
            reverse("workspace-list"),
            {
                "name": "Sample School",
                "sections": ["PRIMARY", "JUNIOR_SECONDARY"],
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["monthly_fee_kes"], 500)
        workspace = Workspace.objects.get(name="Sample School")
        self.assertEqual(workspace.sections, ["PRIMARY", "JUNIOR_SECONDARY"])
        self.assertTrue(
            WorkspaceMembership.objects.filter(
                workspace=workspace, user=user, role="OWNER"
            ).exists()
        )
