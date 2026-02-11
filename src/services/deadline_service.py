"""Service: Fristen und Abgabetermine."""

from datetime import date, timedelta

from ..dto import CourseDeadline
from ..entities import Course, CourseStatus, Enrollment


class DeadlineService:
    """
    Ermittelt Fristen und Abgabetermine für laufende Kurse
    sowie die nächste anstehende Deadline.
    """

    def calculate_days_per_ects(
        self,
        enrollment: Enrollment,
        today: date,
        courses: list[Course],
    ) -> float:
        """Verbleibende Tage pro verbleibendem ECTS."""
        remaining = enrollment.ects_remaining(courses)
        days_left = enrollment.days_remaining(today)
        if remaining <= 0:
            return 0.0
        if days_left <= 0:
            return 0.0
        return days_left / remaining

    def calculate_deadlines(
        self,
        enrollment: Enrollment,
        today: date,
        courses: list[Course] | None = None,
        unlocked_codes: set[str] | None = None,
    ) -> list[CourseDeadline]:
        """Ermittelt kumulative Fristen für offene Kurse basierend auf recommended_semester."""
        if not courses:
            return self._fallback_deadlines(enrollment, today, courses or [])

        days_per_ects = self.calculate_days_per_ects(enrollment, today, courses)
        if days_per_ects <= 0:
            return []

        progress_map: dict[str, CourseStatus] = {}
        for entry in enrollment.course_progress:
            progress_map[entry.course_code] = entry.status

        open_courses: list[Course] = []
        for c in courses:
            status = progress_map.get(c.course_code)
            if status in (CourseStatus.GRADED, CourseStatus.SUBMITTED, CourseStatus.CREDITED):
                continue
            if unlocked_codes is not None and c.course_code not in unlocked_codes:
                continue
            open_courses.append(c)

        # IN_PROGRESS zuerst (Prio 0), dann OPEN (Prio 1), jeweils nach Semester
        def _sort_key(c: Course) -> tuple[int, int, int]:
            status = progress_map.get(c.course_code)
            prio = 0 if status == CourseStatus.IN_PROGRESS else 1
            return (prio, c.recommended_semester, c.ects)

        open_courses.sort(key=_sort_key)

        deadlines: list[CourseDeadline] = []
        cumulative_ects = 0
        for c in open_courses:
            cumulative_ects += c.ects
            deadline_date = today + timedelta(days=int(cumulative_ects * days_per_ects))
            deadlines.append(
                CourseDeadline(
                    course_code=c.course_code,
                    deadline=deadline_date,
                    ects=c.ects,
                    title=c.title,
                )
            )
        return deadlines

    def _fallback_deadlines(
        self,
        enrollment: Enrollment,
        today: date,
        courses: list[Course],
    ) -> list[CourseDeadline]:
        """Fallback: Fristen für Kurse in Bearbeitung (wenn keine Kursliste vorhanden)."""
        days_per_ects = self.calculate_days_per_ects(enrollment, today, courses)
        course_map = {c.course_code: c for c in courses}
        progress = getattr(enrollment, "course_progress", []) or []
        deadlines: list[CourseDeadline] = []
        cumulative_ects = 0
        for entry in progress:
            if entry.status not in (CourseStatus.IN_PROGRESS, CourseStatus.OPEN):
                continue
            course = course_map.get(entry.course_code)
            ects = course.ects if course else 5
            cumulative_ects += ects
            if days_per_ects > 0:
                deadline_date = today + timedelta(
                    days=int(cumulative_ects * days_per_ects)
                )
            else:
                deadline_date = today + timedelta(days=30)
            deadlines.append(
                CourseDeadline(
                    course_code=entry.course_code,
                    deadline=deadline_date,
                    ects=ects,
                )
            )
        return deadlines

    def next_deadline(
        self, deadlines: list[CourseDeadline]
    ) -> CourseDeadline | None:
        """Nächste Frist aus der Liste (frühestes Datum)."""
        if not deadlines:
            return None
        return min(deadlines, key=lambda d: d.deadline)
