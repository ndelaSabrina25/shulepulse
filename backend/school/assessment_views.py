from django.db import transaction
from django.db.models import Q
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from .models import Assessment, AssessmentResult, Student
from .extended_models import TeacherAssignment
from .assessment_serializers import (
    AssessmentSerializer, AssessmentResultSerializer, BulkMarksItemSerializer,
)
from .tenancy import get_request_membership, get_request_workspace


class AssessmentViewSet(viewsets.ModelViewSet):
    serializer_class = AssessmentSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["title", "school_class__name", "subject__name", "term"]
    ordering_fields = ["assessment_date", "academic_year", "title"]
    ordering = ["-assessment_date", "title"]

    def get_queryset(self):
        membership = get_request_membership(self.request)
        queryset = Assessment.objects.select_related(
            "school_class", "subject", "grading_scale"
        ).prefetch_related("results").filter(school_class__workspace=membership.workspace)
        if membership.role == "TEACHER":
            allowed = Q(pk__in=[])
            for assignment in TeacherAssignment.objects.filter(membership=membership):
                allowed |= Q(school_class=assignment.school_class, subject=assignment.subject)
            queryset = queryset.filter(allowed)
        return queryset

    def _check_teacher_assignment(self, school_class, subject):
        membership = get_request_membership(self.request)
        if membership.role == "TEACHER" and not TeacherAssignment.objects.filter(
            membership=membership, school_class=school_class, subject=subject
        ).exists():
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("You can only manage assessments for your assigned classes and learning areas.")

    def perform_create(self, serializer):
        self._check_teacher_assignment(serializer.validated_data["school_class"], serializer.validated_data["subject"])
        serializer.save()

    def perform_update(self, serializer):
        self._check_teacher_assignment(
            serializer.validated_data.get("school_class", serializer.instance.school_class),
            serializer.validated_data.get("subject", serializer.instance.subject),
        )
        serializer.save()

    @action(detail=True, methods=["get", "post"], url_path="results")
    def results(self, request, pk=None):
        assessment = self.get_object()
        if request.method == "GET":
            results = assessment.results.select_related("student", "assessment__grading_scale")
            return Response(AssessmentResultSerializer(results, many=True).data)

        incoming = request.data.get("results", []) if isinstance(request.data, dict) else request.data
        if not isinstance(incoming, list):
            raise ValidationError({"results": "Submit a list of learner marks."})
        serializer = BulkMarksItemSerializer(data=incoming, many=True, context={"request": request})
        serializer.is_valid(raise_exception=True)
        student_ids = [item["student"].id for item in serializer.validated_data]
        if len(student_ids) != len(set(student_ids)):
            raise ValidationError({"results": "A learner can appear only once in this submission."})
        workspace = get_request_workspace(request)
        wrong_class = [
            item["student"].id
            for item in serializer.validated_data
            if item["student"].school_class_id != assessment.school_class_id
            or item["student"].workspace_id != workspace.id
        ]
        if wrong_class:
            raise ValidationError({
                "results": "Every learner must belong to the assessment class in this school workspace."
            })
        too_high = [
            item["student"].assessment_number
            for item in serializer.validated_data
            if item["score"] > assessment.maximum_score
        ]
        if too_high:
            raise ValidationError({
                "results": "Scores exceed the assessment maximum for: " + ", ".join(too_high)
            })

        with transaction.atomic():
            for item in serializer.validated_data:
                AssessmentResult.objects.update_or_create(
                    assessment=assessment,
                    student=item["student"],
                    defaults={"score": item["score"]},
                )
        saved = assessment.results.select_related("student", "assessment__grading_scale")
        return Response(
            AssessmentResultSerializer(saved, many=True).data,
            status=status.HTTP_200_OK,
        )
