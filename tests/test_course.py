"""Tests: Course-Entität. is_unlocked()."""

from datetime import date

from src.entities import (
    Assessment, AssessmentType, Course, CourseProgress,
    CourseStatus, DegreeProgram, Enrollment,
)


# ---------------------------------------------------------------------------
# Hilfsfunktionen
# ---------------------------------------------------------------------------

def _kurs(code: str, prerequisites: list | None = None) -> Course:
    return Course(
        course_code=code,
        title=f"Kurs {code}",
        ects=5,
        assessment_type=AssessmentType.EXAM,
        is_elective=False,
        prerequisites=prerequisites or [],
    )


def _bestanden(code: str, note: float = 2.0) -> CourseProgress:
    return CourseProgress(
        course_code=code,
        status=CourseStatus.GRADED,
        assessment=Assessment(completed_at=date(2024, 6, 1), grade=note),
    )


def _anerkannt(code: str) -> CourseProgress:
    return CourseProgress(
        course_code=code,
        status=CourseStatus.CREDITED,
    )


def _einschreibung(fortschritte: list[CourseProgress] | None = None) -> Enrollment:
    return Enrollment(
        start_date=date(2024, 1, 1),
        degree_program=DegreeProgram("Test", 180, 6),
        course_progress=fortschritte or [],
    )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestIsUnlocked:
    """Course.is_unlocked(). Voraussetzungsprüfung direkt auf der Entität."""

    def test_ohne_voraussetzungen(self):
        """Kurs ohne Voraussetzungen ist immer freigeschaltet."""
        kurs = _kurs("A")
        assert kurs.is_unlocked(_einschreibung()) is True

    def test_einzelne_voraussetzung_erfuellt(self):
        """Einzelne Voraussetzung bestanden -> freigeschaltet."""
        kurs = _kurs("B", prerequisites=["A"])
        einschreibung = _einschreibung([_bestanden("A")])
        assert kurs.is_unlocked(einschreibung) is True

    def test_einzelne_voraussetzung_nicht_erfuellt(self):
        """Voraussetzung fehlt -> gesperrt."""
        kurs = _kurs("B", prerequisites=["A"])
        assert kurs.is_unlocked(_einschreibung()) is False

    def test_voraussetzung_durchgefallen(self):
        """Nicht bestanden (Note > 4.0) -> gesperrt."""
        kurs = _kurs("B", prerequisites=["A"])
        einschreibung = _einschreibung([_bestanden("A", note=5.0)])
        assert kurs.is_unlocked(einschreibung) is False

    def test_voraussetzung_anerkannt(self):
        """CREDITED-Kurs erfüllt Voraussetzung."""
        kurs = _kurs("B", prerequisites=["A"])
        einschreibung = _einschreibung([_anerkannt("A")])
        assert kurs.is_unlocked(einschreibung) is True

    def test_und_gruppe_alle_erfuellt(self):
        """UND-Gruppe (A+B) bestanden -> freigeschaltet."""
        kurs = _kurs("C", prerequisites=[["A", "B"]])
        einschreibung = _einschreibung([_bestanden("A"), _bestanden("B")])
        assert kurs.is_unlocked(einschreibung) is True

    def test_und_gruppe_teilweise(self):
        """UND-Gruppe nur halb erfüllt -> gesperrt."""
        kurs = _kurs("C", prerequisites=[["A", "B"]])
        einschreibung = _einschreibung([_bestanden("A")])
        assert kurs.is_unlocked(einschreibung) is False

    def test_oder_erster_zweig(self):
        """Erster ODER-Zweig erfüllt -> freigeschaltet."""
        kurs = _kurs("C", prerequisites=["A", "B"])
        einschreibung = _einschreibung([_bestanden("A")])
        assert kurs.is_unlocked(einschreibung) is True

    def test_oder_zweiter_zweig(self):
        """Zweiter ODER-Zweig erfüllt -> freigeschaltet."""
        kurs = _kurs("C", prerequisites=["A", "B"])
        einschreibung = _einschreibung([_bestanden("B")])
        assert kurs.is_unlocked(einschreibung) is True

    def test_komplex_und_oder(self):
        """(A UND B) ODER C. ODER-Zweig C erfüllt."""
        kurs = _kurs("D", prerequisites=[["A", "B"], "C"])
        einschreibung = _einschreibung([_bestanden("C")])
        assert kurs.is_unlocked(einschreibung) is True

    def test_komplex_und_zweig(self):
        """(A UND B) ODER C. UND-Zweig (A+B) erfüllt."""
        kurs = _kurs("D", prerequisites=[["A", "B"], "C"])
        einschreibung = _einschreibung([_bestanden("A"), _bestanden("B")])
        assert kurs.is_unlocked(einschreibung) is True

    def test_komplex_keiner_erfuellt(self):
        """(A UND B) ODER C. Nichts erfüllt -> gesperrt."""
        kurs = _kurs("D", prerequisites=[["A", "B"], "C"])
        einschreibung = _einschreibung([_bestanden("A")])
        assert kurs.is_unlocked(einschreibung) is False

    def test_grenzfall_note_4_0(self):
        """Note 4.0 ist bestanden -> Voraussetzung erfüllt."""
        kurs = _kurs("B", prerequisites=["A"])
        einschreibung = _einschreibung([_bestanden("A", note=4.0)])
        assert kurs.is_unlocked(einschreibung) is True

    def test_in_progress_zaehlt_nicht(self):
        """IN_PROGRESS-Kurs erfüllt Voraussetzung nicht."""
        kurs = _kurs("B", prerequisites=["A"])
        fortschritt = CourseProgress(
            course_code="A",
            status=CourseStatus.IN_PROGRESS,
        )
        einschreibung = _einschreibung([fortschritt])
        assert kurs.is_unlocked(einschreibung) is False

    def test_oder_zwei_string_branches_keiner_erfuellt(self):
        """ODER mit 2 String-Branches, keiner erfüllt -> False."""
        kurs = _kurs("C", prerequisites=["A", "B"])
        einschreibung = _einschreibung()
        assert kurs.is_unlocked(einschreibung) is False

    def test_weder_liste_noch_string_wird_uebersprungen(self):
        """Branch weder list noch str -> wird übersprungen, nächster Branch zählt."""
        kurs = _kurs("C", prerequisites=[42, "A"])
        einschreibung = _einschreibung([_bestanden("A")])
        assert kurs.is_unlocked(einschreibung) is True

    def test_weder_liste_noch_string_alle_uebersprungen(self):
        """Nur nicht-str/list Branches -> gesperrt."""
        kurs = _kurs("C", prerequisites=[42])
        einschreibung = _einschreibung()
        assert kurs.is_unlocked(einschreibung) is False
