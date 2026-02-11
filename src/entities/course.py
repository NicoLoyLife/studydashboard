"""Entität: Kurs/Modul."""

from dataclasses import dataclass, field

from .assessment_type import AssessmentType
from .enrollment import Enrollment


@dataclass
class Course:
    """Kurs bzw. Modul."""

    course_code: str
    title: str
    ects: int
    assessment_type: AssessmentType
    is_elective: bool
    prerequisites: list[str | list[str]] = field(default_factory=list)
    recommended_semester: int = 0

    def is_unlocked(self, enrollment: Enrollment) -> bool:
        """Ob der Kurs freigeschaltet ist (alle Voraussetzungen erfüllt)."""
        if not self.prerequisites:
            return True
        completed = enrollment.completed_course_codes()
        for branch in self.prerequisites:
            if isinstance(branch, list):
                if all(code in completed for code in branch):
                    return True
            elif isinstance(branch, str):
                if branch in completed:
                    return True
        return False
