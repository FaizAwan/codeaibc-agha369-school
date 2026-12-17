from django.conf import settings
from django.db import models, transaction as db_transaction

from .core import Tenant
from .people import Student, Teacher

USER = settings.AUTH_USER_MODEL


class FeeStructure(models.Model):
    """Monthly fee per class: tuition + fixed components."""
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="fee_structures")
    school_class = models.ForeignKey("school.SchoolClass", on_delete=models.CASCADE, related_name="fee_structures")
    tuition_pkr = models.DecimalField(max_digits=10, decimal_places=2)
    transport_pkr = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    hostel_pkr = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    exam_fee_pkr = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    effective_from = models.DateField()

    class Meta:
        unique_together = [("school_class", "effective_from")]
        constraints = [
            models.CheckConstraint(check=models.Q(tuition_pkr__gte=0), name="fee_tuition_non_negative"),
        ]
        indexes = [models.Index(fields=["tenant"])]

    @property
    def total_pkr(self):
        return self.tuition_pkr + self.transport_pkr + self.hostel_pkr + self.exam_fee_pkr


class Scholarship(models.Model):
    KIND = [("percent", "percent"), ("amount", "amount")]
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="scholarships")
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="scholarships")
    name = models.CharField(max_length=120)
    kind = models.CharField(max_length=10, choices=KIND, default="percent")
    value = models.DecimalField(max_digits=10, decimal_places=2)
    is_active = models.BooleanField(default=True)

    class Meta:
        indexes = [models.Index(fields=["tenant", "student"])]
        constraints = [
            models.CheckConstraint(check=models.Q(value__gte=0), name="scholarship_non_negative"),
        ]


class FeeChallan(models.Model):
    """No hard delete: cancel with who/when/why."""
    STATUS = [("open", "open"), ("paid", "paid"), ("partial", "partial"), ("cancelled", "cancelled")]
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT, related_name="fee_challans")
    student = models.ForeignKey(Student, on_delete=models.PROTECT, related_name="challans")
    challan_no = models.CharField(max_length=30, unique=True)
    month = models.CharField(max_length=7)  # YYYY-MM
    gross_pkr = models.DecimalField(max_digits=10, decimal_places=2)
    discount_pkr = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    net_pkr = models.DecimalField(max_digits=10, decimal_places=2)
    paid_pkr = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    status = models.CharField(max_length=10, choices=STATUS, default="open")
    cancelled_by = models.ForeignKey(USER, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancel_reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("tenant", "challan_no")]
        constraints = [
            # net = gross - discount, always. Enforced by the database.
            models.CheckConstraint(
                check=models.Q(net_pkr=models.F("gross_pkr") - models.F("discount_pkr")),
                name="challan_net_equals_gross_minus_discount",
            ),
            models.CheckConstraint(check=models.Q(paid_pkr__gte=0), name="challan_paid_non_negative"),
        ]
        indexes = [models.Index(fields=["tenant", "status"]), models.Index(fields=["student", "month"])]

    @db_transaction.atomic
    def apply_payment(self, amount):
        if self.status == "cancelled":
            raise ValueError("Cannot pay a cancelled challan")
        if amount <= 0:
            raise ValueError("Payment must be positive")
        new_paid = self.paid_pkr + amount
        if new_paid > self.net_pkr:
            raise ValueError("Payment exceeds challan net amount")
        self.paid_pkr = new_paid
        self.status = "paid" if new_paid == self.net_pkr else "partial"
        self.save(update_fields=["paid_pkr", "status"])


class FeePayment(models.Model):
    """No hard delete: reverse with who/when/why (reversal also rolls back the challan)."""
    STATUS = [("posted", "posted"), ("reversed", "reversed")]
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT, related_name="fee_payments")
    challan = models.ForeignKey(FeeChallan, on_delete=models.PROTECT, related_name="payments")
    amount_pkr = models.DecimalField(max_digits=10, decimal_places=2)
    method = models.CharField(max_length=20, default="cash")
    received_by = models.ForeignKey(USER, null=True, on_delete=models.SET_NULL, related_name="+")
    status = models.CharField(max_length=10, choices=STATUS, default="posted")
    reversed_by = models.ForeignKey(USER, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    reversed_at = models.DateTimeField(null=True, blank=True)
    reverse_reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.CheckConstraint(check=models.Q(amount_pkr__gt=0), name="payment_amount_positive")]
        indexes = [models.Index(fields=["tenant", "status"])]


class Expense(models.Model):
    """No hard delete: cancel with who/when/why."""
    STATUS = [("posted", "posted"), ("cancelled", "cancelled")]
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT, related_name="expenses")
    category = models.CharField(max_length=80)
    description = models.CharField(max_length=200)
    amount_pkr = models.DecimalField(max_digits=10, decimal_places=2)
    spent_on = models.DateField()
    status = models.CharField(max_length=10, choices=STATUS, default="posted")
    cancelled_by = models.ForeignKey(USER, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancel_reason = models.TextField(blank=True)

    class Meta:
        constraints = [models.CheckConstraint(check=models.Q(amount_pkr__gt=0), name="expense_amount_positive")]
        indexes = [models.Index(fields=["tenant", "status"])]


class PayrollEntry(models.Model):
    """No hard delete: cancel with who/when/why."""
    STATUS = [("draft", "draft"), ("paid", "paid"), ("cancelled", "cancelled")]
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT, related_name="payroll")
    teacher = models.ForeignKey(Teacher, on_delete=models.PROTECT, related_name="payroll")
    month = models.CharField(max_length=7)  # YYYY-MM
    base_salary_pkr = models.DecimalField(max_digits=10, decimal_places=2)
    deductions_pkr = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    net_pay_pkr = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=10, choices=STATUS, default="draft")
    cancelled_by = models.ForeignKey(USER, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancel_reason = models.TextField(blank=True)

    class Meta:
        unique_together = [("teacher", "month")]
        constraints = [
            models.CheckConstraint(
                check=models.Q(net_pay_pkr=models.F("base_salary_pkr") - models.F("deductions_pkr")),
                name="payroll_net_valid",
            ),
        ]
        indexes = [models.Index(fields=["tenant", "month"])]