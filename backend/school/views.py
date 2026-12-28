from rest_framework import filters, viewsets
from rest_framework.generics import ListAPIView
from rest_framework.permissions import IsAuthenticated
from .models import GradingScale, SchoolClass, Student, Subject
from .serializers import (
    GradingScaleSerializer, SchoolClassSerializer, StudentSerializer,
    SubjectSerializer,
)


class GradingScaleListView(ListAPIView):
    """List active grading scales and their configured score bands."""
    serializer_class = GradingScaleSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return GradingScale.objects.filter(is_active=True).prefetch_related("bands")


class SchoolClassViewSet(viewsets.ModelViewSet):
    """Authenticated class and stream management."""
    serializer_class = SchoolClassSerializer
    permission_classes = [IsAuthenticated]
    queryset = SchoolClass.objects.all()
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["name", "stream"]
    ordering_fields = ["name", "academic_year", "stream"]
    ordering = ["-academic_year", "name", "stream"]


class StudentViewSet(viewsets.ModelViewSet):
    """Authenticated learner registration and record management."""
    serializer_class = StudentSerializer
    permission_classes = [IsAuthenticated]
    queryset = Student.objects.select_related("school_class").all()
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["admission_number", "first_name", "last_name", "school_class__name", "school_class__stream"]
    ordering_fields = ["admission_number", "first_name", "last_name", "date_admitted"]
    ordering = ["last_name", "first_name"]


class SubjectViewSet(viewsets.ModelViewSet):
    """Authenticated subject catalogue management."""
    serializer_class = SubjectSerializer
    permission_classes = [IsAuthenticated]
    queryset = Subject.objects.all()
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["code", "name"]
    ordering_fields = ["code", "name"]
    ordering = ["name"]
