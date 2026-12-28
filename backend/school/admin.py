from django.contrib import admin
from .models import SchoolClass, Student


@admin.register(SchoolClass)
class SchoolClassAdmin(admin.ModelAdmin):
    list_display = ("name", "academic_year", "stream")
    search_fields = ("name", "stream")


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ("admission_number", "first_name", "last_name", "school_class", "is_active")
    list_filter = ("school_class", "is_active")
    search_fields = ("admission_number", "first_name", "last_name")
