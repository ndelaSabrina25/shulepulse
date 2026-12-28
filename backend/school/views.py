from rest_framework import filters, viewsets
from rest_framework.generics import ListAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import PermissionDenied
from .models import GradingScale, SchoolClass, Student, Subject, Workspace, WorkspaceMembership
from .serializers import (
    GradingScaleSerializer, SchoolClassSerializer, StudentSerializer,
    SubjectSerializer, WorkspaceSerializer,
)
from .tenancy import get_request_membership, get_request_workspace


class GradingScaleListView(ListAPIView):
    serializer_class = GradingScaleSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return GradingScale.objects.filter(
            is_active=True, scale_type=GradingScale.ScaleType.CBE
        ).prefetch_related("bands")


class SchoolClassViewSet(viewsets.ModelViewSet):
    serializer_class = SchoolClassSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["name", "stream"]
    ordering_fields = ["name", "academic_year", "stream"]
    ordering = ["-academic_year", "name", "stream"]

    def get_queryset(self):
        return SchoolClass.objects.filter(workspace=get_request_workspace(self.request))


class StudentViewSet(viewsets.ModelViewSet):
    serializer_class = StudentSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["assessment_number", "first_name", "last_name", "school_class__name", "school_class__stream"]
    ordering_fields = ["assessment_number", "first_name", "last_name", "date_admitted"]
    ordering = ["last_name", "first_name"]

    def get_queryset(self):
        return Student.objects.select_related("school_class").filter(
            workspace=get_request_workspace(self.request)
        )


class SubjectViewSet(viewsets.ModelViewSet):
    serializer_class = SubjectSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["code", "name"]
    ordering_fields = ["code", "name"]
    ordering = ["name"]

    def get_queryset(self):
        return Subject.objects.filter(workspace=get_request_workspace(self.request))


class WorkspaceViewSet(viewsets.ModelViewSet):
    serializer_class = WorkspaceSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_queryset(self):
        return Workspace.objects.filter(
            memberships__user=self.request.user,
            memberships__is_active=True,
            is_active=True,
        ).distinct()

    def partial_update(self, request, *args, **kwargs):
        membership = get_request_membership(request)
        if membership.role not in {"OWNER", "ADMIN"}:
            raise PermissionDenied("Only school owners and administrators can change workspace settings.")
        return super().partial_update(request, *args, **kwargs)
