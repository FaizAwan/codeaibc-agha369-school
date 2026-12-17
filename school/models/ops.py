from django.db import models

from .core import Tenant
from .people import Student


class LibraryBook(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="books")
    title = models.CharField(max_length=200)
    author = models.CharField(max_length=160, blank=True)
    isbn = models.CharField(max_length=20, blank=True)
    copies_total = models.PositiveIntegerField(default=1)
    copies_available = models.PositiveIntegerField(default=1)

    class Meta:
        indexes = [models.Index(fields=["tenant"])]
        constraints = [
            models.CheckConstraint(check=models.Q(copies_available__lte=models.F("copies_total")), name="copies_valid"),
        ]


class BookLoan(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="loans")
    book = models.ForeignKey(LibraryBook, on_delete=models.CASCADE, related_name="loans")
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="loans")
    issued_on = models.DateField()
    due_on = models.DateField()
    returned_on = models.DateField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["tenant", "returned_on"])]


class TransportRoute(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="routes")
    name = models.CharField(max_length=120)
    stops = models.TextField(blank=True)
    fare_pkr = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    students = models.ManyToManyField(Student, blank=True, related_name="routes")

    class Meta:
        unique_together = [("tenant", "name")]
        indexes = [models.Index(fields=["tenant"])]


class HostelRoom(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="hostel_rooms")
    room_no = models.CharField(max_length=20)
    beds = models.PositiveIntegerField(default=4)
    occupants = models.ManyToManyField(Student, blank=True, related_name="rooms")

    class Meta:
        unique_together = [("tenant", "room_no")]
        indexes = [models.Index(fields=["tenant"])]


class Certificate(models.Model):
    KIND = [("leaving", "leaving"), ("character", "character"), ("bonafide", "bonafide")]
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="certificates")
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="certificates")
    kind = models.CharField(max_length=12, choices=KIND)
    issued_on = models.DateField()
    serial_no = models.CharField(max_length=40, blank=True)

    class Meta:
        indexes = [models.Index(fields=["tenant", "kind"])]


class Event(models.Model):
    KIND = [("event", "event"), ("notice", "notice"), ("holiday", "holiday")]
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="events")
    title = models.CharField(max_length=200)
    kind = models.CharField(max_length=8, choices=KIND, default="notice")
    body = models.TextField(blank=True)
    starts_on = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["tenant", "starts_on"])]
        ordering = ["-starts_on"]