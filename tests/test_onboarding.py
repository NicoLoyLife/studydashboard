"""Tests: Onboarding-Flow. Ersteinrichtung für neue Studierende."""

from datetime import date
from unittest.mock import patch

import pytest
from unittest.mock import patch as mock_patch, MagicMock

from src.entities import (
    Assessment, AssessmentType, Course, CourseProgress, CourseStatus,
    DegreeProgram, ElectiveGroup, Enrollment, Student,
)
from src.entities.elective_slot import ElectiveSlot
from src.entities.elective_selection import ElectiveSelection
from src.ui.onboarding import (
    _ask_non_empty,
    _ask_date,
    _ask_grade_target,
    _ask_ja_nein,
    _ask_grade,
    _collect_course_progress,
    _find_course_by_code,
    _format_prerequisite_line,
    _unfulfilled_prerequisite_codes,
    _register_elective_for_prerequisite,
    _resolve_prerequisites,
    _filter_available_electives,
    _ask_elective_slot,
    _onboarding_sortkey,
    _ask_semester_progress,
    run_onboarding,
)


# ---------------------------------------------------------------------------
# Hilfsfunktionen
# ---------------------------------------------------------------------------

def _kurs(
    code: str = "TST01",
    titel: str = "Testkurs",
    ects: int = 5,
    semester: int = 1,
    is_elective: bool = False,
    prerequisites: list | None = None,
) -> Course:
    return Course(
        course_code=code,
        title=titel,
        ects=ects,
        assessment_type=AssessmentType.EXAM,
        is_elective=is_elective,
        prerequisites=prerequisites or [],
        recommended_semester=semester,
    )


def _studiengang(name: str = "Test B.Sc.", ects: int = 180, semester: int = 6) -> DegreeProgram:
    return DegreeProgram(program_name=name, ects_total=ects, semesters_regular=semester)


INPUT_PATCH = "src.ui.onboarding.input"


# ---------------------------------------------------------------------------
# Tests: _ask_non_empty
# ---------------------------------------------------------------------------

class TestAskNonEmpty:
    """Eingabe darf nicht leer sein."""

    @patch(INPUT_PATCH, return_value="Max Mustermann")
    def test_gueltige_eingabe_wird_zurueckgegeben(self, mock_input):
        assert _ask_non_empty("Name: ") == "Max Mustermann"

    @patch(INPUT_PATCH, side_effect=["", "  ", "Wert"])
    def test_leere_eingaben_werden_wiederholt(self, mock_input):
        result = _ask_non_empty("Test: ")
        assert result == "Wert"
        assert mock_input.call_count == 3

    @patch(INPUT_PATCH, return_value="  Spaces  ")
    def test_eingabe_wird_gestrippt(self, mock_input):
        assert _ask_non_empty("Test: ") == "Spaces"


# ---------------------------------------------------------------------------
# Tests: _ask_date
# ---------------------------------------------------------------------------

class TestAskDate:
    """Datum im Format TT.MM.JJJJ validieren."""

    @patch(INPUT_PATCH, return_value="01.10.2024")
    def test_gueltiges_datum(self, mock_input):
        assert _ask_date("Datum: ") == date(2024, 10, 1)

    @patch(INPUT_PATCH, side_effect=["abc", "31.13.2024", "01.10.2024"])
    def test_ungueltiges_datum_wird_wiederholt(self, mock_input):
        result = _ask_date("Datum: ")
        assert result == date(2024, 10, 1)
        assert mock_input.call_count == 3

    @patch(INPUT_PATCH, return_value="29.02.2024")
    def test_schaltjahr(self, mock_input):
        assert _ask_date("Datum: ") == date(2024, 2, 29)

    @patch(INPUT_PATCH, side_effect=["29.02.2023", "28.02.2023"])
    def test_kein_schaltjahr_wird_wiederholt(self, mock_input):
        result = _ask_date("Datum: ")
        assert result == date(2023, 2, 28)
        assert mock_input.call_count == 2

    @patch(INPUT_PATCH, side_effect=["01-10-2024", "01.10.2024"])
    def test_falsches_trennzeichen_wird_wiederholt(self, mock_input):
        result = _ask_date("Datum: ")
        assert result == date(2024, 10, 1)

    @patch(INPUT_PATCH, side_effect=["", "01.10.2024"])
    def test_leere_eingabe_wird_wiederholt(self, mock_input):
        result = _ask_date("Datum: ")
        assert result == date(2024, 10, 1)


# ---------------------------------------------------------------------------
# Tests: _ask_grade_target
# ---------------------------------------------------------------------------

class TestAskGradeTarget:
    """Zielnote 1.0–4.0, Default 2.5."""

    @patch(INPUT_PATCH, return_value="")
    def test_default_bei_enter(self, mock_input):
        assert _ask_grade_target() == 2.5

    @patch(INPUT_PATCH, return_value="1.3")
    def test_gueltige_zielnote(self, mock_input):
        assert _ask_grade_target() == 1.3

    @patch(INPUT_PATCH, return_value="1.0")
    def test_untergrenze(self, mock_input):
        assert _ask_grade_target() == 1.0

    @patch(INPUT_PATCH, return_value="4.0")
    def test_obergrenze(self, mock_input):
        assert _ask_grade_target() == 4.0

    @patch(INPUT_PATCH, side_effect=["0.5", "2.0"])
    def test_unter_eins_wird_wiederholt(self, mock_input):
        assert _ask_grade_target() == 2.0

    @patch(INPUT_PATCH, side_effect=["4.5", "2.0"])
    def test_ueber_vier_wird_wiederholt(self, mock_input):
        assert _ask_grade_target() == 2.0

    @patch(INPUT_PATCH, side_effect=["abc", "2.0"])
    def test_ungueltige_eingabe_wird_wiederholt(self, mock_input):
        assert _ask_grade_target() == 2.0


# ---------------------------------------------------------------------------
# Tests: _ask_ja_nein
# ---------------------------------------------------------------------------

class TestAskJaNein:
    """Ja/Nein-Abfrage mit Default-Nein."""

    @patch(INPUT_PATCH, return_value="j")
    def test_ja(self, mock_input):
        assert _ask_ja_nein("Frage: ") is True

    @patch(INPUT_PATCH, return_value="n")
    def test_nein(self, mock_input):
        assert _ask_ja_nein("Frage: ") is False

    @patch(INPUT_PATCH, return_value="")
    def test_enter_ist_nein(self, mock_input):
        assert _ask_ja_nein("Frage: ") is False

    @patch(INPUT_PATCH, return_value="J")
    def test_grossbuchstabe_j(self, mock_input):
        assert _ask_ja_nein("Frage: ") is True

    @patch(INPUT_PATCH, return_value="N")
    def test_grossbuchstabe_n(self, mock_input):
        assert _ask_ja_nein("Frage: ") is False

    @patch(INPUT_PATCH, side_effect=["x", "j"])
    def test_ungueltige_eingabe_wird_wiederholt(self, mock_input):
        assert _ask_ja_nein("Frage: ") is True
        assert mock_input.call_count == 2


# ---------------------------------------------------------------------------
# Tests: _ask_grade
# ---------------------------------------------------------------------------

class TestAskGrade:
    """Noteneingabe 1.0–5.0."""

    @patch(INPUT_PATCH, return_value="1.7")
    def test_gueltige_note(self, mock_input):
        assert _ask_grade("Note: ") == 1.7

    @patch(INPUT_PATCH, return_value="1.0")
    def test_beste_note(self, mock_input):
        assert _ask_grade("Note: ") == 1.0

    @patch(INPUT_PATCH, return_value="5.0")
    def test_schlechteste_note(self, mock_input):
        assert _ask_grade("Note: ") == 5.0

    @patch(INPUT_PATCH, side_effect=["0.5", "2.0"])
    def test_unter_eins_wird_wiederholt(self, mock_input):
        assert _ask_grade("Note: ") == 2.0

    @patch(INPUT_PATCH, side_effect=["5.5", "2.0"])
    def test_ueber_fuenf_wird_wiederholt(self, mock_input):
        assert _ask_grade("Note: ") == 2.0

    @patch(INPUT_PATCH, side_effect=["abc", "3.0"])
    def test_ungueltige_eingabe_wird_wiederholt(self, mock_input):
        assert _ask_grade("Note: ") == 3.0


