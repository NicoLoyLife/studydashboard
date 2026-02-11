"""DTO: Kurs-Frist."""

from dataclasses import dataclass
from datetime import date


@dataclass
class CourseDeadline:
    """Frist bzw. Abgabetermin eines Kurses (Kurs-Code + Datum)."""

    course_code: str
    deadline: date
    ects: int = 0
    title: str = ""
