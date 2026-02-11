"""Service: Fortschrittsberechnung."""

from datetime import date, timedelta

from ..dto import StatusIndicator
from ..entities import Course, CourseStatus, Enrollment


class ProgressService:
    """
    Berechnet ECTS-Fortschritt in Zeiträumen und bewertet
    das Abschlussrisiko (Soll vs. Ist).
    """

    def ects_completed_in_period(
        self,
        enrollment: Enrollment,
        days: int,
        today: date,
        courses: list[Course],
    ) -> int:
        """Anzahl ECTS, die in den letzten [days] Tagen abgeschlossen wurden."""
        course_map = {c.course_code: c for c in courses}
        progress = getattr(enrollment, "course_progress", []) or []
        period_start = today - timedelta(days=days)
        total = 0
        for entry in progress:
            if entry.status not in (CourseStatus.GRADED, CourseStatus.CREDITED):
                continue
            if entry.completed_at is None:
                continue
            if period_start <= entry.completed_at <= today:
                course = course_map.get(entry.course_code)
                if course is not None:
                    total += course.ects
        return total

    def required_ects_in_period(
        self,
        enrollment: Enrollment,
        days: int,
        today: date,
        courses: list[Course],
    ) -> float:
        """Linear benötigte ECTS in der Periode (gleichmäßig bis Ende)."""
        remaining = enrollment.ects_remaining(courses)
        days_left = enrollment.days_remaining(today)
        if days_left <= 0 or remaining <= 0:
            return 0.0
        per_day = remaining / days_left
        return per_day * min(days, days_left)

    def evaluate_risk(
        self,
        enrollment: Enrollment,
        today: date,
        courses: list[Course],
    ) -> StatusIndicator:
        """Risiko-Indikator: Soll (90 Tage) vs. Ist, mit Early-Study-Guard."""
        if (today - enrollment.start_date).days < 30:
            return StatusIndicator.NONE
        actual = self.ects_completed_in_period(enrollment, 90, today, courses)
        required = self.required_ects_in_period(enrollment, 90, today, courses)
        if required <= 0:
            return StatusIndicator.GREEN
        if actual >= required:
            return StatusIndicator.GREEN
        if actual >= required * 0.5:
            return StatusIndicator.YELLOW
        return StatusIndicator.RED