# ---------------------------------------------------------------------------
# Tests: _find_course_by_code
# ---------------------------------------------------------------------------

class TestFindCourseByCode:
    """Kurs-Suche nach Code in Pflicht- und Wahlpflichtkursen."""

    def test_pflichtkurs_gefunden(self):
        kurs = _kurs(code="PFL01")
        result, group = _find_course_by_code("PFL01", [kurs], {})
        assert result is kurs
        assert group is None

    def test_wahlpflichtkurs_gefunden(self):
        kurs = _kurs(code="WP01", is_elective=True)
        result, group = _find_course_by_code("WP01", [], {"WP-A": [kurs]})
        assert result is kurs
        assert group == "WP-A"

    def test_nicht_gefunden(self):
        result, group = _find_course_by_code("NOPE", [], {})
        assert result is None
        assert group is None

    def test_nicht_in_pflicht_aber_in_zweitem_katalog(self):
        """Code nicht in Pflichtkursen, nicht im 1. Katalog, aber im 2. Katalog."""
        pflicht = _kurs(code="PFL01")
        other = _kurs(code="OTHER", is_elective=True)
        target = _kurs(code="WP01", is_elective=True)
        result, group = _find_course_by_code(
            "WP01", [pflicht], {"G1": [other], "G2": [other, target]}
        )
        assert result is target
        assert group == "G2"


# ---------------------------------------------------------------------------
# Tests: _format_prerequisite_line
# ---------------------------------------------------------------------------

class TestFormatPrerequisiteLine:
    """Voraussetzungs-Info formatieren."""

    def test_keine_voraussetzungen(self):
        """Kurs ohne Voraussetzungen -> None."""
        kurs = _kurs(code="K01")
        assert _format_prerequisite_line(kurs, [], {}) is None

    def test_einzelne_voraussetzung(self):
        """Einzelne Voraussetzung wird als Text dargestellt."""
        prereq = _kurs(code="K01", titel="Vorkurs")
        kurs = _kurs(code="K02", prerequisites=["K01"])
        result = _format_prerequisite_line(kurs, [prereq], {})
        assert result is not None
        assert "Vorkurs" in result
        assert "Voraussetzungen:" in result

    def test_oder_zweige_mit_und_gruppe(self):
        """ODER-Zweige mit UND-Gruppe -> Klammern bei UND-Gruppen."""
        prereq_a = _kurs(code="A", titel="Kurs A")
        prereq_b = _kurs(code="B", titel="Kurs B")
        prereq_c = _kurs(code="C", titel="Kurs C")
        kurs = _kurs(code="K01", prerequisites=[["A", "B"], "C"])
        result = _format_prerequisite_line(kurs, [prereq_a, prereq_b, prereq_c], {})
        assert result is not None
        assert "(Kurs A + Kurs B)" in result
        assert "oder" in result
        assert "Kurs C" in result

    def test_nicht_aufloesbarer_code(self):
        """Code nicht im System -> Raw-Code anzeigen."""
        kurs = _kurs(code="K02", prerequisites=["PHANTOM"])
        result = _format_prerequisite_line(kurs, [], {})
        assert result is not None
        assert "PHANTOM" in result

    def test_oder_mit_einzelnen_strings(self):
        """Mehrere ODER-Zweige (alles Strings) -> ohne Klammern."""
        prereq_a = _kurs(code="A", titel="Kurs A")
        prereq_b = _kurs(code="B", titel="Kurs B")
        kurs = _kurs(code="K01", prerequisites=["A", "B"])
        result = _format_prerequisite_line(kurs, [prereq_a, prereq_b], {})
        assert result is not None
        assert "Kurs A oder Kurs B" in result


# ---------------------------------------------------------------------------
# Tests: _unfulfilled_prerequisite_codes
# ---------------------------------------------------------------------------

class TestUnfulfilledPrerequisiteCodes:
    """Fehlende Voraussetzungs-Codes ermitteln."""

    def test_keine_prerequisites(self):
        kurs = _kurs(code="K01")
        enrollment = Enrollment(start_date=date(2024, 1, 1))
        result = _unfulfilled_prerequisite_codes(kurs, enrollment, [], {})
        assert result == []

    def test_prerequisites_erfuellt(self):
        kurs = _kurs(code="K02", prerequisites=["K01"])
        progress = CourseProgress(
            course_code="K01", status=CourseStatus.GRADED,
            assessment=Assessment(completed_at=date(2024, 5, 1), grade=2.0),
        )
        enrollment = Enrollment(
            start_date=date(2024, 1, 1), course_progress=[progress]
        )
        result = _unfulfilled_prerequisite_codes(kurs, enrollment, [], {})
        assert result == []

    def test_einzeln_fehlend(self):
        prereq = _kurs(code="K01")
        kurs = _kurs(code="K02", prerequisites=["K01"])
        enrollment = Enrollment(start_date=date(2024, 1, 1))
        result = _unfulfilled_prerequisite_codes(kurs, enrollment, [prereq], {})
        assert result == ["K01"]

    def test_und_gruppe_fehlend(self):
        prereq_a = _kurs(code="A")
        prereq_b = _kurs(code="B")
        kurs = _kurs(code="K01", prerequisites=[["A", "B"]])
        enrollment = Enrollment(start_date=date(2024, 1, 1))
        result = _unfulfilled_prerequisite_codes(
            kurs, enrollment, [prereq_a, prereq_b], {}
        )
        assert set(result) == {"A", "B"}

    def test_bester_zweig_wird_gewaehlt(self):
        """Wählt den Zweig mit auflösbaren Codes bevorzugt."""
        prereq_c = _kurs(code="C")
        # Branch 1: ["A", "B"]. A und B nicht im System
        # Branch 2: "C". existiert
        kurs = _kurs(code="K01", prerequisites=[["A", "B"], "C"])
        enrollment = Enrollment(start_date=date(2024, 1, 1))
        result = _unfulfilled_prerequisite_codes(
            kurs, enrollment, [prereq_c], {}
        )
        assert result == ["C"]

    def test_prereqs_nicht_im_system(self):
        """Voraussetzung nicht im System -> nicht auflösbarer Code."""
        kurs = _kurs(code="K01", prerequisites=["PHANTOM"])
        enrollment = Enrollment(start_date=date(2024, 1, 1))
        result = _unfulfilled_prerequisite_codes(kurs, enrollment, [], {})
        assert result == ["PHANTOM"]

    def test_bevorzugt_aufloesbaren_zweig(self):
        """Bevorzugt auflösbaren Zweig mit weniger fehlenden Codes."""
        prereq_a = _kurs(code="A")
        prereq_b = _kurs(code="B")
        # Branch 1: ["A", "B"]. beide auflösbar
        # Branch 2: "PHANTOM". nicht auflösbar
        kurs = _kurs(code="K01", prerequisites=[["A", "B"], "PHANTOM"])
        enrollment = Enrollment(start_date=date(2024, 1, 1))
        result = _unfulfilled_prerequisite_codes(
            kurs, enrollment, [prereq_a, prereq_b], {}
        )
        assert set(result) == {"A", "B"}

    def test_ein_branch_erfuellt_ergibt_leere_liste(self):
        """Wenn ein Branch bereits erfüllt ist -> leere Liste."""
        prereq_a = _kurs(code="A")
        kurs = _kurs(code="K01", prerequisites=["A", "B"])
        fortschritt = CourseProgress(
            course_code="A", status=CourseStatus.GRADED,
            assessment=Assessment(completed_at=date(2024, 5, 1), grade=2.0),
        )
        enrollment = Enrollment(
            start_date=date(2024, 1, 1), course_progress=[fortschritt]
        )
        result = _unfulfilled_prerequisite_codes(
            kurs, enrollment, [prereq_a], {}
        )
        assert result == []

    def test_kuerzerer_aufloesbarer_zweig_bevorzugt(self):
        """Bei gleicher Auflösbarkeit wird der kürzere Zweig bevorzugt."""
        prereq_a = _kurs(code="A")
        prereq_b = _kurs(code="B")
        prereq_c = _kurs(code="C")
        # Branch 1: ["A", "B"]. 2 fehlend, auflösbar
        # Branch 2: "C". 1 fehlend, auflösbar
        kurs = _kurs(code="K01", prerequisites=[["A", "B"], "C"])
        enrollment = Enrollment(start_date=date(2024, 1, 1))
        result = _unfulfilled_prerequisite_codes(
            kurs, enrollment, [prereq_a, prereq_b, prereq_c], {}
        )
        assert result == ["C"]

    @mock_patch("src.ui.onboarding.PrerequisiteService")
    def test_leere_prereqs_nach_failed_check(self, mock_ps_class):
        """prerequisites_fulfilled False aber prereqs leer -> leere Liste."""
        mock_ps = MagicMock()
        mock_ps.prerequisites_fulfilled.return_value = False
        mock_ps_class.return_value = mock_ps

        kurs = _kurs(code="K01")  # Keine prerequisites
        enrollment = Enrollment(start_date=date(2024, 1, 1))
        result = _unfulfilled_prerequisite_codes(kurs, enrollment, [], {})
        assert result == []

    @mock_patch("src.ui.onboarding.PrerequisiteService")
    def test_branch_komplett_erfuellt(self, mock_ps_class):
        """prerequisites_fulfilled False aber ein Branch hat keine fehlenden Codes -> []."""
        mock_ps = MagicMock()
        mock_ps.prerequisites_fulfilled.return_value = False
        mock_ps_class.return_value = mock_ps

        kurs = _kurs(code="K01", prerequisites=["A"])
        fortschritt = CourseProgress(
            course_code="A", status=CourseStatus.GRADED,
            assessment=Assessment(completed_at=date(2024, 5, 1), grade=2.0),
        )
        enrollment = Enrollment(
            start_date=date(2024, 1, 1), course_progress=[fortschritt]
        )
        result = _unfulfilled_prerequisite_codes(kurs, enrollment, [], {})
        assert result == []


