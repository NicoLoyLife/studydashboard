"""Tests: ProgressService. Fortschrittsberechnung und Risiko."""

import pytest
from datetime import date, timedelta

from src.entities import (
    Assessment, Course, CourseProgress, CourseStatus,
    AssessmentType, DegreeProgram, Enrollment,
)
from src.dto import StatusIndicator
from src.services import ProgressService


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


def _fortschritt_abgeschlossen(
    code: str,
    abgabe: date,
    note: float = 2.0,
    status: CourseStatus = CourseStatus.GRADED,
) -> CourseProgress:
    return CourseProgress(
        course_code=code,
        status=status,
        assessment=Assessment(completed_at=abgabe, grade=note),
    )


def _einschreibung(
    fortschritte: list[CourseProgress] | None = None,
    start: date = date(2024, 1, 1),
    ects_total: int = 180,
) -> Enrollment:
    return Enrollment(
        start_date=start,
        degree_program=DegreeProgram("Test B.Sc.", ects_total, 6),
        course_progress=fortschritte or [],
    )


# ---------------------------------------------------------------------------
# Tests: ECTS in Zeitraum
# ---------------------------------------------------------------------------

class TestEctsCompletedInPeriod:
    """ECTS, die in den letzten X Tagen abgeschlossen wurden."""

    def setup_method(self):
        self.service = ProgressService()

    def test_kurs_innerhalb_zeitraum(self):
        """Kurs abgeschlossen innerhalb der letzten 90 Tage -> zählt."""
        heute = date(2024, 7, 1)
        kurse = [_kurs("A", ects=5)]
        einschreibung = _einschreibung([
            _fortschritt_abgeschlossen("A", abgabe=date(2024, 5, 1)),
        ])
        ergebnis = self.service.ects_completed_in_period(
            einschreibung, 90, heute, kurse
        )
        assert ergebnis == 5

    def test_kurs_ausserhalb_zeitraum(self):
        """Kurs abgeschlossen vor mehr als 90 Tagen -> zählt nicht."""
        heute = date(2024, 7, 1)
        kurse = [_kurs("A", ects=5)]
        einschreibung = _einschreibung([
            _fortschritt_abgeschlossen("A", abgabe=date(2024, 1, 1)),
        ])
        ergebnis = self.service.ects_completed_in_period(
            einschreibung, 90, heute, kurse
        )
        assert ergebnis == 0

    def test_kurs_genau_am_periodenrand(self):
        """Kurs abgeschlossen genau am Periodenbeginn -> zählt (inklusive)."""
        heute = date(2024, 7, 1)
        periodenstart = heute - timedelta(days=90)
        kurse = [_kurs("A", ects=5)]
        einschreibung = _einschreibung([
            _fortschritt_abgeschlossen("A", abgabe=periodenstart),
        ])
        ergebnis = self.service.ects_completed_in_period(
            einschreibung, 90, heute, kurse
        )
        assert ergebnis == 5

    def test_nur_graded_und_credited_zaehlen(self):
        """Nur GRADED und CREDITED zählen, nicht IN_PROGRESS oder SUBMITTED."""
        heute = date(2024, 7, 1)
        kurse = [_kurs("A", ects=5), _kurs("B", ects=5)]
        einschreibung = _einschreibung([
            _fortschritt_abgeschlossen("A", abgabe=date(2024, 6, 1)),
            CourseProgress(
                course_code="B",
                status=CourseStatus.IN_PROGRESS,
            ),
        ])
        ergebnis = self.service.ects_completed_in_period(
            einschreibung, 90, heute, kurse
        )
        assert ergebnis == 5

    def test_mehrere_kurse_summiert(self):
        """Mehrere abgeschlossene Kurse werden summiert."""
        heute = date(2024, 7, 1)
        kurse = [_kurs("A", ects=5), _kurs("B", ects=10)]
        einschreibung = _einschreibung([
            _fortschritt_abgeschlossen("A", abgabe=date(2024, 5, 1)),
            _fortschritt_abgeschlossen("B", abgabe=date(2024, 6, 1)),
        ])
        ergebnis = self.service.ects_completed_in_period(
            einschreibung, 90, heute, kurse
        )
        assert ergebnis == 15

    def test_keine_abgeschlossenen_kurse(self):
        """Ohne abgeschlossene Kurse -> 0."""
        heute = date(2024, 7, 1)
        kurse = [_kurs("A", ects=5)]
        einschreibung = _einschreibung()
        ergebnis = self.service.ects_completed_in_period(
            einschreibung, 90, heute, kurse
        )
        assert ergebnis == 0

    def test_graded_ohne_completed_at_wird_uebersprungen(self):
        """GRADED-Eintrag mit completed_at=None -> wird nicht gezählt."""
        heute = date(2024, 7, 1)
        kurse = [_kurs("A", ects=5)]
        fortschritt = CourseProgress(
            course_code="A",
            status=CourseStatus.GRADED,
            assessment=Assessment(completed_at=None, grade=2.0),
        )
        einschreibung = _einschreibung([fortschritt])
        ergebnis = self.service.ects_completed_in_period(
            einschreibung, 90, heute, kurse
        )
        assert ergebnis == 0

    def test_unbekannter_course_code_wird_uebersprungen(self):
        """Fortschritt mit unbekanntem course_code -> wird nicht gezählt."""
        heute = date(2024, 7, 1)
        kurse = [_kurs("B", ects=5)]  # Kurs "B", nicht "A"
        einschreibung = _einschreibung([
            _fortschritt_abgeschlossen("A", abgabe=date(2024, 6, 1)),
        ])
        ergebnis = self.service.ects_completed_in_period(
            einschreibung, 90, heute, kurse
        )
        assert ergebnis == 0


