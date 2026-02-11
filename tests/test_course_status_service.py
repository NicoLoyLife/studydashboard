"""Tests: CourseStatusService. Statusübergänge und Validierung."""

import pytest
from datetime import date

from src.entities import (
    Assessment, Course, CourseProgress, CourseStatus,
    AssessmentType, Enrollment,
)
from src.services import CourseStatusService, PrerequisiteService


# ---------------------------------------------------------------------------
# Hilfsfunktionen
# ---------------------------------------------------------------------------

def _kurs(code: str = "K1", prerequisites: list | None = None) -> Course:
    """Erzeugt einen Kurs mit optionalen Voraussetzungen."""
    return Course(
        course_code=code,
        title=f"Kurs {code}",
        ects=5,
        assessment_type=AssessmentType.EXAM,
        is_elective=False,
        prerequisites=prerequisites or [],
    )


def _fortschritt(code: str, status: CourseStatus, note: float | None = None) -> CourseProgress:
    """Erzeugt einen Kursfortschritt mit optionaler Note."""
    assessment = None
    if note is not None:
        assessment = Assessment(completed_at=date(2024, 6, 1), grade=note)
    return CourseProgress(course_code=code, status=status, assessment=assessment)


def _enrollment(progress: list[CourseProgress] | None = None) -> Enrollment:
    """Erzeugt ein Enrollment mit optionalem Fortschritt."""
    return Enrollment(
        start_date=date(2024, 1, 1),
        course_progress=progress or [],
    )


# ---------------------------------------------------------------------------
# Tests: erlaubte_zielstatus
# ---------------------------------------------------------------------------

class TestErlaubteZielstatus:
    """Testet die erlaubten Statusübergänge."""

    def setup_method(self):
        self.service = CourseStatusService()

    def test_open_erlaubt_alle_ausser_open(self):
        erlaubte = self.service.erlaubte_zielstatus(CourseStatus.OPEN)
        assert erlaubte == {
            CourseStatus.IN_PROGRESS,
            CourseStatus.SUBMITTED,
            CourseStatus.GRADED,
            CourseStatus.CREDITED,
        }

    def test_in_progress_erlaubt_ruecknahme_und_weiter(self):
        erlaubte = self.service.erlaubte_zielstatus(CourseStatus.IN_PROGRESS)
        assert CourseStatus.OPEN in erlaubte
        assert CourseStatus.SUBMITTED in erlaubte
        assert CourseStatus.GRADED in erlaubte
        assert CourseStatus.CREDITED in erlaubte

    def test_submitted_erlaubt_ruecknahme_und_bewertung(self):
        erlaubte = self.service.erlaubte_zielstatus(CourseStatus.SUBMITTED)
        assert CourseStatus.IN_PROGRESS in erlaubte
        assert CourseStatus.GRADED in erlaubte
        assert CourseStatus.CREDITED in erlaubte
        assert CourseStatus.OPEN not in erlaubte

    def test_graded_keine_aenderung(self):
        erlaubte = self.service.erlaubte_zielstatus(CourseStatus.GRADED)
        assert erlaubte == set()

    def test_credited_keine_aenderung(self):
        erlaubte = self.service.erlaubte_zielstatus(CourseStatus.CREDITED)
        assert erlaubte == set()


# ---------------------------------------------------------------------------
# Tests: kann_status_aendern
# ---------------------------------------------------------------------------