# ---------------------------------------------------------------------------
# Tests: _register_elective_for_prerequisite
# ---------------------------------------------------------------------------

class TestRegisterElectiveForPrerequisite:
    """Wahlpflicht-Registrierung für Prerequisite-Auflösung."""

    def test_slot_zugewiesen(self):
        kurs = _kurs(code="WP01", is_elective=True)
        gruppe = ElectiveGroup(
            code="WP-A", required_ects=5, slots=[ElectiveSlot(1, 1)]
        )
        result = _register_elective_for_prerequisite(
            kurs, "WP-A", [gruppe], [], set()
        )
        assert result is not None
        assert result.course_code == "WP01"
        assert result.group_code == "WP-A"
        assert result.slot_no == 1

    def test_kein_freier_slot(self):
        kurs = _kurs(code="WP02", is_elective=True)
        gruppe = ElectiveGroup(
            code="WP-A", required_ects=5, slots=[ElectiveSlot(1, 1)]
        )
        bestehend = ElectiveSelection(
            course_code="WP01", group_code="WP-A",
            slot_no=1, selected_at=date.today()
        )
        result = _register_elective_for_prerequisite(
            kurs, "WP-A", [gruppe], [bestehend], {"WP01"}
        )
        assert result is None

    def test_gruppe_nicht_gefunden(self):
        kurs = _kurs(code="WP01", is_elective=True)
        result = _register_elective_for_prerequisite(
            kurs, "NOPE", [], [], set()
        )
        assert result is None

    def test_zweite_gruppe_passt(self):
        """Erste Gruppe passt nicht, zweite schon."""
        kurs = _kurs(code="WP01", is_elective=True)
        gruppe_x = ElectiveGroup(code="WP-X", required_ects=5, slots=[ElectiveSlot(1, 1)])
        gruppe_a = ElectiveGroup(code="WP-A", required_ects=5, slots=[ElectiveSlot(1, 1)])
        result = _register_elective_for_prerequisite(
            kurs, "WP-A", [gruppe_x, gruppe_a], [], set()
        )
        assert result is not None
        assert result.group_code == "WP-A"


# ---------------------------------------------------------------------------
# Tests: _resolve_prerequisites
# ---------------------------------------------------------------------------

