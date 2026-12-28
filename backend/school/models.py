"""Core school data models. More academic models will follow."""
from django.db import models


class SchoolClass(models.Model):
    name = models.CharField(max_length=80, unique=True)
    academic_year = models.PositiveSmallIntegerField()
    stream = models.CharField(max_length=30, blank=True)

    class Meta:
        ordering = ["academic_year", "name"]
        verbose_name_plural = "classes"

    def __str__(self):
        return f"{self.name} ({self.academic_year})"


class Student(models.Model):
    admission_number = models.CharField(max_length=30, unique=True)
    first_name = models.CharField(max_length=80)
    last_name = models.CharField(max_length=80)
    school_class = models.ForeignKey(
        SchoolClass, on_delete=models.PROTECT, related_name="students"
    )
    is_active = models.BooleanField(default=True)
    date_admitted = models.DateField()

    class Meta:
        ordering = ["last_name", "first_name"]

    def __str__(self):
        return f"{self.admission_number} — {self.first_name} {self.last_name}"
