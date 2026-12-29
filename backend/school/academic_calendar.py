"""API views for each school's academic calendar."""
from django.db import transaction
from rest_framework import serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import NotFound

from .extended_models import AcademicYear, AcademicTerm
from .tenancy import get_request_membership


class AcademicYearInputSerializer(serializers.Serializer):
    year = serializers.IntegerField(min_value=2000, max_value=2100)
    starts_on = serializers.DateField(required=False, allow_null=True)
    ends_on = serializers.DateField(required=False, allow_null=True)
    is_active = serializers.BooleanField(required=False, default=False)

    def validate(self, attrs):
        start, end = attrs.get("starts_on"), attrs.get("ends_on")
        if start and end and end < start:
            raise serializers.ValidationError({"ends_on": "Academic year end date must be on or after its start date."})
        return attrs


class AcademicTermInputSerializer(serializers.Serializer):
    starts_on = serializers.DateField(required=False, allow_null=True)
    ends_on = serializers.DateField(required=False, allow_null=True)

    def validate(self, attrs):
        start = attrs.get("starts_on", self.instance.starts_on)
        end = attrs.get("ends_on", self.instance.ends_on)
        if start and end and end < start:
            raise serializers.ValidationError({"ends_on": "Term end date must be on or after its start date."})
        year = self.instance.academic_year
        if start and year.starts_on and start < year.starts_on:
            raise serializers.ValidationError({"starts_on": "A term cannot start before its academic year."})
        if end and year.ends_on and end > year.ends_on:
            raise serializers.ValidationError({"ends_on": "A term cannot end after its academic year."})
        return attrs


def serialize_academic_year(item):
    return {
        "id": item.id,
        "year": item.year,
        "starts_on": item.starts_on,
        "ends_on": item.ends_on,
        "is_active": item.is_active,
        "terms": [{
            "id": term.id,
            "name": term.name,
            "label": term.get_name_display(),
            "starts_on": term.starts_on,
            "ends_on": term.ends_on,
            "is_current": term.is_current,
        } for term in item.terms.all()],
    }


class AcademicCalendarView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        membership = get_request_membership(request)
        years = AcademicYear.objects.filter(workspace=membership.workspace).prefetch_related("terms")
        return Response([serialize_academic_year(item) for item in years])

    def post(self, request):
        membership = get_request_membership(request)
        if membership.role not in {"OWNER", "ADMIN"}:
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("Only school administrators can create academic years.")
        serializer = AcademicYearInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        with transaction.atomic():
            if AcademicYear.objects.filter(workspace=membership.workspace, year=data["year"]).exists():
                raise serializers.ValidationError({"year": "This academic year already exists."})
            if data.get("is_active"):
                AcademicYear.objects.filter(workspace=membership.workspace, is_active=True).update(is_active=False)
            year = AcademicYear.objects.create(workspace=membership.workspace, **data)
            AcademicTerm.objects.bulk_create([
                AcademicTerm(academic_year=year, name=name)
                for name in AcademicTerm.TermName.values
            ])
        return Response(serialize_academic_year(year), status=201)


class AcademicYearActivateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, year_id):
        membership = get_request_membership(request)
        if membership.role not in {"OWNER", "ADMIN"}:
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("Only school administrators can change the active academic year.")
        with transaction.atomic():
            year = AcademicYear.objects.filter(pk=year_id, workspace=membership.workspace).first()
            if year is None:
                raise NotFound("Academic year not found in this school.")
            AcademicYear.objects.filter(workspace=membership.workspace, is_active=True).exclude(pk=year.pk).update(is_active=False)
            year.is_active = True
            year.save(update_fields=["is_active"])
        return Response(serialize_academic_year(year))


class AcademicTermView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, term_id):
        membership = get_request_membership(request)
        if membership.role not in {"OWNER", "ADMIN"}:
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("Only school administrators can edit term dates.")
        term = AcademicTerm.objects.filter(pk=term_id, academic_year__workspace=membership.workspace).select_related("academic_year").first()
        if term is None:
            raise NotFound("Term not found in this school.")
        serializer = AcademicTermInputSerializer(term, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        for field, value in serializer.validated_data.items():
            setattr(term, field, value)
        term.full_clean()
        term.save()
        return Response({
            "id": term.id, "name": term.name, "label": term.get_name_display(),
            "starts_on": term.starts_on, "ends_on": term.ends_on, "is_current": term.is_current,
        })

    def post(self, request, term_id):
        membership = get_request_membership(request)
        if membership.role not in {"OWNER", "ADMIN"}:
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("Only school administrators can set the current term.")
        with transaction.atomic():
            term = AcademicTerm.objects.filter(pk=term_id, academic_year__workspace=membership.workspace).select_related("academic_year").first()
            if term is None:
                raise NotFound("Term not found in this school.")
            AcademicTerm.objects.filter(academic_year=term.academic_year, is_current=True).exclude(pk=term.pk).update(is_current=False)
            term.is_current = True
            term.save(update_fields=["is_current"])
        return Response({
            "id": term.id, "name": term.name, "label": term.get_name_display(),
            "starts_on": term.starts_on, "ends_on": term.ends_on, "is_current": term.is_current,
        })
