
import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.schools.models import School
from apps.academics.models import (
    AcademicTerm,
    SchoolClass,
)


class TimetablePeriod(models.Model):
    """
    A school-wide timetable period.

    Every class in the school shares the same periods and times.
    Breaks and other non-teaching periods are also defined here.
    """

    class PeriodType(models.TextChoices):
        LESSON = "lesson", "Lesson"
        BREAK = "break", "Break"
        ASSEMBLY = "assembly", "Assembly"
        OTHER = "other", "Other"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    school = models.ForeignKey(
        School,
        on_delete=models.CASCADE,
        related_name="timetable_periods",
    )

    name = models.CharField(max_length=100)

    period_type = models.CharField(
        max_length=20,
        choices=PeriodType.choices,
        default=PeriodType.LESSON,
    )

    start_time = models.TimeField()
    end_time = models.TimeField()

    order = models.PositiveSmallIntegerField()

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["order"]

        constraints = [
            models.UniqueConstraint(
                fields=["school", "name"],
                name="unique_school_period_name",
            ),
            models.UniqueConstraint(
                fields=["school", "order"],
                name="unique_school_period_order",
            ),
        ]

        indexes = [
            models.Index(
                fields=["school", "is_active", "order"],
                name="tt_period_school_active_idx",
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        if self.start_time and self.end_time:
            if self.end_time <= self.start_time:
                errors["end_time"] = (
                    "Period end time must be after its start time."
                )

        if (
            self.is_active
            and self.school_id
            and self.start_time
            and self.end_time
        ):
            overlapping_periods = (
                TimetablePeriod.objects
                .filter(
                    school_id=self.school_id,
                    is_active=True,
                    start_time__lt=self.end_time,
                    end_time__gt=self.start_time,
                )
                .exclude(pk=self.pk)
            )

            if overlapping_periods.exists():
                errors["start_time"] = (
                    "This period overlaps with another active "
                    "period in the school."
                )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def is_teaching_period(self):
        return self.period_type == self.PeriodType.LESSON

    def __str__(self):
        return (
            f"{self.name} "
            f"({self.start_time} - {self.end_time})"
        )


class Classroom(models.Model):
    """
    A physical teaching space belonging to one school.
    Examples: Room 1, Science Laboratory, Computer Laboratory.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    school = models.ForeignKey(
        School,
        on_delete=models.CASCADE,
        related_name="classrooms",
    )

    name = models.CharField(max_length=100)

    location = models.CharField(
        max_length=150,
        blank=True,
        default="",
    )

    capacity = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    description = models.TextField(
        blank=True,
        default="",
    )

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

        constraints = [
            models.UniqueConstraint(
                fields=["school", "name"],
                name="unique_school_classroom_name",
            ),
        ]

        indexes = [
            models.Index(
                fields=["school", "is_active"],
                name="tt_room_school_active_idx",
            ),
        ]

    def clean(self):
        super().clean()

        if self.capacity is not None and self.capacity < 1:
            raise ValidationError({
                "capacity": "Classroom capacity must be at least 1."
            })

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Timetable(models.Model):
    """
    A timetable belonging to one class for one academic term.

    Each class has its own timetable for a particular term.
    Published timetables cannot be edited directly.
    """

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    school = models.ForeignKey(
        School,
        on_delete=models.CASCADE,
        related_name="timetables",
    )

    school_class = models.ForeignKey(
        SchoolClass,
        on_delete=models.PROTECT,
        related_name="timetables",
    )

    term = models.ForeignKey(
        AcademicTerm,
        on_delete=models.PROTECT,
        related_name="timetables",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
        db_index=True,
    )

    published_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = [
            "school_class__class_level__display_order",
            "school_class__section_name",
        ]

        constraints = [
            models.UniqueConstraint(
                fields=["school_class", "term"],
                name="unique_class_timetable_per_term",
            ),
        ]

        indexes = [
            models.Index(
                fields=["school", "term", "status"],
                name="tt_school_term_status_idx",
            ),
            models.Index(
                fields=["school_class", "status"],
                name="tt_class_status_idx",
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        if self.school_class_id and self.school_id:
            if self.school_class.school_id != self.school_id:
                errors["school_class"] = (
                    "The class must belong to this school."
                )

            elif not self.school_class.is_active:
                errors["school_class"] = (
                    "An inactive class cannot receive a timetable."
                )

        if self.term_id and self.school_id:
            if self.term.session.school_id != self.school_id:
                errors["term"] = (
                    "The academic term must belong to this school."
                )

        if self.status == self.Status.PUBLISHED:
            if not self.pk:
                errors["status"] = (
                    "Create the timetable as a draft before publishing."
                )
            else:
                entries = self.entries.select_related(
                    "period",
                    "classroom",
                ).all()

                if not entries.exists():
                    errors["status"] = (
                        "A timetable must contain at least one lesson "
                        "before it can be published."
                    )
                else:
                    for entry in entries:
                        try:
                            entry.full_clean()
                        except ValidationError:
                            errors["status"] = (
                                "The timetable contains invalid lessons "
                                "and cannot be published."
                            )
                            break

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        previous_status = None

        if self.pk:
            previous_status = (
                Timetable.objects
                .filter(pk=self.pk)
                .values_list("status", flat=True)
                .first()
            )

        if (
            previous_status == self.Status.PUBLISHED
            and self.status != self.Status.DRAFT
        ):
            raise ValidationError(
                "A published timetable must first be returned "
                "to draft before it can be changed."
            )

        if self.status == self.Status.PUBLISHED:
            if previous_status != self.Status.PUBLISHED:
                self.published_at = timezone.now()

        elif self.status == self.Status.DRAFT:
            self.published_at = None

        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return (
            f"{self.school_class.full_name} - "
            f"{self.term.name} - {self.term.session.name}"
        )


class TimetableEntry(models.Model):
    """
    One scheduled subject inside a class timetable.

    Subjects are entered directly by the timetable manager.
    Teacher assignments are not required.
    """

    class Weekday(models.IntegerChoices):
        MONDAY = 1, "Monday"
        TUESDAY = 2, "Tuesday"
        WEDNESDAY = 3, "Wednesday"
        THURSDAY = 4, "Thursday"
        FRIDAY = 5, "Friday"
        SATURDAY = 6, "Saturday"
        SUNDAY = 7, "Sunday"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    timetable = models.ForeignKey(
        Timetable,
        on_delete=models.CASCADE,
        related_name="entries",
    )

    subject_name = models.CharField(max_length=150)

    period = models.ForeignKey(
        TimetablePeriod,
        on_delete=models.PROTECT,
        related_name="timetable_entries",
    )

    classroom = models.ForeignKey(
        Classroom,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="timetable_entries",
    )

    weekday = models.PositiveSmallIntegerField(
        choices=Weekday.choices,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["weekday", "period__order"]

        constraints = [
            models.UniqueConstraint(
                fields=["timetable", "weekday", "period"],
                name="unique_class_timetable_slot",
            ),
            models.CheckConstraint(
                condition=Q(weekday__gte=1) & Q(weekday__lte=7),
                name="valid_timetable_weekday",
            ),
        ]

        indexes = [
            models.Index(
                fields=["weekday", "period"],
                name="tt_entry_day_period_idx",
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        self.subject_name = (
            self.subject_name.strip()
            if self.subject_name
            else ""
        )

        if not self.subject_name:
            errors["subject_name"] = (
                "Enter a subject name for this lesson."
            )

        if not self.timetable_id:
            if errors:
                raise ValidationError(errors)
            return

        timetable = self.timetable

        if self.period_id:
            period = self.period

            if period.school_id != timetable.school_id:
                errors["period"] = (
                    "The period must belong to this school."
                )

            elif not period.is_active:
                errors["period"] = (
                    "An inactive period cannot be scheduled."
                )

            elif not period.is_teaching_period:
                errors["period"] = (
                    "Lessons cannot be scheduled during "
                    "breaks or non-teaching periods."
                )

        if self.classroom_id:
            if self.classroom.school_id != timetable.school_id:
                errors["classroom"] = (
                    "The classroom must belong to this school."
                )

            elif not self.classroom.is_active:
                errors["classroom"] = (
                    "An inactive classroom cannot be scheduled."
                )

        if (
            self.classroom_id
            and self.period_id
            and self.weekday
            and not errors
        ):
            classroom_conflict = (
                TimetableEntry.objects
                .filter(
                    classroom_id=self.classroom_id,
                    weekday=self.weekday,
                    period_id=self.period_id,
                    timetable__term_id=timetable.term_id,
                )
                .exclude(pk=self.pk)
                .exists()
            )

            if classroom_conflict:
                errors["classroom"] = (
                    "This classroom is already booked "
                    "during this period."
                )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.subject_name = (
            self.subject_name.strip()
            if self.subject_name
            else ""
        )

        if self.timetable_id:
            timetable_status = (
                Timetable.objects
                .filter(pk=self.timetable_id)
                .values_list("status", flat=True)
                .first()
            )

            if timetable_status == Timetable.Status.PUBLISHED:
                raise ValidationError(
                    "Lessons in a published timetable cannot be edited. "
                    "Return the timetable to draft first."
                )

        self.full_clean()
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        if self.timetable.status == Timetable.Status.PUBLISHED:
            raise ValidationError(
                "Lessons in a published timetable cannot be deleted. "
                "Return the timetable to draft first."
            )

        return super().delete(*args, **kwargs)

    def __str__(self):
        return (
            f"{self.subject_name} - "
            f"{self.timetable.school_class.full_name} - "
            f"{self.get_weekday_display()}"
        )
