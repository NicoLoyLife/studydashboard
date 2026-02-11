"""Service: Statusübergänge und Validierung für Kurse."""

from ..entities import Course, CourseProgress, CourseStatus, Enrollment
from ..entities.assessment import Assessment
from .prerequisite_service import PrerequisiteService


class CourseStatusService:
    """
    Verwaltet erlaubte Statusübergänge und prüft
    Voraussetzungen vor Statusänderungen.
    """

    _UEBERGAENGE: dict[CourseStatus, set[CourseStatus]] = {
        CourseStatus.OPEN: {
            CourseStatus.IN_PROGRESS,
            CourseStatus.SUBMITTED,
            CourseStatus.GRADED,
            CourseStatus.CREDITED,
        },
        CourseStatus.IN_PROGRESS: {
            CourseStatus.OPEN,
            CourseStatus.SUBMITTED,
            CourseStatus.GRADED,
            CourseStatus.CREDITED,
        },
        CourseStatus.SUBMITTED: {
            CourseStatus.IN_PROGRESS,
            CourseStatus.GRADED,
            CourseStatus.CREDITED,
        },
        CourseStatus.GRADED: set(),
        CourseStatus.CREDITED: set(),
    }

    def __init__(
        self,
        prerequisite_service: PrerequisiteService | None = None,
    ) -> None:
        self._prerequisite = prerequisite_service or PrerequisiteService()

    def erlaubte_zielstatus(self, aktueller_status: CourseStatus) -> set[CourseStatus]:
        """Gibt die erlaubten Zielstatus für den aktuellen Status zurück."""
        return set(self._UEBERGAENGE.get(aktueller_status, set()))

    def kann_status_aendern(
        self, course: Course, enrollment: Enrollment
    ) -> bool:
        """Prüft ob der Kurs-Status geändert werden kann.

        Bedingungen: Voraussetzungen erfüllt UND Status ist nicht final.
        """
        aktueller_status = self._aktueller_status(course.course_code, enrollment)
        if not self.erlaubte_zielstatus(aktueller_status):
            return False
        return self._prerequisite.prerequisites_fulfilled(course, enrollment)

    def status_aendern(
        self,
        course_code: str,
        neuer_status: CourseStatus,
        enrollment: Enrollment,
        assessment: Assessment | None = None,
    ) -> Enrollment:
        """Ändert den Status eines Kurses in der Enrollment (in-place).

        - OPEN als Ziel -> Eintrag entfernen
        - Bestehender Eintrag -> ersetzen
        - Kein Eintrag -> neuen CourseProgress anhängen
        """
        if neuer_status == CourseStatus.OPEN:
            enrollment.course_progress = [
                cp for cp in enrollment.course_progress
                if cp.course_code != course_code
            ]
            return enrollment

        # Bestehenden Eintrag suchen und ersetzen
        for i, cp in enumerate(enrollment.course_progress):
            if cp.course_code == course_code:
                enrollment.course_progress[i] = CourseProgress(
                    course_code=course_code,
                    status=neuer_status,
                    assessment=assessment,
                )
                return enrollment

        # Kein Eintrag vorhanden -> neu anhängen
        enrollment.course_progress.append(
            CourseProgress(
                course_code=course_code,
                status=neuer_status,
                assessment=assessment,
            )
        )
        return enrollment

    @staticmethod
    def _aktueller_status(
        course_code: str, enrollment: Enrollment
    ) -> CourseStatus:
        """Ermittelt den aktuellen Status eines Kurses (OPEN wenn kein Eintrag)."""
        for cp in enrollment.course_progress:
            if cp.course_code == course_code:
                return cp.status
        return CourseStatus.OPEN
