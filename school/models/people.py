from django.conf import settings
from django.db import models

from .core import Branch, Tenant

USER = settings.AUTH_USER_MODEL


class Teacher(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="teachers")
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.SET_NULL, related_name="teachers")
    user = models.OneToOneField(USER, null=True, blank=True, on_delete=models.SET_NULL, related_name="teacher_profile")
    name = models.CharField(max_length=120)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    qualification = models.CharField(max_length=160, blank=True)
    salary_pkr = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        indexes = [models.Index(fields=["tenant", "is_active"])]
        ordering = ["name"]


class Parent(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="parents")
    user = models.OneToOneField(USER, null=True, blank=True, on_delete=models.SET_NULL, related_name="parent_profile")
    name = models.CharField(max_length=120)
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    relation = models.CharField(max_length=40, default="father")
    address = models.TextField(blank=True)

    class Meta:
        indexes = [models.Index(fields=["tenant"])]
        ordering = ["name"]


class SchoolClass(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="classes")
    name = models.CharField(max_length=60)  # e.g. "Grade 6"
    level = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = [("tenant", "name")]
        ordering = ["level", "name"]
        indexes = [models.Index(fields=["tenant"])]


class Section(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="sections")
    school_class = models.ForeignKey(SchoolClass, on_delete=models.PROTECT, related_name="sections")
    name = models.CharField(max_length=30)  # e.g. "A"
    class_teacher = models.ForeignKey(Teacher, null=True, blank=True, on_delete=models.SET_NULL, related_name="head_sections")
    capacity = models.PositiveIntegerField(default=40)

    class Meta:
        unique_together = [("school_class", "name")]
        indexes = [models.Index(fields=["tenant"])]


class Student(models.Model):
    GENDER = [("male", "male"), ("female", "female")]
    STATUS = [("applicant", "applicant"), ("active", "active"), ("graduated", "graduated"), ("withdrawn", "withdrawn")]
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="students")
    admission_no = models.CharField(max_length=30)
    name = models.CharField(max_length=120)
    gender = models.CharField(max_length=10, choices=GENDER, default="male")
    date_of_birth = models.DateField(null=True, blank=True)
    section = models.ForeignKey(Section, null=True, blank=True, on_delete=models.SET_NULL, related_name="students")
    parents = models.ManyToManyField(Parent, blank=True, related_name="children")
    status = models.CharField(max_length=12, choices=STATUS, default="active")
    joined_on = models.DateField(null=True, blank=True)
    phone = models.CharField(max_length=30, blank=True)
    address = models.TextField(blank=True)

    class Meta:
        unique_together = [("tenant", "admission_no")]
        indexes = [models.Index(fields=["tenant", "status"]), models.Index(fields=["name"])]
        ordering = ["name"]


class Admission(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="admissions")
    applicant_name = models.CharField(max_length=120)
    applied_class = models.ForeignKey(SchoolClass, null=True, blank=True, on_delete=models.SET_NULL, related_name="admissions")
    guardian_phone = models.CharField(max_length=30, blank=True)
    STATUS = [("received", "received"), ("interview", "interview"), ("accepted", "accepted"), ("rejected", "rejected")]
    status = models.CharField(max_length=12, choices=STATUS, default="received")
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["tenant", "status"])]
        ordering = ["-created_at"]


class StaffAttendance(models.Model):
    teacher = models.ForeignKey(Teacher, on_delete=models.CASCADE, related_name="attendance")
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="staff_attendance")
    date = models.DateField()
    STATUS = [("present", "present"), ("absent", "absent"), ("leave", "leave"), ("late", "late")]
    status = models.CharField(max_length=10, choices=STATUS)
    marked_by = models.ForeignKey(USER, null=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        unique_together = [("teacher", "date")]
        indexes = [models.Index(fields=["tenant", "date"])]

from django.contrib.auth.models import AbstractUser


class User(AbstractUser):
    class Role(models.TextChoices):
        SUPER_ADMIN = "super_admin", "Super admin"
        ADMIN = "admin", "Admin"
        TEACHER = "teacher", "Teacher"
        STUDENT = "student", "Student"
        PARENT = "parent", "Parent"

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.STUDENT)
    tenant = models.ForeignKey(Tenant, null=True, blank=True, on_delete=models.CASCADE, related_name="users")
    student = models.ForeignKey(Student, null=True, blank=True, on_delete=models.SET_NULL, related_name="users")
    parent = models.ForeignKey(Parent, null=True, blank=True, on_delete=models.SET_NULL, related_name="users")
