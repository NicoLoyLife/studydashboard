"""Tests: Assessment- und CourseProgress-Entitäten."""

import pytest
from datetime import date

from src.entities import Assessment, CourseProgress, CourseStatus


# ---------------------------------------------------------------------------
# Tests: Assessment
# ---------------------------------------------------------------------------

class TestAssessment:
    """Prüfung/Leistungsnachweis."""

    def test_bestanden_mit_guter_note(self):
        """Note 1.7 -> bestanden."""
        bewertung = Assessment(completed_at=date(2024, 6, 1), grade=1.7)
        assert bewertung.is_passed() is True

    def test_bestanden_mit_note_4_0(self):
        """Note 4.0 (Grenzwert) -> gerade noch bestanden."""
        bewertung = Assessment(completed_at=date(2024, 6, 1), grade=4.0)
        assert bewertung.is_passed() is True

    def test_nicht_bestanden_mit_5_0(self):
        """Note 5.0 -> nicht bestanden."""
        bewertung = Assessment(completed_at=date(2024, 6, 1), grade=5.0)
        assert bewertung.is_passed() is False

    def test_nicht_bestanden_mit_4_1(self):
        """Note 4.1 -> nicht bestanden."""
        bewertung = Assessment(completed_at=date(2024, 6, 1), grade=4.1)
        assert bewertung.is_passed() is False

    def test_keine_note_nicht_bestanden(self):
        """Keine Note vergeben -> nicht bestanden."""
        bewertung = Assessment(completed_at=date(2024, 6, 1), grade=None)
        assert bewertung.is_passed() is False

    def test_beste_note(self):
        """Note 1.0 -> bestanden."""
        bewertung = Assessment(completed_at=date(2024, 6, 1), grade=1.0)
        assert bewertung.is_passed() is True


# ---------------------------------------------------------------------------
# Tests: CourseProgress
# ---------------------------------------------------------------------------

class TestCourseProgress:
    """Kursfortschritt. Delegation an Assessment."""

    def test_note_delegation(self):
        """Grade-Property delegiert an Assessment."""
        fortschritt = CourseProgress(
            course_code="A",
            status=CourseStatus.GRADED,
            assessment=Assessment(completed_at=date(2024, 6, 1), grade=2.3),
        )
        assert fortschritt.grade == 2.3

    def test_note_ohne_assessment_ist_none(self):
        """Ohne Assessment -> Note ist None."""
        fortschritt = CourseProgress(
            course_code="A",
            status=CourseStatus.OPEN,
        )
        assert fortschritt.grade is None

    def test_abschlussdatum_delegation(self):
        """completed_at-Property delegiert an Assessment."""
        fortschritt = CourseProgress(
            course_code="A",
            status=CourseStatus.GRADED,
            assessment=Assessment(completed_at=date(2024, 6, 15), grade=2.0),
        )
        assert fortschritt.completed_at == date(2024, 6, 15)

    def test_abschlussdatum_ohne_assessment_ist_none(self):
        """Ohne Assessment -> completed_at ist None."""
        fortschritt = CourseProgress(
            course_code="A",
            status=CourseStatus.OPEN,
        )
        assert fortschritt.completed_at is None

    def test_is_completed_graded(self):
        """GRADED -> abgeschlossen."""
        fortschritt = CourseProgress(
            course_code="A",
            status=CourseStatus.GRADED,
            assessment=Assessment(completed_at=date(2024, 6, 1), grade=2.0),
        )
        assert fortschritt.is_completed() is True

    def test_is_completed_credited(self):
        """CREDITED -> abgeschlossen."""
        fortschritt = CourseProgress(
            course_code="A",
            status=CourseStatus.CREDITED,
        )
        assert fortschritt.is_completed() is True

    def test_is_not_completed_open(self):
        """OPEN -> nicht abgeschlossen."""
        fortschritt = CourseProgress(
            course_code="A",
            status=CourseStatus.OPEN,
        )
        assert fortschritt.is_completed() is False

    def test_is_not_completed_in_progress(self):
        """IN_PROGRESS -> nicht abgeschlossen."""
        fortschritt = CourseProgress(
            course_code="A",
            status=CourseStatus.IN_PROGRESS,
        )
        assert fortschritt.is_completed() is False

    def test_is_not_completed_submitted(self):
        """SUBMITTED -> nicht abgeschlossen."""
        fortschritt = CourseProgress(
            course_code="A",
            status=CourseStatus.SUBMITTED,
        )
        assert fortschritt.is_completed() is False
