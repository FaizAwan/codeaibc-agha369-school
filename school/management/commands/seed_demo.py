from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from school.models import (Attendance, Exam, FeeChallan, Parent, Plan, SchoolClass,
                          Section, Student, Subject, Subscription, Teacher, Tenant)

User = get_user_model()


class Command(BaseCommand):
    help = "Seed one demo tenant with users and sample data."

    def handle(self, *args, **options):
        plan, _ = Plan.objects.get_or_create(name="Standard", defaults={"price_pkr": 6000})
        tenant, _ = Tenant.objects.get_or_create(name="City School", slug="city",
                                                 defaults={"owner_email": "owner@cityschool.pk"})
        Subscription.objects.get_or_create(tenant=tenant, plan=plan,
                                           starts_on=date.today(), ends_on=date.today() + timedelta(days=30))
        users = [
            ("admin", "admin", "pass1234"),
            ("teacher", "teacher", "pass1234"),
            ("student", "student", "pass1234"),
            ("parent", "parent", "pass1234"),
        ]
        for username, role, pw in users:
            User.objects.get_or_create(username=username, defaults={"role": role, "tenant": tenant, "is_staff": role == "admin"})
        u = User.objects.get(username="admin")
        u.set_password("pass1234"); u.save()
        for username, role, _ in users[1:]:
            other = User.objects.get(username=username)
            other.set_password("pass1234"); other.save()

        cls, _ = SchoolClass.objects.get_or_create(tenant=tenant, name="Grade 5", defaults={"level": 5})
        sec, _ = Section.objects.get_or_create(tenant=tenant, school_class=cls, name="A")
        teacher, _ = Teacher.objects.get_or_create(tenant=tenant, name="Sara Ahmed", defaults={"salary_pkr": 60000})
        parent, _ = Parent.objects.get_or_create(tenant=tenant, name="Kamran Khan", defaults={"phone": "03001234567"})
        student, _ = Student.objects.get_or_create(tenant=tenant, admission_no="S-001",
                                                   defaults={"name": "Ali Khan", "section": sec, "joined_on": date.today()})
        student.parents.add(parent)
        subj, _ = Subject.objects.get_or_create(tenant=tenant, name="Maths", defaults={"max_marks": 100})
        exam, _ = Exam.objects.get_or_create(tenant=tenant, name="Mid Term 2025",
                                             defaults={"starts_on": date.today(), "ends_on": date.today() + timedelta(days=7)})
        for i in range(5):
            Attendance.objects.get_or_create(tenant=tenant, student=student,
                                              date=date.today() - timedelta(days=i),
                                              defaults={"status": "present" if i % 4 else "absent"})
        FeeChallan.objects.get_or_create(tenant=tenant, student=student, challan_no="C-0001",
                                         month=date.today().strftime("%Y-%m"),
                                         defaults={"gross_pkr": 5000, "discount_pkr": 500, "net_pkr": 4500})
        self.stdout.write(self.style.SUCCESS("Demo data seeded. Logins: admin/teacher/student/parent, password pass1234"))