from django.conf import settings
from django.db import models

USER = settings.AUTH_USER_MODEL


class Tenant(models.Model):
    """One school business. All tenant-scoped rows point here."""
    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=60, unique=True)
    owner_email = models.EmailField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Plan(models.Model):
    name = models.CharField(max_length=60, unique=True)
    price_pkr = models.DecimalField(max_digits=10, decimal_places=2)
    billing_cycle = models.CharField(max_length=20, default="monthly")
    max_students = models.PositiveIntegerField(default=1000)
    is_active = models.BooleanField(default=True)


class Subscription(models.Model):
    STATUS = [("active", "active"), ("cancelled", "cancelled"), ("expired", "expired")]
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT, related_name="subscriptions")
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT)
    starts_on = models.DateField()
    ends_on = models.DateField()
    status = models.CharField(max_length=20, choices=STATUS, default="active")
    cancelled_by = models.ForeignKey(USER, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancel_reason = models.TextField(blank=True)

    class Meta:
        indexes = [models.Index(fields=["tenant", "status"])]
        constraints = [
            models.CheckConstraint(check=models.Q(ends_on__gte=models.F("starts_on")), name="sub_dates_valid"),
        ]


class SubscriptionPayment(models.Model):
    METHODS = [("jazzcash", "jazzcash"), ("easypaisa", "easypaisa"), ("card", "card"), ("bank_transfer", "bank_transfer")]
    STATUS = [("pending", "pending"), ("approved", "approved"), ("rejected", "rejected"), ("reversed", "reversed")]
    subscription = models.ForeignKey(Subscription, on_delete=models.PROTECT, related_name="payments")
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT, related_name="subscription_payments")
    amount_pkr = models.DecimalField(max_digits=10, decimal_places=2)
    method = models.CharField(max_length=20, choices=METHODS)
    reference = models.CharField(max_length=80, blank=True)
    status = models.CharField(max_length=20, choices=STATUS, default="pending")
    approved_by = models.ForeignKey(USER, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    reversed_by = models.ForeignKey(USER, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    reversed_at = models.DateTimeField(null=True, blank=True)
    reverse_reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["tenant", "status"])]
        constraints = [
            models.CheckConstraint(check=models.Q(amount_pkr__gt=0), name="subpay_amount_positive"),
        ]


class Branch(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="branches")
    name = models.CharField(max_length=120)
    address = models.TextField(blank=True)
    phone = models.CharField(max_length=30, blank=True)

    class Meta:
        unique_together = [("tenant", "name")]
        indexes = [models.Index(fields=["tenant"])]


class SchoolSetting(models.Model):
    tenant = models.OneToOneField(Tenant, on_delete=models.CASCADE, related_name="settings")
    currency = models.CharField(max_length=8, default="PKR")
    attendance_threshold = models.DecimalField(max_digits=5, decimal_places=2, default=75.00)
    late_fee_pkr = models.DecimalField(max_digits=8, decimal_places=2, default=0)


class Notification(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="notifications")
    user = models.ForeignKey(USER, null=True, blank=True, on_delete=models.CASCADE, related_name="notifications")
    title = models.CharField(max_length=160)
    body = models.TextField(blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["tenant", "user", "is_read"])]
        ordering = ["-created_at"]


class ContactMessage(models.Model):
    tenant = models.ForeignKey(Tenant, null=True, blank=True, on_delete=models.CASCADE, related_name="contact_messages")
    name = models.CharField(max_length=120)
    email = models.EmailField()
    message = models.TextField()
    handled = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class AuditLog(models.Model):
    """Written automatically by the API layer. Read-only for everyone."""
    ACTION = [("create", "create"), ("update", "update"), ("delete", "delete"), ("cancel", "cancel"), ("reverse", "reverse"), ("login", "login")]
    tenant = models.ForeignKey(Tenant, null=True, on_delete=models.SET_NULL, related_name="audit_logs")
    user = models.ForeignKey(USER, null=True, on_delete=models.SET_NULL, related_name="audit_logs")
    action = models.CharField(max_length=10, choices=ACTION)
    entity = models.CharField(max_length=60)
    entity_id = models.PositiveIntegerField(null=True, blank=True)
    detail = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["tenant", "entity"]), models.Index(fields=["created_at"])]
        ordering = ["-created_at"]