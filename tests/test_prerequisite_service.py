"""Tests: PrerequisiteService. Kurs-Voraussetzungen."""

import pytest
from datetime import date

from src.entities import (
    Assessment, Course, CourseProgress, CourseStatus,
    AssessmentType, DegreeProgram, Enrollment,
)
from src.services import PrerequisiteService


# ---------------------------------------------------------------------------
# Hilfsfunktionen
# ---------------------------------------------------------------------------

def _kurs(code: str, prerequisites: list | None = None) -> Course:
    """Erzeugt einen Kurs mit optionalen Voraussetzungen."""
    return Course(
        course_code=code,
        title=f"Kurs {code}",
        ects=5,
        assessment_type=AssessmentType.EXAM,
        is_elective=False,
        prerequisites=prerequisites or [],
    )


def _fortschritt_bestanden(code: str, note: float = 2.0) -> CourseProgress:
    """Erzeugt einen bestandenen (GRADED) Kursfortschritt."""
    return CourseProgress(
        course_code=code,
        status=CourseStatus.GRADED,
        assessment=Assessment(
            completed_at=date(2024, 6, 1),
            grade=note,
        ),
    )


def _fortschritt_anerkannt(code: str) -> CourseProgress:
    """Erzeugt einen anerkannten (CREDITED) Kursfortschritt."""
    return CourseProgress(
        course_code=code,
        status=CourseStatus.CREDITED,
        assessment=None,
    )


def _fortschritt_durchgefallen(code: str) -> CourseProgress:
    """Erzeugt einen nicht bestandenen Kursfortschritt (Note 5.0)."""
    return CourseProgress(
        course_code=code,
        status=CourseStatus.GRADED,
        assessment=Assessment(
            completed_at=date(2024, 6, 1),
            grade=5.0,
        ),
    )


def _einschreibung(fortschritte: list[CourseProgress] | None = None) -> Enrollment:
    """Erzeugt eine Einschreibung mit optionalen Kursfortschritten."""
    return Enrollment(
        start_date=date(2024, 1, 1),
        degree_program=DegreeProgram("Test B.Sc.", 180, 6),
        course_progress=fortschritte or [],
    )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestPrerequisitesFulfilled:
    """Kurs-Voraussetzungen prüfen."""

    def setup_method(self):
        self.service = PrerequisiteService()

    def test_kurs_ohne_voraussetzungen_ist_immer_freigeschaltet(self):
        """Ein Kurs ohne Voraussetzungen ist immer belegbar."""
        kurs = _kurs("KURS-A")
        einschreibung = _einschreibung()
        assert self.service.prerequisites_fulfilled(kurs, einschreibung) is True

    def test_einzelne_voraussetzung_erfuellt(self):
        """Einzelne Voraussetzung bestanden -> Kurs freigeschaltet."""
        kurs = _kurs("KURS-B", prerequisites=["KURS-A"])
        einschreibung = _einschreibung([_fortschritt_bestanden("KURS-A")])
        assert self.service.prerequisites_fulfilled(kurs, einschreibung) is True

    def test_einzelne_voraussetzung_nicht_erfuellt(self):
        """Voraussetzung nicht bestanden -> Kurs gesperrt."""
        kurs = _kurs("KURS-B", prerequisites=["KURS-A"])
        einschreibung = _einschreibung()
        assert self.service.prerequisites_fulfilled(kurs, einschreibung) is False

    def test_voraussetzung_durchgefallen_zaehlt_nicht(self):
        """Note > 4.0 zählt nicht als bestanden -> Kurs bleibt gesperrt."""
        kurs = _kurs("KURS-B", prerequisites=["KURS-A"])
        einschreibung = _einschreibung([_fortschritt_durchgefallen("KURS-A")])
        assert self.service.prerequisites_fulfilled(kurs, einschreibung) is False

    def test_voraussetzung_anerkannt_zaehlt(self):
        """CREDITED-Kurse erfüllen Voraussetzungen."""
        kurs = _kurs("KURS-B", prerequisites=["KURS-A"])
        einschreibung = _einschreibung([_fortschritt_anerkannt("KURS-A")])
        assert self.service.prerequisites_fulfilled(kurs, einschreibung) is True

    def test_voraussetzung_in_bearbeitung_zaehlt_nicht(self):
        """IN_PROGRESS-Kurse erfüllen Voraussetzungen NICHT."""
        kurs = _kurs("KURS-B", prerequisites=["KURS-A"])
        fortschritt = CourseProgress(
            course_code="KURS-A",
            status=CourseStatus.IN_PROGRESS,
        )
        einschreibung = _einschreibung([fortschritt])
        assert self.service.prerequisites_fulfilled(kurs, einschreibung) is False

    def test_voraussetzung_eingereicht_zaehlt_nicht(self):
        """SUBMITTED-Kurse erfüllen Voraussetzungen NICHT."""
        kurs = _kurs("KURS-B", prerequisites=["KURS-A"])
        fortschritt = CourseProgress(
            course_code="KURS-A",
            status=CourseStatus.SUBMITTED,
        )
        einschreibung = _einschreibung([fortschritt])
        assert self.service.prerequisites_fulfilled(kurs, einschreibung) is False


