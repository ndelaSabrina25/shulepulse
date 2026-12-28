from rest_framework import serializers
from .models import (
    GradeBand, GradingScale, SchoolClass, Student, Subject,
)


class GradeBandSerializer(serializers.ModelSerializer):
    class Meta:
        model = GradeBand
        fields = ["id", "label", "minimum_score", "maximum_score", "description", "points", "order"]


class GradingScaleSerializer(serializers.ModelSerializer):
    bands = GradeBandSerializer(many=True, read_only=True)

    class Meta:
        model = GradingScale
        fields = [
            "id", "name", "scale_type", "description", "minimum_score",
            "maximum_score", "is_active", "bands",
        ]


class SchoolClassSerializer(serializers.ModelSerializer):
    learner_count = serializers.IntegerField(source="students.count", read_only=True)

    class Meta:
        model = SchoolClass
        fields = ["id", "name", "academic_year", "stream", "learner_count"]


class StudentSerializer(serializers.ModelSerializer):
    school_class_name = serializers.StringRelatedField(source="school_class", read_only=True)

    class Meta:
        model = Student
        fields = [
            "id", "admission_number", "first_name", "last_name",
            "school_class", "school_class_name", "is_active", "date_admitted",
        ]

    def validate_admission_number(self, value):
        value = value.strip()
        queryset = Student.objects.filter(admission_number__iexact=value)
        if self.instance:
            queryset = queryset.exclude(pk=self.instance.pk)
        if queryset.exists():
            raise serializers.ValidationError("This admission number is already in use.")
        return value

    def validate(self, attrs):
        school_class = attrs.get(
            "school_class",
            self.instance.school_class if self.instance else None,
        )
        if school_class is None:
            raise serializers.ValidationError({"school_class": "Select a class for this learner."})
        return attrs


class SubjectSerializer(serializers.ModelSerializer):
    class Meta:
        model = Subject
        fields = ["id", "code", "name", "is_active"]
