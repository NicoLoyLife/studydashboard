"""DTO: Informationen zu einem abgeschlossenen Kurs."""

from dataclasses import dataclass
from datetime import date


@dataclass
class CompletedCourseInfo:
    """Zusammenfassung eines abgeschlossenen Kurses für die Dashboard-Anzeige."""

    course_code: str
    title: str
    completed_at: date
    grade: float
    ects: int
