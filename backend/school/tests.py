from datetime import date
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APITestCase
from .models import GradeBand, GradingScale, SchoolClass, Student, Subject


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
            admission_number="SP001", first_name="Amina", last_name="Otieno",
            school_class=self.school_class, date_admitted=date(2026, 1, 10),
        )
        self.other_student = Student.objects.create(
            admission_number="SP002", first_name="Brian", last_name="Ouma",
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
