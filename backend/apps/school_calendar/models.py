
import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q, F


class SchoolCalendarEvent(models.Model):

    class EventType(models.TextChoices):
        PUBLIC_HOLIDAY = "public_holiday", "Public Holiday"
        SCHOOL_HOLIDAY = "school_holiday", "School Holiday"
        MIDTERM_BREAK = "midterm_break", "Midterm Break"
        VACATION = "vacation", "Vacation"
        SCHOOL_CLOSURE = "school_closure", "School Closure"
        EXAM = "exam", "Examination"
        STAFF_TRAINING = "staff_training", "Staff Training"
        SPECIAL_SCHOOL_DAY = "special_school_day", "Special School Day"
        OTHER = "other", "Other"

    class AttendanceRule(models.TextChoices):
        CLOSED = "closed", "Attendance Not Required"
        REQUIRED = "required", "Attendance Required"
        CONFIGURABLE = "configurable", "Configurable"

    CLOSED_EVENT_TYPES = {
        EventType.PUBLIC_HOLIDAY,
        EventType.SCHOOL_HOLIDAY,
        EventType.MIDTERM_BREAK,
        EventType.VACATION,
        EventType.SCHOOL_CLOSURE,
    }

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    school = models.ForeignKey(
        "schools.School",
        on_delete=models.CASCADE,
        related_name="calendar_events",
    )

    title = models.CharField(max_length=150)

    description = models.TextField(blank=True)

    event_type = models.CharField(
        max_length=30,
        choices=EventType.choices,
    )

    start_date = models.DateField()

    end_date = models.DateField()

    attendance_rule = models.CharField(
        max_length=20,
        choices=AttendanceRule.choices,
        default=AttendanceRule.REQUIRED,
    )

    is_active = models.BooleanField(default=True)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_school_calendar_events",
    )

    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="updated_school_calendar_events",
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["start_date", "title"]

        indexes = [
            models.Index(
                fields=["school", "start_date", "end_date"],
                name="cal_school_dates_idx",
            ),
            models.Index(
                fields=["school", "event_type", "is_active"],
                name="cal_school_type_idx",
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=Q(end_date__gte=F("start_date")),
                name="cal_end_date_after_start",
            ),
        ]

    def clean(self):
        super().clean()

        if self.start_date and self.end_date:
            if self.end_date < self.start_date:
                raise ValidationError({
                    "end_date": "End date cannot be earlier than start date."
                })

        if not self.school_id or not self.start_date or not self.end_date:
            return

        # Holiday and closure events must never require attendance.
        if self.event_type in self.CLOSED_EVENT_TYPES:
            if self.attendance_rule != self.AttendanceRule.CLOSED:
                raise ValidationError({
                    "attendance_rule": (
                        "Holiday, break, vacation and closure events "
                        "must have attendance marked as not required."
                    )
                })

        # Examination days always require attendance.
        if self.event_type == self.EventType.EXAM:
            if self.attendance_rule != self.AttendanceRule.REQUIRED:
                raise ValidationError({
                    "attendance_rule": (
                        "Examination days must require student attendance."
                    )
                })

        # Special school days must require attendance.
        if self.event_type == self.EventType.SPECIAL_SCHOOL_DAY:
            if self.attendance_rule != self.AttendanceRule.REQUIRED:
                raise ValidationError({
                    "attendance_rule": (
                        "A special school day must require attendance."
                    )
                })

        # Prevent conflicting or duplicate active date ranges.
        overlapping_events = SchoolCalendarEvent.objects.filter(
            school_id=self.school_id,
            is_active=True,
            start_date__lte=self.end_date,
            end_date__gte=self.start_date,
        )

        if self.pk:
            overlapping_events = overlapping_events.exclude(pk=self.pk)

        if overlapping_events.exists():
            raise ValidationError(
                "This event overlaps another active calendar event "
                "for this school. Please adjust the dates."
            )

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return (
            f"{self.title} "
            f"({self.start_date} - {self.end_date})"
        )
