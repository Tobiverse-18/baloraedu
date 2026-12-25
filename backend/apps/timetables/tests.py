
from datetime import date, time

from django.core.exceptions import ValidationError
from django.test import TestCase

from apps.schools.models import School
from apps.academics.models import (
    AcademicSession,
    AcademicTerm,
    ClassLevel,
    SchoolClass,
)

from .models import (
    Classroom,
    Timetable,
    TimetableEntry,
    TimetablePeriod,
)
from .services import (
    create_timetable,
    save_timetable_entry,
    delete_timetable_entry,
    publish_timetable,
    return_timetable_to_draft,
)


class TimetableTestBase(TestCase):

    def setUp(self):
        self.school = School.objects.create(
            name="Timetable Test School",
        )

        self.other_school = School.objects.create(
            name="Another Timetable School",
        )

        self.session = AcademicSession.objects.create(
            school=self.school,
            name="2026/2027",
            start_date=date(2026, 9, 1),
            end_date=date(2027, 7, 31),
            is_current=True,
        )

        self.other_session = AcademicSession.objects.create(
            school=self.other_school,
            name="2026/2027",
            start_date=date(2026, 9, 1),
            end_date=date(2027, 7, 31),
            is_current=True,
        )

        self.term = AcademicTerm.objects.create(
            session=self.session,
            name="First Term",
            term_number=1,
            start_date=date(2026, 9, 1),
            end_date=date(2026, 12, 15),
            is_current=True,
        )

        self.other_term = AcademicTerm.objects.create(
            session=self.other_session,
            name="First Term",
            term_number=1,
            start_date=date(2026, 9, 1),
            end_date=date(2026, 12, 15),
            is_current=True,
        )

        self.class_level = ClassLevel.objects.create(
            school=self.school,
            name="JSS 1",
            category=ClassLevel.Category.JUNIOR_SECONDARY,
        )

        self.school_class = SchoolClass.objects.create(
            school=self.school,
            class_level=self.class_level,
            section_name="A",
        )

        self.second_class = SchoolClass.objects.create(
            school=self.school,
            class_level=self.class_level,
            section_name="B",
        )

        self.other_class_level = ClassLevel.objects.create(
            school=self.other_school,
            name="JSS 1",
            category=ClassLevel.Category.JUNIOR_SECONDARY,
        )

        self.other_school_class = SchoolClass.objects.create(
            school=self.other_school,
            class_level=self.other_class_level,
            section_name="A",
        )

        self.period = self.create_period(
            name="Period 1",
            start_time=time(8, 0),
            end_time=time(9, 0),
            order=1,
        )

        self.second_period = self.create_period(
            name="Period 2",
            start_time=time(9, 0),
            end_time=time(10, 0),
            order=2,
        )

        self.break_period = self.create_period(
            name="Break",
            period_type=TimetablePeriod.PeriodType.BREAK,
            start_time=time(10, 0),
            end_time=time(10, 30),
            order=3,
        )

        self.classroom = Classroom.objects.create(
            school=self.school,
            name="Room 1",
            capacity=40,
        )

        self.second_classroom = Classroom.objects.create(
            school=self.school,
            name="Room 2",
            capacity=30,
        )

        self.timetable = self.create_timetable()

    def create_period(self, **kwargs):
        defaults = {
            "school": self.school,
            "name": "Period",
            "period_type": TimetablePeriod.PeriodType.LESSON,
            "start_time": time(8, 0),
            "end_time": time(9, 0),
            "order": 1,
        }

        defaults.update(kwargs)

        return TimetablePeriod.objects.create(**defaults)

    def create_timetable(self, **kwargs):
        defaults = {
            "school": self.school,
            "school_class": self.school_class,
            "term": self.term,
        }

        defaults.update(kwargs)

        return Timetable.objects.create(**defaults)

    def create_entry(self, **kwargs):
        defaults = {
            "timetable": self.timetable,
            "subject_name": "Mathematics",
            "period": self.period,
            "weekday": TimetableEntry.Weekday.MONDAY,
        }

        defaults.update(kwargs)

        return TimetableEntry.objects.create(**defaults)

    def create_service_entry(self, **kwargs):
        defaults = {
            "school_id": self.school.pk,
            "timetable_id": self.timetable.pk,
            "subject_name": "Mathematics",
            "period_id": self.period.pk,
            "weekday": TimetableEntry.Weekday.MONDAY,
        }

        defaults.update(kwargs)

        return save_timetable_entry(**defaults)


