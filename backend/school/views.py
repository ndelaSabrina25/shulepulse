from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.tokens import default_token_generator
from django.conf import settings
from django.core.mail import send_mail
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from urllib.parse import urlencode
import logging
from django.db import transaction
from django.utils.crypto import get_random_string
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.generics import ListAPIView
from rest_framework.views import APIView
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.permissions import AllowAny
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied, ValidationError
from .models import GradingScale, SchoolClass, Student, Subject, Workspace, WorkspaceMembership
from .serializers import (
    GradingScaleSerializer, SchoolClassSerializer, StudentSerializer,
    SubjectSerializer, WorkspaceSerializer, SchoolRegistrationSerializer,
)
from .tenancy import get_request_membership, get_request_workspace
from .extended_models import TeacherAssignment

logger = logging.getLogger(__name__)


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
        membership = get_request_membership(self.request)
        queryset = SchoolClass.objects.filter(workspace=membership.workspace)
        if membership.role == "TEACHER":
            queryset = queryset.filter(teacher_assignments__membership=membership).distinct()
        return queryset

    def _require_admin_for_structure_changes(self):
        membership = get_request_membership(self.request)
        if membership.role not in {"OWNER", "ADMIN"}:
            raise PermissionDenied("Only school administrators can create or change classes.")
    def perform_create(self, serializer):
        self._require_admin_for_structure_changes()
        serializer.save()
    def perform_update(self, serializer):
        self._require_admin_for_structure_changes()
        serializer.save()
    def perform_destroy(self, instance):
        self._require_admin_for_structure_changes()
        instance.delete()


class StudentViewSet(viewsets.ModelViewSet):
    serializer_class = StudentSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["assessment_number", "first_name", "last_name", "school_class__name", "school_class__stream"]
    ordering_fields = ["assessment_number", "first_name", "last_name", "date_admitted"]
    ordering = ["last_name", "first_name"]

    def get_queryset(self):
        membership = get_request_membership(self.request)
        queryset = Student.objects.select_related("school_class").filter(workspace=membership.workspace)
        if membership.role == "TEACHER":
            queryset = queryset.filter(school_class__teacher_assignments__membership=membership).distinct()
        return queryset

    def _check_class_permission(self, school_class):
        membership = get_request_membership(self.request)
        if membership.role == "TEACHER" and not TeacherAssignment.objects.filter(
            membership=membership, school_class=school_class
        ).exists():
            raise PermissionDenied("You can only manage learners in your assigned classes.")
    def perform_create(self, serializer):
        self._check_class_permission(serializer.validated_data["school_class"])
        serializer.save()
    def perform_update(self, serializer):
        self._check_class_permission(serializer.validated_data.get("school_class", serializer.instance.school_class))
        serializer.save()
    def perform_destroy(self, instance):
        self._check_class_permission(instance.school_class)
        # Preserve learner details and linked academic history by archiving.
        instance.is_active = False
        instance.save(update_fields=["is_active"])


class SubjectViewSet(viewsets.ModelViewSet):
    serializer_class = SubjectSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["code", "name"]
    ordering_fields = ["code", "name"]
    ordering = ["name"]

    def get_queryset(self):
        membership = get_request_membership(self.request)
        queryset = Subject.objects.filter(workspace=membership.workspace)
        if membership.role == "TEACHER":
            queryset = queryset.filter(teacher_assignments__membership=membership).distinct()
        return queryset

    def _require_admin_for_structure_changes(self):
        membership = get_request_membership(self.request)
        if membership.role not in {"OWNER", "ADMIN"}:
            raise PermissionDenied("Only school administrators can create or change learning areas.")
    def perform_create(self, serializer):
        self._require_admin_for_structure_changes()
        serializer.save()
    def perform_update(self, serializer):
        self._require_admin_for_structure_changes()
        serializer.save()
    def perform_destroy(self, instance):
        self._require_admin_for_structure_changes()
        instance.delete()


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
                {"id": item.user_id, "membership_id": item.id, "username": item.user.username,
                 "email": item.user.email, "first_name": item.user.first_name, "last_name": item.user.last_name,
                 "designation": item.get_designation_display() if item.designation else "",
                 "teaching_areas": list(item.teaching_areas.order_by("name").values_list("name", flat=True))}
                for item in teachers
            ])

        username = str(request.data.get("username", "")).strip()
        email = str(request.data.get("email", "")).strip()
        first_name = str(request.data.get("first_name", "")).strip()
        last_name = str(request.data.get("last_name", "")).strip()
        designation = str(request.data.get("designation", "")).strip()
        teaching_area_ids = request.data.get("teaching_areas", [])
        valid_designations = {choice for choice, _ in WorkspaceMembership.Designation.choices}
        if designation and designation not in valid_designations:
            raise ValidationError({"designation": "Choose a valid teacher designation."})
        if not isinstance(teaching_area_ids, list) or any(not str(value).isdigit() for value in teaching_area_ids):
            raise ValidationError({"teaching_areas": "Select valid learning areas."})
        teaching_area_ids = list(dict.fromkeys(int(value) for value in teaching_area_ids))
        selected_subjects = Subject.objects.filter(workspace=workspace, is_active=True, id__in=teaching_area_ids)
        if selected_subjects.count() != len(teaching_area_ids):
            raise ValidationError({"teaching_areas": "Select learning areas belonging to this school."})
        if not username:
            raise ValidationError({"username": "Enter a username for the teacher."})
        if not first_name or not last_name:
            raise ValidationError({"name": "Enter the teacher's first and last names."})
        User = get_user_model()
        if User.objects.filter(username__iexact=username).exists():
            raise ValidationError({"username": "This username is already in use."})

        temporary_password = get_random_string(16)
        with transaction.atomic():
            teacher = User.objects.create_user(
                username=username, email=email, first_name=first_name, last_name=last_name, password=temporary_password
            )
            teacher_membership = WorkspaceMembership.objects.create(
                workspace=workspace, user=teacher,
                role=WorkspaceMembership.Role.TEACHER,
                designation=designation,
            )
            teacher_membership.teaching_areas.set(selected_subjects)
        return Response({
            "id": teacher.id,
            "username": teacher.username,
            "email": teacher.email,
            "temporary_password": temporary_password,
            "message": "Give this temporary password to the teacher securely. Email delivery is not configured.",
        }, status=status.HTTP_201_CREATED)


