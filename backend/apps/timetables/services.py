
from django.core.exceptions import ValidationError
from django.db import transaction

from apps.schools.models import School
from apps.academics.models import AcademicTerm

from .models import (
    Classroom,
    Timetable,
    TimetableEntry,
    TimetablePeriod,
)


def _lock_school(school_id):
    """
    Serialize timetable changes within one school.

    PostgreSQL holds this row lock until the surrounding transaction
    finishes. All timetable mutation services must acquire this lock
    before reading or changing scheduling data.
    """
    try:
        return School.objects.select_for_update().get(pk=school_id)
    except School.DoesNotExist:
        raise ValidationError("The selected school does not exist.")


def _get_timetable(*, timetable_id, school_id):
    try:
        return (
            Timetable.objects
            .select_for_update()
            .get(
                pk=timetable_id,
                school_id=school_id,
            )
        )
    except Timetable.DoesNotExist:
        raise ValidationError(
            "The timetable does not exist in this school."
        )


def _ensure_draft(timetable):
    if timetable.status != Timetable.Status.DRAFT:
        raise ValidationError(
            "This timetable is published. Return it to draft "
            "before making changes."
        )


def _get_period(*, period_id, school_id):
    try:
        return TimetablePeriod.objects.get(
            pk=period_id,
            school_id=school_id,
        )
    except TimetablePeriod.DoesNotExist:
        raise ValidationError(
            "The selected timetable period does not belong "
            "to this school."
        )


def _get_classroom(*, classroom_id, school_id):
    if classroom_id is None:
        return None

    try:
        return Classroom.objects.get(
            pk=classroom_id,
            school_id=school_id,
        )
    except Classroom.DoesNotExist:
        raise ValidationError(
            "The selected classroom does not belong "
            "to this school."
        )


@transaction.atomic
def create_timetable(
    *,
    school_id,
    school_class,
    term,
):
    """
    Create one draft timetable for a class and academic term.

    The class and term must belong to the selected school.
    """
    school = _lock_school(school_id)

    if school_class.school_id != school.pk:
        raise ValidationError(
            "The selected class does not belong to this school."
        )

    if term.session.school_id != school.pk:
        raise ValidationError(
            "The selected academic term does not belong "
            "to this school."
        )

    timetable = Timetable(
        school=school,
        school_class=school_class,
        term=term,
        status=Timetable.Status.DRAFT,
    )

    timetable.full_clean()
    timetable.save()

    return timetable


@transaction.atomic
def save_timetable_entry(
    *,
    school_id,
    timetable_id,
    subject_name,
    period_id,
    weekday,
    classroom_id=None,
    entry_id=None,
):
    """
    Create or update a subject lesson in a draft timetable.

    The school lock ensures competing scheduling requests cannot
    simultaneously pass classroom conflict checks.
    """
    school = _lock_school(school_id)

    timetable = _get_timetable(
        timetable_id=timetable_id,
        school_id=school.pk,
    )

    _ensure_draft(timetable)

    period = _get_period(
        period_id=period_id,
        school_id=school.pk,
    )

    classroom = _get_classroom(
        classroom_id=classroom_id,
        school_id=school.pk,
    )

    if entry_id is not None:
        try:
            entry = (
                TimetableEntry.objects
                .select_for_update()
                .get(
                    pk=entry_id,
                    timetable=timetable,
                )
            )
        except TimetableEntry.DoesNotExist:
            raise ValidationError(
                "The selected lesson does not exist "
                "in this timetable."
            )

        entry.subject_name = subject_name
        entry.period = period
        entry.classroom = classroom
        entry.weekday = weekday

    else:
        entry = TimetableEntry(
            timetable=timetable,
            subject_name=subject_name,
            period=period,
            classroom=classroom,
            weekday=weekday,
        )

    entry.full_clean()
    entry.save()

    return entry


@transaction.atomic
def delete_timetable_entry(
    *,
    school_id,
    timetable_id,
    entry_id,
):
    """
    Delete a lesson from a draft timetable.
    """
    school = _lock_school(school_id)

    timetable = _get_timetable(
        timetable_id=timetable_id,
        school_id=school.pk,
    )

    _ensure_draft(timetable)

    try:
        entry = (
            TimetableEntry.objects
            .select_for_update()
            .get(
                pk=entry_id,
                timetable=timetable,
            )
        )
    except TimetableEntry.DoesNotExist:
        raise ValidationError(
            "The selected lesson does not exist "
            "in this timetable."
        )

    entry.delete()


@transaction.atomic
def publish_timetable(
    *,
    school_id,
    timetable_id,
):
    """
    Validate and publish a draft timetable.

    Every lesson is checked again immediately before publication.
    """
    school = _lock_school(school_id)

    timetable = _get_timetable(
        timetable_id=timetable_id,
        school_id=school.pk,
    )

    _ensure_draft(timetable)

    entries = (
        TimetableEntry.objects
        .filter(timetable=timetable)
        .select_related(
            "period",
            "classroom",
        )
    )

    if not entries.exists():
        raise ValidationError(
            "A timetable must contain at least one lesson "
            "before it can be published."
        )

    for entry in entries:
        entry.full_clean()

    timetable.status = Timetable.Status.PUBLISHED
    timetable.published_at = None
    timetable.save()

    return timetable


@transaction.atomic
def return_timetable_to_draft(
    *,
    school_id,
    timetable_id,
):
    """
    Return a published timetable to draft so authorised managers
    can make changes.
    """
    school = _lock_school(school_id)

    timetable = _get_timetable(
        timetable_id=timetable_id,
        school_id=school.pk,
    )

    if timetable.status != Timetable.Status.PUBLISHED:
        raise ValidationError(
            "Only a published timetable can be returned to draft."
        )

    timetable.status = Timetable.Status.DRAFT
    timetable.save()

    return timetable


@transaction.atomic
def create_timetable_period(*, school_id, data):
    """Create a timetable period for a school."""
    school = _lock_school(school_id)

    period = TimetablePeriod(
        school=school,
        **data,
    )

    period.full_clean()
    period.save()

    return period


@transaction.atomic
def update_timetable_period(*, school_id, period_id, data):
    """Update a period belonging to a school."""
    school = _lock_school(school_id)

    try:
        period = TimetablePeriod.objects.select_for_update().get(
            pk=period_id,
            school=school,
        )
    except TimetablePeriod.DoesNotExist:
        raise ValidationError(
            "The selected timetable period does not exist."
        )

    for field, value in data.items():
        setattr(period, field, value)

    period.full_clean()
    period.save()

    return period


@transaction.atomic
def create_classroom(*, school_id, data):
    """Create a classroom for a school."""
    school = _lock_school(school_id)

    classroom = Classroom(
        school=school,
        **data,
    )

    classroom.full_clean()
    classroom.save()

    return classroom


@transaction.atomic
def update_classroom(*, school_id, classroom_id, data):
    """Update a classroom belonging to a school."""
    school = _lock_school(school_id)

    try:
        classroom = Classroom.objects.select_for_update().get(
            pk=classroom_id,
            school=school,
        )
    except Classroom.DoesNotExist:
        raise ValidationError(
            "The selected classroom does not exist."
        )

    for field, value in data.items():
        setattr(classroom, field, value)

    classroom.full_clean()
    classroom.save()

    return classroom
