"""Tests: DeadlineService. Fristen und Abgabetermine."""

import pytest
from datetime import date, timedelta

from src.entities import (
    Assessment, Course, CourseProgress, CourseStatus,
    AssessmentType, DegreeProgram, Enrollment,
)
from src.services import DeadlineService


# ---------------------------------------------------------------------------
# Hilfsfunktionen
# ---------------------------------------------------------------------------

def _kurs(code: str, ects: int = 5, semester: int = 1) -> Course:
    return Course(
        course_code=code,
        title=f"Kurs {code}",
        ects=ects,
        assessment_type=AssessmentType.EXAM,
        is_elective=False,
        recommended_semester=semester,
    )


def _fortschritt(
    code: str,
    status: CourseStatus = CourseStatus.GRADED,
    note: float = 2.0,
) -> CourseProgress:
    return CourseProgress(
        course_code=code,
        status=status,
        assessment=Assessment(completed_at=date(2024, 6, 1), grade=note),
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
# Tests: Tage pro ECTS
# ---------------------------------------------------------------------------

class TestCalculateDaysPerEcts:
    """Berechnung der verbleibenden Tage pro ECTS."""

    def setup_method(self):
        self.service = DeadlineService()

    def test_regulaere_berechnung(self):
        """Standard: verbleibende Tage / verbleibende ECTS."""
        einschreibung = _einschreibung(start=date(2024, 1, 1))
        heute = date(2024, 7, 1)
        kurse = [_kurs("A", ects=5)]
        # 180 ECTS verbleibend, ~900 Tage verbleibend
        ergebnis = self.service.calculate_days_per_ects(einschreibung, heute, kurse)
        assert ergebnis > 0

    def test_keine_ects_verbleibend(self):
        """Alle ECTS abgeschlossen -> 0.0."""
        kurse = [_kurs("A", ects=180)]
        einschreibung = _einschreibung(
            fortschritte=[_fortschritt("A")],
            ects_total=180,
        )
        heute = date(2025, 1, 1)
        ergebnis = self.service.calculate_days_per_ects(einschreibung, heute, kurse)
        assert ergebnis == 0.0

    def test_studienende_ueberschritten(self):
        """Nach Regelstudienende -> 0.0."""
        einschreibung = _einschreibung(start=date(2020, 1, 1))
        heute = date(2027, 1, 1)  # Weit nach 3 Jahren Regelstudienzeit
        kurse = [_kurs("A", ects=5)]
        ergebnis = self.service.calculate_days_per_ects(einschreibung, heute, kurse)
        assert ergebnis == 0.0


# ---------------------------------------------------------------------------
# Tests: Deadline-Berechnung
# ---------------------------------------------------------------------------

class TestCalculateDeadlines:
    """Kumulative Fristen für offene Kurse."""

    def setup_method(self):
        self.service = DeadlineService()

    def test_keine_kurse_ergibt_leere_liste(self):
        """Ohne Kurse -> leere Deadline-Liste."""
        einschreibung = _einschreibung()
        ergebnis = self.service.calculate_deadlines(einschreibung, date(2024, 7, 1))
        assert ergebnis == []

    def test_benotete_kurse_werden_ausgeschlossen(self):
        """GRADED-Kurse erhalten keine Deadline."""
        kurse = [_kurs("A"), _kurs("B")]
        einschreibung = _einschreibung([_fortschritt("A")])
        heute = date(2024, 7, 1)
        deadlines = self.service.calculate_deadlines(einschreibung, heute, kurse)
        codes = [d.course_code for d in deadlines]
        assert "A" not in codes
        assert "B" in codes

    def test_eingereichte_kurse_werden_ausgeschlossen(self):
        """SUBMITTED-Kurse erhalten keine Deadline."""
        kurse = [_kurs("A")]
        fortschritt = CourseProgress(
            course_code="A",
            status=CourseStatus.SUBMITTED,
            assessment=Assessment(completed_at=date(2024, 6, 1), grade=None),
        )
        einschreibung = _einschreibung([fortschritt])
        heute = date(2024, 7, 1)
        deadlines = self.service.calculate_deadlines(einschreibung, heute, kurse)
        assert all(d.course_code != "A" for d in deadlines)

    def test_anerkannte_kurse_werden_ausgeschlossen(self):
        """CREDITED-Kurse erhalten keine Deadline."""
        kurse = [_kurs("A")]
        fortschritt = CourseProgress(
            course_code="A",
            status=CourseStatus.CREDITED,
        )
        einschreibung = _einschreibung([fortschritt])
        heute = date(2024, 7, 1)
        deadlines = self.service.calculate_deadlines(einschreibung, heute, kurse)
        assert len(deadlines) == 0

    def test_sortierung_nach_semester_und_ects(self):
        """Offene Deadlines sind nach recommended_semester, dann ECTS sortiert."""
        kurse = [
            _kurs("C", ects=10, semester=2),
            _kurs("A", ects=5, semester=1),
            _kurs("B", ects=10, semester=1),
        ]
        einschreibung = _einschreibung()
        heute = date(2024, 7, 1)
        deadlines = self.service.calculate_deadlines(einschreibung, heute, kurse)
        codes = [d.course_code for d in deadlines]
        assert codes == ["A", "B", "C"]

    def test_in_progress_vor_open(self):
        """IN_PROGRESS-Kurse kommen vor OPEN-Kursen, jeweils nach Semester."""
        kurse = [
            _kurs("A", ects=5, semester=1),
            _kurs("B", ects=5, semester=2),
            _kurs("C", ects=5, semester=3),
        ]
        # B (Semester 2) ist IN_PROGRESS, A und C sind OPEN
        fortschritt = CourseProgress(
            course_code="B",
            status=CourseStatus.IN_PROGRESS,
        )
        einschreibung = _einschreibung([fortschritt])
        heute = date(2024, 7, 1)
        deadlines = self.service.calculate_deadlines(einschreibung, heute, kurse)
        codes = [d.course_code for d in deadlines]
        assert codes == ["B", "A", "C"]

    def test_mehrere_in_progress_nach_semester_sortiert(self):
        """Mehrere IN_PROGRESS-Kurse werden untereinander nach Semester sortiert."""
        kurse = [
            _kurs("A", ects=5, semester=1),
            _kurs("B", ects=5, semester=3),
            _kurs("C", ects=5, semester=2),
        ]
        fortschritte = [
            CourseProgress(course_code="B", status=CourseStatus.IN_PROGRESS),
            CourseProgress(course_code="C", status=CourseStatus.IN_PROGRESS),
        ]
        einschreibung = _einschreibung(fortschritte)
        heute = date(2024, 7, 1)
        deadlines = self.service.calculate_deadlines(einschreibung, heute, kurse)
        codes = [d.course_code for d in deadlines]
        # C (Sem 2) vor B (Sem 3). Beide IN_PROGRESS; dann A (Sem 1) OPEN
        assert codes == ["C", "B", "A"]

    def test_kumulative_deadlines_aufsteigend(self):
        """Deadlines sind kumulativ und damit chronologisch aufsteigend."""
        kurse = [_kurs("A", ects=5, semester=1), _kurs("B", ects=5, semester=2)]
        einschreibung = _einschreibung()
        heute = date(2024, 7, 1)
        deadlines = self.service.calculate_deadlines(einschreibung, heute, kurse)
        assert len(deadlines) == 2
        assert deadlines[0].deadline < deadlines[1].deadline

    def test_deadline_liegt_nach_heute(self):
        """Berechnete Deadlines liegen in der Zukunft."""
        kurse = [_kurs("A", ects=5)]
        einschreibung = _einschreibung()
        heute = date(2024, 7, 1)
        deadlines = self.service.calculate_deadlines(einschreibung, heute, kurse)
        assert len(deadlines) == 1
        assert deadlines[0].deadline > heute

    def test_nicht_freigeschaltete_kurse_werden_gefiltert(self):
        """Kurse, die nicht in unlocked_codes sind, werden ausgeschlossen."""
        kurse = [_kurs("A"), _kurs("B")]
        einschreibung = _einschreibung()
        heute = date(2024, 7, 1)
        unlocked = {"A"}  # Nur A ist freigeschaltet
        deadlines = self.service.calculate_deadlines(
            einschreibung, heute, kurse, unlocked
        )
        codes = [d.course_code for d in deadlines]
        assert "A" in codes
        assert "B" not in codes


# ---------------------------------------------------------------------------
# Tests: Nächste Deadline
# ---------------------------------------------------------------------------

class TestNextDeadline:
    """Nächste anstehende Deadline."""

    def setup_method(self):
        self.service = DeadlineService()

    def test_leere_liste_ergibt_none(self):
        """Leere Deadline-Liste -> None."""
        assert self.service.next_deadline([]) is None

    def test_naechste_deadline_ist_frueheste(self):
        """Die nächste Deadline ist die mit dem frühesten Datum."""
        from src.dto import CourseDeadline
        deadlines = [
            CourseDeadline("B", date(2025, 3, 1)),
            CourseDeadline("A", date(2025, 1, 1)),
            CourseDeadline("C", date(2025, 6, 1)),
        ]
        ergebnis = self.service.next_deadline(deadlines)
        assert ergebnis is not None
        assert ergebnis.course_code == "A"

    def test_einzelne_deadline(self):
        """Bei nur einer Deadline wird diese zurückgegeben."""
        from src.dto import CourseDeadline
        deadlines = [CourseDeadline("A", date(2025, 1, 1))]
        ergebnis = self.service.next_deadline(deadlines)
        assert ergebnis is not None
        assert ergebnis.course_code == "A"


# ---------------------------------------------------------------------------
# Tests: Deadline-Berechnung. Sonderfälle
# ---------------------------------------------------------------------------

class TestCalculateDeadlinesSonderfaelle:
    """Sonderfälle bei der Deadline-Berechnung."""

    def setup_method(self):
        self.service = DeadlineService()

    def test_alles_abgeschlossen_ergibt_leere_liste(self):
        """days_per_ects <= 0 (alles abgeschlossen) -> leere Liste."""
        kurse = [_kurs("A", ects=180)]
        einschreibung = _einschreibung(
            fortschritte=[_fortschritt("A")],
            ects_total=180,
        )
        heute = date(2025, 1, 1)
        deadlines = self.service.calculate_deadlines(einschreibung, heute, kurse)
        assert deadlines == []


# ---------------------------------------------------------------------------
# Tests: _fallback_deadlines
# ---------------------------------------------------------------------------

class TestFallbackDeadlines:
    """Fallback-Fristen für Kurse in Bearbeitung."""

    def setup_method(self):
        self.service = DeadlineService()

    def test_ohne_kursliste(self):
        """Ohne Kursliste -> Fallback-Deadlines basierend auf Fortschritten."""
        fortschritt = CourseProgress(
            course_code="A",
            status=CourseStatus.IN_PROGRESS,
        )
        einschreibung = _einschreibung([fortschritt])
        heute = date(2024, 7, 1)
        deadlines = self.service._fallback_deadlines(einschreibung, heute, [])
        assert len(deadlines) == 1
        assert deadlines[0].course_code == "A"
        assert deadlines[0].ects == 5  # default

    def test_days_per_ects_null_ergibt_30_tage_fallback(self):
        """days_per_ects <= 0 -> 30-Tage-Fallback."""
        fortschritt = CourseProgress(
            course_code="A",
            status=CourseStatus.IN_PROGRESS,
        )
        # Studienende überschritten -> days_per_ects = 0
        einschreibung = _einschreibung(
            [fortschritt],
            start=date(2020, 1, 1),
        )
        heute = date(2027, 1, 1)
        deadlines = self.service._fallback_deadlines(einschreibung, heute, [])
        assert len(deadlines) == 1
        from datetime import timedelta
        assert deadlines[0].deadline == heute + timedelta(days=30)

    def test_graded_wird_nicht_aufgenommen(self):
        """GRADED-Kurse werden in Fallback nicht berücksichtigt."""
        einschreibung = _einschreibung([
            _fortschritt("A", status=CourseStatus.GRADED),
        ])
        heute = date(2024, 7, 1)
        deadlines = self.service._fallback_deadlines(einschreibung, heute, [])
        assert len(deadlines) == 0