class TestKannStatusAendern:
    """Testet die Voraussetzungsprüfung für Statusänderungen."""

    def setup_method(self):
        self.service = CourseStatusService()

    def test_kurs_ohne_voraussetzungen_offen(self):
        kurs = _kurs("K1")
        enrollment = _enrollment()
        assert self.service.kann_status_aendern(kurs, enrollment) is True

    def test_kurs_mit_erfuellten_voraussetzungen(self):
        kurs = _kurs("K2", prerequisites=["K1"])
        enrollment = _enrollment([
            _fortschritt("K1", CourseStatus.GRADED, note=2.0),
        ])
        assert self.service.kann_status_aendern(kurs, enrollment) is True

    def test_kurs_mit_fehlenden_voraussetzungen(self):
        kurs = _kurs("K2", prerequisites=["K1"])
        enrollment = _enrollment()
        assert self.service.kann_status_aendern(kurs, enrollment) is False

    def test_finaler_status_graded(self):
        kurs = _kurs("K1")
        enrollment = _enrollment([
            _fortschritt("K1", CourseStatus.GRADED, note=2.0),
        ])
        assert self.service.kann_status_aendern(kurs, enrollment) is False

    def test_finaler_status_credited(self):
        kurs = _kurs("K1")
        enrollment = _enrollment([
            _fortschritt("K1", CourseStatus.CREDITED),
        ])
        assert self.service.kann_status_aendern(kurs, enrollment) is False

    def test_gesperrt_und_in_progress(self):
        kurs = _kurs("K2", prerequisites=["K1"])
        enrollment = _enrollment([
            _fortschritt("K2", CourseStatus.IN_PROGRESS),
        ])
        assert self.service.kann_status_aendern(kurs, enrollment) is False


# ---------------------------------------------------------------------------
# Tests: status_aendern
# ---------------------------------------------------------------------------

class TestStatusAendern:
    """Testet die Enrollment-Mutation bei Statusänderungen."""

    def setup_method(self):
        self.service = CourseStatusService()

    def test_neuer_eintrag_wird_angehaengt(self):
        enrollment = _enrollment()
        self.service.status_aendern("K1", CourseStatus.IN_PROGRESS, enrollment)
        assert len(enrollment.course_progress) == 1
        assert enrollment.course_progress[0].course_code == "K1"
        assert enrollment.course_progress[0].status == CourseStatus.IN_PROGRESS

    def test_bestehender_eintrag_wird_ersetzt(self):
        enrollment = _enrollment([
            _fortschritt("K1", CourseStatus.IN_PROGRESS),
        ])
        self.service.status_aendern("K1", CourseStatus.SUBMITTED, enrollment)
        assert len(enrollment.course_progress) == 1
        assert enrollment.course_progress[0].status == CourseStatus.SUBMITTED

    def test_open_als_ziel_entfernt_eintrag(self):
        enrollment = _enrollment([
            _fortschritt("K1", CourseStatus.IN_PROGRESS),
            _fortschritt("K2", CourseStatus.SUBMITTED),
        ])
        self.service.status_aendern("K1", CourseStatus.OPEN, enrollment)
        assert len(enrollment.course_progress) == 1
        assert enrollment.course_progress[0].course_code == "K2"

    def test_open_bei_nicht_vorhandenem_eintrag(self):
        enrollment = _enrollment()
        self.service.status_aendern("K1", CourseStatus.OPEN, enrollment)
        assert len(enrollment.course_progress) == 0

    def test_graded_mit_assessment(self):
        enrollment = _enrollment()
        assessment = Assessment(completed_at=date(2024, 6, 1), grade=1.7)
        self.service.status_aendern(
            "K1", CourseStatus.GRADED, enrollment, assessment
        )
        assert len(enrollment.course_progress) == 1
        cp = enrollment.course_progress[0]
        assert cp.status == CourseStatus.GRADED
        assert cp.grade == 1.7
        assert cp.completed_at == date(2024, 6, 1)

    def test_andere_eintraege_bleiben_erhalten(self):
        enrollment = _enrollment([
            _fortschritt("K1", CourseStatus.GRADED, note=2.0),
            _fortschritt("K2", CourseStatus.IN_PROGRESS),
        ])
        self.service.status_aendern("K2", CourseStatus.SUBMITTED, enrollment)
        assert len(enrollment.course_progress) == 2
        assert enrollment.course_progress[0].course_code == "K1"
        assert enrollment.course_progress[0].status == CourseStatus.GRADED
        assert enrollment.course_progress[1].course_code == "K2"
        assert enrollment.course_progress[1].status == CourseStatus.SUBMITTED

    def test_gibt_enrollment_zurueck(self):
        enrollment = _enrollment()
        result = self.service.status_aendern(
            "K1", CourseStatus.IN_PROGRESS, enrollment
        )
        assert result is enrollment
