from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils.crypto import get_random_string
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.generics import ListAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied, ValidationError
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
        workspace = self.get_object()
        membership = WorkspaceMembership.objects.filter(
            workspace=workspace, user=request.user, is_active=True
        ).first()
        if not membership or membership.role not in {"OWNER", "ADMIN"}:
            raise PermissionDenied("Only school owners and administrators can change workspace settings.")
        return super().partial_update(request, *args, **kwargs)

    @action(detail=True, methods=["get", "post"], url_path="teachers")
    def teachers(self, request, pk=None):
        workspace = self.get_object()
        membership = WorkspaceMembership.objects.filter(
            workspace=workspace, user=request.user, is_active=True
        ).first()
        if not membership or membership.role not in {"OWNER", "ADMIN"}:
            raise PermissionDenied("Only school owners and administrators can manage teacher accounts.")

        if request.method == "GET":
            teachers = WorkspaceMembership.objects.filter(
                workspace=workspace, is_active=True, role="TEACHER"
            ).select_related("user").order_by("user__username")
            return Response([
                {"id": item.user_id, "membership_id": item.id, "username": item.user.username, "email": item.user.email}
                for item in teachers
            ])

        username = str(request.data.get("username", "")).strip()
        email = str(request.data.get("email", "")).strip()
        if not username:
            raise ValidationError({"username": "Enter a username for the teacher."})
        User = get_user_model()
        if User.objects.filter(username__iexact=username).exists():
            raise ValidationError({"username": "This username is already in use."})

        temporary_password = get_random_string(16)
        with transaction.atomic():
            teacher = User.objects.create_user(
                username=username, email=email, password=temporary_password
            )
            WorkspaceMembership.objects.create(
                workspace=workspace, user=teacher,
                role=WorkspaceMembership.Role.TEACHER,
            )
        return Response({
            "id": teacher.id,
            "username": teacher.username,
            "email": teacher.email,
            "temporary_password": temporary_password,
            "message": "Give this temporary password to the teacher securely. Email delivery is not configured.",
        }, status=status.HTTP_201_CREATED)