class TestResolvePrerequisites:
    """Prerequisite-Auflösung mit Nutzer-Interaktion."""

    def test_ohne_prereqs(self):
        kurs = _kurs(code="K01")
        enrollment = Enrollment(start_date=date(2024, 1, 1))
        result = _resolve_prerequisites(
            kurs, [], {}, [], enrollment, [], [], set(), set()
        )
        assert result is True

    def test_bereits_erfuellt(self):
        kurs = _kurs(code="K02", prerequisites=["K01"])
        progress = CourseProgress(
            course_code="K01", status=CourseStatus.GRADED,
            assessment=Assessment(completed_at=date(2024, 5, 1), grade=2.0),
        )
        progress_list = [progress]
        enrollment = Enrollment(
            start_date=date(2024, 1, 1), course_progress=progress_list
        )
        result = _resolve_prerequisites(
            kurs, [], {}, [], enrollment, progress_list, [], set(), set()
        )
        assert result is True

    @patch(INPUT_PATCH, side_effect=[
        "j",                                       # Fortschritt nachtragen?
        "3", "2.0", "15.06.2024",                  # K01: GRADED
    ])
    def test_pflichtkurs_nachtragen(self, mock_input):
        prereq = _kurs(code="K01", titel="Vorkurs")
        kurs = _kurs(code="K02", prerequisites=["K01"])
        progress_list: list[CourseProgress] = []
        enrollment = Enrollment(
            start_date=date(2024, 1, 1), course_progress=progress_list
        )
        result = _resolve_prerequisites(
            kurs, [prereq], {}, [], enrollment,
            progress_list, [], set(), set()
        )
        assert result is True
        assert len(progress_list) == 1
        assert progress_list[0].course_code == "K01"

    @patch(INPUT_PATCH, return_value="n")
    def test_nachtragen_abgelehnt(self, mock_input):
        prereq = _kurs(code="K01")
        kurs = _kurs(code="K02", prerequisites=["K01"])
        enrollment = Enrollment(start_date=date(2024, 1, 1))
        result = _resolve_prerequisites(
            kurs, [prereq], {}, [], enrollment, [], [], set(), set()
        )
        assert result is False

    @patch(INPUT_PATCH, side_effect=[
        "j",                                       # Fortschritt nachtragen?
        "3", "2.0", "15.06.2024",                  # WP01: GRADED
    ])
    def test_elective_registrieren(self, mock_input):
        wp_kurs = _kurs(code="WP01", is_elective=True, titel="Wahlkurs")
        kurs = _kurs(code="K02", prerequisites=["WP01"])
        gruppe = ElectiveGroup(
            code="WP-A", required_ects=5, slots=[ElectiveSlot(1, 1)]
        )
        progress_list: list[CourseProgress] = []
        selections: list[ElectiveSelection] = []
        chosen_codes: set[str] = set()
        enrollment = Enrollment(
            start_date=date(2024, 1, 1), course_progress=progress_list
        )
        result = _resolve_prerequisites(
            kurs, [], {"WP-A": [wp_kurs]}, [gruppe], enrollment,
            progress_list, selections, chosen_codes, set()
        )
        assert result is True
        assert len(selections) == 1
        assert selections[0].course_code == "WP01"
        assert "WP01" in chosen_codes

    def test_phantom_code_nicht_aufloesbar(self):
        """Code existiert nicht im System -> nicht auflösbar."""
        kurs = _kurs(code="K02", prerequisites=["PHANTOM"])
        enrollment = Enrollment(start_date=date(2024, 1, 1))
        result = _resolve_prerequisites(
            kurs, [], {}, [], enrollment, [], [], set(), set()
        )
        assert result is False

    @patch(INPUT_PATCH, side_effect=[
        "j",                                       # K03: Fortschritt nachtragen?
        "j",                                       # K02: Fortschritt nachtragen?
        "3", "2.0", "15.05.2024",                  # K01: GRADED
        "3", "2.0", "15.06.2024",                  # K02: GRADED
    ])
    def test_rekursiv(self, mock_input):
        """K03 braucht K02, K02 braucht K01 -> rekursive Auflösung."""
        k01 = _kurs(code="K01", titel="Basis")
        k02 = _kurs(code="K02", titel="Aufbau", prerequisites=["K01"])
        k03 = _kurs(code="K03", prerequisites=["K02"])
        progress_list: list[CourseProgress] = []
        enrollment = Enrollment(
            start_date=date(2024, 1, 1), course_progress=progress_list
        )
        result = _resolve_prerequisites(
            k03, [k01, k02], {}, [], enrollment,
            progress_list, [], set(), set()
        )
        assert result is True
        assert len(progress_list) == 2

    def test_nicht_aufloesbare_prereqs(self):
        """Nicht auflösbare Voraussetzungen -> False."""
        kurs = _kurs(code="K02", prerequisites=["PHANTOM"])
        enrollment = Enrollment(start_date=date(2024, 1, 1))
        result = _resolve_prerequisites(
            kurs, [], {}, [], enrollment, [], [], set(), set()
        )
        assert result is False

    @patch(INPUT_PATCH, side_effect=[
        "j",                                       # Fortschritt nachtragen?
        "3", "2.0", "15.06.2024",                  # WP01: GRADED
    ])
    def test_wahlpflichtkurs_als_prereq(self, mock_input):
        """Wahlpflichtkurs als Voraussetzung -> wird registriert."""
        wp_kurs = _kurs(code="WP01", is_elective=True, titel="Wahl")
        kurs = _kurs(code="K02", prerequisites=["WP01"])
        gruppe = ElectiveGroup(
            code="WP-A", required_ects=5, slots=[ElectiveSlot(1, 1)]
        )
        progress_list: list[CourseProgress] = []
        selections: list[ElectiveSelection] = []
        chosen_codes: set[str] = set()
        enrollment = Enrollment(
            start_date=date(2024, 1, 1), course_progress=progress_list
        )
        result = _resolve_prerequisites(
            kurs, [], {"WP-A": [wp_kurs]}, [gruppe], enrollment,
            progress_list, selections, chosen_codes, set()
        )
        assert result is True
        assert len(selections) == 1
        assert "WP01" in chosen_codes

    @patch(INPUT_PATCH, side_effect=[
        "j",                                       # Fortschritt nachtragen?
        "3", "2.0", "15.06.2024",                  # K01: GRADED
    ])
    def test_handled_codes_werden_uebersprungen(self, mock_input):
        """Code in handled_codes -> wird nicht erneut verarbeitet."""
        k01 = _kurs(code="K01", titel="Vorkurs")
        kurs = _kurs(code="K02", prerequisites=[["K01", "K03"]])
        k03 = _kurs(code="K03", titel="Zusatz")
        progress_list: list[CourseProgress] = []
        enrollment = Enrollment(
            start_date=date(2024, 1, 1), course_progress=progress_list
        )
        # K03 ist schon in handled_codes -> wird übersprungen
        handled = {"K03"}
        result = _resolve_prerequisites(
            kurs, [k01, k03], {}, [], enrollment,
            progress_list, [], set(), handled,
        )
        # K01 wurde verarbeitet, K03 übersprungen
        assert len(progress_list) == 1
        assert progress_list[0].course_code == "K01"

    @mock_patch("src.ui.onboarding._find_course_by_code")
    @mock_patch("src.ui.onboarding._unfulfilled_prerequisite_codes", return_value=["PHANTOM"])
    @mock_patch("src.ui.onboarding._ask_ja_nein", return_value=True)
    def test_found_course_none_im_loop(self, mock_ja, mock_unfulfilled, mock_find):
        """Code in missing, aber _find_course_by_code gibt None -> continue."""
        # Erster Aufruf für Prüfung all_resolvable -> True
        # Zweiter Aufruf für Anzeige -> None
        # Dritter Aufruf im Loop -> None
        mock_find.return_value = (None, None)
        # all_resolvable muss True sein -> patchen wir direkt
        mock_find.side_effect = [
            (_kurs(code="PHANTOM"), None),  # 1. Aufruf: namen-Anzeige
            (_kurs(code="PHANTOM"), None),  # 2. Aufruf: all_resolvable check
            (None, None),                   # 3. Aufruf: im Loop
        ]

        kurs = _kurs(code="K02", prerequisites=["PHANTOM"])
        enrollment = Enrollment(start_date=date(2024, 1, 1))
        result = _resolve_prerequisites(
            kurs, [], {}, [], enrollment, [], [], set(), set()
        )
        # Kann nicht erfüllt werden, weil found_course None -> continue -> Prereqs nicht erfüllt
        assert result is False

    @patch(INPUT_PATCH, side_effect=[
        "j",                                       # Fortschritt nachtragen?
        "0",                                       # WP01: OPEN
    ])
    def test_elective_kein_freier_slot(self, mock_input):
        """Wahlpflichtkurs als Prereq ohne freien Slot -> selection None."""
        wp_kurs = _kurs(code="WP01", is_elective=True, titel="Wahl")
        kurs = _kurs(code="K02", prerequisites=["WP01"])
        gruppe = ElectiveGroup(
            code="WP-A", required_ects=5, slots=[ElectiveSlot(1, 1)]
        )
        # Slot 1 ist schon belegt
        bestehend = [ElectiveSelection(
            course_code="ANDERE", group_code="WP-A",
            slot_no=1, selected_at=date.today(),
        )]
        progress_list: list[CourseProgress] = []
        chosen_codes: set[str] = set()
        enrollment = Enrollment(
            start_date=date(2024, 1, 1), course_progress=progress_list
        )
        result = _resolve_prerequisites(
            kurs, [], {"WP-A": [wp_kurs]}, [gruppe], enrollment,
            progress_list, bestehend, chosen_codes, set()
        )
        # WP01 wird verarbeitet aber kein freier Slot -> selection None
        assert len(progress_list) == 0  # OPEN -> None


# ---------------------------------------------------------------------------
# Tests: _collect_course_progress
# ---------------------------------------------------------------------------

class TestCollectCourseProgress:
    """Kursfortschritt basierend auf Status-Auswahl (0–4)."""

    @patch(INPUT_PATCH, return_value="0")
    def test_open_gibt_none_zurueck(self, mock_input):
        kurs = _kurs()
        assert _collect_course_progress(kurs) is None

    @patch(INPUT_PATCH, return_value="1")
    def test_in_progress(self, mock_input):
        kurs = _kurs(code="K01")
        result = _collect_course_progress(kurs)
        assert result is not None
        assert result.course_code == "K01"
        assert result.status == CourseStatus.IN_PROGRESS
        assert result.assessment is None

    @patch(INPUT_PATCH, return_value="4")
    def test_credited(self, mock_input):
        kurs = _kurs(code="K02")
        result = _collect_course_progress(kurs)
        assert result is not None
        assert result.course_code == "K02"
        assert result.status == CourseStatus.CREDITED
        assert result.assessment is None

    @patch(INPUT_PATCH, return_value="2")
    def test_submitted(self, mock_input):
        kurs = _kurs(code="K03")
        result = _collect_course_progress(kurs)
        assert result is not None
        assert result.course_code == "K03"
        assert result.status == CourseStatus.SUBMITTED
        assert result.assessment is None

    @patch(INPUT_PATCH, side_effect=["3", "2.3", "15.06.2024"])
    def test_graded_mit_note_und_datum(self, mock_input):
        kurs = _kurs(code="K04")
        result = _collect_course_progress(kurs)
        assert result is not None
        assert result.course_code == "K04"
        assert result.status == CourseStatus.GRADED
        assert result.assessment.completed_at == date(2024, 6, 15)
        assert result.assessment.grade == 2.3

    @patch(INPUT_PATCH, side_effect=["5", "0"])
    def test_ungueltige_eingabe_wird_wiederholt(self, mock_input):
        """Eingabe '5' ist ungültig -> Wiederholung, dann OPEN."""
        kurs = _kurs(code="K05")
        result = _collect_course_progress(kurs)
        assert result is None

    @patch(INPUT_PATCH, return_value="4")
    def test_credited_status(self, mock_input):
        """Eingabe '4' -> CREDITED."""
        kurs = _kurs(code="K06")
        result = _collect_course_progress(kurs)
        assert result is not None
        assert result.status == CourseStatus.CREDITED

    @patch(INPUT_PATCH, return_value="")
    def test_enter_ist_open(self, mock_input):
        """Leere Eingabe -> OPEN (None)."""
        kurs = _kurs(code="K07")
        result = _collect_course_progress(kurs)
        assert result is None

    @patch(INPUT_PATCH, return_value="0")
    def test_mit_extra_info(self, mock_input, capsys):
        """extra_info wird als Zusatzinformation angezeigt."""
        kurs = _kurs(code="K08", titel="Spezial")
        result = _collect_course_progress(kurs, extra_info="    Hinweis: Besonderer Kurs")
        assert result is None
        ausgabe = capsys.readouterr().out
        assert "Hinweis: Besonderer Kurs" in ausgabe


