from rest_framework import serializers
from .models import GradeBand, GradingScale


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
