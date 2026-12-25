import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from apps.schools.models import School
from apps.students.models import StudentEnrollment


class AttendanceRecord(models.Model):
    """
    Stores a student's attendance for a particular date.

    Each record belongs to a student enrollment, preserving
    the student's class and academic session history.
    """

    class Status(models.TextChoices):
        PRESENT = "present", "Present"
        ABSENT = "absent", "Absent"
        LATE = "late", "Late"
        EXCUSED = "excused", "Excused"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    school = models.ForeignKey(
        School,
        on_delete=models.CASCADE,
        related_name="attendance_records",
    )

    enrollment = models.ForeignKey(
        StudentEnrollment,
        on_delete=models.PROTECT,
        related_name="attendance_records",
    )

    attendance_date = models.DateField(
        db_index=True,
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PRESENT,
        db_index=True,
    )

    remarks = models.TextField(
        blank=True,
        default="",
    )

    marked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="marked_attendance_records",
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Attendance Record"
        verbose_name_plural = "Attendance Records"
        ordering = ["-attendance_date", "enrollment__student__last_name"]

        constraints = [
            models.UniqueConstraint(
                fields=["enrollment", "attendance_date"],
                name="unique_enrollment_attendance_date",
            ),
        ]

        indexes = [
            models.Index(
                fields=["school", "attendance_date"],
                name="attendance_school_date_idx",
            ),
            models.Index(
                fields=["school", "status", "attendance_date"],
                name="attendance_school_status_idx",
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        if self.school_id and self.enrollment_id:
            if self.enrollment.school_id != self.school_id:
                errors["enrollment"] = (
                    "The enrollment does not belong to this school."
                )

        if self.enrollment_id and self.attendance_date:
            enrollment = self.enrollment

            if self.attendance_date < enrollment.enrollment_date:
                errors["attendance_date"] = (
                    "Attendance date cannot be before the student's "
                    "enrollment date."
                )

            if not (
                enrollment.session.start_date
                <= self.attendance_date
                <= enrollment.session.end_date
            ):
                errors["attendance_date"] = (
                    "Attendance date must fall within the "
                    "academic session."
                )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return (
            f"{self.enrollment.student.full_name} - "
            f"{self.attendance_date} - "
            f"{self.get_status_display()}"
        )