# ---------------------------------------------------------------------------
# Tests: _filter_available_electives
# ---------------------------------------------------------------------------

class TestFilterAvailableElectives:
    """Wahlfächer filtern nach Verfügbarkeit und Prerequisites."""

    def test_leerer_katalog(self):
        enrollment = Enrollment(start_date=date(2024, 1, 1))
        assert _filter_available_electives([], set(), enrollment) == []

    def test_bereits_gewaehlt_wird_entfernt(self):
        kurs_a = _kurs(code="WA01", is_elective=True)
        kurs_b = _kurs(code="WA02", is_elective=True)
        enrollment = Enrollment(start_date=date(2024, 1, 1))
        result = _filter_available_electives([kurs_a, kurs_b], {"WA01"}, enrollment)
        assert len(result) == 1
        assert result[0].course_code == "WA02"

    def test_ohne_voraussetzungen_alle_verfuegbar(self):
        kurse = [_kurs(code="WA01"), _kurs(code="WA02")]
        enrollment = Enrollment(start_date=date(2024, 1, 1))
        result = _filter_available_electives(kurse, set(), enrollment)
        assert len(result) == 2

    def test_nicht_erfuellte_voraussetzung_entfernt(self):
        kurs = _kurs(code="WA01", prerequisites=["PFLICHT01"])
        enrollment = Enrollment(start_date=date(2024, 1, 1), course_progress=[])
        result = _filter_available_electives([kurs], set(), enrollment)
        assert len(result) == 0

    def test_erfuellte_voraussetzung_bleibt(self):
        kurs = _kurs(code="WA01", prerequisites=["PFLICHT01"])
        fortschritt = CourseProgress(
            course_code="PFLICHT01",
            status=CourseStatus.GRADED,
            assessment=Assessment(completed_at=date(2024, 5, 1), grade=2.0),
        )
        enrollment = Enrollment(
            start_date=date(2024, 1, 1),
            course_progress=[fortschritt],
        )
        result = _filter_available_electives([kurs], set(), enrollment)
        assert len(result) == 1


# ---------------------------------------------------------------------------
# Tests: _ask_elective_slot
# ---------------------------------------------------------------------------

class TestAskElectiveSlot:
    """Wahlpflicht-Slot abfragen."""

    def _gruppe(self, code: str = "WP-A") -> ElectiveGroup:
        return ElectiveGroup(code=code, required_ects=10, slots=[ElectiveSlot(1, 3)])

    @patch(INPUT_PATCH, return_value="n")
    def test_ablehnung_gibt_none_zurueck(self, mock_input):
        gruppe = self._gruppe()
        katalog = [_kurs(code="WA01", is_elective=True)]
        enrollment = Enrollment(start_date=date(2024, 1, 1))
        sel, prog = _ask_elective_slot(gruppe, 1, katalog, set(), enrollment)
        assert sel is None
        assert prog is None

    def test_leerer_katalog_gibt_none_zurueck(self):
        gruppe = self._gruppe()
        enrollment = Enrollment(start_date=date(2024, 1, 1))
        sel, prog = _ask_elective_slot(gruppe, 1, [], set(), enrollment)
        assert sel is None
        assert prog is None

    @patch(INPUT_PATCH, side_effect=["j", "1", "0"])
    def test_auswahl_mit_status_open(self, mock_input):
        """Wahl eines Moduls, Status = Open -> Selection aber kein Progress."""
        gruppe = self._gruppe()
        katalog = [_kurs(code="WA01", titel="Wahlmodul A", is_elective=True)]
        enrollment = Enrollment(start_date=date(2024, 1, 1))
        sel, prog = _ask_elective_slot(gruppe, 1, katalog, set(), enrollment)
        assert sel is not None
        assert sel.course_code == "WA01"
        assert sel.group_code == "WP-A"
        assert sel.slot_no == 1
        assert prog is None

    @patch(INPUT_PATCH, side_effect=["j", "1", "1"])
    def test_auswahl_mit_status_in_progress(self, mock_input):
        """Wahl eines Moduls, Status = In Progress."""
        gruppe = self._gruppe()
        katalog = [_kurs(code="WA01", is_elective=True)]
        enrollment = Enrollment(start_date=date(2024, 1, 1))
        sel, prog = _ask_elective_slot(gruppe, 1, katalog, set(), enrollment)
        assert sel is not None
        assert prog is not None
        assert prog.status == CourseStatus.IN_PROGRESS

    @patch(INPUT_PATCH, side_effect=["x", "j", "1", "0"])
    def test_ungueltige_ja_nein_antwort_wird_wiederholt(self, mock_input):
        gruppe = self._gruppe()
        katalog = [_kurs(code="WA01", is_elective=True)]
        enrollment = Enrollment(start_date=date(2024, 1, 1))
        sel, prog = _ask_elective_slot(gruppe, 1, katalog, set(), enrollment)
        assert sel is not None
        assert sel.course_code == "WA01"

    def test_alle_bereits_gewaehlt_gibt_none_zurueck(self):
        """Alle Kurse im Katalog bereits gewählt -> keine Verfügbarkeit."""
        gruppe = self._gruppe()
        katalog = [_kurs(code="WA01", is_elective=True)]
        enrollment = Enrollment(start_date=date(2024, 1, 1))
        sel, prog = _ask_elective_slot(gruppe, 1, katalog, {"WA01"}, enrollment)
        assert sel is None
        assert prog is None

    def test_keine_verfuegbaren_mit_locked(self, capsys):
        """Keine verfügbaren Module, aber gesperrte -> Locked-Anzeige."""
        gruppe = self._gruppe()
        locked_kurs = _kurs(
            code="WA01", is_elective=True,
            prerequisites=["PFLICHT01"],
        )
        enrollment = Enrollment(start_date=date(2024, 1, 1))
        sel, prog = _ask_elective_slot(
            gruppe, 1, [locked_kurs], set(), enrollment,
        )
        assert sel is None
        assert prog is None
        ausgabe = capsys.readouterr().out
        assert "Keine verfügbaren Module" in ausgabe
        assert "Gesperrt" in ausgabe

    @patch(INPUT_PATCH, side_effect=["j", "abc", "1", "0"])
    def test_ungueltige_nummereingabe(self, mock_input):
        """Ungültige Nummer -> Wiederholung."""
        gruppe = self._gruppe()
        katalog = [_kurs(code="WA01", is_elective=True)]
        enrollment = Enrollment(start_date=date(2024, 1, 1))
        sel, prog = _ask_elective_slot(gruppe, 1, katalog, set(), enrollment)
        assert sel is not None
        assert sel.course_code == "WA01"

    @patch(INPUT_PATCH, side_effect=["j", "99", "1", "0"])
    def test_nummer_ausser_bereich(self, mock_input):
        """Nummer außer Bereich -> Wiederholung."""
        gruppe = self._gruppe()
        katalog = [_kurs(code="WA01", is_elective=True)]
        enrollment = Enrollment(start_date=date(2024, 1, 1))
        sel, prog = _ask_elective_slot(gruppe, 1, katalog, set(), enrollment)
        assert sel is not None
        assert sel.course_code == "WA01"

    @patch(INPUT_PATCH, side_effect=["j", "1", "0"])
    def test_locked_und_available_gemischt(self, mock_input, capsys):
        """Gemischt: verfügbare und gesperrte Kurse."""
        gruppe = self._gruppe()
        avail_kurs = _kurs(code="WA01", is_elective=True)
        locked_kurs = _kurs(
            code="WA02", is_elective=True,
            prerequisites=["PFLICHT01"],
        )
        pflicht = _kurs(code="PFLICHT01", semester=1)
        enrollment = Enrollment(start_date=date(2024, 1, 1))
        sel, prog = _ask_elective_slot(
            gruppe, 1, [avail_kurs, locked_kurs], set(), enrollment,
            courses=[pflicht], elective_catalogs={},
        )
        assert sel is not None
        assert sel.course_code == "WA01"
        ausgabe = capsys.readouterr().out
        assert "Gesperrt" in ausgabe

    @mock_patch("src.ui.onboarding._format_prerequisite_line", return_value=None)
    def test_locked_ohne_prereq_info(self, mock_format, capsys):
        """Locked-Kurse ohne Prereq-Info (info=None) -> kein Prereq-Text."""
        gruppe = self._gruppe()
        locked_kurs = _kurs(
            code="WA01", is_elective=True,
            prerequisites=["PFLICHT01"],
        )
        enrollment = Enrollment(start_date=date(2024, 1, 1))
        sel, prog = _ask_elective_slot(
            gruppe, 1, [locked_kurs], set(), enrollment,
        )
        assert sel is None
        assert prog is None
        ausgabe = capsys.readouterr().out
        assert "Gesperrt" in ausgabe

    @mock_patch("src.ui.onboarding._format_prerequisite_line", return_value=None)
    @patch(INPUT_PATCH, side_effect=["j", "1", "0"])
    def test_available_und_locked_ohne_prereq_info(self, mock_input, mock_format, capsys):
        """Verfügbare + Locked, Locked ohne Prereq-Info."""
        gruppe = self._gruppe()
        avail_kurs = _kurs(code="WA01", is_elective=True)
        locked_kurs = _kurs(
            code="WA02", is_elective=True,
            prerequisites=["PFLICHT01"],
        )
        enrollment = Enrollment(start_date=date(2024, 1, 1))
        sel, prog = _ask_elective_slot(
            gruppe, 1, [avail_kurs, locked_kurs], set(), enrollment,
        )
        assert sel is not None
        assert sel.course_code == "WA01"
        ausgabe = capsys.readouterr().out
        assert "Gesperrt" in ausgabe


