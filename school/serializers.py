from rest_framework import serializers

from .models import (
    Admission, Attendance, AuditLog, BookLoan, Branch, Certificate, ContactMessage, Event,
    Exam, Expense, FeeChallan, FeePayment, FeeStructure, Homework, HostelRoom, LibraryBook,
    Mark, Notification, Parent, PayrollEntry, Plan, ResultCard, Scholarship, SchoolClass,
    SchoolSetting, Section, StaffAttendance, Student, Subject, Subscription,
    SubscriptionPayment, Teacher, TimetableSlot, TransportRoute,
)


class TenantModelSerializer(serializers.ModelSerializer):
    """Base serializer: pops tenant (always taken from the logged-in user)."""

    def to_internal_value(self, data):
        data = dict(data)
        data.pop("tenant", None)
        return super().to_internal_value(data)


def make(model, fields, extra=None, read_only=()):
    """Small factory so 30+ serializers stay in one screen of code."""
    attrs = {"Meta": type("Meta", (), {"model": model, "fields": fields})}
    if read_only:
        attrs["Meta"].read_only_fields = tuple(read_only)
    attrs.update(extra or {})
    return type(f"{model.__name__}Serializer", (TenantModelSerializer,), attrs)


StudentSerializer = make(Student, ["id", "admission_no", "name", "gender", "date_of_birth",
                                    "section", "status", "joined_on", "phone", "address", "parents"])
ParentSerializer = make(Parent, ["id", "name", "phone", "email", "relation", "address"])
AdmissionSerializer = make(Admission, ["id", "applicant_name", "applied_class", "guardian_phone", "status", "notes"])
SchoolClassSerializer = make(SchoolClass, ["id", "name", "level"])
SectionSerializer = make(Section, ["id", "school_class", "name", "class_teacher", "capacity"])
SubjectSerializer = make(Subject, ["id", "name", "code", "max_marks"])
TeacherSerializer = make(Teacher, ["id", "branch", "name", "email", "phone", "qualification", "salary_pkr", "is_active"])
TimetableSerializer = make(TimetableSlot, ["id", "section", "subject", "teacher", "day", "period", "start_time", "end_time"])
AttendanceSerializer = make(Attendance, ["id", "student", "date", "status"])
StaffAttendanceSerializer = make(StaffAttendance, ["id", "teacher", "date", "status"])
HomeworkSerializer = make(Homework, ["id", "section", "subject", "teacher", "title", "details", "due_date"])
ExamSerializer = make(Exam, ["id", "name", "starts_on", "ends_on", "is_published"])
MarkSerializer = make(Mark, ["id", "exam", "student", "subject", "obtained", "remarks"])
ResultCardSerializer = make(ResultCard, ["id", "exam", "student", "total_obtained", "total_maximum", "percentage", "grade"])
FeeStructureSerializer = make(FeeStructure, ["id", "school_class", "tuition_pkr", "transport_pkr", "hostel_pkr", "exam_fee_pkr", "effective_from"])
FeeChallanSerializer = make(FeeChallan, ["id", "student", "challan_no", "month", "gross_pkr",
                                         "discount_pkr", "net_pkr", "paid_pkr", "status", "cancel_reason"],
                            read_only=("paid_pkr", "status", "cancel_reason"))
FeePaymentSerializer = make(FeePayment, ["id", "challan", "amount_pkr", "method", "status", "reverse_reason"],
                            read_only=("status", "reverse_reason"))
ScholarshipSerializer = make(Scholarship, ["id", "student", "name", "kind", "value", "is_active"])
ExpenseSerializer = make(Expense, ["id", "category", "description", "amount_pkr", "spent_on", "status", "cancel_reason"],
                         read_only=("status", "cancel_reason"))
PayrollSerializer = make(PayrollEntry, ["id", "teacher", "month", "base_salary_pkr", "deductions_pkr",
                                        "net_pay_pkr", "status", "cancel_reason"],
                         read_only=("status", "cancel_reason"))
LibraryBookSerializer = make(LibraryBook, ["id", "title", "author", "isbn", "copies_total", "copies_available"])
BookLoanSerializer = make(BookLoan, ["id", "book", "student", "issued_on", "due_on", "returned_on"])
TransportRouteSerializer = make(TransportRoute, ["id", "name", "stops", "fare_pkr"])
HostelRoomSerializer = make(HostelRoom, ["id", "room_no", "beds"])
CertificateSerializer = make(Certificate, ["id", "student", "kind", "issued_on", "serial_no"])
EventSerializer = make(Event, ["id", "title", "kind", "body", "starts_on"])
BranchSerializer = make(Branch, ["id", "name", "address", "phone"])
SettingSerializer = make(SchoolSetting, ["id", "tenant", "currency", "attendance_threshold", "late_fee_pkr"], read_only=("tenant",))
NotificationSerializer = make(Notification, ["id", "title", "body", "is_read"])
ContactMessageSerializer = make(ContactMessage, ["id", "name", "email", "message", "handled"])
AuditLogSerializer = make(AuditLog, ["id", "action", "entity", "entity_id", "detail", "created_at"])
PlanSerializer = make(Plan, ["id", "name", "price_pkr", "billing_cycle", "max_students", "is_active"])
SubscriptionSerializer = make(Subscription, ["id", "tenant", "plan", "starts_on", "ends_on", "status", "cancel_reason"],
                              read_only=("status", "cancel_reason"))
SubscriptionPaymentSerializer = make(SubscriptionPayment, ["id", "subscription", "tenant", "amount_pkr", "method",
                                                            "reference", "status", "reverse_reason"],
                                     read_only=("status", "reverse_reason"))


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField()


class MarkWriteSerializer(MarkSerializer):
    def validate(self, attrs):
        subject = attrs.get("subject") or (self.instance and self.instance.subject)
        obtained = attrs.get("obtained", self.instance and self.instance.obtained)
        if subject and obtained is not None and obtained > subject.max_marks:
            raise serializers.ValidationError({"obtained": f"Cannot exceed subject max of {subject.max_marks}"})
        return attrs