class TestUndGruppe:
    """UND-Verknüpfung: Alle Kurse einer Gruppe müssen bestanden sein."""

    def setup_method(self):
        self.service = PrerequisiteService()

    def test_und_gruppe_alle_erfuellt(self):
        """Alle Kurse der UND-Gruppe bestanden -> freigeschaltet."""
        kurs = _kurs("KURS-C", prerequisites=[["KURS-A", "KURS-B"]])
        einschreibung = _einschreibung([
            _fortschritt_bestanden("KURS-A"),
            _fortschritt_bestanden("KURS-B"),
        ])
        assert self.service.prerequisites_fulfilled(kurs, einschreibung) is True

    def test_und_gruppe_teilweise_erfuellt(self):
        """Nur ein Kurs der UND-Gruppe bestanden -> gesperrt."""
        kurs = _kurs("KURS-C", prerequisites=[["KURS-A", "KURS-B"]])
        einschreibung = _einschreibung([_fortschritt_bestanden("KURS-A")])
        assert self.service.prerequisites_fulfilled(kurs, einschreibung) is False

    def test_und_gruppe_keiner_erfuellt(self):
        """Kein Kurs der UND-Gruppe bestanden -> gesperrt."""
        kurs = _kurs("KURS-C", prerequisites=[["KURS-A", "KURS-B"]])
        einschreibung = _einschreibung()
        assert self.service.prerequisites_fulfilled(kurs, einschreibung) is False


class TestOderVerknuepfung:
    """ODER-Verknüpfung: Mindestens ein Zweig muss erfüllt sein."""

    def setup_method(self):
        self.service = PrerequisiteService()

    def test_oder_erster_zweig_erfuellt(self):
        """Erster ODER-Zweig erfüllt -> freigeschaltet."""
        kurs = _kurs("KURS-C", prerequisites=["KURS-A", "KURS-B"])
        einschreibung = _einschreibung([_fortschritt_bestanden("KURS-A")])
        assert self.service.prerequisites_fulfilled(kurs, einschreibung) is True

    def test_oder_zweiter_zweig_erfuellt(self):
        """Zweiter ODER-Zweig erfüllt -> freigeschaltet."""
        kurs = _kurs("KURS-C", prerequisites=["KURS-A", "KURS-B"])
        einschreibung = _einschreibung([_fortschritt_bestanden("KURS-B")])
        assert self.service.prerequisites_fulfilled(kurs, einschreibung) is True

    def test_oder_kein_zweig_erfuellt(self):
        """Kein ODER-Zweig erfüllt -> gesperrt."""
        kurs = _kurs("KURS-C", prerequisites=["KURS-A", "KURS-B"])
        einschreibung = _einschreibung()
        assert self.service.prerequisites_fulfilled(kurs, einschreibung) is False


