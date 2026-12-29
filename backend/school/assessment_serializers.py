from rest_framework import serializers
from .models import Assessment, AssessmentResult, GradingScale, Student
from .extended_models import AcademicYear
from .services.grading import grade_percentage
from .tenancy import get_request_workspace


class AssessmentSerializer(serializers.ModelSerializer):
    class_name = serializers.StringRelatedField(source="school_class", read_only=True)
    subject_name = serializers.CharField(source="subject.name", read_only=True)
    grading_scale_name = serializers.CharField(source="grading_scale.name", read_only=True)
    result_count = serializers.IntegerField(source="results.count", read_only=True)
    submission_status = serializers.SerializerMethodField()
    submitted_at = serializers.SerializerMethodField()

    class Meta:
        model = Assessment
        fields = [
            "id", "title", "school_class", "class_name", "subject", "subject_name",
            "grading_scale", "grading_scale_name", "academic_year", "term",
            "assessment_date", "maximum_score", "result_count", "submission_status", "submitted_at",
        ]

    def get_submission_status(self, obj):
        submission = getattr(obj, "mark_submission", None)
        return submission.status if submission else "DRAFT"

    def get_submitted_at(self, obj):
        submission = getattr(obj, "mark_submission", None)
        return submission.submitted_at if submission else None

    def validate(self, attrs):
        school_class = attrs.get("school_class", getattr(self.instance, "school_class", None))
        subject = attrs.get("subject", getattr(self.instance, "subject", None))
        grading_scale = attrs.get("grading_scale", getattr(self.instance, "grading_scale", None))
        year = attrs.get("academic_year", getattr(self.instance, "academic_year", None))
        workspace = get_request_workspace(self.context["request"])
        if school_class and school_class.workspace_id != workspace.id:
            raise serializers.ValidationError({"school_class": "Select a class in your active school workspace."})
        if subject and subject.workspace_id != workspace.id:
            raise serializers.ValidationError({"subject": "Select a subject in your active school workspace."})
        if school_class and year and school_class.academic_year != year:
            raise serializers.ValidationError({"academic_year": "The academic year must match the selected class."})
        assessment_date = attrs.get("assessment_date", getattr(self.instance, "assessment_date", None))
        if year is not None:
            calendar_year = AcademicYear.objects.filter(workspace=workspace, year=year).first()
            if calendar_year:
                term_name = attrs.get("term", getattr(self.instance, "term", None))
                term_record = calendar_year.terms.filter(name=term_name).first()
                if term_record is None:
                    raise serializers.ValidationError({"term": "Select one of the three terms configured for this academic year."})
                if assessment_date and term_record.starts_on and assessment_date < term_record.starts_on:
                    raise serializers.ValidationError({"assessment_date": "The assessment date is before the selected term starts."})
                if assessment_date and term_record.ends_on and assessment_date > term_record.ends_on:
                    raise serializers.ValidationError({"assessment_date": "The assessment date is after the selected term ends."})
        if subject and not subject.is_active:
            raise serializers.ValidationError({"subject": "Select an active subject."})
        if grading_scale and (
            grading_scale.scale_type != GradingScale.ScaleType.CBE or not grading_scale.is_active
        ):
            raise serializers.ValidationError({"grading_scale": "ShulePulse assessments use the active CBE eight-level grading scale."})
        maximum = attrs.get("maximum_score", getattr(self.instance, "maximum_score", 100))
        if maximum <= 0:
            raise serializers.ValidationError({"maximum_score": "Maximum score must be greater than zero."})
        return attrs


class AssessmentResultSerializer(serializers.ModelSerializer):
    student_name = serializers.SerializerMethodField()
    assessment_number = serializers.CharField(source="student.assessment_number", read_only=True)
    percentage = serializers.SerializerMethodField()
    grade = serializers.SerializerMethodField()
    grade_description = serializers.SerializerMethodField()

    class Meta:
        model = AssessmentResult
        fields = ["id", "student", "student_name", "assessment_number", "score", "percentage", "grade", "grade_description"]
        read_only_fields = ["id", "student_name", "assessment_number", "percentage", "grade", "grade_description"]

    def get_student_name(self, obj):
        return f"{obj.student.first_name} {obj.student.last_name}"

    def _grade(self, obj):
        try:
            return grade_percentage(obj.score, obj.assessment.maximum_score, obj.assessment.grading_scale)
        except ValueError:
            return {"percentage": None, "grade": None, "description": None}

    def get_percentage(self, obj):
        return self._grade(obj)["percentage"]

    def get_grade(self, obj):
        return self._grade(obj)["grade"]

    def get_grade_description(self, obj):
        return self._grade(obj)["description"]


class BulkMarksItemSerializer(serializers.Serializer):
    student = serializers.PrimaryKeyRelatedField(queryset=Student.objects.none())
    score = serializers.DecimalField(max_digits=7, decimal_places=2, min_value=0)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request:
            self.fields["student"].queryset = Student.objects.filter(
                workspace=get_request_workspace(request), is_active=True
            )
