from decimal import Decimal
from io import BytesIO

from django.http import HttpResponse
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Assessment, AssessmentResult, SchoolClass, Student, Subject
from .transcript_models import LearnerSubjectComment, LearnerReportRemarks
from .extended_models import TeacherAssignment
from .services.grading import grade_percentage
from .tenancy import get_request_membership, get_request_workspace


VALID_TERMS = {"TERM_1", "TERM_2", "TERM_3"}

def _automatic_subject_comment(grade, subject_name):
    """Generate a supportive subject comment from the CBE achievement level."""
    if not grade:
        return ""
    swahili = "kiswahili" in subject_name.lower() or "swahili" in subject_name.lower()
    comments = {
        "EE1": "Hongera sana! Unaonyesha umahiri wa hali ya juu. Endelea hivyo hivyo." if swahili else "Excellent achievement! You demonstrate outstanding mastery. Keep it up.",
        "EE2": "Hongera! Unaonyesha umahiri mzuri sana. Endelea kujitahidi." if swahili else "Very good achievement! You demonstrate strong understanding. Keep working hard.",
        "ME1": "Vizuri! Unaelewa dhana nyingi. Jitahidi kufikia kiwango cha juu zaidi." if swahili else "Good progress! You understand most concepts. Keep working towards a higher level.",
        "ME2": "Vizuri, lakini unahitaji kufanya mazoezi zaidi ili kuimarisha uelewa." if swahili else "You are making progress. More practice will strengthen your understanding.",
        "AE1": "Unaendelea vizuri. Jitahidi zaidi ili kuimarisha umahiri wako." if swahili else "You are developing your skills. More effort and practice will improve your achievement.",
        "AE2": "Unahitaji kuongeza juhudi na kufanya mazoezi mara kwa mara." if swahili else "You need to put in more effort and practise regularly to improve.",
        "BE1": "Unahitaji msaada na mazoezi zaidi. Usikate tamaa." if swahili else "You need additional support and regular practice. Do not give up.",
        "BE2": "Unahitaji kujitahidi zaidi na kupata mwongozo wa karibu." if swahili else "You need focused support, guidance and consistent practice to make progress.",
    }
    return comments.get(grade, "")



def _learner_and_period(request, student_id):
    workspace = get_request_workspace(request)
    try:
        student = Student.objects.select_related("school_class", "workspace").get(
            pk=student_id, workspace=workspace
        )
    except Student.DoesNotExist:
        raise ValidationError("Learner not found in this school.")
    membership = get_request_membership(request)
    if membership.role not in {"OWNER", "ADMIN", "TEACHER"}:
        raise PermissionDenied("Your account cannot access learner academic reports.")
    if membership.role == "TEACHER" and not TeacherAssignment.objects.filter(
        membership=membership, school_class=student.school_class
    ).exists():
        raise PermissionDenied("You can only access reports for learners in your assigned classes.")
    year = request.query_params.get("academic_year") or request.data.get("academic_year")
    term = request.query_params.get("term") or request.data.get("term")
    if not year:
        year = student.school_class.academic_year
    try:
        year = int(year)
    except (TypeError, ValueError):
        raise ValidationError({"academic_year": "Enter a valid academic year."})
    if term and term not in VALID_TERMS:
        raise ValidationError({"term": "Choose Term 1, Term 2 or Term 3."})
    return workspace, student, membership, year, term


class LearnerSubjectCommentsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, student_id):
        workspace, student, membership, year, term = _learner_and_period(request, student_id)
        comments = LearnerSubjectComment.objects.filter(
            workspace=workspace, student=student, academic_year=year
        )
        if term:
            comments = comments.filter(term=term)
        if membership.role == "TEACHER":
            assigned = TeacherAssignment.objects.filter(
                membership=membership, school_class=student.school_class
            ).values_list("subject_id", flat=True)
            comments = comments.filter(subject_id__in=assigned)
        return Response([{
            "id": item.id, "subject": item.subject_id, "subject_name": item.subject.name,
            "academic_year": item.academic_year, "term": item.term,
            "comment": item.comment,
        } for item in comments.select_related("subject")])

    def post(self, request, student_id):
        workspace, student, membership, year, term = _learner_and_period(request, student_id)
        if not term:
            raise ValidationError({"term": "Choose a term before saving a subject comment."})
        try:
            subject = Subject.objects.get(
                pk=request.data.get("subject"), workspace=workspace, is_active=True
            )
        except Subject.DoesNotExist:
            raise ValidationError({"subject": "Choose an active learning area in this school."})
        if membership.role == "TEACHER" and not TeacherAssignment.objects.filter(
            membership=membership, school_class=student.school_class, subject=subject
        ).exists():
            raise PermissionDenied("You can only comment on your assigned learning areas.")
        if not Assessment.objects.filter(
            school_class=student.school_class, subject=subject,
            academic_year=year, term=term
        ).exists():
            raise ValidationError("There is no assessment for this learning area in the selected term.")
        comment = str(request.data.get("comment", "")).strip()
        if len(comment) > 3000:
            raise ValidationError({"comment": "Keep the teacher comment under 3,000 characters."})
        item, _ = LearnerSubjectComment.objects.update_or_create(
            student=student, subject=subject, academic_year=year, term=term,
            defaults={"workspace": workspace, "comment": comment, "recorded_by": request.user},
        )
        return Response({
            "id": item.id, "subject": subject.id, "subject_name": subject.name,
            "academic_year": year, "term": term, "comment": item.comment,
        }, status=200)


class LearnerReportRemarksView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, student_id):
        workspace, student, membership, year, term = _learner_and_period(request, student_id)
        remarks = LearnerReportRemarks.objects.filter(
            workspace=workspace, student=student, academic_year=year
        )
        if term:
            remarks = remarks.filter(term=term)
        return Response([{
            "id": item.id, "academic_year": item.academic_year, "term": item.term,
            "class_teacher_remarks": item.class_teacher_remarks,
            "principal_remarks": item.principal_remarks,
        } for item in remarks])

    def post(self, request, student_id):
        workspace, student, membership, year, term = _learner_and_period(request, student_id)
        if not term:
            raise ValidationError({"term": "Choose a term before saving report remarks."})
        existing = LearnerReportRemarks.objects.filter(
            workspace=workspace, student=student, academic_year=year, term=term
        ).first()
        class_text = str(request.data.get("class_teacher_remarks", existing.class_teacher_remarks if existing else "")).strip()
        principal_text = str(request.data.get("principal_remarks", existing.principal_remarks if existing else "")).strip()
        if len(class_text) > 3000 or len(principal_text) > 3000:
            raise ValidationError("Each remarks section must be under 3,000 characters.")
        if membership.role == "TEACHER":
            if not TeacherAssignment.objects.filter(
                membership=membership, school_class=student.school_class
            ).exists():
                raise PermissionDenied("You are not assigned to this learner's class.")
            if "principal_remarks" in request.data:
                raise PermissionDenied("Only a school owner or administrator can enter principal remarks.")
            principal_text = existing.principal_remarks if existing else ""
        item, _ = LearnerReportRemarks.objects.update_or_create(
            student=student, academic_year=year, term=term,
            defaults={
                "workspace": workspace, "class_teacher_remarks": class_text,
                "principal_remarks": principal_text, "updated_by": request.user,
            },
        )
        return Response({
            "id": item.id, "academic_year": year, "term": term,
            "class_teacher_remarks": item.class_teacher_remarks,
            "principal_remarks": item.principal_remarks,
        })


