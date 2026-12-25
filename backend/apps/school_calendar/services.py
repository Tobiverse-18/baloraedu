from datetime import timedelta

from apps.school_calendar.models import SchoolCalendarEvent


CLOSED_EVENT_TYPES = {
    SchoolCalendarEvent.EventType.PUBLIC_HOLIDAY,
    SchoolCalendarEvent.EventType.SCHOOL_HOLIDAY,
    SchoolCalendarEvent.EventType.MIDTERM_BREAK,
    SchoolCalendarEvent.EventType.VACATION,
    SchoolCalendarEvent.EventType.SCHOOL_CLOSURE,
}


def get_school_day_status(school, target_date):
    """
    Determines whether attendance is expected on a particular date.
    """

    return get_school_day_statuses(
        school,
        target_date,
        target_date,
    )[target_date]


def get_school_day_statuses(school, start_date, end_date):
    """
    Determines instructional-day status for a date range.

    Calendar events are loaded once to avoid an N+1 query
    when generating attendance history.
    """

    events = list(
        SchoolCalendarEvent.objects.filter(
            school=school,
            is_active=True,
            start_date__lte=end_date,
            end_date__gte=start_date,
        ).order_by("start_date", "created_at")
    )

    results = {}
    current_date = start_date

    while current_date <= end_date:
        weekday = current_date.strftime("%A")

        matching_events = [
            event
            for event in events
            if event.start_date <= current_date <= event.end_date
        ]

        closed_event = next(
            (
                event
                for event in matching_events
                if event.event_type in CLOSED_EVENT_TYPES
            ),
            None,
        )

        if closed_event:
            results[current_date] = {
                "date": current_date,
                "weekday": weekday,
                "is_instructional_day": False,
                "can_mark_attendance": False,
                "reason": (
                    f"{closed_event.title}. Attendance is unavailable "
                    "on this date."
                ),
                "event": {
                    "id": str(closed_event.id),
                    "title": closed_event.title,
                    "event_type": closed_event.event_type,
                    "start_date": closed_event.start_date,
                    "end_date": closed_event.end_date,
                },
            }

            current_date += timedelta(days=1)
            continue

        explicit_event = next(
            (
                event
                for event in matching_events
                if event.attendance_rule in [
                    SchoolCalendarEvent.AttendanceRule.REQUIRED,
                    SchoolCalendarEvent.AttendanceRule.CLOSED,
                ]
            ),
            None,
        )

        if explicit_event:
            required = (
                explicit_event.attendance_rule
                == SchoolCalendarEvent.AttendanceRule.REQUIRED
            )

            results[current_date] = {
                "date": current_date,
                "weekday": weekday,
                "is_instructional_day": required,
                "can_mark_attendance": required,
                "reason": (
                    f"{explicit_event.title}. "
                    + (
                        "Attendance is expected."
                        if required
                        else "Attendance is not required."
                    )
                ),
                "event": {
                    "id": str(explicit_event.id),
                    "title": explicit_event.title,
                    "event_type": explicit_event.event_type,
                    "start_date": explicit_event.start_date,
                    "end_date": explicit_event.end_date,
                },
            }

            current_date += timedelta(days=1)
            continue

        is_weekday = current_date.weekday() < 5

        results[current_date] = {
            "date": current_date,
            "weekday": weekday,
            "is_instructional_day": is_weekday,
            "can_mark_attendance": is_weekday,
            "reason": (
                "Normal school day."
                if is_weekday
                else (
                    "Weekend — Attendance unavailable. "
                    "Your school operates Monday to Friday, "
                    "so attendance cannot be marked today."
                )
            ),
            "event": None,
        }

        current_date += timedelta(days=1)

    return results