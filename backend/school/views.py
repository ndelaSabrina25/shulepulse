from rest_framework import generics
from rest_framework.permissions import AllowAny
from .models import GradingScale
from .serializers import GradingScaleSerializer


class GradingScaleListView(generics.ListAPIView):
    """List active grading scales and their configured score bands."""
    serializer_class = GradingScaleSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        return GradingScale.objects.filter(is_active=True).prefetch_related("bands")
