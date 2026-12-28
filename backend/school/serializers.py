from django.db import transaction
from django.utils.text import slugify
from uuid import uuid4
from rest_framework import serializers
from .models import (
    GradeBand, GradingScale, SchoolClass, Student, Subject, Workspace, WorkspaceMembership,
)
from .tenancy import get_request_workspace


class GradeBandSerializer(serializers.ModelSerializer):
    class Meta:
        model = GradeBand
        fields = ["id", "label", "minimum_score", "maximum_score", "description", "points", "order"]


class GradingScaleSerializer(serializers.ModelSerializer):
    bands = GradeBandSerializer(many=True, read_only=True)

    class Meta:
        model = GradingScale
        fields = ["id", "name", "scale_type", "description", "minimum_score", "maximum_score", "is_active", "bands"]


class WorkspaceSerializer(serializers.ModelSerializer):
    role = serializers.SerializerMethodField()

    class Meta:
        model = Workspace
        fields = ["id", "name", "workspace_type", "sections", "role"]
        read_only_fields = ["id", "workspace_type", "role"]

    def get_role(self, obj):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return None
        membership = WorkspaceMembership.objects.filter(
            workspace=obj, user=request.user, is_active=True
        ).first()
        return membership.role if membership else None

    def create(self, validated_data):
        request = self.context["request"]
        name = validated_data["name"].strip()
        base_slug = slugify(name)[:170] or "school"
        slug = f"{base_slug}-{uuid4().hex[:8]}"
        with transaction.atomic():
            workspace = Workspace.objects.create(name=name, slug=slug, workspace_type=Workspace.WorkspaceType.SCHOOL, sections=validated_data["sections"])
            WorkspaceMembership.objects.create(workspace=workspace, user=request.user, role=WorkspaceMembership.Role.OWNER)
        return workspace

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Enter the school name.")
        return value

    def validate_sections(self, value):
        allowed = {"PRIMARY", "JUNIOR_SECONDARY", "SENIOR_SECONDARY"}
        if not isinstance(value, list) or not value:
            raise serializers.ValidationError("Select at least one education section.")
        if len(value) != len(set(value)):
            raise serializers.ValidationError("An education section can only be selected once.")
        if set(value) - allowed:
            raise serializers.ValidationError("One or more education sections are invalid.")
        return value


class SchoolClassSerializer(serializers.ModelSerializer):
    education_section = serializers.CharField(read_only=True)
    learner_count = serializers.IntegerField(source="students.count", read_only=True)

    class Meta:
        model = SchoolClass
        fields = ["id", "name", "grade", "education_section", "academic_year", "stream", "learner_count"]

    def validate(self, attrs):
        workspace = get_request_workspace(self.context["request"])
        grade = attrs.get("grade", self.instance.grade if self.instance else None)
        if grade is not None:
            section = "PRIMARY" if 1 <= grade <= 6 else "JUNIOR_SECONDARY" if 7 <= grade <= 9 else "SENIOR_SECONDARY"
            if section not in (workspace.sections or []):
                raise serializers.ValidationError({"grade": "This school has not enabled the education section for that grade."})
        return attrs

    def create(self, validated_data):
        validated_data["workspace"] = get_request_workspace(self.context["request"])
        return super().create(validated_data)


class StudentSerializer(serializers.ModelSerializer):
    school_class_name = serializers.StringRelatedField(source="school_class", read_only=True)

    class Meta:
        model = Student
        fields = ["id", "assessment_number", "first_name", "last_name", "school_class", "school_class_name", "is_active", "date_admitted"]

    def validate_assessment_number(self, value):
        value = value.strip()
        workspace = get_request_workspace(self.context["request"])
        queryset = Student.objects.filter(workspace=workspace, assessment_number__iexact=value)
        if self.instance:
            queryset = queryset.exclude(pk=self.instance.pk)
        if queryset.exists():
            raise serializers.ValidationError("This assessment number is already in use.")
        return value

    def validate(self, attrs):
        school_class = attrs.get("school_class", self.instance.school_class if self.instance else None)
        if school_class is None:
            raise serializers.ValidationError({"school_class": "Select a class for this learner."})
        workspace = get_request_workspace(self.context["request"])
        if school_class.workspace_id != workspace.id:
            raise serializers.ValidationError({"school_class": "Select a class belonging to your active school workspace."})
        attrs["workspace"] = workspace
        return attrs


class SubjectSerializer(serializers.ModelSerializer):
    class Meta:
        model = Subject
        fields = ["id", "code", "name", "is_active"]

    def validate_code(self, value):
        workspace = get_request_workspace(self.context["request"])
        queryset = Subject.objects.filter(workspace=workspace, code__iexact=value.strip())
        if self.instance:
            queryset = queryset.exclude(pk=self.instance.pk)
        if queryset.exists():
            raise serializers.ValidationError("This subject code is already in use in this school.")
        return value.strip()

    def validate_name(self, value):
        workspace = get_request_workspace(self.context["request"])
        queryset = Subject.objects.filter(workspace=workspace, name__iexact=value.strip())
        if self.instance:
            queryset = queryset.exclude(pk=self.instance.pk)
        if queryset.exists():
            raise serializers.ValidationError("This subject already exists in this school.")
        return value.strip()

    def create(self, validated_data):
        validated_data["workspace"] = get_request_workspace(self.context["request"])
        return super().create(validated_data)
