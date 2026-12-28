from rest_framework import filters, viewsets
from rest_framework.generics import ListAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from .models import GradingScale, SchoolClass, Student, Subject, SubscriptionPlan, Workspace, WorkspaceMembership
from .serializers import (
    GradingScaleSerializer, SchoolClassSerializer, StudentSerializer,
    SubjectSerializer, WorkspaceSerializer,
)


class GradingScaleListView(ListAPIView):
    """Expose the CBE eight-level scale for new assessments."""
    serializer_class = GradingScaleSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return GradingScale.objects.filter(
            is_active=True, scale_type=GradingScale.ScaleType.CBE
        ).prefetch_related("bands")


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
    search_fields = ["assessment_number", "first_name", "last_name", "school_class__name", "school_class__stream"]
    ordering_fields = ["assessment_number", "first_name", "last_name", "date_admitted"]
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


class SubscriptionPricingView(ListAPIView):
    """Legacy public pricing endpoint retained for backward compatibility."""
    permission_classes = [AllowAny]

    def list(self, request, *args, **kwargs):
        plans = {plan.code: plan for plan in SubscriptionPlan.objects.filter(is_active=True, billing_interval="MONTHLY", code__in=["school-one-section-monthly", "school-multi-section-monthly"])}
        one_price = plans.get("school-one-section-monthly")
        multi_price = plans.get("school-multi-section-monthly")
        return Response({
            "currency": "KES",
            "billing_interval": "MONTHLY",
            "sections": [
                {"code": "PRIMARY", "name": "Primary", "grades": list(range(1, 7))},
                {"code": "JUNIOR_SECONDARY", "name": "Junior Secondary", "grades": list(range(7, 10))},
                {"code": "SENIOR_SECONDARY", "name": "Senior Secondary", "grades": list(range(10, 13))},
            ],
            "school_pricing": [
                {"section_count": 1, "monthly_fee_kes": int(one_price.price_kes) if one_price else 300},
                {"section_count": 2, "monthly_fee_kes": int(multi_price.price_kes) if multi_price else 500},
                {"section_count": 3, "monthly_fee_kes": int(multi_price.price_kes) if multi_price else 500},
            ],
        })


class WorkspaceViewSet(viewsets.ModelViewSet):
    """List member workspaces and allow owners/admins to change selected sections."""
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
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("Only workspace owners or administrators can change education sections.")
        return super().partial_update(request, *args, **kwargs)
