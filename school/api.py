"""One registry drives every module's CRUD viewset: list with search,
filter, sort and pagination, plus detail, create, update and delete."""
from django.db import connection, models, transaction as db_transaction
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from . import serializers as ser
from .audit import log_action
from .models import (
    Admission, Attendance, AuditLog, BookLoan, Branch, Certificate, ContactMessage, Event,
    Exam, Expense, FeeChallan, FeePayment, FeeStructure, Homework, HostelRoom, LibraryBook,
    Mark, Notification, Parent, PayrollEntry, Plan, ResultCard, Scholarship, SchoolClass,
    SchoolSetting, Section, StaffAttendance, Student, Subject, Subscription,
    SubscriptionPayment, Teacher, Tenant, TimetableSlot, TransportRoute,
)
from .permissions import NO_HARD_DELETE_MODELS, RolePermission


class TenantScopedViewSet(viewsets.ModelViewSet):
    """Base viewset: every queryset is filtered to the caller's tenant."""
    permission_classes = [RolePermission]
    module = None  # set by the registry

    def get_queryset(self):
        qs = super().get_queryset()
        model = self.queryset.model
        user = self.request.user
        if user.role == "super_admin":
            if model is not Tenant and hasattr(model, "tenant_id"):
                tenant_id = self.request.query_params.get("tenant")
                if tenant_id:
                    qs = qs.filter(tenant_id=tenant_id)
            return qs
        if hasattr(model, "tenant_id"):
            qs = qs.filter(tenant_id=user.tenant_id)
        # Scope students and parents to their own records.
        if model is Student and user.role == "student":
            qs = qs.filter(id=user.student_id) if user.student_id else qs.none()
        if model is Student and user.role == "parent" and user.parent_id:
            qs = qs.filter(parents__id=user.parent_id)
        if model is Attendance and user.role == "student" and user.student_id:
            qs = qs.filter(student_id=user.student_id)
        if model is Attendance and user.role == "parent" and user.parent_id:
            qs = qs.filter(student__parents__id=user.parent_id)
        if model is Homework and user.role == "student" and user.student_id:
            qs = qs.filter(section__students__id=user.student_id)
        if model is FeeChallan and user.role == "student" and user.student_id:
            qs = qs.filter(student_id=user.student_id)
        if model is FeeChallan and user.role == "parent" and user.parent_id:
            qs = qs.filter(student__parents__id=user.parent_id)
        if model is Mark and user.role == "student" and user.student_id:
            qs = qs.filter(student_id=user.student_id)
        if model is Mark and user.role == "parent" and user.parent_id:
            qs = qs.filter(student__parents__id=user.parent_id)
        return qs

    def filter_queryset(self, queryset):
        """search=<q>, sort=<field> or -<field>, plus any exact field filter."""
        qs = queryset
        params = self.request.query_params
        if s := params.get("search"):
            filters = []
            for f in self.search_fields:
                filters.append(models.Q(**{f"{f}__icontains": s}))
            if filters:
                qs = qs.filter(filters[0] if len(filters) == 1 else models.Q(*filters, _connector=models.Q.OR))
        for key, value in params.items():
            if key in ("search", "sort", "page", "tenant"):
                continue
            try:
                qs.filter(**{key: value})
                qs = qs.filter(**{key: value})
            except (ValueError, FieldError):
                pass
        if sort := params.get("sort"):
            try:
                qs = qs.order_by(sort)
            except FieldError:
                pass
        return qs

    # ---- audit + soft-delete behaviour -------------------------------------
    def perform_create(self, serializer):
        model = self.queryset.model
        if hasattr(model, "tenant_id") and not getattr(model, "tenant", None):
            pass
        if hasattr(model, "tenant_id"):
            instance = serializer.save(tenant=self.request.user.tenant)
        else:
            instance = serializer.save()
        log_action(self.request, "create", instance)

    def perform_update(self, serializer):
        instance = serializer.save()
        log_action(self.request, "update", instance)

    def perform_destroy(self, instance):
        if isinstance(instance, NO_HARD_DELETE_MODELS):
            return Response(
                {"error": {"message": "This record cannot be deleted. Use cancel or reverse instead."}},
                status=status.HTTP_405_METHOD_NOT_ALLOWED)
        log_action(self.request, "delete", instance)
        instance.delete()

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if isinstance(instance, NO_HARD_DELETE_MODELS):
            return Response(
                {"error": {"message": "This record cannot be deleted. Use cancel or reverse instead."}},
                status=status.HTTP_405_METHOD_NOT_ALLOWED)
        self.perform_destroy(instance)
        return Response(status=status.HTTP_204_NO_CONTENT)

    # ---- cancel / reverse for financial records ----------------------------
    @action(detail=True, methods=["post"])
    @db_transaction.atomic
    def cancel(self, request, pk=None):
        return self._close(request, pk, "cancelled", "cancel")

    @action(detail=True, methods=["post"])
    @db_transaction.atomic
    def reverse(self, request, pk=None):
        return self._close(request, pk, "reversed", "reverse")

    def _close(self, request, pk, status_value, verb):
        instance = self.get_object()
        reason = (request.data.get("reason") or "").strip()
        if not reason:
            return Response({"error": {"message": "A reason is required"}}, status=400)
        if isinstance(instance, FeePayment):
            challan = instance.challan
            challan.paid_pkr -= instance.amount_pkr
            challan.status = "paid" if challan.paid_pkr >= challan.net_pkr else (
                "partial" if challan.paid_pkr > 0 else "open")
            challan.save(update_fields=["paid_pkr", "status"])
            instance.status = status_value
            instance.reversed_by = request.user
            from django.utils import timezone
            instance.reversed_at = timezone.now()
            instance.reverse_reason = reason
        elif isinstance(instance, SubscriptionPayment):
            instance.status = status_value
            instance.reversed_by = request.user
            from django.utils import timezone
            instance.reversed_at = timezone.now()
            instance.reverse_reason = reason
        elif hasattr(instance, "status"):
            instance.status = status_value
        else:
            return Response({"error": {"message": "Not supported"}}, status=400)
        who_field = "cancelled_by" if verb == "cancel" else "reversed_by"
        if hasattr(instance, who_field):
            setattr(instance, who_field, request.user)
        at_field = "cancelled_at" if verb == "cancel" else "reversed_at"
        if hasattr(instance, at_field):
            from django.utils import timezone
            setattr(instance, at_field, timezone.now())
        if hasattr(instance, "cancel_reason"):
            instance.cancel_reason = reason
        instance.save()
        log_action(request, verb, instance, detail=reason)
        return Response(self.get_serializer(instance).data)

    @action(detail=True, methods=["post"])
    @db_transaction.atomic
    def pay(self, request, pk=None):
        """Record a fee payment against a challan; totals stay consistent."""
        challan = self.get_object()
        try:
            amount = float(request.data.get("amount", 0))
        except (TypeError, ValueError):
            return Response({"error": {"message": "Invalid amount"}}, status=400)
        try:
            challan.apply_payment(amount)
        except ValueError as exc:
            return Response({"error": {"message": str(exc)}}, status=400)
        payment = FeePayment.objects.create(
            tenant=challan.tenant, challan=challan, amount_pkr=amount,
            method=request.data.get("method", "cash"), received_by=request.user)
        log_action(request, "create", payment)
        return Response(ser.FeePaymentSerializer(payment).data, status=201)