class TimetablePeriodTests(TimetableTestBase):

    def test_period_can_be_created(self):
        self.assertEqual(self.period.school, self.school)
        self.assertEqual(self.period.name, "Period 1")

    def test_period_has_uuid_primary_key(self):
        self.assertIsNotNone(self.period.pk)

    def test_period_end_must_be_after_start(self):
        with self.assertRaises(ValidationError):
            self.create_period(
                name="Invalid Period",
                order=10,
                start_time=time(10, 0),
                end_time=time(9, 0),
            )

    def test_active_periods_cannot_overlap(self):
        with self.assertRaises(ValidationError):
            self.create_period(
                name="Overlapping Period",
                order=10,
                start_time=time(8, 30),
                end_time=time(9, 30),
            )

    def test_adjacent_periods_are_allowed(self):
        period = self.create_period(
            name="Period 4",
            order=4,
            start_time=time(10, 30),
            end_time=time(11, 30),
        )

        self.assertIsNotNone(period.pk)

    def test_inactive_period_does_not_block_overlap(self):
        self.period.is_active = False
        self.period.save()

        overlapping = TimetablePeriod.objects.create(
            school=self.school,
            name="Replacement Period",
            start_time=time(8, 30),
            end_time=time(8, 50),
            order=10,
            is_active=True,
        )

        self.assertIsNotNone(overlapping.pk)

    def test_non_teaching_period_is_identified(self):
        self.assertFalse(self.break_period.is_teaching_period)
        self.assertTrue(self.period.is_teaching_period)

    def test_duplicate_period_name_is_rejected(self):
        with self.assertRaises(ValidationError):
            self.create_period(
                name="Period 1",
                order=10,
                start_time=time(11, 0),
                end_time=time(12, 0),
            )

    def test_duplicate_period_order_is_rejected(self):
        with self.assertRaises(ValidationError):
            self.create_period(
                name="Another Period",
                order=1,
                start_time=time(11, 0),
                end_time=time(12, 0),
            )

    def test_different_schools_can_use_same_period_name(self):
        period = TimetablePeriod.objects.create(
            school=self.other_school,
            name="Period 1",
            start_time=time(8, 0),
            end_time=time(9, 0),
            order=1,
        )

        self.assertEqual(period.school, self.other_school)


class ClassroomTests(TimetableTestBase):

    def test_classroom_can_be_created(self):
        self.assertEqual(self.classroom.name, "Room 1")

    def test_classroom_capacity_must_be_positive(self):
        with self.assertRaises(ValidationError):
            Classroom.objects.create(
                school=self.school,
                name="Invalid Room",
                capacity=0,
            )

    def test_classroom_capacity_can_be_blank(self):
        classroom = Classroom.objects.create(
            school=self.school,
            name="Open Space",
        )

        self.assertIsNone(classroom.capacity)

    def test_duplicate_classroom_name_is_rejected(self):
        with self.assertRaises(ValidationError):
            Classroom.objects.create(
                school=self.school,
                name="Room 1",
            )

    def test_same_classroom_name_can_exist_in_another_school(self):
        classroom = Classroom.objects.create(
            school=self.other_school,
            name="Room 1",
        )

        self.assertEqual(classroom.school, self.other_school)


class TimetableModelTests(TimetableTestBase):

    def test_timetable_can_be_created_as_draft(self):
        self.assertEqual(
            self.timetable.status,
            Timetable.Status.DRAFT,
        )

    def test_timetable_has_uuid_primary_key(self):
        self.assertIsNotNone(self.timetable.pk)

    def test_class_cannot_have_two_timetables_for_same_term(self):
        with self.assertRaises(ValidationError):
            self.create_timetable()

    def test_class_can_have_timetable_for_another_term(self):
        second_term = AcademicTerm.objects.create(
            session=self.session,
            name="Second Term",
            term_number=2,
            start_date=date(2027, 1, 5),
            end_date=date(2027, 4, 10),
        )

        timetable = self.create_timetable(term=second_term)

        self.assertEqual(timetable.term, second_term)

    def test_class_from_another_school_is_rejected(self):
        with self.assertRaises(ValidationError):
            self.create_timetable(
                school_class=self.other_school_class,
            )

    def test_term_from_another_school_is_rejected(self):
        with self.assertRaises(ValidationError):
            self.create_timetable(
                term=self.other_term,
            )

    def test_inactive_class_cannot_receive_timetable(self):
        self.school_class.is_active = False
        self.school_class.save()

        with self.assertRaises(ValidationError):
            self.create_timetable(
                school_class=self.school_class,
            )

    def test_empty_timetable_cannot_be_published(self):
        self.timetable.status = Timetable.Status.PUBLISHED

        with self.assertRaises(ValidationError):
            self.timetable.save()

    def test_published_timetable_cannot_be_edited_directly(self):
        self.create_entry()

        self.timetable.status = Timetable.Status.PUBLISHED
        self.timetable.save()

        self.timetable.refresh_from_db()

        with self.assertRaises(ValidationError):
            self.timetable.save()

    def test_published_timetable_can_be_returned_to_draft(self):
        self.create_entry()

        self.timetable.status = Timetable.Status.PUBLISHED
        self.timetable.save()

        self.timetable.status = Timetable.Status.DRAFT
        self.timetable.save()

        self.timetable.refresh_from_db()

        self.assertEqual(
            self.timetable.status,
            Timetable.Status.DRAFT,
        )

        self.assertIsNone(self.timetable.published_at)


