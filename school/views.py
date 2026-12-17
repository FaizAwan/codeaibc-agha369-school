from django.contrib.auth import authenticate, login
from django.db.models import Avg, Count, Q, Sum
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .audit import log_action
from .models import Attendance, Exam, FeeChallan, Mark, ResultCard, Student, Subscription
from .serializers import LoginSerializer


class LoginView(APIView):
    permission_classes = []

    def post(self, request):
        s = LoginSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user = authenticate(request, username=s.validated_data["username"],
                            password=s.validated_data["password"])
        if user is None:
            return Response({"error": {"message": "Invalid username or password"}}, status=400)
        login(request, user)
        log_action(request, "login", user)
        return Response({"data": {"id": user.id, "name": user.get_full_name() or user.username,
                                  "role": user.role, "tenant_id": user.tenant_id}})


class MeView(APIView):
    def get(self, request):
        u = request.user
        return Response({"data": {"id": u.id, "name": u.get_full_name() or u.username,
                                   "role": u.role, "tenant_id": u.tenant_id}})


class AttendanceReportView(APIView):
    """Attendance % per student, computed from real rows."""

    def get(self, request):
        qs = Attendance.objects.all()
        if request.user.role != "super_admin":
            qs = qs.filter(tenant_id=request.user.tenant_id)
        student_id = request.query_params.get("student")
        if student_id:
            qs = qs.filter(student_id=student_id)
        rows = (qs.values("student_id", "student__name")
                .annotate(total=Count("id"),
                          present=Count("id", filter=Q(status__in=["present", "late"])))
                .order_by("student__name"))
        data = [{"student_id": r["student_id"], "student": r["student__name"],
                 "total": r["total"], "present": r["present"],
                 "percentage": round(r["present"] * 100.0 / r["total"], 2) if r["total"] else 0}
                for r in rows]
        return Response({"data": data})


class FeeReportView(APIView):
    """Fee totals per month: billed, collected, outstanding."""

    def get(self, request):
        qs = FeeChallan.objects.filter(status__in=["open", "paid", "partial"])
        if request.user.role != "super_admin":
            qs = qs.filter(tenant_id=request.user.tenant_id)
        rows = (qs.values("month")
                .annotate(billed=Sum("net_pkr"), collected=Sum("paid_pkr"))
                .order_by("-month")[:12])
        return Response({"data": [{"month": r["month"], "billed": r["billed"],
                                   "collected": r["collected"],
                                   "outstanding": (r["billed"] or 0) - (r["collected"] or 0)}
                                  for r in rows]})


class ResultCardView(APIView):
    """Generate (idempotently) and return one student's result card for an exam."""

    def post(self, request, pk):
        exam_id = request.data.get("exam")
        if not exam_id:
            return Response({"error": {"message": "exam is required"}}, status=400)
        marks = Mark.objects.filter(student_id=pk, exam_id=exam_id)
        if request.user.role != "super_admin":
            marks = marks.filter(tenant_id=request.user.tenant_id)
        student = Student.objects.filter(id=pk).first()
        if not student:
            return Response({"error": {"message": "Student not found"}}, status=404)
        total_obtained = sum(m.obtained for m in marks)
        total_max = sum(m.subject.max_marks for m in marks)
        pct = round(total_obtained * 100 / total_max, 2) if total_max else 0
        grade = "A+" if pct >= 90 else "A" if pct >= 80 else "B" if pct >= 70 else "C" if pct >= 60 else "F"
        card, _ = ResultCard.objects.update_or_create(
            exam_id=exam_id, student_id=pk,
            defaults={"tenant_id": student.tenant_id, "total_obtained": total_obtained,
                      "total_maximum": total_max, "percentage": pct, "grade": grade})
        return Response({"data": {"student": student.name, "percentage": pct, "grade": grade,
                                  "total_obtained": total_obtained, "total_maximum": total_max,
                                  "subjects": [{"subject": m.subject.name, "obtained": m.obtained,
                                                "max": m.subject.max_marks} for m in marks]}})

    def get(self, request, pk):
        return self.post(request, pk)