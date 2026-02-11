"""Tests: DashboardService. Orchestrierung aller Services."""

import pytest
from datetime import date

from src.entities import (
    Assessment, Course, CourseProgress, CourseStatus,
    AssessmentType, DegreeProgram, Enrollment,
)
from src.dto import StatusIndicator
from src.services import DashboardService


# ---------------------------------------------------------------------------
# Hilfsfunktionen
# ---------------------------------------------------------------------------

def _kurs(code: str, ects: int = 5, semester: int = 1, prerequisites: list | None = None) -> Course:
    return Course(
        course_code=code,
        title=f"Kurs {code}",
        ects=ects,
        assessment_type=AssessmentType.EXAM,
        is_elective=False,
        prerequisites=prerequisites or [],
        recommended_semester=semester,
    )


def _fortschritt(
    code: str,
    note: float = 2.0,
    abgabe: date = date(2024, 6, 1),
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
# Tests: Plan-Status
# ---------------------------------------------------------------------------

class TestEvaluatePlanStatus:
    """Machbarkeit des Studienplans anhand Tage pro 5 ECTS."""

    def test_komfortabel_ergibt_gruen(self):
        """≥ 25 Tage pro 5 ECTS -> GREEN (machbar)."""
        assert DashboardService._evaluate_plan_status(30.0) == StatusIndicator.GREEN

    def test_genau_25_tage_ergibt_gruen(self):
        """Exakt 25 Tage pro 5 ECTS -> GREEN."""
        assert DashboardService._evaluate_plan_status(25.0) == StatusIndicator.GREEN

    def test_eng_ergibt_gelb(self):
        """15-24 Tage pro 5 ECTS -> YELLOW (eng)."""
        assert DashboardService._evaluate_plan_status(20.0) == StatusIndicator.YELLOW

    def test_genau_15_tage_ergibt_gelb(self):
        """Exakt 15 Tage pro 5 ECTS -> YELLOW."""
        assert DashboardService._evaluate_plan_status(15.0) == StatusIndicator.YELLOW

    def test_unrealistisch_ergibt_rot(self):
        """< 15 Tage pro 5 ECTS -> RED (unrealistisch)."""
        assert DashboardService._evaluate_plan_status(10.0) == StatusIndicator.RED

    def test_null_tage_ergibt_none(self):
        """0 oder negativ -> NONE."""
        assert DashboardService._evaluate_plan_status(0.0) == StatusIndicator.NONE
        assert DashboardService._evaluate_plan_status(-5.0) == StatusIndicator.NONE


# ---------------------------------------------------------------------------
# Tests: Vollständiger Snapshot
# ---------------------------------------------------------------------------

class TestBuildSnapshot:
    """Integration: Vollständiger Dashboard-Snapshot."""

    def setup_method(self):
        self.service = DashboardService()

    def test_leerer_snapshot(self):
        """Frisch eingeschrieben, keine Kurse abgeschlossen."""
        kurse = [_kurs("A"), _kurs("B"), _kurs("C")]
        einschreibung = _einschreibung()
        heute = date(2024, 7, 1)

        snapshot = self.service.build_snapshot(einschreibung, 2.5, heute, kurse)

        assert snapshot.avg_grade == 0.0
        assert snapshot.grade_status == StatusIndicator.NONE
        assert snapshot.ects_remaining == 180
        assert snapshot.days_remaining > 0
        assert snapshot.target_grade == 2.5
        assert snapshot.total_courses == 3
        assert snapshot.graded_courses == 0

    def test_snapshot_mit_fortschritt(self):
        """Teilweise abgeschlossene Kurse."""
        kurse = [_kurs("A", ects=5), _kurs("B", ects=10)]
        einschreibung = _einschreibung([
            _fortschritt("A", note=1.7, abgabe=date(2024, 5, 1)),
        ])
        heute = date(2024, 7, 1)

        snapshot = self.service.build_snapshot(einschreibung, 2.5, heute, kurse)

        assert snapshot.avg_grade == pytest.approx(1.7)
        assert snapshot.grade_status == StatusIndicator.GREEN
        assert snapshot.ects_remaining == 175
        assert snapshot.graded_courses == 1

    def test_snapshot_deadlines_beruecksichtigen_voraussetzungen(self):
        """Deadlines enthalten nur freigeschaltete Kurse."""
        kurse = [
            _kurs("A", semester=1),
            _kurs("B", semester=2, prerequisites=["A"]),
        ]
        einschreibung = _einschreibung()
        heute = date(2024, 7, 1)

        snapshot = self.service.build_snapshot(einschreibung, 2.5, heute, kurse)

        # B ist gesperrt (A nicht bestanden), also nur A in Deadlines
        deadline_codes = [d.course_code for d in snapshot.all_deadlines]
        assert "A" in deadline_codes
        assert "B" not in deadline_codes

    def test_snapshot_nach_voraussetzung_erfuellt(self):
        """Nach Bestehen von A -> B erscheint in Deadlines."""
        kurse = [
            _kurs("A", semester=1),
            _kurs("B", semester=2, prerequisites=["A"]),
        ]
        einschreibung = _einschreibung([
            _fortschritt("A", note=2.0, abgabe=date(2024, 5, 1)),
        ])
        heute = date(2024, 7, 1)

        snapshot = self.service.build_snapshot(einschreibung, 2.5, heute, kurse)

        deadline_codes = [d.course_code for d in snapshot.all_deadlines]
        # A ist abgeschlossen -> nicht in Deadlines; B ist freigeschaltet
        assert "A" not in deadline_codes
        assert "B" in deadline_codes

    def test_snapshot_monate_und_ects_pro_monat(self):
        """months_remaining und ects_per_month werden korrekt berechnet."""
        kurse = [_kurs("A", ects=5)]
        einschreibung = _einschreibung()
        heute = date(2024, 7, 1)

        snapshot = self.service.build_snapshot(einschreibung, 2.5, heute, kurse)

        assert snapshot.months_remaining > 0
        assert snapshot.ects_per_month > 0

    def test_snapshot_completed_in_period(self):
        """Kürzlich abgeschlossene Kurse erscheinen in completed_courses_in_period."""
        kurse = [_kurs("A", ects=5)]
        einschreibung = _einschreibung([
            _fortschritt("A", note=1.3, abgabe=date(2024, 6, 15)),
        ])
        heute = date(2024, 7, 1)

        snapshot = self.service.build_snapshot(einschreibung, 2.5, heute, kurse)

        assert len(snapshot.completed_courses_in_period) == 1
        assert snapshot.completed_courses_in_period[0].course_code == "A"
        assert snapshot.completed_courses_in_period[0].grade == 1.3


# ---------------------------------------------------------------------------
# Tests: _completed_in_period. Randfälle
# ---------------------------------------------------------------------------

class TestCompletedInPeriod:
    """Randfälle der _completed_in_period-Methode."""

    def test_grade_none_wird_uebersprungen(self):
        """GRADED-Eintrag mit grade=None -> wird nicht aufgenommen."""
        kurse = [_kurs("A", ects=5)]
        fortschritt = CourseProgress(
            course_code="A",
            status=CourseStatus.GRADED,
            assessment=Assessment(completed_at=date(2024, 6, 15), grade=None),
        )
        einschreibung = _einschreibung([fortschritt])
        heute = date(2024, 7, 1)
        result = DashboardService._completed_in_period(
            einschreibung, 90, heute, kurse
        )
        assert len(result) == 0

    def test_completed_at_none_wird_uebersprungen(self):
        """GRADED-Eintrag mit completed_at=None -> wird nicht aufgenommen."""
        kurse = [_kurs("A", ects=5)]
        fortschritt = CourseProgress(
            course_code="A",
            status=CourseStatus.GRADED,
            assessment=Assessment(completed_at=None, grade=2.0),
        )
        einschreibung = _einschreibung([fortschritt])
        heute = date(2024, 7, 1)
        result = DashboardService._completed_in_period(
            einschreibung, 90, heute, kurse
        )
        assert len(result) == 0

    def test_datum_ausserhalb_periode_wird_uebersprungen(self):
        """GRADED-Eintrag mit Datum außerhalb der Periode -> nicht aufgenommen."""
        kurse = [_kurs("A", ects=5)]
        einschreibung = _einschreibung([
            _fortschritt("A", note=2.0, abgabe=date(2024, 1, 1)),
        ])
        heute = date(2024, 7, 1)
        result = DashboardService._completed_in_period(
            einschreibung, 90, heute, kurse
        )
        assert len(result) == 0

    def test_nicht_graded_wird_uebersprungen(self):
        """IN_PROGRESS-Eintrag -> wird von _completed_in_period ignoriert."""
        kurse = [_kurs("A", ects=5)]
        fortschritt = CourseProgress(
            course_code="A",
            status=CourseStatus.IN_PROGRESS,
        )
        einschreibung = _einschreibung([fortschritt])
        heute = date(2024, 7, 1)
        result = DashboardService._completed_in_period(
            einschreibung, 90, heute, kurse
        )
        assert len(result) == 0
