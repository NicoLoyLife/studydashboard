"""Tests: Enrollment-Entität. berechnete Felder."""

import pytest
from datetime import date

from src.entities import (
    Assessment, Course, CourseProgress, CourseStatus,
    AssessmentType, DegreeProgram, Enrollment,
)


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


# ---------------------------------------------------------------------------
# Tests: planned_end_date
# ---------------------------------------------------------------------------

class TestPlannedEndDate:
    """Regelstudienende = Start + (Semester * 6 Monate)."""

    def test_regulaerer_start_januar(self):
        """Start am 1. Januar, 6 Semester -> Ende am 1. Januar + 3 Jahre."""
        einschreibung = Enrollment(
            start_date=date(2024, 1, 1),
            degree_program=DegreeProgram("Test", 180, 6),
        )
        assert einschreibung.planned_end_date() == date(2027, 1, 1)

    def test_regulaerer_start_oktober(self):
        """Start im Oktober, 6 Semester -> Ende in 3 Jahren (April)."""
        einschreibung = Enrollment(
            start_date=date(2024, 10, 1),
            degree_program=DegreeProgram("Test", 180, 6),
        )
        # 10 + 36 Monate = 46 Monate -> 3 Jahre + 10 Monate = April
        assert einschreibung.planned_end_date() == date(2027, 10, 1)

    def test_randdatum_31_januar(self):
        """Start am 31. Januar -> Ende berücksichtigt Monatstage."""
        einschreibung = Enrollment(
            start_date=date(2024, 1, 31),
            degree_program=DegreeProgram("Test", 180, 6),
        )
        # 6 Semester * 6 Monate = 36 Monate = 3 Jahre
        # Jan 31 + 36 Monate = Jan 31, 2027
        assert einschreibung.planned_end_date() == date(2027, 1, 31)

    def test_randdatum_31_august(self):
        """Start am 31. August + 6 Monate -> Februar hat weniger Tage."""
        einschreibung = Enrollment(
            start_date=date(2024, 8, 31),
            degree_program=DegreeProgram("Test", 60, 2),
        )
        # 2 Semester * 6 Monate = 12 Monate -> Aug 31 2025
        assert einschreibung.planned_end_date() == date(2025, 8, 31)

    def test_ohne_studiengang(self):
        """Ohne Studiengang -> Enddatum = Startdatum."""
        einschreibung = Enrollment(
            start_date=date(2024, 1, 1),
            degree_program=None,
        )
        assert einschreibung.planned_end_date() == date(2024, 1, 1)

    def test_start_29_februar_schaltjahr(self):
        """Start am 29. Feb (Schaltjahr), + 12 Monate -> 28. Feb (kein Schaltjahr)."""
        einschreibung = Enrollment(
            start_date=date(2024, 2, 29),
            degree_program=DegreeProgram("Test", 60, 2),
        )
        # 2*6 = 12 Monate -> Feb 2025, max 28 Tage
        assert einschreibung.planned_end_date() == date(2025, 2, 28)


# ---------------------------------------------------------------------------
# Tests: ects_earned
# ---------------------------------------------------------------------------