# ---------------------------------------------------------------------------
# Tests: _onboarding_sortkey
# ---------------------------------------------------------------------------

class TestOnboardingSortkey:
    """Sortierung im Onboarding: Wahlpflicht vor Pflicht vor Thesis vor Colloquium."""

    def test_thesis_kommt_spaet(self):
        """THESIS-Kurs hat hohen Sortierkey."""
        thesis = Course(
            course_code="BA", title="Bachelorarbeit", ects=9,
            assessment_type=AssessmentType.THESIS, is_elective=False,
            recommended_semester=6,
        )
        key = _onboarding_sortkey(("kurs", thesis))
        assert key[0] == 3

    def test_colloquium_kommt_am_spaetesten(self):
        """COLLOQUIUM-Kurs hat höchsten Sortierkey."""
        colloquium = Course(
            course_code="KO", title="Kolloquium", ects=5,
            assessment_type=AssessmentType.COLLOQUIUM, is_elective=False,
            recommended_semester=6,
        )
        key = _onboarding_sortkey(("kurs", colloquium))
        assert key[0] == 4

    def test_pflichtkurs_mittlerer_key(self):
        """Regulärer Pflichtkurs hat Sortierkey 1."""
        kurs = _kurs(code="PK01", semester=1)
        key = _onboarding_sortkey(("kurs", kurs))
        assert key[0] == 1

    def test_wahlpflicht_d_slot(self):
        """Wahlpflicht-D-Slot hat Sortierkey 2."""
        group_d = ElectiveGroup(code="D", required_ects=30, slots=[ElectiveSlot(1, 1)])
        key = _onboarding_sortkey(("slot", group_d, 1))
        assert key[0] == 2

    def test_wahlpflicht_a_slot(self):
        """Wahlpflicht-A-Slot hat Sortierkey 0."""
        group_a = ElectiveGroup(code="A", required_ects=10, slots=[ElectiveSlot(1, 5)])
        key = _onboarding_sortkey(("slot", group_a, 1))
        assert key[0] == 0


# ---------------------------------------------------------------------------
# Tests: _ask_semester_progress
# ---------------------------------------------------------------------------