class TimetableEntryTests(TimetableTestBase):

    def test_lesson_can_be_created_without_teacher(self):
        entry = self.create_entry()

        self.assertEqual(entry.subject_name, "Mathematics")
        self.assertEqual(entry.period, self.period)

    def test_subject_name_is_trimmed(self):
        entry = self.create_entry(
            subject_name="  English Language  ",
        )

        self.assertEqual(entry.subject_name, "English Language")

    def test_blank_subject_name_is_rejected(self):
        with self.assertRaises(ValidationError):
            self.create_entry(subject_name="")

    def test_whitespace_subject_name_is_rejected(self):
        with self.assertRaises(ValidationError):
            self.create_entry(subject_name="   ")

    def test_break_period_cannot_be_used_for_a_lesson(self):
        with self.assertRaises(ValidationError):
            self.create_entry(period=self.break_period)

    def test_inactive_period_cannot_be_used(self):
        self.period.is_active = False
        self.period.save()

        with self.assertRaises(ValidationError):
            self.create_entry()

    def test_period_from_another_school_is_rejected(self):
        other_period = TimetablePeriod.objects.create(
            school=self.other_school,
            name="Period 1",
            start_time=time(8, 0),
            end_time=time(9, 0),
            order=1,
        )

        with self.assertRaises(ValidationError):
            self.create_entry(period=other_period)

    def test_classroom_from_another_school_is_rejected(self):
        other_room = Classroom.objects.create(
            school=self.other_school,
            name="Room 1",
        )

        with self.assertRaises(ValidationError):
            self.create_entry(classroom=other_room)

    def test_inactive_classroom_cannot_be_used(self):
        self.classroom.is_active = False
        self.classroom.save()

        with self.assertRaises(ValidationError):
            self.create_entry(classroom=self.classroom)

    def test_different_classes_can_have_lessons_at_same_time(self):
        second_timetable = self.create_timetable(
            school_class=self.second_class,
        )

        self.create_entry()

        entry = TimetableEntry.objects.create(
            timetable=second_timetable,
            subject_name="English Language",
            period=self.period,
            weekday=TimetableEntry.Weekday.MONDAY,
        )

        self.assertIsNotNone(entry.pk)

    def test_classroom_cannot_be_booked_twice_in_same_period(self):
        second_timetable = self.create_timetable(
            school_class=self.second_class,
        )

        self.create_entry(classroom=self.classroom)

        with self.assertRaises(ValidationError):
            TimetableEntry.objects.create(
                timetable=second_timetable,
                subject_name="English Language",
                period=self.period,
                classroom=self.classroom,
                weekday=TimetableEntry.Weekday.MONDAY,
            )

    def test_different_classrooms_can_be_used_at_same_time(self):
        second_timetable = self.create_timetable(
            school_class=self.second_class,
        )

        self.create_entry(classroom=self.classroom)

        entry = TimetableEntry.objects.create(
            timetable=second_timetable,
            subject_name="English Language",
            period=self.period,
            classroom=self.second_classroom,
            weekday=TimetableEntry.Weekday.MONDAY,
        )

        self.assertIsNotNone(entry.pk)

    def test_same_class_cannot_have_two_lessons_in_same_slot(self):
        self.create_entry()

        with self.assertRaises(ValidationError):
            self.create_entry(
                subject_name="English Language",
            )

    def test_same_class_can_have_lessons_in_different_periods(self):
        self.create_entry()

        entry = self.create_entry(
            period=self.second_period,
            subject_name="English Language",
        )

        self.assertIsNotNone(entry.pk)

    def test_same_class_can_have_lessons_on_another_day(self):
        self.create_entry()

        entry = self.create_entry(
            weekday=TimetableEntry.Weekday.TUESDAY,
        )

        self.assertIsNotNone(entry.pk)

    def test_published_timetable_entry_cannot_be_edited(self):
        entry = self.create_entry()

        self.timetable.status = Timetable.Status.PUBLISHED
        self.timetable.save()

        entry.weekday = TimetableEntry.Weekday.TUESDAY

        with self.assertRaises(ValidationError):
            entry.save()

    def test_published_timetable_entry_cannot_be_deleted(self):
        entry = self.create_entry()

        self.timetable.status = Timetable.Status.PUBLISHED
        self.timetable.save()

        with self.assertRaises(ValidationError):
            entry.delete()


