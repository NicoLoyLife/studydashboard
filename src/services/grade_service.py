"""Service: Notenberechnung und -verwaltung."""

from ..dto import StatusIndicator
from ..entities import Course, CourseStatus, Enrollment


class GradeService:
    """
    Berechnet Notenkennzahlen und bewertet den Studienstatus
    anhand definierter Zielwerte.
    """

    def calculate_weighted_average(
        self, enrollment: Enrollment, courses: list[Course]
    ) -> float:
        """Berechnet den gewichteten Notenschnitt über alle abgeschlossenen Kurse."""
        course_map = {c.course_code: c for c in courses}
        progress = getattr(enrollment, "course_progress", []) or []
        total_weight = 0.0
        weighted_sum = 0.0
        for entry in progress:
            if entry.status != CourseStatus.GRADED or entry.grade is None:
                continue
            course = course_map.get(entry.course_code)
            if course is None:
                continue
            ects = course.ects
            total_weight += ects
            weighted_sum += entry.grade * ects
        if total_weight == 0:
            return 0.0
        return weighted_sum / total_weight

    def evaluate_grade_status(
        self, avg: float, target: float
    ) -> StatusIndicator:
        """Ermittelt die Ampel (GREEN/YELLOW/RED) für den Notenstatus."""
        if avg <= 0.0:
            return StatusIndicator.NONE
        if avg <= target:
            return StatusIndicator.GREEN
        if avg <= target + 0.5:
            return StatusIndicator.YELLOW
        return StatusIndicator.RED