class TestAskSemesterProgress:
    """Semesterweiser Fortschritts-Flow."""

    @patch(INPUT_PATCH, side_effect=[
        "n",          # Semester 1: skip=n
        "0",          # K01: OPEN
        "0",          # K02: OPEN
        "n", "n", "n", "n", "n",  # Semesters 2-6: skip=n
    ])
    def test_alle_kurse_offen(self, mock_input):
        """Alle Kurse als Open überspringen -> leere Listen."""
        kurse = [
            _kurs(code="K01", semester=1),
            _kurs(code="K02", semester=1),
        ]
        progress, selections = _ask_semester_progress(kurse, [], {})
        assert progress == []
        assert selections == []

    @patch(INPUT_PATCH, side_effect=[
        "n",          # Semester 1: skip=n
        "1",          # K01: IN_PROGRESS
        "0",          # K02: OPEN
        "n", "n", "n", "n", "n",  # Semesters 2-6: skip=n
    ])
    def test_ein_kurs_in_progress(self, mock_input):
        """Ein Kurs In Progress, einer Open."""
        kurse = [
            _kurs(code="K01", semester=1),
            _kurs(code="K02", semester=1),
        ]
        progress, selections = _ask_semester_progress(kurse, [], {})
        assert len(progress) == 1
        assert progress[0].course_code == "K01"
        assert progress[0].status == CourseStatus.IN_PROGRESS

    @patch(INPUT_PATCH, side_effect=[
        "n",                                       # Semester 1: skip=n
        "3", "1.7", "15.06.2024",                  # K01: GRADED
        "n", "n", "n", "n", "n",                   # Semesters 2-6: skip=n
    ])
    def test_ein_kurs_benotet(self, mock_input):
        """Ein Kurs benotet in Semester 1."""
        kurse = [_kurs(code="K01", semester=1)]
        progress, selections = _ask_semester_progress(kurse, [], {})
        assert len(progress) == 1
        assert progress[0].status == CourseStatus.GRADED
        assert progress[0].assessment.grade == 1.7

    @patch(INPUT_PATCH, side_effect=[
        "n",              # Semester 1: skip=n
        "j", "1",         # Wahlmodul: ja, Nummer 1 (non-D Slot kommt vor Pflichtkurs)
        "0",              # Wahlmodul-Status: OPEN
        "0",              # K01: OPEN
        "n", "n", "n", "n", "n",  # Semesters 2-6: skip=n
    ])
    def test_wahlpflicht_slot_wird_abgefragt(self, mock_input):
        """Wahlpflicht-Slot im richtigen Semester abfragen."""
        kurse = [_kurs(code="K01", semester=1)]
        gruppe = ElectiveGroup(
            code="WP-A", required_ects=5,
            slots=[ElectiveSlot(slot_no=1, recommended_semester_no=1)],
        )
        katalog = {"WP-A": [_kurs(code="WA01", is_elective=True, semester=1)]}
        progress, selections = _ask_semester_progress(kurse, [gruppe], katalog)
        assert len(selections) == 1
        assert selections[0].course_code == "WA01"

    @patch(INPUT_PATCH, side_effect=[
        "n",      # Semester 1: skip=n
        "n",      # Wahlmodul: nein (non-D Slot kommt vor Pflichtkurs)
        "0",      # K01: OPEN
        "n", "n", "n", "n", "n",  # Semesters 2-6: skip=n
    ])
    def test_wahlpflicht_ablehnung(self, mock_input):
        """Wahlpflicht-Slot abgelehnt -> keine Selection."""
        kurse = [_kurs(code="K01", semester=1)]
        gruppe = ElectiveGroup(
            code="WP-A", required_ects=5,
            slots=[ElectiveSlot(slot_no=1, recommended_semester_no=1)],
        )
        katalog = {"WP-A": [_kurs(code="WA01", is_elective=True, semester=1)]}
        progress, selections = _ask_semester_progress(kurse, [gruppe], katalog)
        assert len(selections) == 0

    @patch(INPUT_PATCH, side_effect=[
        "n",                                       # Semester 1: skip=n
        # K02 (Aufbaukurs) kommt zuerst (alphabetisch) und hat prereq K01
        "j",                                       # Prereq nachtragen?
        "3", "2.0", "15.05.2024",                  # K01: GRADED (prereq nachtragen)
        "0",                                       # K02: OPEN (nach Freischaltung)
        # K01 (Vorkurs) kommt danach, aber K01 ist schon handled -> show_title=False
        "0",                                       # K01: OPEN (wird nochmal gefragt)
        "n", "n", "n", "n", "n",                   # Semesters 2-6: skip=n
    ])
    def test_kurs_mit_prereqs_freigeschaltet(self, mock_input, capsys):
        """Kurs mit Prereqs: zeigt Freigeschaltet/Gesperrt-Info."""
        k01 = _kurs(code="K01", titel="Vorkurs", semester=1)
        k02 = _kurs(code="K02", titel="Aufbaukurs", semester=1, prerequisites=["K01"])
        progress, selections = _ask_semester_progress([k01, k02], [], {})
        ausgabe = capsys.readouterr().out
        assert "Voraussetzungen:" in ausgabe

    @patch(INPUT_PATCH, side_effect=[
        "n",                                       # Semester 1: skip=n
        "0",                                       # K01: OPEN
        "n", "n", "n", "n", "n",                   # Semesters 2-6: skip=n
    ])
    def test_wahlpflicht_slot_leerer_katalog(self, mock_input):
        """Wahlpflicht-Slot mit leerem Katalog -> wird übersprungen."""
        kurse = [_kurs(code="K01", semester=1)]
        gruppe = ElectiveGroup(
            code="WP-A", required_ects=5,
            slots=[ElectiveSlot(slot_no=1, recommended_semester_no=1)],
        )
        # Leerer Katalog -> Slot wird übersprungen (continue)
        katalog: dict[str, list[Course]] = {"WP-A": []}
        progress, selections = _ask_semester_progress(kurse, [gruppe], katalog)
        assert len(selections) == 0

    @patch(INPUT_PATCH, side_effect=[
        "n",              # Semester 1: skip=n
        "j", "1",         # Wahlmodul: ja, Nummer 1
        "1",              # Wahlmodul-Status: IN_PROGRESS
        "0",              # K01: OPEN
        "n", "n", "n", "n", "n",  # Semesters 2-6: skip=n
    ])
    def test_elective_selection_und_progress(self, mock_input):
        """Wahlpflichtkurs gewählt mit Status -> Selection + Progress."""
        kurse = [_kurs(code="K01", semester=1)]
        gruppe = ElectiveGroup(
            code="WP-A", required_ects=5,
            slots=[ElectiveSlot(slot_no=1, recommended_semester_no=1)],
        )
        katalog = {"WP-A": [_kurs(code="WA01", is_elective=True, semester=1)]}
        progress, selections = _ask_semester_progress(kurse, [gruppe], katalog)
        assert len(selections) == 1
        assert selections[0].course_code == "WA01"
        assert len(progress) == 1
        assert progress[0].status == CourseStatus.IN_PROGRESS

    @patch(INPUT_PATCH, side_effect=[
        "n",              # Semester 1: skip=n
        "0",              # K01 (ohne Prereqs): OPEN
        "n", "n", "n", "n", "n",  # Semesters 2-6: skip=n
    ])
    def test_kurs_mit_unaufloesbare_prereqs_wird_uebersprungen(self, mock_input, capsys):
        """Kurs mit nicht auflösbaren Prereqs -> wird übersprungen."""
        k01 = _kurs(code="K01", titel="Vorkurs", semester=1)
        # K02 hat Prereq PHANTOM, der nicht existiert -> wird übersprungen
        k02 = _kurs(code="K02", titel="Aufbaukurs", semester=1, prerequisites=["PHANTOM"])
        progress, selections = _ask_semester_progress([k01, k02], [], {})
        ausgabe = capsys.readouterr().out
        assert "wird übersprungen" in ausgabe or "Voraussetzungen fehlen" in ausgabe

    @patch(INPUT_PATCH, side_effect=[
        "n",                                       # Semester 1: skip=n
        "3", "2.0", "15.05.2024",                  # K01 (Grundlagen): GRADED
        "0",                                       # K02 (Vertiefung, prereqs erfüllt): OPEN
        "n", "n", "n", "n", "n",                   # Semesters 2-6: skip=n
    ])
    def test_kurs_mit_erfuellten_prereqs(self, mock_input, capsys):
        """Kurs mit bereits erfüllten Prereqs -> direkt Status abfragen."""
        k01 = _kurs(code="K01", titel="Grundlagen", semester=1)
        k02 = _kurs(code="K02", titel="Vertiefung", semester=1, prerequisites=["K01"])
        progress, selections = _ask_semester_progress([k01, k02], [], {})
        ausgabe = capsys.readouterr().out
        assert "Freigeschaltet" in ausgabe
        assert len(progress) == 1
        assert progress[0].course_code == "K01"


# ---------------------------------------------------------------------------
# Tests: Semester-Skip
# ---------------------------------------------------------------------------

class TestSemesterSkip:
    """Semester-Überspringen-Funktionalität."""

    @patch(INPUT_PATCH, side_effect=[
        "j",                          # Semester 1: überspringen
        "n", "n", "n", "n", "n",      # Semesters 2-6: nicht überspringen
    ])
    def test_semester_ueberspringen(self, mock_input):
        """Übersprungenes Semester erzeugt keine Fortschritte."""
        kurse = [_kurs(code="K01", semester=1)]
        progress, selections = _ask_semester_progress(kurse, [], {})
        assert progress == []
        assert selections == []

    @patch(INPUT_PATCH, side_effect=[
        "n",          # Semester 1: nicht überspringen
        "1",          # K01: IN_PROGRESS
        "n", "n", "n", "n", "n",  # Semesters 2-6: skip=n
    ])
    def test_nicht_ueberspringen(self, mock_input):
        kurse = [_kurs(code="K01", semester=1)]
        progress, selections = _ask_semester_progress(kurse, [], {})
        assert len(progress) == 1
        assert progress[0].status == CourseStatus.IN_PROGRESS

    @patch(INPUT_PATCH, side_effect=[
        "j",          # Semester 1: überspringen
        "j",          # Semester 2: überspringen
        "n",          # Semester 3: nicht überspringen
        "1",          # K03: IN_PROGRESS
        "n", "n", "n",  # Semesters 4-6: skip=n
    ])
    def test_mehrere_semester_skip(self, mock_input):
        kurse = [
            _kurs(code="K01", semester=1),
            _kurs(code="K02", semester=2),
            _kurs(code="K03", semester=3),
        ]
        progress, selections = _ask_semester_progress(kurse, [], {})
        assert len(progress) == 1
        assert progress[0].course_code == "K03"


# ---------------------------------------------------------------------------
# Tests: run_onboarding (Integrationstest)
# ---------------------------------------------------------------------------

