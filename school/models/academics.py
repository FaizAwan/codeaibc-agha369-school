from django.conf import settings
from django.db import models

from .core import Tenant
from .people import Section, Student, Teacher

USER = settings.AUTH_USER_MODEL


class Subject(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="subjects")
    name = models.CharField(max_length=80)
    code = models.CharField(max_length=20, blank=True)
    max_marks = models.PositiveIntegerField(default=100)

    class Meta:
        unique_together = [("tenant", "name")]
        indexes = [models.Index(fields=["tenant"])]


class TimetableSlot(models.Model):
    DAYS = [("mon", "mon"), ("tue", "tue"), ("wed", "wed"), ("thu", "thu"), ("fri", "fri"), ("sat", "sat")]
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="timetable")
    section = models.ForeignKey(Section, on_delete=models.CASCADE, related_name="timetable")
    subject = models.ForeignKey(Subject, on_delete=models.PROTECT, related_name="slots")
    teacher = models.ForeignKey(Teacher, null=True, blank=True, on_delete=models.SET_NULL, related_name="slots")
    day = models.CharField(max_length=3, choices=DAYS)
    period = models.PositiveIntegerField()
    start_time = models.TimeField()
    end_time = models.TimeField()

    class Meta:
        unique_together = [("section", "day", "period")]
        constraints = [
            models.CheckConstraint(check=models.Q(end_time__gt=models.F("start_time")), name="slot_times_valid"),
        ]
        indexes = [models.Index(fields=["tenant", "day"])]


class Attendance(models.Model):
    """Student attendance. One row per student per date."""
    STATUS = [("present", "present"), ("absent", "absent"), ("late", "late"), ("leave", "leave")]
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="attendance")
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="attendance")
    date = models.DateField()
    status = models.CharField(max_length=10, choices=STATUS)
    marked_by = models.ForeignKey(USER, null=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        unique_together = [("student", "date")]
        indexes = [models.Index(fields=["tenant", "date"])]
        ordering = ["-date"]


class Homework(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="homework")
    section = models.ForeignKey(Section, on_delete=models.CASCADE, related_name="homework")
    subject = models.ForeignKey(Subject, on_delete=models.PROTECT, related_name="homework")
    teacher = models.ForeignKey(Teacher, null=True, blank=True, on_delete=models.SET_NULL, related_name="homework")
    title = models.CharField(max_length=160)
    details = models.TextField(blank=True)
    due_date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["tenant", "due_date"])]
        ordering = ["-due_date"]


class Exam(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="exams")
    name = models.CharField(max_length=120)  # "Mid Term 2025"
    starts_on = models.DateField()
    ends_on = models.DateField()
    is_published = models.BooleanField(default=False)

    class Meta:
        unique_together = [("tenant", "name")]
        constraints = [
            models.CheckConstraint(check=models.Q(ends_on__gte=models.F("starts_on")), name="exam_dates_valid"),
        ]
        indexes = [models.Index(fields=["tenant"])]


class Mark(models.Model):
    """One mark row per student per exam per subject. Total is validated on save."""
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="marks")
    exam = models.ForeignKey(Exam, on_delete=models.CASCADE, related_name="marks")
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="marks")
    subject = models.ForeignKey(Subject, on_delete=models.PROTECT, related_name="marks")
    obtained = models.DecimalField(max_digits=6, decimal_places=2)
    remarks = models.CharField(max_length=160, blank=True)

    class Meta:
        unique_together = [("exam", "student", "subject")]
        constraints = [
            models.CheckConstraint(check=models.Q(obtained__gte=0), name="mark_non_negative"),
        ]
        indexes = [models.Index(fields=["tenant", "exam"])]

    def save(self, *args, **kwargs):
        # Integrity rule: obtained marks can never exceed the subject maximum.
        if self.obtained is not None and self.subject_id and self.obtained > self.subject.max_marks:
            raise ValueError(f"obtained ({self.obtained}) exceeds max marks ({self.subject.max_marks})")
        super().save(*args, **kwargs)


class ResultCard(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="result_cards")
    exam = models.ForeignKey(Exam, on_delete=models.CASCADE, related_name="result_cards")
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="result_cards")
    total_obtained = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    total_maximum = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    percentage = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    grade = models.CharField(max_length=4, blank=True)
    generated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [("exam", "student")]
        indexes = [models.Index(fields=["tenant", "exam"])]