class TestKomplexeVoraussetzungen:
    """Komplexe Voraussetzungsstrukturen: (A UND B) ODER C."""

    def setup_method(self):
        self.service = PrerequisiteService()

    def test_und_oder_kombination_und_zweig_erfuellt(self):
        """[['A', 'B'], 'C']. UND-Zweig (A+B) erfüllt -> freigeschaltet."""
        kurs = _kurs("KURS-D", prerequisites=[["KURS-A", "KURS-B"], "KURS-C"])
        einschreibung = _einschreibung([
            _fortschritt_bestanden("KURS-A"),
            _fortschritt_bestanden("KURS-B"),
        ])
        assert self.service.prerequisites_fulfilled(kurs, einschreibung) is True

    def test_und_oder_kombination_oder_zweig_erfuellt(self):
        """[['A', 'B'], 'C']. ODER-Zweig (C) erfüllt -> freigeschaltet."""
        kurs = _kurs("KURS-D", prerequisites=[["KURS-A", "KURS-B"], "KURS-C"])
        einschreibung = _einschreibung([_fortschritt_bestanden("KURS-C")])
        assert self.service.prerequisites_fulfilled(kurs, einschreibung) is True

    def test_und_oder_kombination_keine_erfuellt(self):
        """[['A', 'B'], 'C']. Weder UND- noch ODER-Zweig -> gesperrt."""
        kurs = _kurs("KURS-D", prerequisites=[["KURS-A", "KURS-B"], "KURS-C"])
        einschreibung = _einschreibung([_fortschritt_bestanden("KURS-A")])
        assert self.service.prerequisites_fulfilled(kurs, einschreibung) is False

    def test_und_oder_kombination_nur_halbe_und_gruppe(self):
        """[['A', 'B'], 'C']. Nur A bestanden (nicht B) und kein C -> gesperrt."""
        kurs = _kurs("KURS-D", prerequisites=[["KURS-A", "KURS-B"], "KURS-C"])
        einschreibung = _einschreibung([_fortschritt_bestanden("KURS-A")])
        assert self.service.prerequisites_fulfilled(kurs, einschreibung) is False


class TestUnlockedCodes:
    """Set aller freigeschalteten Kurs-Codes."""

    def setup_method(self):
        self.service = PrerequisiteService()

    def test_alle_kurse_ohne_voraussetzungen(self):
        """Kurse ohne Voraussetzungen sind alle freigeschaltet."""
        kurse = [_kurs("A"), _kurs("B"), _kurs("C")]
        einschreibung = _einschreibung()
        codes = self.service.unlocked_codes(kurse, einschreibung)
        assert codes == {"A", "B", "C"}

    def test_gesperrte_kurse_nicht_in_ergebnis(self):
        """Gesperrte Kurse erscheinen nicht im Ergebnis."""
        kurse = [
            _kurs("A"),
            _kurs("B", prerequisites=["A"]),
        ]
        einschreibung = _einschreibung()
        codes = self.service.unlocked_codes(kurse, einschreibung)
        assert "A" in codes
        assert "B" not in codes

    def test_grenzfall_note_genau_4_0(self):
        """Note 4.0 ist gerade noch bestanden -> Voraussetzung erfüllt."""
        kurs = _kurs("B", prerequisites=["A"])
        einschreibung = _einschreibung([_fortschritt_bestanden("A", note=4.0)])
        assert self.service.prerequisites_fulfilled(kurs, einschreibung) is True

    def test_grenzfall_note_4_1_nicht_bestanden(self):
        """Note 4.1 ist nicht bestanden -> Voraussetzung nicht erfüllt."""
        kurs = _kurs("B", prerequisites=["A"])
        fortschritt = CourseProgress(
            course_code="A",
            status=CourseStatus.GRADED,
            assessment=Assessment(completed_at=date(2024, 6, 1), grade=4.1),
        )
        einschreibung = _einschreibung([fortschritt])
        assert self.service.prerequisites_fulfilled(kurs, einschreibung) is False

    def test_unlocked_delegiert_an_prerequisites_fulfilled(self):
        """unlocked() gibt dasselbe Ergebnis wie prerequisites_fulfilled()."""
        kurs = _kurs("B", prerequisites=["A"])
        einschreibung = _einschreibung([_fortschritt_bestanden("A")])
        assert self.service.unlocked(kurs, einschreibung) is True

    def test_unlocked_gesperrter_kurs(self):
        """unlocked() gibt False zurück wenn Voraussetzung fehlt."""
        kurs = _kurs("B", prerequisites=["A"])
        einschreibung = _einschreibung()
        assert self.service.unlocked(kurs, einschreibung) is False