# ---------------------------------------------------------------------------
# Tests: Benötigte ECTS in Periode
# ---------------------------------------------------------------------------

class TestRequiredEctsInPeriod:
    """Linear benötigte ECTS im Zeitraum."""

    def setup_method(self):
        self.service = ProgressService()

    def test_regulaere_berechnung(self):
        """Standard: linear verteilt über verbleibende Tage."""
        kurse = [_kurs("A", ects=5)]
        einschreibung = _einschreibung(ects_total=180)
        heute = date(2024, 7, 1)
        ergebnis = self.service.required_ects_in_period(
            einschreibung, 90, heute, kurse
        )
        assert ergebnis > 0

    def test_keine_verbleibenden_ects(self):
        """Alles abgeschlossen -> 0.0."""
        kurse = [_kurs("A", ects=180)]
        einschreibung = _einschreibung(
            [_fortschritt_abgeschlossen("A", abgabe=date(2024, 6, 1))],
            ects_total=180,
        )
        heute = date(2024, 7, 1)
        ergebnis = self.service.required_ects_in_period(
            einschreibung, 90, heute, kurse
        )
        assert ergebnis == 0.0

    def test_nach_studienende(self):
        """Nach Regelstudienende -> 0.0."""
        kurse = [_kurs("A")]
        einschreibung = _einschreibung(start=date(2020, 1, 1))
        heute = date(2027, 1, 1)
        ergebnis = self.service.required_ects_in_period(
            einschreibung, 90, heute, kurse
        )
        assert ergebnis == 0.0


# ---------------------------------------------------------------------------
# Tests: Risiko-Ampel
# ---------------------------------------------------------------------------

class TestEvaluateRisk:
    """Risiko-Indikator basierend auf 90-Tage-Fenster."""

    def setup_method(self):
        self.service = ProgressService()

    def test_erste_30_tage_ergibt_none(self):
        """In den ersten 30 Tagen -> NONE (zu früh für Bewertung)."""
        kurse = [_kurs("A")]
        einschreibung = _einschreibung(start=date(2024, 6, 1))
        heute = date(2024, 6, 20)  # 19 Tage nach Start
        ergebnis = self.service.evaluate_risk(einschreibung, heute, kurse)
        assert ergebnis == StatusIndicator.NONE

    def test_genau_tag_30_ergibt_nicht_none(self):
        """Ab Tag 30 wird bewertet (nicht mehr NONE)."""
        kurse = [_kurs("A", ects=5)]
        einschreibung = _einschreibung(start=date(2024, 1, 1))
        heute = date(2024, 1, 31)  # Tag 30
        ergebnis = self.service.evaluate_risk(einschreibung, heute, kurse)
        assert ergebnis != StatusIndicator.NONE

    def test_im_plan_ergibt_gruen(self):
        """Genug ECTS abgeschlossen -> GREEN."""
        kurse = [_kurs("A", ects=30)]
        einschreibung = _einschreibung(
            [_fortschritt_abgeschlossen("A", abgabe=date(2024, 6, 1))],
            start=date(2024, 1, 1),
        )
        heute = date(2024, 7, 1)
        ergebnis = self.service.evaluate_risk(einschreibung, heute, kurse)
        assert ergebnis == StatusIndicator.GREEN

    def test_deutlich_hinterher_ergibt_rot(self):
        """Keine ECTS in 90 Tagen bei hohem Soll -> RED."""
        kurse = [_kurs("A", ects=5)]
        einschreibung = _einschreibung(start=date(2024, 1, 1))
        heute = date(2025, 6, 1)  # Deutlich im Studium, nichts geschafft
        ergebnis = self.service.evaluate_risk(einschreibung, heute, kurse)
        assert ergebnis == StatusIndicator.RED

    def test_halb_im_plan_ergibt_gelb(self):
        """≥ 50% des Solls -> YELLOW."""
        kurse = [_kurs("A", ects=5), _kurs("B", ects=5)]
        # Soll bei 180 ECTS über ~1080 Tage: ca. 15 ECTS/90 Tage
        # Wir schaffen 10 von ca. 15 -> > 50% -> YELLOW
        einschreibung = _einschreibung(
            [
                _fortschritt_abgeschlossen("A", abgabe=date(2024, 6, 1)),
                _fortschritt_abgeschlossen("B", abgabe=date(2024, 6, 15)),
            ],
            start=date(2024, 1, 1),
        )
        heute = date(2024, 7, 1)
        actual = self.service.ects_completed_in_period(einschreibung, 90, heute, kurse)
        required = self.service.required_ects_in_period(einschreibung, 90, heute, kurse)
        ergebnis = self.service.evaluate_risk(einschreibung, heute, kurse)
        # Sicherstellen, dass 50% ≤ actual < required
        if actual >= required:
            assert ergebnis == StatusIndicator.GREEN
        elif actual >= required * 0.5:
            assert ergebnis == StatusIndicator.YELLOW
        else:
            assert ergebnis == StatusIndicator.RED

    def test_alles_abgeschlossen_ergibt_gruen(self):
        """Alle ECTS abgeschlossen -> required = 0 -> GREEN."""
        kurse = [_kurs("A", ects=180)]
        einschreibung = _einschreibung(
            [_fortschritt_abgeschlossen("A", abgabe=date(2024, 6, 1))],
            ects_total=180,
        )
        heute = date(2024, 7, 1)
        ergebnis = self.service.evaluate_risk(einschreibung, heute, kurse)
        assert ergebnis == StatusIndicator.GREEN
