import csv
from datetime import date
from decimal import Decimal
from io import BytesIO
from django.db import transaction
from django.db.models import Count, Avg, Sum, Q, F, ExpressionWrapper, FloatField
from django.http import HttpResponse
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied, ValidationError
from .models import Student, SchoolClass, Subject, Assessment, AssessmentResult, WorkspaceMembership
from .extended_models import (
    Strand, SubStrand, LearnerProgress, Guardian, LearnerGuardian,
    TeacherAssignment, AttendanceRecord, FeeAccount, FeeTransaction,
    Announcement, MessageDelivery,
)
from .tenancy import get_request_membership, get_request_workspace
from .services.grading import grade_percentage


def require_admin(membership):
    if membership.role not in {"OWNER", "ADMIN"}:
        raise PermissionDenied("Only school owners and administrators can perform this action.")


def require_teacher_or_admin(membership):
    if membership.role not in {"OWNER", "ADMIN", "TEACHER"}:
        raise PermissionDenied("Your account cannot perform this action.")


class DashboardView(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        workspace = get_request_workspace(request)
        learners = Student.objects.filter(workspace=workspace)
        classes = SchoolClass.objects.filter(workspace=workspace)
        assessments = Assessment.objects.filter(school_class__workspace=workspace)
        results = AssessmentResult.objects.filter(assessment__school_class__workspace=workspace)
        today = timezone.localdate()
        attendance = AttendanceRecord.objects.filter(workspace=workspace, attendance_date=today)
        return Response({
            "school": workspace.name, "sections": workspace.sections,
            "learners_total": learners.count(), "learners_active": learners.filter(is_active=True).count(),
            "classes_total": classes.count(), "subjects_total": Subject.objects.filter(workspace=workspace, is_active=True).count(),
            "teachers_total": WorkspaceMembership.objects.filter(workspace=workspace, role="TEACHER", is_active=True).count(),
            "assessments_total": assessments.count(), "marks_recorded": results.count(),
            "average_score_percentage": round(float(results.aggregate(v=Avg("score"))["v"] or 0), 2),
            "attendance_today": {"marked": attendance.count(), "present": attendance.filter(status="PRESENT").count(),
                "absent": attendance.filter(status="ABSENT").count(), "late": attendance.filter(status="LATE").count()},
            "fee_balance_total": str(sum((self._balance(a) for a in FeeAccount.objects.filter(workspace=workspace)), Decimal("0.00"))),
        })
    @staticmethod
    def _balance(account):
        totals = account.transactions.aggregate(charges=Sum("amount", filter=Q(kind="CHARGE")),
            payments=Sum("amount", filter=Q(kind="PAYMENT")), credits=Sum("amount", filter=Q(kind="CREDIT")))
        return (totals["charges"] or Decimal("0")) - (totals["payments"] or Decimal("0")) - (totals["credits"] or Decimal("0"))


class AnalyticsView(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        workspace = get_request_workspace(request)
        year = request.query_params.get("academic_year")
        term = request.query_params.get("term")
        assessments = Assessment.objects.filter(school_class__workspace=workspace)
        if year:
            assessments = assessments.filter(academic_year=year)
        if term:
            if term not in {"TERM_1", "TERM_2", "TERM_3"}:
                raise ValidationError({"term": "Choose Term 1, Term 2 or Term 3."})
            assessments = assessments.filter(term=term)
        membership = get_request_membership(request)
        if membership.role == "TEACHER":
            allowed = Q(pk__in=[])
            for assignment in TeacherAssignment.objects.filter(membership=membership):
                allowed |= Q(school_class=assignment.school_class, subject=assignment.subject)
            assessments = assessments.filter(allowed)
        results = AssessmentResult.objects.filter(assessment__in=assessments).select_related("assessment__subject", "assessment__school_class", "assessment__grading_scale", "student")
        percentage_expression = ExpressionWrapper(
            F("score") * 100.0 / F("assessment__maximum_score"),
            output_field=FloatField(),
        )
        by_subject = results.values("assessment__subject__name").annotate(
            entries=Count("id"), average=Avg("score"),
            average_percentage=Avg(percentage_expression),
        ).order_by("assessment__subject__name")
        by_class = results.values("assessment__school_class__name").annotate(
            entries=Count("id"), average=Avg("score"),
            average_percentage=Avg(percentage_expression),
        ).order_by("assessment__school_class__name")
        ranked_assessments = []
        for assessment in assessments.select_related("school_class", "subject").order_by("-assessment_date")[:12]:
            marks = list(AssessmentResult.objects.filter(assessment=assessment).select_related("student").order_by("-score", "student__last_name"))
            position = 0
            previous_score = None
            entries = []
            for index, mark in enumerate(marks, start=1):
                if previous_score is None or mark.score != previous_score:
                    position = index
                previous_score = mark.score
                pct = (mark.score / assessment.maximum_score * 100) if assessment.maximum_score else 0
                entries.append({"position": position, "learner": f"{mark.student.first_name} {mark.student.last_name}",
                    "assessment_number": mark.student.assessment_number, "score": str(mark.score),
                    "percentage": round(float(pct), 2)})
            ranked_assessments.append({"assessment_id": assessment.id, "assessment": assessment.title,
                "class": assessment.school_class.name, "learning_area": assessment.subject.name, "rankings": entries})
        # Use the already scoped assessment queryset so teacher analytics never
        # include progress from classes or learning areas they are not assigned.
        progress = LearnerProgress.objects.filter(workspace=workspace, assessment__in=assessments)
        progress_summary = list(progress.values("level").annotate(learners=Count("student", distinct=True)).order_by("level"))
        visible_learners = Student.objects.filter(workspace=workspace, is_active=True)
        if membership.role == "TEACHER":
            visible_class_ids = TeacherAssignment.objects.filter(
                membership=membership
            ).values_list("school_class_id", flat=True)
            visible_learners = visible_learners.filter(school_class_id__in=visible_class_ids)

        # CBE distribution is calculated from each recorded assessment percentage,
        # using that assessment's configured eight-level CBE scale.
        cbe_levels = ["EE1", "EE2", "ME1", "ME2", "AE1", "AE2", "BE1", "BE2"]
        cbe_distribution = {level: 0 for level in cbe_levels}
        for result in results:
            scale = result.assessment.grading_scale
            if scale.scale_type != "CBE_8" or not result.assessment.maximum_score:
                continue
            grade = grade_percentage(
                result.score, result.assessment.maximum_score, scale
            ).get("grade")
            if grade in cbe_distribution:
                cbe_distribution[grade] += 1

        missing_marks = []
        for assessment in assessments.select_related("school_class", "subject").order_by(
            "school_class__name", "subject__name", "assessment_date", "title"
        ):
            expected = Student.objects.filter(
                workspace=workspace, school_class=assessment.school_class, is_active=True
            ).count()
            recorded = AssessmentResult.objects.filter(assessment=assessment).count()
            missing_marks.append({
                "assessment_id": assessment.id,
                "class_name": assessment.school_class.name,
                "learning_area": assessment.subject.name,
                "assessment": assessment.title,
                "expected_learners": expected,
                "marks_recorded": recorded,
                "missing_marks": max(expected - recorded, 0),
            })
        return Response({
            "academic_year": year or "all",
            "overall": {"learners": visible_learners.count(),
                "assessments": assessments.count(), "marks": results.count(),
                "average_raw_score": round(float(results.aggregate(v=Avg("score"))["v"] or 0), 2),
                "average_percentage": round(float(results.aggregate(v=Avg(percentage_expression))["v"] or 0), 2)},
            "by_learning_area": [{"learning_area": x["assessment__subject__name"], "entries": x["entries"], "average_raw_score": round(float(x["average"] or 0),2), "average_percentage": round(float(x["average_percentage"] or 0),2)} for x in by_subject],
            "by_class": [{"class_name": x["assessment__school_class__name"], "entries": x["entries"], "average_raw_score": round(float(x["average"] or 0),2), "average_percentage": round(float(x["average_percentage"] or 0),2)} for x in by_class],
            "cbe_progress_levels": progress_summary,
            "cbe_assessment_distribution": cbe_distribution,
            "missing_marks": missing_marks,
            "assessment_rankings": ranked_assessments,
        })


class StrandsView(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        w=get_request_workspace(request)
        qs=Strand.objects.filter(workspace=w).select_related("subject")
        return Response([{"id":x.id,"subject":x.subject_id,"subject_name":x.subject.name,"code":x.code,"name":x.name} for x in qs])
    def post(self, request):
        m=get_request_membership(request); require_admin(m); w=m.workspace
        try: subject=Subject.objects.get(pk=request.data.get("subject"),workspace=w)
        except Subject.DoesNotExist: raise ValidationError({"subject":"Choose a learning area in this school."})
        obj=Strand.objects.create(workspace=w,subject=subject,code=str(request.data.get("code","")).strip(),name=str(request.data.get("name","")).strip())
        return Response({"id":obj.id,"subject":obj.subject_id,"code":obj.code,"name":obj.name},status=201)


class SubStrandsView(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        qs=SubStrand.objects.filter(workspace=get_request_workspace(request)).select_related("strand")
        return Response([{"id":x.id,"strand":x.strand_id,"strand_name":x.strand.name,"code":x.code,"name":x.name} for x in qs])
    def post(self, request):
        m=get_request_membership(request); require_admin(m)
        try: strand=Strand.objects.get(pk=request.data.get("strand"),workspace=m.workspace)
        except Strand.DoesNotExist: raise ValidationError({"strand":"Choose a strand in this school."})
        obj=SubStrand.objects.create(workspace=m.workspace,strand=strand,code=str(request.data.get("code","")).strip(),name=str(request.data.get("name","")).strip())
        return Response({"id":obj.id,"strand":obj.strand_id,"code":obj.code,"name":obj.name},status=201)


class LearnerProgressView(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        membership=get_request_membership(request); w=membership.workspace
        qs=LearnerProgress.objects.filter(workspace=w).select_related("student","sub_strand","assessment")
        if membership.role == "TEACHER":
            qs=qs.filter(assessment__school_class__teacher_assignments__membership=membership,assessment__subject__teacher_assignments__membership=membership).distinct()
        if request.query_params.get("student"): qs=qs.filter(student_id=request.query_params["student"])
        return Response([{"id":x.id,"student":x.student_id,"learner":f"{x.student.first_name} {x.student.last_name}",
            "assessment":x.assessment_id,"sub_strand":x.sub_strand_id,"sub_strand_name":x.sub_strand.name,
            "level":x.level,"teacher_comment":x.teacher_comment,"recorded_at":x.recorded_at} for x in qs])
    def post(self, request):
        m=get_request_membership(request); require_teacher_or_admin(m); w=m.workspace
        try:
            student=Student.objects.get(pk=request.data.get("student"),workspace=w)
            assessment=Assessment.objects.get(pk=request.data.get("assessment"),school_class__workspace=w)
            sub=SubStrand.objects.get(pk=request.data.get("sub_strand"),workspace=w)
        except (Student.DoesNotExist,Assessment.DoesNotExist,SubStrand.DoesNotExist):
            raise ValidationError("Select a learner, assessment and sub-strand belonging to this school.")
        if student.school_class_id != assessment.school_class_id or sub.strand.subject_id != assessment.subject_id:
            raise ValidationError("The learner, assessment and sub-strand must belong to the same class and learning area.")
        if m.role == "TEACHER" and not TeacherAssignment.objects.filter(membership=m,school_class=assessment.school_class,subject=assessment.subject).exists():
            raise PermissionDenied("You can only record progress for your assigned classes and learning areas.")
        level=request.data.get("level")
        if level not in {"EE","ME","AE","BE"}: raise ValidationError({"level":"Use EE, ME, AE or BE."})
        obj,_=LearnerProgress.objects.update_or_create(student=student,sub_strand=sub,assessment=assessment,
            defaults={"workspace":w,"level":level,"teacher_comment":str(request.data.get("teacher_comment","")),"recorded_by":request.user})
        return Response({"id":obj.id,"level":obj.level},status=201)


class AttendanceView(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        m=get_request_membership(request); w=m.workspace
        qs=AttendanceRecord.objects.filter(workspace=w).select_related("student","school_class")
        if m.role == "TEACHER": qs=qs.filter(school_class__teacher_assignments__membership=m).distinct()
        if request.query_params.get("date"): qs=qs.filter(attendance_date=request.query_params["date"])
        if request.query_params.get("class"): qs=qs.filter(school_class_id=request.query_params["class"])
        return Response([{"id":x.id,"student":x.student_id,"learner":f"{x.student.first_name} {x.student.last_name}",
            "assessment_number":x.student.assessment_number,"school_class":x.school_class_id,"class_name":x.school_class.name,
            "date":x.attendance_date,"status":x.status,"note":x.note} for x in qs])
    def post(self, request):
        m=get_request_membership(request); require_teacher_or_admin(m); w=m.workspace
        class_id=request.data.get("school_class"); day=request.data.get("date") or str(date.today())
        entries=request.data.get("records")
        if not isinstance(entries,list) or not entries: raise ValidationError({"records":"Submit a non-empty list of attendance records."})
        try: school_class=SchoolClass.objects.get(pk=class_id,workspace=w)
        except SchoolClass.DoesNotExist: raise ValidationError({"school_class":"Choose a class in this school."})
        if m.role == "TEACHER" and not TeacherAssignment.objects.filter(membership=m,school_class=school_class).exists():
            raise PermissionDenied("You can only mark attendance for your assigned classes.")
        valid={"PRESENT","ABSENT","LATE","EXCUSED"}
        with transaction.atomic():
            saved=[]
            for item in entries:
                try: student=Student.objects.get(pk=item.get("student"),workspace=w,school_class=school_class)
                except Student.DoesNotExist: raise ValidationError("Every learner must belong to the selected class.")
                status_value=item.get("status")
                if status_value not in valid: raise ValidationError({"status":"Use PRESENT, ABSENT, LATE or EXCUSED."})
                obj,_=AttendanceRecord.objects.update_or_create(student=student,attendance_date=day,
                    defaults={"workspace":w,"school_class":school_class,"status":status_value,"note":str(item.get("note","")),"marked_by":request.user})
                saved.append(obj)
        return Response({"saved":len(saved)},status=200)


class GuardianView(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        m=get_request_membership(request); require_admin(m); w=m.workspace
        return Response([{"id":g.id,"full_name":g.full_name,"phone_number":g.phone_number,"email":g.email,
            "relationship":g.relationship,"learners":[{"id":l.student_id,"name":f"{l.student.first_name} {l.student.last_name}","assessment_number":l.student.assessment_number} for l in g.learner_links.select_related("student")]}
            for g in Guardian.objects.filter(workspace=w).prefetch_related("learner_links__student")])
    def post(self, request):
        m=get_request_membership(request); require_admin(m); w=m.workspace
        try: student=Student.objects.get(pk=request.data.get("student"),workspace=w)
        except Student.DoesNotExist: raise ValidationError({"student":"Choose a learner in this school."})
        guardian=Guardian.objects.create(workspace=w,full_name=str(request.data.get("full_name","")).strip(),
            phone_number=str(request.data.get("phone_number","")).strip(),email=str(request.data.get("email","")).strip(),
            relationship=str(request.data.get("relationship","")).strip())
        LearnerGuardian.objects.create(student=student,guardian=guardian,is_primary=bool(request.data.get("is_primary",False)))
        return Response({"id":guardian.id,"full_name":guardian.full_name},status=201)


class TeacherAssignmentsView(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        membership = get_request_membership(request)
        qs = TeacherAssignment.objects.filter(
            membership__workspace=membership.workspace
        ).select_related("membership__user", "school_class", "subject")
        if membership.role == "TEACHER":
            qs = qs.filter(membership=membership)
        elif membership.role not in {"OWNER", "ADMIN"}:
            raise PermissionDenied("Your account cannot view teacher assignments.")
        return Response([{
            "id": x.id, "teacher_id": x.membership.user_id,
            "teacher": x.membership.user.username,
            "teacher_first_name": x.membership.user.first_name,
            "teacher_last_name": x.membership.user.last_name,
            "class_id": x.school_class_id, "class_name": x.school_class.name,
            "subject_id": x.subject_id, "subject": x.subject.name,
        } for x in qs])
    def post(self, request):
        m=get_request_membership(request); require_admin(m)
        try:
            membership=WorkspaceMembership.objects.get(pk=request.data.get("membership"),workspace=m.workspace,role="TEACHER",is_active=True)
            school_class=SchoolClass.objects.get(pk=request.data.get("school_class"),workspace=m.workspace)
            subject=Subject.objects.get(pk=request.data.get("subject"),workspace=m.workspace)
        except (WorkspaceMembership.DoesNotExist,SchoolClass.DoesNotExist,Subject.DoesNotExist):
            raise ValidationError("Select a teacher, class and learning area from this school.")
        obj,_=TeacherAssignment.objects.get_or_create(membership=membership,school_class=school_class,subject=subject,defaults={"assigned_by":request.user})
        return Response({"id":obj.id},status=201)


class FinanceView(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        m=get_request_membership(request); require_admin(m); w=m.workspace
        accounts=FeeAccount.objects.filter(workspace=w).select_related("student")
        rows=[]
        for a in accounts:
            sums=a.transactions.aggregate(charges=Sum("amount",filter=Q(kind="CHARGE")),payments=Sum("amount",filter=Q(kind="PAYMENT")),credits=Sum("amount",filter=Q(kind="CREDIT")))
            balance=(sums["charges"] or Decimal("0"))-(sums["payments"] or Decimal("0"))-(sums["credits"] or Decimal("0"))
            rows.append({"account":a.id,"student":a.student_id,"learner":f"{a.student.first_name} {a.student.last_name}","assessment_number":a.student.assessment_number,"academic_year":a.academic_year,"charges":str(sums["charges"] or 0),"payments":str(sums["payments"] or 0),"balance":str(balance)})
        return Response(rows)
    def post(self, request):
        m=get_request_membership(request); require_admin(m); w=m.workspace
        try: student=Student.objects.get(pk=request.data.get("student"),workspace=w)
        except Student.DoesNotExist: raise ValidationError({"student":"Choose a learner in this school."})
        year=int(request.data.get("academic_year") or date.today().year)
        account,_=FeeAccount.objects.get_or_create(workspace=w,student=student,academic_year=year)
        kind=request.data.get("kind"); amount=Decimal(str(request.data.get("amount","0")))
        if kind not in {"CHARGE","PAYMENT","CREDIT"} or amount<=0: raise ValidationError("Enter a valid transaction type and positive amount.")
        tx=FeeTransaction.objects.create(account=account,kind=kind,amount=amount,description=str(request.data.get("description","")).strip() or kind.title(),reference=str(request.data.get("reference","")).strip(),transaction_date=request.data.get("date") or date.today(),recorded_by=request.user)
        return Response({"transaction_id":tx.id,"account_id":account.id},status=201)


class AnnouncementView(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        w=get_request_workspace(request); qs=Announcement.objects.filter(workspace=w)
        if get_request_membership(request).role=="PARENT": qs=qs.filter(published=True)
        return Response([{"id":x.id,"title":x.title,"body":x.body,"target_section":x.target_section,"published":x.published,"created_at":x.created_at} for x in qs])
    def post(self, request):
        m=get_request_membership(request); require_admin(m)
        obj=Announcement.objects.create(workspace=m.workspace,title=str(request.data.get("title","")).strip(),body=str(request.data.get("body","")).strip(),target_section=str(request.data.get("target_section","")).strip(),published=bool(request.data.get("published",False)),published_at=timezone.now() if request.data.get("published") else None,created_by=request.user)
        return Response({"id":obj.id,"published":obj.published},status=201)


class ParentPortalView(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        links=LearnerGuardian.objects.filter(guardian__user=request.user,guardian__is_active=True).select_related("student","guardian","student__school_class")
        data=[]
        for link in links:
            student=link.student; w=student.workspace
            results=AssessmentResult.objects.filter(student=student).select_related("assessment","assessment__subject").order_by("-assessment__assessment_date")[:30]
            attendance=AttendanceRecord.objects.filter(student=student)
            fee_rows=[]
            for account in FeeAccount.objects.filter(student=student):
                totals=account.transactions.aggregate(charges=Sum("amount",filter=Q(kind="CHARGE")),payments=Sum("amount",filter=Q(kind="PAYMENT")),credits=Sum("amount",filter=Q(kind="CREDIT")))
                balance=(totals["charges"] or Decimal("0"))-(totals["payments"] or Decimal("0"))-(totals["credits"] or Decimal("0"))
                fee_rows.append({"academic_year":account.academic_year,"balance":str(balance)})
            notices=list(Announcement.objects.filter(workspace=w,published=True).filter(Q(target_section="")|Q(target_section=student.school_class.education_section)).values("id","title","body","published_at")[:10])
            data.append({"learner":{"id":student.id,"name":f"{student.first_name} {student.last_name}","assessment_number":student.assessment_number,"class":student.school_class.name},
                "assessments":[{"title":r.assessment.title,"learning_area":r.assessment.subject.name,"date":r.assessment.assessment_date,"score":str(r.score),"maximum":str(r.assessment.maximum_score)} for r in results],
                "attendance":{"marked":attendance.count(),"present":attendance.filter(status="PRESENT").count(),"absent":attendance.filter(status="ABSENT").count()},
                "fees":fee_rows,"announcements":notices})
        return Response({"children":data})


class LearnerReportView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, student_id):
        workspace = get_request_workspace(request)
        try:
            student = Student.objects.select_related("school_class", "workspace").get(
                pk=student_id, workspace=workspace
            )
        except Student.DoesNotExist:
            raise ValidationError("Learner not found in this school.")

        membership = get_request_membership(request)
        if membership.role == "TEACHER" and not TeacherAssignment.objects.filter(
            membership=membership, school_class=student.school_class
        ).exists():
            raise PermissionDenied("You can only download reports for learners in your assigned classes.")

        year = request.query_params.get("academic_year")
        term = request.query_params.get("term")
        if term and term not in {"TERM_1", "TERM_2", "TERM_3"}:
            raise ValidationError({"term": "Choose Term 1, Term 2 or Term 3."})
        report_assessments = Assessment.objects.filter(school_class=student.school_class)
        if year:
            report_assessments = report_assessments.filter(academic_year=year)
        if term:
            report_assessments = report_assessments.filter(term=term)
        if membership.role == "TEACHER":
            assigned_subject_ids = TeacherAssignment.objects.filter(
                membership=membership, school_class=student.school_class
            ).values_list("subject_id", flat=True)
            report_assessments = report_assessments.filter(subject_id__in=assigned_subject_ids)
        report_assessments = list(report_assessments.select_related(
            "subject", "grading_scale"
        ).order_by("academic_year", "term", "assessment_date", "subject__name", "title"))
        results_by_assessment = {
            result.assessment_id: result
            for result in AssessmentResult.objects.filter(
                student=student, assessment__in=report_assessments
            ).select_related("assessment__subject", "assessment__grading_scale")
        }
        results = list(results_by_assessment.values())
        buffer = BytesIO()
        document = SimpleDocTemplate(
            buffer, pagesize=A4, rightMargin=14*mm, leftMargin=14*mm,
            topMargin=14*mm, bottomMargin=14*mm
        )
        styles = getSampleStyleSheet()
        story = [
            Paragraph(student.workspace.name, styles["Title"]),
            Paragraph("LEARNER ACADEMIC TRANSCRIPT", styles["Heading2"]),
            Spacer(1, 8),
        ]
        details = [
            ["Learner", f"{student.first_name} {student.last_name}",
             "Assessment number", student.assessment_number],
            ["Class", student.school_class.name, "Academic year",
             year or str(student.school_class.academic_year)],
        ]
        info = Table(details, colWidths=[27*mm, 58*mm, 31*mm, 59*mm])
        info.setStyle(TableStyle([
            ("BACKGROUND", (0,0), (0,-1), colors.HexColor("#eaf1f8")),
            ("BACKGROUND", (2,0), (2,-1), colors.HexColor("#eaf1f8")),
            ("GRID", (0,0), (-1,-1), 0.4, colors.HexColor("#cbd5e1")),
            ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
            ("PADDING", (0,0), (-1,-1), 6),
        ]))
        story.extend([info, Spacer(1, 12)])

        if report_assessments:
            summary = {}
            for assessment in report_assessments:
                summary.setdefault(assessment.subject.name, {"assessments": 0, "percentages": []})
                summary[assessment.subject.name]["assessments"] += 1
                result = results_by_assessment.get(assessment.id)
                if result and assessment.maximum_score:
                    summary[assessment.subject.name]["percentages"].append(
                        result.score / assessment.maximum_score * 100
                    )
            summary_rows = [["Learning area", "Assessments", "Marks recorded", "Average percentage"]]
            for subject, values in sorted(summary.items()):
                percentages = values["percentages"]
                average = f"{(sum(percentages) / len(percentages)):.2f}%" if percentages else "—"
                summary_rows.append([subject, str(values["assessments"]),
                                     str(len(percentages)), average])
            summary_table = Table(summary_rows, repeatRows=1,
                                  colWidths=[57*mm, 30*mm, 35*mm, 53*mm])
            summary_table.setStyle(TableStyle([
                ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#17365d")),
                ("TEXTCOLOR", (0,0), (-1,0), colors.white),
                ("GRID", (0,0), (-1,-1), 0.35, colors.HexColor("#cbd5e1")),
                ("ROWBACKGROUNDS", (0,1), (-1,-1),
                 [colors.white, colors.HexColor("#f4f7fb")]),
                ("FONTSIZE", (0,0), (-1,-1), 8),
                ("PADDING", (0,0), (-1,-1), 5),
            ]))
            story.extend([Paragraph("Learning area summary", styles["Heading3"]),
                          summary_table, Spacer(1, 12)])

        rows = [["Year", "Term", "Assessment", "Learning area", "Score",
                 "Max", "Percent", "CBE level", "Position"]]
        for assessment in report_assessments:
            result = results_by_assessment.get(assessment.id)
            if result:
                percentage = (result.score / assessment.maximum_score * 100
                              if assessment.maximum_score else Decimal("0"))
                grade = grade_percentage(result.score, assessment.maximum_score,
                                         assessment.grading_scale)
                higher = AssessmentResult.objects.filter(
                    assessment=assessment, student__school_class=student.school_class,
                    score__gt=result.score
                ).count()
                score, percent, cbe_level, position = (
                    str(result.score), f"{percentage:.2f}%",
                    grade.get("grade") or "—", str(higher + 1)
                )
            else:
                score, percent, cbe_level, position = "—", "—", "—", "—"
            rows.append([
                str(assessment.academic_year),
                assessment.term.replace("_", " ").title(),
                assessment.title, assessment.subject.name, score,
                str(assessment.maximum_score), percent, cbe_level, position,
            ])
        if not results:
            rows.append(["—", "—", "No marks recorded yet", "—", "—", "—", "—", "—", "—"])
        marks = Table(rows, repeatRows=1,
                      colWidths=[12*mm, 15*mm, 31*mm, 29*mm, 14*mm,
                                 13*mm, 18*mm, 15*mm, 11*mm])
        marks.setStyle(TableStyle([
            ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#17365d")),
            ("TEXTCOLOR", (0,0), (-1,0), colors.white),
            ("GRID", (0,0), (-1,-1), 0.35, colors.HexColor("#cbd5e1")),
            ("ROWBACKGROUNDS", (0,1), (-1,-1),
             [colors.white, colors.HexColor("#f4f7fb")]),
            ("FONTSIZE", (0,0), (-1,-1), 6.5),
            ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
            ("PADDING", (0,0), (-1,-1), 4),
        ]))
        story.extend([Paragraph("Assessment-by-assessment record", styles["Heading3"]),
                      marks, Spacer(1, 10)])
        if results:
            all_percentages = [
                (r.score / r.assessment.maximum_score * 100)
                for r in results if r.assessment.maximum_score
            ]
            if all_percentages:
                average = sum(all_percentages) / len(all_percentages)
                story.append(Paragraph(
                    f"Overall average across recorded assessment entries: <b>{average:.2f}%</b>",
                    styles["Heading3"]
                ))
        story.extend([
            Spacer(1, 12),
            Paragraph(
                "This transcript lists assessments scheduled in the selected reporting period, "
                "including assessments where this learner has no recorded mark. A dash indicates "
                "that no mark has been recorded.",
                styles["Italic"
                ],
            ),
            Spacer(1, 8),
            Paragraph(f"Generated: {timezone.localtime():%d %B %Y, %H:%M}", styles["Normal"]),
        ])
        document.build(story)
        response = HttpResponse(buffer.getvalue(), content_type="application/pdf")
        response["Content-Disposition"] = (
            f'attachment; filename="shulepulse-transcript-{student.assessment_number}.pdf"'
        )
        return response


class GuardianInviteView(APIView):
    permission_classes = [IsAuthenticated]
    def post(self, request, guardian_id):
        m=get_request_membership(request); require_admin(m)
        try: guardian=Guardian.objects.get(pk=guardian_id,workspace=m.workspace)
        except Guardian.DoesNotExist: raise ValidationError("Guardian not found in this school.")
        if guardian.user_id: raise ValidationError("This guardian already has a portal account.")
        username=str(request.data.get("username","")).strip()
        email=str(request.data.get("email",guardian.email)).strip()
        if not username: raise ValidationError({"username":"Enter a parent portal username."})
        from django.contrib.auth import get_user_model
        from django.utils.crypto import get_random_string
        User=get_user_model()
        if User.objects.filter(username__iexact=username).exists(): raise ValidationError({"username":"This username is already in use."})
        password=get_random_string(18)
        user=User.objects.create_user(username=username,email=email,password=password)
        guardian.user=user
        guardian.email=email
        guardian.save(update_fields=["user","email"])
        return Response({"username":username,"temporary_password":password,"message":"Give this password to the guardian securely."},status=201)


class CommunicationQueueView(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        m=get_request_membership(request); require_admin(m)
        qs=MessageDelivery.objects.filter(workspace=m.workspace).select_related("guardian")
        return Response([{"id":x.id,"channel":x.channel,"recipient":x.recipient,"message":x.message,
            "status":x.status,"failure_reason":x.failure_reason,"created_at":x.created_at} for x in qs])
    def post(self, request):
        m=get_request_membership(request); require_admin(m)
        channel=request.data.get("channel","IN_APP")
        if channel not in {"SMS","EMAIL","IN_APP"}: raise ValidationError({"channel":"Choose SMS, EMAIL or IN_APP."})
        guardian_id=request.data.get("guardian")
        guardians=Guardian.objects.filter(workspace=m.workspace,is_active=True)
        if guardian_id: guardians=guardians.filter(pk=guardian_id)
        if not guardians.exists(): raise ValidationError({"guardian":"No matching active guardian was found."})
        message=str(request.data.get("message","")).strip()
        if not message: raise ValidationError({"message":"Enter a message."})
        created=[]
        for guardian in guardians:
            recipient=guardian.phone_number if channel=="SMS" else (guardian.email if channel=="EMAIL" else str(guardian.user_id or guardian.id))
            if not recipient: continue
            created.append(MessageDelivery.objects.create(workspace=m.workspace,guardian=guardian,channel=channel,
                recipient=recipient,message=message,created_by=request.user))
        return Response({"queued":len(created),"delivery":"Queued only; connect an SMS/email provider to send externally."},status=201)


class ClassReportView(APIView):
    """Download a class broadsheet with mark coverage and tie-aware rankings."""
    permission_classes = [IsAuthenticated]

    def get(self, request, class_id):
        workspace = get_request_workspace(request)
        try:
            school_class = SchoolClass.objects.get(pk=class_id, workspace=workspace)
        except SchoolClass.DoesNotExist:
            raise ValidationError("Class not found in this school.")

        membership = get_request_membership(request)
        if membership.role == "TEACHER" and not TeacherAssignment.objects.filter(
            membership=membership, school_class=school_class
        ).exists():
            raise PermissionDenied("You can only download reports for your assigned classes.")

        assessments = Assessment.objects.filter(school_class=school_class).select_related("subject")
        if membership.role == "TEACHER":
            assigned_subject_ids = TeacherAssignment.objects.filter(
                membership=membership, school_class=school_class
            ).values_list("subject_id", flat=True)
            assessments = assessments.filter(subject_id__in=assigned_subject_ids)
        elif membership.role not in {"OWNER", "ADMIN"}:
            raise PermissionDenied("Your account cannot download class broadsheets.")
        year = request.query_params.get("academic_year")
        term = request.query_params.get("term")
        if year:
            assessments = assessments.filter(academic_year=year)
        if term:
            if term not in {"TERM_1", "TERM_2", "TERM_3"}:
                raise ValidationError({"term": "Choose Term 1, Term 2 or Term 3."})
            assessments = assessments.filter(term=term)

        assessment_list = list(assessments)
        subject_names = sorted({assessment.subject.name for assessment in assessment_list})
        assessment_counts = {name: 0 for name in subject_names}
        for assessment in assessment_list:
            assessment_counts[assessment.subject.name] += 1

        learners = list(Student.objects.filter(
            workspace=workspace, school_class=school_class, is_active=True
        ).order_by("last_name", "first_name", "assessment_number"))
        marks = AssessmentResult.objects.filter(
            student__in=learners, assessment__in=assessment_list
        ).select_related("assessment__subject", "assessment")
        grouped = {}
        for mark in marks:
            key = (mark.student_id, mark.assessment.subject.name)
            grouped.setdefault(key, []).append(
                (mark.score / mark.assessment.maximum_score * 100)
                if mark.assessment.maximum_score else Decimal("0")
            )

        # Overall is the mean of learning-area averages with recorded marks.
        # A mark in every learning area is not required.
        overall_by_learner = {}
        for learner in learners:
            area_averages = []
            for subject in subject_names:
                values = grouped.get((learner.id, subject), [])
                if values:
                    area_averages.append(sum(values) / len(values))
            overall_by_learner[learner.id] = (
                sum(area_averages) / len(area_averages) if area_averages else None
            )

        ranked_values = [value for value in overall_by_learner.values() if value is not None]
        positions = {
            learner.id: (
                1 + sum(1 for other_value in ranked_values
                        if other_value > overall_by_learner[learner.id])
                if overall_by_learner[learner.id] is not None else None
            )
            for learner in learners
        }

        report_rows = []
        for learner in learners:
            row = [learner.assessment_number,
                   f"{learner.first_name} {learner.last_name}"]
            areas_with_marks = 0
            for subject in subject_names:
                values = grouped.get((learner.id, subject), [])
                average = sum(values) / len(values) if values else None
                expected = assessment_counts[subject]
                if average is not None:
                    areas_with_marks += 1
                    row.append(f"{average:.2f}% ({len(values)}/{expected})")
                else:
                    row.append(f"— (0/{expected})")
            overall = overall_by_learner[learner.id]
            row.extend([
                str(areas_with_marks),
                str(len(subject_names) - areas_with_marks),
                f"{overall:.2f}" if overall is not None else "",
                str(positions[learner.id]) if positions[learner.id] is not None else "",
            ])
            report_rows.append((overall, row))

        report_rows.sort(key=lambda item: (
            item[0] is None, -(item[0] or Decimal("0")), item[1][1].lower()
        ))
        headers = (
            ["Assessment number", "Learner"]
            + [f"{name} (average %; recorded/expected)" for name in subject_names]
            + [
                "Learning areas with marks",
                "Learning areas without marks",
                "Overall average across recorded learning areas (%)",
                "Position",
            ]
        )
        filename = f"shulepulse-{school_class.name.replace(' ', '-')}-broadsheet"
        if request.query_params.get("format", "").lower() == "pdf":
            buffer = BytesIO()
            document = SimpleDocTemplate(
                buffer, pagesize=(A4[1] * 1.414, A4[0] * 1.414),
                rightMargin=8 * mm, leftMargin=8 * mm,
                topMargin=8 * mm, bottomMargin=8 * mm,
                title=f"{school_class.name} class broadsheet",
            )
            styles = getSampleStyleSheet()
            story = [
                Paragraph("ShulePulse — Class Broadsheet", styles["Title"]),
                Paragraph(
                    f"{school_class.name} | Academic year: {year or 'All years'} | "
                    f"Term: {term.replace('_', ' ').title() if term else 'All terms'}",
                    styles["Normal"],
                ),
                Spacer(1, 5 * mm),
                Paragraph(
                    "Learning-area averages are percentages. Each cell shows average percentage "
                    "and recorded/expected assessment marks. Overall average is calculated across "
                    "learning areas with recorded marks; a mark in every learning area is not required. "
                    "A dash indicates no mark recorded.",
                    styles["小" if "小" in styles else "Normal"],
                ),
                Spacer(1, 4 * mm),
            ]
            table_data = [headers] + [row for _, row in report_rows]
            table = Table(table_data, repeatRows=1, hAlign="LEFT")
            table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#17365D")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 7),
                ("LEADING", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#B7C9D6")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#EEF3F8")]),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]))
            story.append(table)
            document.build(story)
            response = HttpResponse(buffer.getvalue(), content_type="application/pdf")
            response["Content-Disposition"] = f'attachment; filename="{filename}.pdf"'
            return response

        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="{filename}.csv"'
        writer = csv.writer(response)
        writer.writerow(headers)
        for _, row in report_rows:
            writer.writerow(row)
        return response