class TestEctsEarned:
    """Erreichte ECTS aus abgeschlossenen Kursen."""

    def test_keine_kurse(self):
        """Ohne Fortschritt -> 0 ECTS."""
        einschreibung = Enrollment(
            start_date=date(2024, 1, 1),
            degree_program=DegreeProgram("Test", 180, 6),
        )
        assert einschreibung.ects_earned([]) == 0

    def test_bestandener_kurs(self):
        """GRADED-Kurs zählt seine ECTS."""
        kurse = [_kurs("A", ects=5)]
        einschreibung = Enrollment(
            start_date=date(2024, 1, 1),
            degree_program=DegreeProgram("Test", 180, 6),
            course_progress=[_fortschritt("A")],
        )
        assert einschreibung.ects_earned(kurse) == 5

    def test_anerkannter_kurs(self):
        """CREDITED-Kurs zählt seine ECTS."""
        kurse = [_kurs("A", ects=10)]
        fortschritt = CourseProgress(
            course_code="A",
            status=CourseStatus.CREDITED,
        )
        einschreibung = Enrollment(
            start_date=date(2024, 1, 1),
            degree_program=DegreeProgram("Test", 180, 6),
            course_progress=[fortschritt],
        )
        assert einschreibung.ects_earned(kurse) == 10

    def test_in_progress_zaehlt_nicht(self):
        """IN_PROGRESS-Kurs zählt keine ECTS."""
        kurse = [_kurs("A", ects=5)]
        fortschritt = CourseProgress(
            course_code="A",
            status=CourseStatus.IN_PROGRESS,
        )
        einschreibung = Enrollment(
            start_date=date(2024, 1, 1),
            degree_program=DegreeProgram("Test", 180, 6),
            course_progress=[fortschritt],
        )
        assert einschreibung.ects_earned(kurse) == 0

    def test_mehrere_kurse_summiert(self):
        """Mehrere abgeschlossene Kurse werden summiert."""
        kurse = [_kurs("A", ects=5), _kurs("B", ects=10)]
        einschreibung = Enrollment(
            start_date=date(2024, 1, 1),
            degree_program=DegreeProgram("Test", 180, 6),
            course_progress=[_fortschritt("A"), _fortschritt("B")],
        )
        assert einschreibung.ects_earned(kurse) == 15


# ---------------------------------------------------------------------------
# Tests: ects_remaining
# ---------------------------------------------------------------------------

class TestEctsRemaining:
    """Verbleibende ECTS bis zum Abschluss."""

    def test_alle_offen(self):
        """Nichts abgeschlossen -> alle ECTS verbleibend."""
        kurse = [_kurs("A", ects=5)]
        einschreibung = Enrollment(
            start_date=date(2024, 1, 1),
            degree_program=DegreeProgram("Test", 180, 6),
        )
        assert einschreibung.ects_remaining(kurse) == 180

    def test_teilweise_abgeschlossen(self):
        """Teils abgeschlossen -> Differenz."""
        kurse = [_kurs("A", ects=30)]
        einschreibung = Enrollment(
            start_date=date(2024, 1, 1),
            degree_program=DegreeProgram("Test", 180, 6),
            course_progress=[_fortschritt("A")],
        )
        assert einschreibung.ects_remaining(kurse) == 150

    def test_alles_abgeschlossen(self):
        """Alles abgeschlossen -> 0 verbleibend."""
        kurse = [_kurs("A", ects=180)]
        einschreibung = Enrollment(
            start_date=date(2024, 1, 1),
            degree_program=DegreeProgram("Test", 180, 6),
            course_progress=[_fortschritt("A")],
        )
        assert einschreibung.ects_remaining(kurse) == 0

    def test_ohne_studiengang(self):
        """Ohne Studiengang -> 0 verbleibend."""
        kurse = [_kurs("A")]
        einschreibung = Enrollment(start_date=date(2024, 1, 1), degree_program=None)
        assert einschreibung.ects_remaining(kurse) == 0

    def test_nicht_negativ(self):
        """Verbleibende ECTS werden nie negativ (max 0)."""
        kurse = [_kurs("A", ects=200)]
        einschreibung = Enrollment(
            start_date=date(2024, 1, 1),
            degree_program=DegreeProgram("Test", 180, 6),
            course_progress=[_fortschritt("A")],
        )
        assert einschreibung.ects_remaining(kurse) == 0


# ---------------------------------------------------------------------------
# Tests: completed_course_codes
# ---------------------------------------------------------------------------

