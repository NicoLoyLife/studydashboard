"""Service: Prüfung von Voraussetzungen (Prerequisites)."""

from ..entities import Course, Enrollment


class PrerequisiteService:
    """
    Prüft Kurs-Voraussetzungen und ob ein Kurs
    für die Einschreibung freigeschaltet ist.

    Voraussetzungsstruktur:
      [["A", "B"], "C"]  bedeutet  (A UND B) ODER C
      String-Eintrag = einzelne Voraussetzung (ODER-Zweig)
      Listen-Eintrag = UND-Gruppe (alle müssen erfüllt sein)
    """

    def prerequisites_fulfilled(
        self, course: Course, enrollment: Enrollment
    ) -> bool:
        """Prüft, ob die Voraussetzungen des Kurses erfüllt sind."""
        return course.is_unlocked(enrollment)

    def unlocked(self, course: Course, enrollment: Enrollment) -> bool:
        """Kurs ist freigeschaltet, wenn Voraussetzungen erfüllt sind."""
        return self.prerequisites_fulfilled(course, enrollment)

    def unlocked_codes(
        self, courses: list[Course], enrollment: Enrollment
    ) -> set[str]:
        """Set aller freigeschalteten Kurs-Codes."""
        return {
            c.course_code for c in courses
            if self.prerequisites_fulfilled(c, enrollment)
        }
