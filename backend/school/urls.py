from django.urls import path
from .views import GradingScaleListView

urlpatterns = [
    path("grading-scales/", GradingScaleListView.as_view(), name="grading-scale-list"),
]