class TestCompletedCourseCodes:
    """Codes aller bestandenen Kurse."""

    def test_leer_ohne_fortschritt(self):
        """Ohne Kursfortschritt -> leeres Set."""
        einschreibung = Enrollment(
            start_date=date(2024, 1, 1),
            degree_program=DegreeProgram("Test", 180, 6),
        )
        assert einschreibung.completed_course_codes() == set()

    def test_bestandener_kurs_enthalten(self):
        """GRADED mit bestandener Note -> im Set."""
        einschreibung = Enrollment(
            start_date=date(2024, 1, 1),
            course_progress=[_fortschritt("A", note=2.0)],
        )
        assert einschreibung.completed_course_codes() == {"A"}

    def test_durchgefallener_kurs_nicht_enthalten(self):
        """GRADED mit Note > 4.0 -> nicht im Set."""
        einschreibung = Enrollment(
            start_date=date(2024, 1, 1),
            course_progress=[_fortschritt("A", note=5.0)],
        )
        assert einschreibung.completed_course_codes() == set()

    def test_anerkannter_kurs_enthalten(self):
        """CREDITED -> im Set."""
        fortschritt = CourseProgress(
            course_code="A",
            status=CourseStatus.CREDITED,
        )
        einschreibung = Enrollment(
            start_date=date(2024, 1, 1),
            course_progress=[fortschritt],
        )
        assert einschreibung.completed_course_codes() == {"A"}

    def test_in_progress_nicht_enthalten(self):
        """IN_PROGRESS -> nicht im Set."""
        fortschritt = CourseProgress(
            course_code="A",
            status=CourseStatus.IN_PROGRESS,
        )
        einschreibung = Enrollment(
            start_date=date(2024, 1, 1),
            course_progress=[fortschritt],
        )
        assert einschreibung.completed_course_codes() == set()

    def test_gemischt(self):
        """Nur bestandene und anerkannte Kurse im Set."""
        einschreibung = Enrollment(
            start_date=date(2024, 1, 1),
            course_progress=[
                _fortschritt("A", note=1.7),
                _fortschritt("B", note=5.0),
                CourseProgress(course_code="C", status=CourseStatus.CREDITED),
                CourseProgress(course_code="D", status=CourseStatus.IN_PROGRESS),
            ],
        )
        assert einschreibung.completed_course_codes() == {"A", "C"}

    def test_grenzfall_note_4_0(self):
        """Note 4.0 ist gerade noch bestanden -> im Set."""
        einschreibung = Enrollment(
            start_date=date(2024, 1, 1),
            course_progress=[_fortschritt("A", note=4.0)],
        )
        assert einschreibung.completed_course_codes() == {"A"}


# ---------------------------------------------------------------------------
# Tests: days_remaining
# ---------------------------------------------------------------------------

class TestDaysRemaining:
    """Verbleibende Tage bis Regelstudienende."""

    def test_tage_in_der_zukunft(self):
        """Vor Studienende -> positive Tage."""
        einschreibung = Enrollment(
            start_date=date(2024, 1, 1),
            degree_program=DegreeProgram("Test", 180, 6),
        )
        heute = date(2024, 7, 1)
        assert einschreibung.days_remaining(heute) > 0

    def test_tage_nach_studienende_negativ(self):
        """Nach Regelstudienende -> negative Tage."""
        einschreibung = Enrollment(
            start_date=date(2020, 1, 1),
            degree_program=DegreeProgram("Test", 180, 6),
        )
        heute = date(2025, 1, 1)  # 2 Jahre nach Ende (2023-01-01)
        assert einschreibung.days_remaining(heute) < 0

    def test_genau_am_studienende(self):
        """Genau am Regelstudienende -> 0 Tage."""
        einschreibung = Enrollment(
            start_date=date(2024, 1, 1),
            degree_program=DegreeProgram("Test", 180, 6),
        )
        ende = einschreibung.planned_end_date()
        assert einschreibung.days_remaining(ende) == 0


class TestEctsEarnedUnbekannterCode:
    """Unbekannter course_code wird übersprungen."""

    def test_unbekannter_code_wird_uebersprungen(self):
        """CourseProgress mit unbekanntem course_code -> 0 ECTS."""
        kurse = [_kurs("B", ects=10)]
        einschreibung = Enrollment(
            start_date=date(2024, 1, 1),
            degree_program=DegreeProgram("Test", 180, 6),
            course_progress=[_fortschritt("UNBEKANNT")],
        )
        assert einschreibung.ects_earned(kurse) == 0
