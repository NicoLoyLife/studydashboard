"""Tests: GradeService. Notenberechnung und -bewertung."""

import pytest
from datetime import date

from src.entities import (
    Assessment, Course, CourseProgress, CourseStatus,
    AssessmentType, DegreeProgram, Enrollment,
)
from src.dto import StatusIndicator
from src.services import GradeService


# ---------------------------------------------------------------------------
# Hilfsfunktionen
# ---------------------------------------------------------------------------

def _kurs(code: str, ects: int = 5) -> Course:
    return Course(
        course_code=code,
        title=f"Kurs {code}",
        ects=ects,
        assessment_type=AssessmentType.EXAM,
        is_elective=False,
    )


def _fortschritt(code: str, note: float, status: CourseStatus = CourseStatus.GRADED) -> CourseProgress:
    return CourseProgress(
        course_code=code,
        status=status,
        assessment=Assessment(completed_at=date(2024, 6, 1), grade=note),
    )


def _einschreibung(fortschritte: list[CourseProgress] | None = None) -> Enrollment:
    return Enrollment(
        start_date=date(2024, 1, 1),
        degree_program=DegreeProgram("Test B.Sc.", 180, 6),
        course_progress=fortschritte or [],
    )


# ---------------------------------------------------------------------------
# Tests: Gewichteter Notendurchschnitt
# ---------------------------------------------------------------------------

class TestCalculateWeightedAverage:
    """ECTS-gewichteter Notendurchschnitt."""

    def setup_method(self):
        self.service = GradeService()

    def test_keine_benoteten_kurse_ergibt_null(self):
        """Ohne benotete Kurse ist der Schnitt 0.0."""
        einschreibung = _einschreibung()
        assert self.service.calculate_weighted_average(einschreibung, []) == 0.0

    def test_einzelner_kurs(self):
        """Einzelner Kurs: Schnitt = Note des Kurses."""
        kurse = [_kurs("A", ects=5)]
        einschreibung = _einschreibung([_fortschritt("A", note=2.3)])
        assert self.service.calculate_weighted_average(einschreibung, kurse) == 2.3

    def test_gleiche_ects_gewichtung(self):
        """Gleiche ECTS -> einfacher Durchschnitt."""
        kurse = [_kurs("A", ects=5), _kurs("B", ects=5)]
        einschreibung = _einschreibung([
            _fortschritt("A", note=1.0),
            _fortschritt("B", note=3.0),
        ])
        ergebnis = self.service.calculate_weighted_average(einschreibung, kurse)
        assert ergebnis == pytest.approx(2.0)

    def test_unterschiedliche_ects_gewichtung(self):
        """Unterschiedliche ECTS -> gewichteter Durchschnitt."""
        kurse = [_kurs("A", ects=10), _kurs("B", ects=5)]
        einschreibung = _einschreibung([
            _fortschritt("A", note=2.0),
            _fortschritt("B", note=3.0),
        ])
        # (2.0*10 + 3.0*5) / (10+5) = 35/15 = 2.333...
        ergebnis = self.service.calculate_weighted_average(einschreibung, kurse)
        assert ergebnis == pytest.approx(35.0 / 15.0)

    def test_nur_graded_kurse_zaehlen(self):
        """Nur GRADED-Kurse fließen in den Schnitt ein, nicht CREDITED."""
        kurse = [_kurs("A", ects=5), _kurs("B", ects=5)]
        einschreibung = _einschreibung([
            _fortschritt("A", note=2.0),
            _fortschritt("B", note=1.0, status=CourseStatus.CREDITED),
        ])
        ergebnis = self.service.calculate_weighted_average(einschreibung, kurse)
        assert ergebnis == pytest.approx(2.0)

    def test_in_progress_kurse_zaehlen_nicht(self):
        """IN_PROGRESS-Kurse fließen nicht in den Schnitt ein."""
        kurse = [_kurs("A", ects=5)]
        fortschritt = CourseProgress(
            course_code="A",
            status=CourseStatus.IN_PROGRESS,
        )
        einschreibung = _einschreibung([fortschritt])
        assert self.service.calculate_weighted_average(einschreibung, kurse) == 0.0

    def test_kurs_ohne_note_wird_ignoriert(self):
        """GRADED-Kurs ohne Note (None) wird ignoriert."""
        kurse = [_kurs("A", ects=5)]
        fortschritt = CourseProgress(
            course_code="A",
            status=CourseStatus.GRADED,
            assessment=Assessment(completed_at=date(2024, 6, 1), grade=None),
        )
        einschreibung = _einschreibung([fortschritt])
        assert self.service.calculate_weighted_average(einschreibung, kurse) == 0.0

    def test_kurs_nicht_in_kursliste_wird_ignoriert(self):
        """Fortschritt ohne passenden Kurs in der Kursliste wird ignoriert."""
        kurse = []  # Leere Kursliste
        einschreibung = _einschreibung([_fortschritt("UNBEKANNT", note=1.0)])
        assert self.service.calculate_weighted_average(einschreibung, kurse) == 0.0


# ---------------------------------------------------------------------------
# Tests: Noten-Ampel
# ---------------------------------------------------------------------------

class TestEvaluateGradeStatus:
    """Ampel-Status für den Notendurchschnitt."""

    def setup_method(self):
        self.service = GradeService()

    def test_kein_schnitt_ergibt_none(self):
        """Schnitt 0.0 -> NONE (keine Daten)."""
        assert self.service.evaluate_grade_status(0.0, 2.5) == StatusIndicator.NONE

    def test_schnitt_unter_ziel_ist_gruen(self):
        """Schnitt besser als Ziel -> GREEN."""
        assert self.service.evaluate_grade_status(1.5, 2.5) == StatusIndicator.GREEN

    def test_schnitt_gleich_ziel_ist_gruen(self):
        """Schnitt genau auf Ziel -> GREEN."""
        assert self.service.evaluate_grade_status(2.5, 2.5) == StatusIndicator.GREEN

    def test_schnitt_knapp_ueber_ziel_ist_gelb(self):
        """Schnitt leicht über Ziel (≤ +0.5) -> YELLOW."""
        assert self.service.evaluate_grade_status(2.8, 2.5) == StatusIndicator.YELLOW

    def test_schnitt_genau_halbe_ueber_ziel_ist_gelb(self):
        """Schnitt exakt 0.5 über Ziel -> YELLOW."""
        assert self.service.evaluate_grade_status(3.0, 2.5) == StatusIndicator.YELLOW

    def test_schnitt_deutlich_ueber_ziel_ist_rot(self):
        """Schnitt deutlich über Ziel (> +0.5) -> RED."""
        assert self.service.evaluate_grade_status(3.5, 2.5) == StatusIndicator.RED

    def test_beste_note_ist_gruen(self):
        """Note 1.0 mit Ziel 2.0 -> GREEN."""
        assert self.service.evaluate_grade_status(1.0, 2.0) == StatusIndicator.GREEN

    def test_schlechteste_note_ist_rot(self):
        """Note 5.0 -> RED (unabhängig vom Ziel)."""
        assert self.service.evaluate_grade_status(5.0, 2.0) == StatusIndicator.RED