class TestRunOnboarding:
    """Gesamter Onboarding-Flow."""

    @patch(INPUT_PATCH, side_effect=[
        "Max Mustermann",     # Name
        "12345678",           # Matrikelnummer
        "max@example.de",     # E-Mail
        "",                   # Zielnote -> Default 2.5
        "01.10.2024",         # Startdatum
        "n", "n", "n", "n", "n", "n",  # 6 Semester: skip=n
    ])
    def test_minimaler_flow_ohne_kurse(self, mock_input):
        """Onboarding ohne Kurse -> Student + Enrollment mit leeren Listen."""
        programm = _studiengang()
        student, enrollment = run_onboarding(programm, [])
        assert isinstance(student, Student)
        assert student.name == "Max Mustermann"
        assert student.matrikelnummer == "12345678"
        assert student.email == "max@example.de"
        assert student.grade_target == 2.5
        assert isinstance(enrollment, Enrollment)
        assert enrollment.start_date == date(2024, 10, 1)
        assert enrollment.degree_program == programm
        assert enrollment.course_progress == []
        assert enrollment.elective_selections == []

    @patch(INPUT_PATCH, side_effect=[
        "Anna Muster",        # Name
        "87654321",            # Matrikelnummer
        "anna@example.de",    # E-Mail
        "1.7",                # Zielnote
        "01.04.2023",         # Startdatum
        "n",                  # Semester 1: skip=n
        "0",                  # K02 (Mathe): OPEN (alphabetisch vor Programmieren)
        "3", "2.3", "20.06.2023",  # K01 (Programmieren): GRADED
        "n", "n", "n", "n", "n",  # Semesters 2-6: skip=n
    ])
    def test_flow_mit_einem_benoteten_kurs(self, mock_input):
        """Onboarding mit einem benoteten und einem offenen Kurs."""
        programm = _studiengang()
        kurse = [
            _kurs(code="K01", titel="Programmieren", semester=1),
            _kurs(code="K02", titel="Mathe", semester=1),
        ]
        student, enrollment = run_onboarding(programm, kurse)
        assert student.name == "Anna Muster"
        assert student.grade_target == 1.7
        assert enrollment.start_date == date(2023, 4, 1)
        assert len(enrollment.course_progress) == 1
        assert enrollment.course_progress[0].course_code == "K01"
        assert enrollment.course_progress[0].status == CourseStatus.GRADED
        assert enrollment.course_progress[0].assessment.grade == 2.3

    @patch(INPUT_PATCH, side_effect=[
        "Lisa Test",           # Name
        "11112222",            # Matrikelnummer
        "lisa@example.de",     # E-Mail
        "2.0",                 # Zielnote
        "01.10.2024",          # Startdatum
        "n",                   # Semester 1: skip=n
        "j", "1",              # Wahlmodul: ja, Nummer 1 (non-D Slot vor Pflichtkurs)
        "0",                   # Wahlmodul-Status: OPEN
        "0",                   # K01: OPEN
        "n", "n", "n", "n", "n",  # Semesters 2-6: skip=n
    ])
    def test_flow_mit_wahlpflicht(self, mock_input):
        """Onboarding mit einem Wahlpflichtmodul."""
        programm = _studiengang()
        kurse = [_kurs(code="K01", semester=1)]
        gruppe = ElectiveGroup(
            code="WP-A", required_ects=5,
            slots=[ElectiveSlot(slot_no=1, recommended_semester_no=1)],
        )
        katalog = {"WP-A": [_kurs(code="WA01", titel="Wahlmodul", is_elective=True)]}
        student, enrollment = run_onboarding(programm, kurse, [gruppe], katalog)
        assert student.name == "Lisa Test"
        assert len(enrollment.elective_selections) == 1
        assert enrollment.elective_selections[0].course_code == "WA01"

    @patch(INPUT_PATCH, side_effect=[
        "Tim Test",           # Name
        "33334444",           # Matrikelnummer
        "tim@example.de",    # E-Mail
        "",                   # Zielnote -> Default 2.5
        "01.10.2024",        # Startdatum
        "n", "n", "n", "n", "n", "n",  # 6 Semester: skip=n
    ])
    def test_planned_end_date_wird_berechnet(self, mock_input, capsys):
        """Zusammenfassung zeigt geplantes Ende an."""
        programm = _studiengang(semester=6)
        student, enrollment = run_onboarding(programm, [])
        assert enrollment.planned_end_date() == date(2027, 10, 1)
        ausgabe = capsys.readouterr().out
        assert "01.10.2027" in ausgabe

    @patch(INPUT_PATCH, side_effect=[
        "Test User",          # Name
        "99990000",           # Matrikelnummer
        "test@example.de",   # E-Mail
        "",                   # Zielnote -> Default 2.5
        "01.10.2024",        # Startdatum
        "n", "n", "n", "n", "n", "n",  # 6 Semester: skip=n
    ])
    def test_willkommensnachricht_wird_angezeigt(self, mock_input, capsys):
        """Begrüßungstext erscheint in der Ausgabe."""
        programm = _studiengang()
        run_onboarding(programm, [])
        ausgabe = capsys.readouterr().out
        assert "Willkommen zum Studiendashboard" in ausgabe
        assert "Einrichtung abgeschlossen" in ausgabe

    @patch(INPUT_PATCH, side_effect=[
        "Test User",          # Name
        "99990000",           # Matrikelnummer
        "test@example.de",   # E-Mail
        "",                   # Zielnote -> Default 2.5
        "01.10.2024",        # Startdatum
        "n", "n", "n", "n", "n", "n",  # 6 Semester: skip=n
    ])
    def test_studiengang_info_wird_angezeigt(self, mock_input, capsys):
        """Studiengangs-Informationen werden korrekt angezeigt."""
        programm = _studiengang(name="Informatik B.Sc.", ects=180, semester=6)
        run_onboarding(programm, [])
        ausgabe = capsys.readouterr().out
        assert "Informatik B.Sc." in ausgabe
        assert "180" in ausgabe
        assert "6 Semester" in ausgabe

    @patch(INPUT_PATCH, side_effect=[
        "Test User",          # Name
        "99990000",           # Matrikelnummer
        "test@example.de",   # E-Mail
        "",                   # Zielnote -> Default
        "01.10.2024",        # Startdatum
        "n",                  # Semester 1: skip=n
        "1",                  # K01: IN_PROGRESS
        "2",                  # K02: SUBMITTED
        "n", "n", "n", "n", "n",  # Semesters 2-6: skip=n
    ])
    def test_zusammenfassung_zeigt_anzahl_kurse(self, mock_input, capsys):
        """Zusammenfassung zeigt Anzahl erfasster Kurse."""
        programm = _studiengang()
        kurse = [
            _kurs(code="K01", semester=1),
            _kurs(code="K02", semester=1),
        ]
        run_onboarding(programm, kurse)
        ausgabe = capsys.readouterr().out
        assert "Kurse erfasst:     2" in ausgabe

    @patch(INPUT_PATCH, side_effect=[
        "Test User",
        "99990000",
        "test@example.de",
        "",                   # Zielnote -> Default
        "01.10.2024",
        "n", "n", "n", "n", "n", "n",  # 6 Semester: skip=n
    ])
    def test_ohne_elective_groups_kein_fehler(self, mock_input):
        """Ohne Wahlpflichtgruppen (None) läuft der Flow fehlerfrei."""
        programm = _studiengang()
        student, enrollment = run_onboarding(programm, [], None, None)
        assert isinstance(student, Student)
        assert enrollment.elective_selections == []

    @patch(INPUT_PATCH, side_effect=[
        "Test User",
        "99990000",
        "test@example.de",
        "",
        "01.10.2024",
        "n",                              # Semester 1: skip=n
        "4",                              # K01: CREDITED
        "3", "1.0", "15.06.2024",         # K02: GRADED
        "n", "n", "n", "n", "n",  # Semesters 2-6: skip=n
    ])
    def test_verschiedene_status_gleichzeitig(self, mock_input):
        """Mehrere Kurse mit unterschiedlichem Status."""
        programm = _studiengang()
        kurse = [
            _kurs(code="K01", semester=1),
            _kurs(code="K02", semester=1),
        ]
        student, enrollment = run_onboarding(programm, kurse)
        assert len(enrollment.course_progress) == 2
        codes_und_status = {
            p.course_code: p.status for p in enrollment.course_progress
        }
        assert codes_und_status["K01"] == CourseStatus.CREDITED
        assert codes_und_status["K02"] == CourseStatus.GRADED