class TimetableServiceTests(TimetableTestBase):

    def test_create_timetable_service(self):
        timetable = create_timetable(
            school_id=self.school.pk,
            school_class=self.second_class,
            term=self.term,
        )

        self.assertEqual(timetable.school, self.school)
        self.assertEqual(timetable.school_class, self.second_class)

    def test_create_timetable_rejects_class_from_another_school(self):
        with self.assertRaises(ValidationError):
            create_timetable(
                school_id=self.school.pk,
                school_class=self.other_school_class,
                term=self.term,
            )

    def test_create_timetable_rejects_term_from_another_school(self):
        with self.assertRaises(ValidationError):
            create_timetable(
                school_id=self.school.pk,
                school_class=self.school_class,
                term=self.other_term,
            )

    def test_save_timetable_entry_service(self):
        entry = self.create_service_entry()

        self.assertEqual(entry.subject_name, "Mathematics")
        self.assertEqual(entry.period, self.period)

    def test_update_timetable_entry_service(self):
        entry = self.create_service_entry()

        updated = self.create_service_entry(
            entry_id=entry.pk,
            subject_name="English Language",
            period_id=self.second_period.pk,
            weekday=TimetableEntry.Weekday.TUESDAY,
        )

        self.assertEqual(updated.pk, entry.pk)
        self.assertEqual(updated.subject_name, "English Language")
        self.assertEqual(updated.period, self.second_period)
        self.assertEqual(
            updated.weekday,
            TimetableEntry.Weekday.TUESDAY,
        )

    def test_save_entry_rejects_blank_subject_name(self):
        with self.assertRaises(ValidationError):
            self.create_service_entry(subject_name="   ")

    def test_save_entry_rejects_period_from_another_school(self):
        other_period = TimetablePeriod.objects.create(
            school=self.other_school,
            name="Period 1",
            start_time=time(8, 0),
            end_time=time(9, 0),
            order=1,
        )

        with self.assertRaises(ValidationError):
            self.create_service_entry(
                period_id=other_period.pk,
            )

    def test_save_entry_rejects_classroom_from_another_school(self):
        other_room = Classroom.objects.create(
            school=self.other_school,
            name="Room 1",
        )

        with self.assertRaises(ValidationError):
            self.create_service_entry(
                classroom_id=other_room.pk,
            )

    def test_delete_timetable_entry_service(self):
        entry = self.create_service_entry()

        delete_timetable_entry(
            school_id=self.school.pk,
            timetable_id=self.timetable.pk,
            entry_id=entry.pk,
        )

        self.assertFalse(
            TimetableEntry.objects.filter(pk=entry.pk).exists()
        )

    def test_publish_timetable_service(self):
        self.create_service_entry()

        timetable = publish_timetable(
            school_id=self.school.pk,
            timetable_id=self.timetable.pk,
        )

        self.assertEqual(
            timetable.status,
            Timetable.Status.PUBLISHED,
        )

        self.assertIsNotNone(timetable.published_at)

    def test_publish_empty_timetable_is_rejected(self):
        with self.assertRaises(ValidationError):
            publish_timetable(
                school_id=self.school.pk,
                timetable_id=self.timetable.pk,
            )

    def test_published_timetable_cannot_receive_new_entry(self):
        self.create_service_entry()

        publish_timetable(
            school_id=self.school.pk,
            timetable_id=self.timetable.pk,
        )

        with self.assertRaises(ValidationError):
            self.create_service_entry(
                weekday=TimetableEntry.Weekday.TUESDAY,
            )

    def test_published_timetable_cannot_be_deleted_through_service(self):
        entry = self.create_service_entry()

        publish_timetable(
            school_id=self.school.pk,
            timetable_id=self.timetable.pk,
        )

        with self.assertRaises(ValidationError):
            delete_timetable_entry(
                school_id=self.school.pk,
                timetable_id=self.timetable.pk,
                entry_id=entry.pk,
            )

    def test_return_published_timetable_to_draft(self):
        self.create_service_entry()

        publish_timetable(
            school_id=self.school.pk,
            timetable_id=self.timetable.pk,
        )

        timetable = return_timetable_to_draft(
            school_id=self.school.pk,
            timetable_id=self.timetable.pk,
        )

        self.assertEqual(
            timetable.status,
            Timetable.Status.DRAFT,
        )

        self.assertIsNone(timetable.published_at)

    def test_return_draft_timetable_to_draft_is_rejected(self):
        with self.assertRaises(ValidationError):
            return_timetable_to_draft(
                school_id=self.school.pk,
                timetable_id=self.timetable.pk,
            )
