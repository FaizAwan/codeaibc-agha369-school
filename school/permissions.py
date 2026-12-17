from rest_framework.permissions import SAFE_METHODS, BasePermission

from .models import AuditLog, FeeChallan, FeePayment, Expense, PayrollEntry, Subscription, SubscriptionPayment

# Roles: super_admin (platform), admin, teacher, student, parent
# Map module -> roles allowed to WRITE. Reads are wider (see RolePermission.has_permission).
WRITE_ROLES = {
    "students": {"admin", "super_admin"},
    "parents": {"admin", "super_admin"},
    "admissions": {"admin", "super_admin"},
    "classes": {"admin", "super_admin"},
    "sections": {"admin", "super_admin"},
    "subjects": {"admin", "super_admin"},
    "teachers": {"admin", "super_admin"},
    "timetable": {"admin", "super_admin"},
    "attendance": {"admin", "teacher", "super_admin"},
    "staff-attendance": {"admin", "super_admin"},
    "homework": {"admin", "teacher", "super_admin"},
    "exams": {"admin", "super_admin"},
    "marks": {"admin", "teacher", "super_admin"},
    "result-cards": {"admin", "super_admin"},
    "fee-structures": {"admin", "super_admin"},
    "fee-challans": {"admin", "super_admin"},
    "fee-payments": {"admin", "super_admin"},
    "scholarships": {"admin", "super_admin"},
    "library-books": {"admin", "super_admin"},
    "book-loans": {"admin", "super_admin"},
    "transport-routes": {"admin", "super_admin"},
    "hostel-rooms": {"admin", "super_admin"},
    "certificates": {"admin", "super_admin"},
    "events": {"admin", "teacher", "super_admin"},
    "expenses": {"admin", "super_admin"},
    "payroll": {"admin", "super_admin"},
    "branches": {"admin", "super_admin"},
    "settings": {"admin", "super_admin"},
    "notifications": {"admin", "teacher", "student", "parent", "super_admin"},
    "contact-messages": {"admin", "super_admin"},
    "audit-logs": {"super_admin", "admin"},  # read only, enforced in the viewset
    "tenants": {"super_admin"},
    "plans": {"super_admin"},
    "subscriptions": {"super_admin"},
    "subscription-payments": {"super_admin"},
}

# Modules a role may never even read (own-scope filtering happens in the viewset).
READ_DENY = {
    "student": {"expenses", "payroll", "staff-attendance", "fee-structures", "admissions",
                "audit-logs", "subscriptions", "subscription-payments", "plans", "tenants"},
    "parent": {"expenses", "payroll", "staff-attendance", "audit-logs",
               "subscriptions", "subscription-payments", "plans", "tenants"},
    "teacher": {"expenses", "payroll", "fee-payments", "scholarships", "audit-logs",
                "subscriptions", "subscription-payments", "plans", "tenants"},
}

NO_HARD_DELETE_MODELS = (FeeChallan, FeePayment, Expense, PayrollEntry, Subscription, SubscriptionPayment, AuditLog)


class RolePermission(BasePermission):
    """Role-based module permission + tenant isolation guard."""

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        module = getattr(view, "module", None)
        if module is None:
            return True
        role = user.role
        if role in READ_DENY.get(role, set()) and module in READ_DENY[role]:
            return False
        if request.method in SAFE_METHODS:
            return True
        if module == "audit-logs":
            return False  # read only for everyone
        return role in WRITE_ROLES.get(module, set())