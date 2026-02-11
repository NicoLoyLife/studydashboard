"""Entität: Kursfortschritt."""

from dataclasses import dataclass
from datetime import date

from .assessment import Assessment
from .course_status import CourseStatus


@dataclass
class CourseProgress:
    """Fortschritt eines Studierenden in einem Kurs."""

    course_code: str
    status: CourseStatus
    assessment: Assessment | None = None

    @property
    def grade(self) -> float | None:
        """Note aus der Prüfung (Delegation an Assessment)."""
        if self.assessment is None:
            return None
        return self.assessment.grade

    @property
    def completed_at(self) -> date | None:
        """Abschlussdatum (Delegation an Assessment)."""
        if self.assessment is None:
            return None
        return self.assessment.completed_at

    def is_completed(self) -> bool:
        """Kurs ist abgeschlossen, wenn bewertet (GRADED) oder anerkannt (CREDITED)."""
        return self.status in (CourseStatus.GRADED, CourseStatus.CREDITED)
