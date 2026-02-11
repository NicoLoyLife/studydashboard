"""Entität: Einschreibung (Immatrikulation)."""

import calendar
from dataclasses import dataclass, field
from datetime import date

from .course_progress import CourseProgress
from .course_status import CourseStatus
from .degree_program import DegreeProgram
from .elective_selection import ElectiveSelection


@dataclass
class Enrollment:
    """Einschreibung in einen Studiengang."""

    start_date: date
    degree_program: DegreeProgram | None = None
    course_progress: list[CourseProgress] = field(default_factory=list)
    elective_selections: list[ElectiveSelection] = field(default_factory=list)

    def planned_end_date(self) -> date:
        """Regelstudienende: start_date + semesters_regular * 6 Monate."""
        if self.degree_program is None:
            return self.start_date
        months = self.degree_program.semesters_regular * 6
        total_months = self.start_date.month - 1 + months
        year = self.start_date.year + total_months // 12
        month = total_months % 12 + 1
        day = min(self.start_date.day, calendar.monthrange(year, month)[1])
        return date(year, month, day)

    def ects_earned(self, courses: list) -> int:
        """Erreichte ECTS: Summe der ECTS aller GRADED-Kurse (Lookup via courses)."""
        course_map = {c.course_code: c for c in courses}
        total = 0
        for entry in self.course_progress:
            if entry.status in (CourseStatus.GRADED, CourseStatus.CREDITED):
                course = course_map.get(entry.course_code)
                if course is not None:
                    total += course.ects
        return total

    def ects_remaining(self, courses: list) -> int:
        """Verbleibende ECTS bis zum Abschluss."""
        if self.degree_program is None:
            return 0
        return max(0, self.degree_program.ects_total - self.ects_earned(courses))

    def completed_course_codes(self) -> set[str]:
        """Codes aller bestandenen Kurse (GRADED+bestanden oder CREDITED)."""
        codes: set[str] = set()
        for cp in self.course_progress:
            if not cp.is_completed():
                continue
            if cp.assessment is None:
                codes.add(cp.course_code)        # CREDITED
            elif cp.assessment.is_passed():
                codes.add(cp.course_code)        # GRADED + bestanden
        return codes

    def days_remaining(self, today: date) -> int:
        """Verbleibende Tage bis planned_end_date."""
        return (self.planned_end_date() - today).days
