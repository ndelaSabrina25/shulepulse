from django.contrib import admin
from .models import (
    Assessment, AssessmentResult, GradeBand, GradingScale,
    SchoolClass, Student, Subject, Subscription, SubscriptionPlan,
    Workspace, WorkspaceMembership,
)


@admin.register(Workspace)
class WorkspaceAdmin(admin.ModelAdmin):
    list_display = ("name", "workspace_type", "sections", "monthly_fee_kes", "country", "is_active", "created_at")
    list_filter = ("workspace_type", "country", "is_active")
    search_fields = ("name", "slug", "email", "phone_number")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(WorkspaceMembership)
class WorkspaceMembershipAdmin(admin.ModelAdmin):
    list_display = ("workspace", "user", "role", "is_active", "joined_at")
    list_filter = ("role", "is_active", "workspace__workspace_type")
    search_fields = ("workspace__name", "user__username", "user__email")


@admin.register(SubscriptionPlan)
class SubscriptionPlanAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "billing_interval", "price_kes", "max_learners", "is_active")
    list_filter = ("billing_interval", "is_active")
    search_fields = ("name", "code")


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ("workspace", "plan", "status", "current_period_start", "current_period_end")
    list_filter = ("status", "plan", "provider")
    search_fields = ("workspace__name", "provider_reference")


@admin.register(SchoolClass)
class SchoolClassAdmin(admin.ModelAdmin):
    list_display = ("name", "grade", "education_section", "stream", "academic_year")
    list_filter = ("academic_year",)
    search_fields = ("name", "stream")


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ("assessment_number", "first_name", "last_name", "school_class", "is_active")
    list_filter = ("school_class", "is_active")
    search_fields = ("assessment_number", "first_name", "last_name")


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "is_active")
    list_filter = ("is_active",)
    search_fields = ("code", "name")


class GradeBandInline(admin.TabularInline):
    model = GradeBand
    extra = 0


@admin.register(GradingScale)
class GradingScaleAdmin(admin.ModelAdmin):
    list_display = ("name", "scale_type", "minimum_score", "maximum_score", "is_active")
    list_filter = ("scale_type", "is_active")
    inlines = [GradeBandInline]


@admin.register(GradeBand)
class GradeBandAdmin(admin.ModelAdmin):
    list_display = ("grading_scale", "label", "minimum_score", "maximum_score", "points")
    list_filter = ("grading_scale",)


class AssessmentResultInline(admin.TabularInline):
    model = AssessmentResult
    extra = 0


@admin.register(Assessment)
class AssessmentAdmin(admin.ModelAdmin):
    list_display = ("title", "school_class", "subject", "academic_year", "term", "assessment_date")
    list_filter = ("academic_year", "term", "school_class", "subject")
    inlines = [AssessmentResultInline]


@admin.register(AssessmentResult)
class AssessmentResultAdmin(admin.ModelAdmin):
    list_display = ("student", "assessment", "score")
    list_filter = ("assessment__academic_year", "assessment__term", "assessment__subject")
    search_fields = ("student__assessment_number", "student__first_name", "student__last_name")