# module -> (model, serializer, search fields, ordering)
SPEC = {
    "students": (Student, ser.StudentSerializer, ["name", "admission_no"], ["name"]),
    "parents": (Parent, ser.ParentSerializer, ["name", "phone"], ["name"]),
    "admissions": (Admission, ser.AdmissionSerializer, ["applicant_name"], ["-created_at"]),
    "classes": (SchoolClass, ser.SchoolClassSerializer, ["name"], ["level"]),
    "sections": (Section, ser.SectionSerializer, ["name"], ["school_class", "name"]),
    "subjects": (Subject, ser.SubjectSerializer, ["name", "code"], ["name"]),
    "teachers": (Teacher, ser.TeacherSerializer, ["name", "email"], ["name"]),
    "timetable": (TimetableSlot, ser.TimetableSerializer, [], ["section", "day", "period"]),
    "attendance": (Attendance, ser.AttendanceSerializer, [], ["-date"]),
    "staff-attendance": (StaffAttendance, ser.StaffAttendanceSerializer, [], ["-date"]),
    "homework": (Homework, ser.HomeworkSerializer, ["title"], ["-due_date"]),
    "exams": (Exam, ser.ExamSerializer, ["name"], ["-starts_on"]),
    "marks": (Mark, ser.MarkWriteSerializer, [], ["exam", "student"]),
    "result-cards": (ResultCard, ser.ResultCardSerializer, [], ["exam"]),
    "fee-structures": (FeeStructure, ser.FeeStructureSerializer, [], ["-effective_from"]),
    "fee-challans": (FeeChallan, ser.FeeChallanSerializer, ["challan_no"], ["-created_at"]),
    "fee-payments": (FeePayment, ser.FeePaymentSerializer, [], ["-created_at"]),
    "scholarships": (Scholarship, ser.ScholarshipSerializer, ["name"], ["student"]),
    "library-books": (LibraryBook, ser.LibraryBookSerializer, ["title", "author"], ["title"]),
    "book-loans": (BookLoan, ser.BookLoanSerializer, [], ["-issued_on"]),
    "transport-routes": (TransportRoute, ser.TransportRouteSerializer, ["name"], ["name"]),
    "hostel-rooms": (HostelRoom, ser.HostelRoomSerializer, ["room_no"], ["room_no"]),
    "certificates": (Certificate, ser.CertificateSerializer, ["serial_no"], ["-issued_on"]),
    "events": (Event, ser.EventSerializer, ["title"], ["-starts_on"]),
    "expenses": (Expense, ser.ExpenseSerializer, ["category", "description"], ["-spent_on"]),
    "payroll": (PayrollEntry, ser.PayrollSerializer, [], ["-month"]),
    "branches": (Branch, ser.BranchSerializer, ["name"], ["name"]),
    "settings": (SchoolSetting, ser.SettingSerializer, [], ["id"]),
    "notifications": (Notification, ser.NotificationSerializer, ["title"], ["-created_at"]),
    "contact-messages": (ContactMessage, ser.ContactMessageSerializer, ["name"], ["-created_at"]),
    "audit-logs": (AuditLog, ser.AuditLogSerializer, ["entity", "detail"], ["-created_at"]),
    "tenants": (Tenant, None, ["name"], ["name"]),  # special-cased below
    "plans": (Plan, ser.PlanSerializer, ["name"], ["name"]),
    "subscriptions": (Subscription, ser.SubscriptionSerializer, [], ["-starts_on"]),
    "subscription-payments": (SubscriptionPayment, ser.SubscriptionPaymentSerializer, ["reference"], ["-created_at"]),
}

REGISTRY = {}
for _module, (_model, _ser, _search, _order) in SPEC.items():
    if _model is Tenant:
        continue  # tenants are managed by super admin via the admin site / subscriptions
    _attrs = {
        "queryset": _model.objects.all().order_by(*_order),
        "serializer_class": _ser,
        "search_fields": _search,
        "module": _module,
    }
    REGISTRY[_module] = type(f"{_module}ViewSet", (TenantScopedViewSet,), _attrs)