class SchoolRegistrationView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        serializer = SchoolRegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        owner, workspace = serializer.save()
        owner_email = getattr(settings, "SHULEPULSE_OWNER_EMAIL", "")
        if owner_email:
            try:
                send_mail(
                    subject=f"New school registered: {workspace.name}",
                    message=(
                        f"A new school has registered on ShulePulse.\n\n"
                        f"School: {workspace.name}\n"
                        f"Administrator: {owner.get_full_name() or owner.username}\n"
                        f"Username: {owner.username}\n"
                        f"Email: {owner.email}\n"
                        f"Registration ID: {workspace.id}"
                    ),
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[owner_email],
                    fail_silently=False,
                )
            except Exception:
                logger.exception("Platform owner registration alert failed for workspace %s", workspace.id)
        try:
            send_mail(
                subject=f"Welcome to ShulePulse — {workspace.name}",
                message=(
                    f"Hello {owner.first_name or owner.username},\n\n"
                    f"Your school workspace for {workspace.name} has been created successfully. "
                    f"You can now sign in using your username and password.\n\n"
                    f"ShulePulse"
                ),
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[owner.email],
                fail_silently=False,
            )
        except Exception:
            logger.exception("School registration confirmation failed for workspace %s", workspace.id)
        return Response({
            "message": "School account created successfully. You can now sign in.",
            "username": owner.username,
            "workspace": {"id": workspace.id, "name": workspace.name},
        }, status=status.HTTP_201_CREATED)


class PasswordResetRequestView(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "password_reset"
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        email = str(request.data.get("email", "")).strip().lower()
        User = get_user_model()
        matches = list(User.objects.filter(email__iexact=email, is_active=True)[:2]) if email else []
        # Always return the same response; do not disclose whether an account exists.
        if len(matches) == 1:
            user = matches[0]
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            token = default_token_generator.make_token(user)
            frontend_url = getattr(settings, "FRONTEND_URL", "http://localhost:5173").rstrip("/")
            reset_url = f"{frontend_url}/?{urlencode({'uid': uid, 'token': token})}"
            try:
                send_mail(
                    subject="Reset your ShulePulse password",
                    message=(
                        f"Hello {user.first_name or user.username},\n\n"
                        f"We received a request to reset your ShulePulse password. "
                        f"Use this secure link within {settings.PASSWORD_RESET_TIMEOUT // 60} minutes:\n"
                        f"{reset_url}\n\n"
                        "If you did not request this, you can ignore this email."
                    ),
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[user.email],
                    fail_silently=False,
                )
            except Exception:
                logger.exception("Password reset email could not be sent")
        return Response({
            "message": "If an account matches that email address, a password reset link has been sent."
        }, status=status.HTTP_200_OK)


class PasswordResetConfirmView(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "password_reset"
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        uid = str(request.data.get("uid", ""))
        token = str(request.data.get("token", ""))
        password = str(request.data.get("password", ""))
        confirm_password = str(request.data.get("confirm_password", ""))
        if not password or password != confirm_password:
            return Response({"confirm_password": "Enter matching new passwords."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            user_id = force_str(urlsafe_base64_decode(uid))
            user = get_user_model().objects.get(pk=user_id, is_active=True)
        except (TypeError, ValueError, OverflowError, get_user_model().DoesNotExist):
            return Response({"token": "This password reset link is invalid or has expired."}, status=status.HTTP_400_BAD_REQUEST)
        if not default_token_generator.check_token(user, token):
            return Response({"token": "This password reset link is invalid or has expired."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            password_validation.validate_password(password, user=user)
        except DjangoValidationError as exc:
            return Response({"password": list(exc.messages)}, status=status.HTTP_400_BAD_REQUEST)
        user.set_password(password)
        user.save(update_fields=["password"])
        return Response({"message": "Your password has been reset. You can now sign in."}, status=status.HTTP_200_OK)