class LearnerTranscriptPDFView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, student_id):
        workspace, student, membership, year, term = _learner_and_period(request, student_id)
        assessments = Assessment.objects.filter(
            school_class=student.school_class, academic_year=year
        ).select_related("subject", "grading_scale")
        if term:
            assessments = assessments.filter(term=term)
        if membership.role == "TEACHER":
            assigned_ids = TeacherAssignment.objects.filter(
                membership=membership, school_class=student.school_class
            ).values_list("subject_id", flat=True)
            assessments = assessments.filter(subject_id__in=assigned_ids)
        assessments = list(assessments.order_by("subject__name", "assessment_date", "title"))
        results = {
            item.assessment_id: item
            for item in AssessmentResult.objects.filter(
                student=student, assessment__in=assessments
            ).select_related("assessment")
        }

        # One report row per learning area, with the average of recorded assessment percentages.
        areas = {}
        for assessment in assessments:
            area = areas.setdefault(assessment.subject_id, {
                "name": assessment.subject.name, "percentages": [],
                "scales": [], "assessments": 0,
            })
            area["assessments"] += 1
            area["scales"].append(assessment.grading_scale)
            result = results.get(assessment.id)
            if result and assessment.maximum_score:
                area["percentages"].append(
                    Decimal(str(result.score)) * Decimal("100") / Decimal(str(assessment.maximum_score))
                )

        buffer = BytesIO()
        document = SimpleDocTemplate(
            buffer, pagesize=landscape(A4), rightMargin=12*mm, leftMargin=12*mm,
            topMargin=10*mm, bottomMargin=10*mm,
            title=f"{student.first_name} {student.last_name} academic report",
        )
        styles = getSampleStyleSheet()
        small = ParagraphStyle("TranscriptSmall", parent=styles["BodyText"], fontSize=7.5, leading=9)
        heading = ParagraphStyle("TranscriptHeading", parent=styles["Heading3"], textColor=colors.HexColor("#17365d"), spaceAfter=5)
        story = [
            Paragraph(workspace.name, styles["Title"]),
            Paragraph("LEARNER ACADEMIC REPORT", styles["Heading2"]),
            Paragraph(f"{year} · {term.replace('_', ' ').title() if term else 'All terms'}", styles["Heading3"]),
            Spacer(1, 5*mm),
        ]
        info = Table([
            ["Learner", f"{student.first_name} {student.last_name}", "Admission / assessment no.", student.assessment_number],
            ["Class", student.school_class.name, "Academic year", str(year)],
        ], colWidths=[32*mm, 65*mm, 48*mm, 90*mm])
        info.setStyle(TableStyle([
            ("BACKGROUND", (0,0), (0,-1), colors.HexColor("#eaf1f8")),
            ("BACKGROUND", (2,0), (2,-1), colors.HexColor("#eaf1f8")),
            ("GRID", (0,0), (-1,-1), .4, colors.HexColor("#cbd5e1")),
            ("VALIGN", (0,0), (-1,-1), "MIDDLE"), ("PADDING", (0,0), (-1,-1), 6),
        ]))
        story.extend([info, Spacer(1, 7*mm), Paragraph("Learning area performance", heading)])

        rows = [[
            Paragraph("<b>Learning area</b>", small),
            Paragraph("<b>Average mark</b>", small),
            Paragraph("<b>CBE level</b>", small),
            Paragraph("<b>Teacher's comments</b>", small),
        ]]
        for subject_id, area in sorted(areas.items(), key=lambda pair: pair[1]["name"].lower()):
            percentages = area["percentages"]
            if percentages:
                average = sum(percentages) / len(percentages)
                scale = area["scales"][-1]
                grade = grade_percentage(average, Decimal("100"), scale).get("grade") or "—"
                average_text = f"{average:.2f}%"
            else:
                grade, average_text = "—", "No mark recorded"
            comment = _automatic_subject_comment(grade, area["name"])
            rows.append([
                Paragraph(area["name"], small), Paragraph(average_text, small),
                Paragraph(grade, small), Paragraph(comment.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br/>"), small),
            ])
        if len(rows) == 1:
            rows.append([Paragraph("No learning areas scheduled for this period.", small), "", "", ""])
        marks = Table(rows, colWidths=[55*mm, 35*mm, 30*mm, 115*mm], repeatRows=1, hAlign="LEFT")
        marks.setStyle(TableStyle([
            ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#17365d")),
            ("TEXTCOLOR", (0,0), (-1,0), colors.white),
            ("GRID", (0,0), (-1,-1), .4, colors.HexColor("#cbd5e1")),
            ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#f4f7fb")]),
            ("VALIGN", (0,0), (-1,-1), "TOP"),
            ("LEFTPADDING", (0,0), (-1,-1), 7), ("RIGHTPADDING", (0,0), (-1,-1), 7),
            ("TOPPADDING", (0,0), (-1,-1), 7), ("BOTTOMPADDING", (0,0), (-1,-1), 7),
            ("FONTSIZE", (0,0), (-1,-1), 8),
        ]))
        story.extend([
            marks, Spacer(1, 8*mm),
            Paragraph("Class teacher's remarks", heading),
            Paragraph("<br/><br/><br/>", styles["BodyText"]),
            Paragraph("Class teacher's signature: __________________________________________", small),
            Spacer(1, 5*mm),
            Paragraph("Head of institution's remarks", heading),
            Paragraph("<br/><br/><br/>", styles["BodyText"]),
            Paragraph("Head of institution's signature: _____________________________   Official stamp: __________________", small),
            Spacer(1, 8*mm),
        ])
        signature = Table([
            ["Parent/guardian's signature: ______________________________", "Closing date: __________________", "Opening date: __________________"],
            [f"Report generated: {timezone.localtime():%d %B %Y}", "", ""],
        ], colWidths=[110*mm, 65*mm, 65*mm])
        signature.setStyle(TableStyle([
            ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
            ("FONTSIZE", (0,0), (-1,-1), 8),
            ("TOPPADDING", (0,0), (-1,-1), 5), ("BOTTOMPADDING", (0,0), (-1,-1), 5),
        ]))
        story.append(signature)
        document.build(story)
        response = HttpResponse(buffer.getvalue(), content_type="application/pdf")
        response["Content-Disposition"] = (
            f'attachment; filename="shulepulse-transcript-{student.assessment_number}.pdf"'
        )
        return response


class AssessmentLearnerCommentsView(APIView):
    """Bulk entry of one learner's term comment for the assessment learning area."""
    permission_classes = [IsAuthenticated]

    def _assessment(self, request, assessment_id):
        workspace = get_request_workspace(request)
        try:
            assessment = Assessment.objects.select_related("school_class", "subject").get(
                pk=assessment_id, school_class__workspace=workspace
            )
        except Assessment.DoesNotExist:
            raise ValidationError("Assessment not found in this school.")
        membership = get_request_membership(request)
        if membership.role not in {"OWNER", "ADMIN", "TEACHER"}:
            raise PermissionDenied("Your account cannot manage subject comments.")
        if membership.role == "TEACHER" and not TeacherAssignment.objects.filter(
            membership=membership, school_class=assessment.school_class,
            subject=assessment.subject
        ).exists():
            raise PermissionDenied("You are not assigned to this class and learning area.")
        return workspace, assessment, membership

    def get(self, request, assessment_id):
        workspace, assessment, membership = self._assessment(request, assessment_id)
        comments = LearnerSubjectComment.objects.filter(
            workspace=workspace, student__school_class=assessment.school_class,
            subject=assessment.subject, academic_year=assessment.academic_year,
            term=assessment.term,
        ).select_related("student")
        return Response([{
            "student": item.student_id,
            "student_name": f"{item.student.first_name} {item.student.last_name}",
            "comment": item.comment,
        } for item in comments])

    def post(self, request, assessment_id):
        workspace, assessment, membership = self._assessment(request, assessment_id)
        entries = request.data.get("comments", []) if isinstance(request.data, dict) else request.data
        if not isinstance(entries, list):
            raise ValidationError({"comments": "Submit a list of learner comments."})
        seen = set()
        saved = []
        for entry in entries:
            try:
                learner = Student.objects.get(
                    pk=entry.get("student"), workspace=workspace,
                    school_class=assessment.school_class, is_active=True,
                )
            except (Student.DoesNotExist, TypeError, ValueError):
                raise ValidationError("Every comment must belong to an active learner in this class.")
            if learner.id in seen:
                raise ValidationError({"comments": "A learner can appear only once."})
            seen.add(learner.id)
            comment = str(entry.get("comment", "")).strip()
            if len(comment) > 3000:
                raise ValidationError({"comment": "Keep each teacher comment under 3,000 characters."})
            item, _ = LearnerSubjectComment.objects.update_or_create(
                student=learner, subject=assessment.subject,
                academic_year=assessment.academic_year, term=assessment.term,
                defaults={
                    "workspace": workspace, "comment": comment,
                    "recorded_by": request.user,
                },
            )
            saved.append({
                "student": learner.id, "student_name": f"{learner.first_name} {learner.last_name}",
                "comment": item.comment,
            })
        return Response(saved)
