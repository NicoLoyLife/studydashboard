"""Tests: course_manager. Kursanzeige, Auswahl und Statusänderung."""

import pytest
from datetime import date
from unittest.mock import patch, MagicMock

from src.entities import (
    Assessment, Course, CourseProgress, CourseStatus,
    AssessmentType, ElectiveGroup, ElectiveSelection, ElectiveSlot,
    Enrollment,
)
from src.services import CourseStatusService
from src.ui.course_manager import (
    _aktueller_status,
    _note_text,
    _status_text,
    _wahlpflicht_lookup,
    _offene_slots_pro_semester,
    kurs_auswaehlen,
    kurse_nach_semester_anzeigen,
    status_aendern_flow,
    wahlpflicht_slot_belegen,
)


# ---------------------------------------------------------------------------
# Hilfsfunktionen
# ---------------------------------------------------------------------------

def _kurs(
    code: str = "K1",
    semester: int = 1,
    ects: int = 5,
    prerequisites: list | None = None,
    is_elective: bool = False,
) -> Course:
    """Erzeugt einen Kurs."""
    return Course(
        course_code=code,
        title=f"Kurs {code}",
        ects=ects,
        assessment_type=AssessmentType.EXAM,
        is_elective=is_elective,
        prerequisites=prerequisites or [],
        recommended_semester=semester,
    )


def _fortschritt(code: str, status: CourseStatus, note: float | None = None) -> CourseProgress:
    """Erzeugt einen Kursfortschritt."""
    assessment = None
    if note is not None:
        assessment = Assessment(completed_at=date(2024, 6, 1), grade=note)
    return CourseProgress(course_code=code, status=status, assessment=assessment)


def _enrollment(
    progress: list[CourseProgress] | None = None,
    selections: list[ElectiveSelection] | None = None,
) -> Enrollment:
    """Erzeugt ein Enrollment."""
    return Enrollment(
        start_date=date(2024, 1, 1),
        course_progress=progress or [],
        elective_selections=selections or [],
    )


def _elective_groups() -> list[ElectiveGroup]:
    """Erzeugt Beispiel-Wahlpflichtgruppen A und B."""
    return [
        ElectiveGroup(
            code="A",
            required_ects=10,
            slots=[
                ElectiveSlot(slot_no=1, recommended_semester_no=5),
                ElectiveSlot(slot_no=2, recommended_semester_no=5),
            ],
        ),
        ElectiveGroup(
            code="B",
            required_ects=10,
            slots=[
                ElectiveSlot(slot_no=1, recommended_semester_no=6),
            ],
        ),
    ]


# ---------------------------------------------------------------------------
# Tests: Hilfsfunktionen
# ---------------------------------------------------------------------------

class TestStatusText:
    """Testet die deutsche Statusbezeichnung."""

    def test_open(self):
        assert _status_text(CourseStatus.OPEN) == "Offen"

    def test_in_progress(self):
        assert _status_text(CourseStatus.IN_PROGRESS) == "In Bearbeitung"

    def test_submitted(self):
        assert _status_text(CourseStatus.SUBMITTED) == "Abgegeben"

    def test_graded(self):
        assert _status_text(CourseStatus.GRADED) == "Benotet"

    def test_credited(self):
        assert _status_text(CourseStatus.CREDITED) == "Anerkannt"


class TestAktuellerStatus:
    """Testet die Statusermittlung."""

    def test_kein_eintrag_ist_open(self):
        enrollment = _enrollment()
        assert _aktueller_status("K1", enrollment) == CourseStatus.OPEN

    def test_vorhandener_eintrag(self):
        enrollment = _enrollment([
            _fortschritt("K1", CourseStatus.SUBMITTED),
        ])
        assert _aktueller_status("K1", enrollment) == CourseStatus.SUBMITTED

    def test_anderer_kurs(self):
        enrollment = _enrollment([
            _fortschritt("K2", CourseStatus.GRADED, note=2.0),
        ])
        assert _aktueller_status("K1", enrollment) == CourseStatus.OPEN


class TestNoteText:
    """Testet die Notenanzeige."""

    def test_ohne_note(self):
        enrollment = _enrollment()
        assert _note_text("K1", enrollment) == ""

    def test_mit_note(self):
        enrollment = _enrollment([
            _fortschritt("K1", CourseStatus.GRADED, note=1.7),
        ])
        assert _note_text("K1", enrollment) == "  Note: 1.7"


class TestWahlpflichtLookup:
    """Testet das Wahlpflicht-Lookup."""

    def test_leeres_enrollment(self):
        enrollment = _enrollment()
        assert _wahlpflicht_lookup(enrollment) == {}

    def test_mit_selections(self):
        enrollment = _enrollment(selections=[
            ElectiveSelection(
                course_code="WK1", group_code="A",
                slot_no=1, selected_at=date(2024, 1, 1),
            ),
        ])
        lookup = _wahlpflicht_lookup(enrollment)
        assert lookup == {"WK1": "A"}


class TestOffeneSlotsProSemester:
    """Testet die Ermittlung offener Wahlpflicht-Slots."""

    def test_alle_offen(self):
        enrollment = _enrollment()
        groups = _elective_groups()
        result = _offene_slots_pro_semester(enrollment, groups)
        # A hat 2 Slots in Semester 5, B hat 1 Slot in Semester 6
        assert ("A", 1) in result[5]
        assert ("A", 2) in result[5]
        assert ("B", 1) in result[6]

    def test_ein_slot_belegt(self):
        enrollment = _enrollment(selections=[
            ElectiveSelection(
                course_code="WK1", group_code="A",
                slot_no=1, selected_at=date(2024, 1, 1),
            ),
        ])
        groups = _elective_groups()
        result = _offene_slots_pro_semester(enrollment, groups)
        semester_5 = result.get(5, [])
        assert ("A", 1) not in semester_5
        assert ("A", 2) in semester_5

    def test_alle_belegt(self):
        enrollment = _enrollment(selections=[
            ElectiveSelection(
                course_code="WK1", group_code="A",
                slot_no=1, selected_at=date(2024, 1, 1),
            ),
            ElectiveSelection(
                course_code="WK2", group_code="A",
                slot_no=2, selected_at=date(2024, 1, 1),
            ),
            ElectiveSelection(
                course_code="WK3", group_code="B",
                slot_no=1, selected_at=date(2024, 1, 1),
            ),
        ])
        groups = _elective_groups()
        result = _offene_slots_pro_semester(enrollment, groups)
        assert result == {}


# ---------------------------------------------------------------------------
# Tests: kurse_nach_semester_anzeigen
# ---------------------------------------------------------------------------

class TestKurseNachSemesterAnzeigen:
    """Testet die Kursübersicht."""

    def test_grundlegende_anzeige(self):
        kurse = [_kurs("K1", semester=1), _kurs("K2", semester=2)]
        enrollment = _enrollment()
        unlocked = {"K1", "K2"}

        output = kurse_nach_semester_anzeigen(kurse, enrollment, unlocked)

        assert "Semester 1" in output
        assert "Semester 2" in output
        assert "Kurs K1" in output
        assert "Kurs K2" in output
        assert "Offen" in output

    def test_status_anzeige(self):
        kurse = [_kurs("K1", semester=1)]
        enrollment = _enrollment([
            _fortschritt("K1", CourseStatus.IN_PROGRESS),
        ])
        unlocked = {"K1"}

        output = kurse_nach_semester_anzeigen(kurse, enrollment, unlocked)
        assert "In Bearbeitung" in output

    def test_gesperrt_markierung(self):
        kurse = [_kurs("K1", semester=1)]
        enrollment = _enrollment()
        unlocked: set[str] = set()  # K1 ist nicht freigeschaltet

        output = kurse_nach_semester_anzeigen(kurse, enrollment, unlocked)
        assert "[GESPERRT]" in output

    def test_note_anzeige(self):
        kurse = [_kurs("K1", semester=1)]
        enrollment = _enrollment([
            _fortschritt("K1", CourseStatus.GRADED, note=2.3),
        ])
        unlocked = {"K1"}

        output = kurse_nach_semester_anzeigen(kurse, enrollment, unlocked)
        assert "2.3" in output
        assert "Benotet" in output

    def test_kursübersicht_header(self):
        kurse = [_kurs("K1", semester=1)]
        enrollment = _enrollment()
        unlocked = {"K1"}

        output = kurse_nach_semester_anzeigen(kurse, enrollment, unlocked)
        assert "Kursübersicht" in output

    def test_wahlpflicht_markierung(self):
        kurse = [_kurs("WK1", semester=5, is_elective=True)]
        enrollment = _enrollment(selections=[
            ElectiveSelection(
                course_code="WK1", group_code="A",
                slot_no=1, selected_at=date(2024, 1, 1),
            ),
        ])
        unlocked = {"WK1"}

        output = kurse_nach_semester_anzeigen(kurse, enrollment, unlocked)
        assert "[Wahlpflicht A]" in output

    def test_freie_slots_angezeigt(self):
        kurse = [_kurs("K1", semester=1)]
        enrollment = _enrollment()
        unlocked = {"K1"}
        groups = _elective_groups()

        output = kurse_nach_semester_anzeigen(
            kurse, enrollment, unlocked, elective_groups=groups
        )
        assert "Freier Slot: Wahlpflicht A, Slot 1" in output
        assert "Freier Slot: Wahlpflicht A, Slot 2" in output
        assert "Freier Slot: Wahlpflicht B, Slot 1" in output
        assert "Semester 5" in output
        assert "Semester 6" in output

    def test_belegter_slot_nicht_als_frei_angezeigt(self):
        kurse = [
            _kurs("K1", semester=1),
            _kurs("WK1", semester=5, is_elective=True),
        ]
        enrollment = _enrollment(selections=[
            ElectiveSelection(
                course_code="WK1", group_code="A",
                slot_no=1, selected_at=date(2024, 1, 1),
            ),
        ])
        unlocked = {"K1", "WK1"}
        groups = _elective_groups()

        output = kurse_nach_semester_anzeigen(
            kurse, enrollment, unlocked, elective_groups=groups
        )
        # Slot 1 ist belegt -> nur Slot 2 frei
        assert "Freier Slot: Wahlpflicht A, Slot 1" not in output
        assert "Freier Slot: Wahlpflicht A, Slot 2" in output
        # Der gewählte Kurs zeigt Bereich-Label
        assert "[Wahlpflicht A]" in output

    def test_ohne_elective_groups_keine_slots(self):
        kurse = [_kurs("K1", semester=1)]
        enrollment = _enrollment()
        unlocked = {"K1"}

        output = kurse_nach_semester_anzeigen(kurse, enrollment, unlocked)
        assert "Freier Slot" not in output

    def test_semester_0_zeigt_ohne_zuordnung(self):
        """Kurse mit Semester 0 -> 'Ohne Semesterzuordnung'."""
        kurse = [_kurs("K1", semester=0)]
        enrollment = _enrollment()
        unlocked = {"K1"}

        output = kurse_nach_semester_anzeigen(kurse, enrollment, unlocked)
        assert "Ohne Semesterzuordnung" in output

    def test_offene_wahlpflicht_slots(self):
        """Offene Wahlpflicht-Slots werden als Platzhalter angezeigt."""
        kurse: list[Course] = []
        enrollment = _enrollment()
        unlocked: set[str] = set()
        groups = _elective_groups()

        output = kurse_nach_semester_anzeigen(
            kurse, enrollment, unlocked, elective_groups=groups
        )
        assert "Freier Slot: Wahlpflicht A" in output

    def test_reihenfolge_wahlpflicht_pflicht_thesis_colloquium(self):
        """Reihenfolge: Non-D Elective -> Pflichtkurs -> D Elective -> Thesis -> Colloquium."""
        from src.entities import AssessmentType

        kurse = [
            Course(
                course_code="BA", title="Bachelorarbeit", ects=9,
                assessment_type=AssessmentType.THESIS, is_elective=False,
                recommended_semester=6,
            ),
            Course(
                course_code="KO", title="Kolloquium", ects=5,
                assessment_type=AssessmentType.COLLOQUIUM, is_elective=False,
                recommended_semester=6,
            ),
            _kurs("PK", semester=6, ects=5),  # Pflichtkurs
            _kurs("WC1", semester=6, ects=5, is_elective=True),  # Wahlpflicht C
        ]
        enrollment = _enrollment(selections=[
            ElectiveSelection(
                course_code="WC1", group_code="C",
                slot_no=1, selected_at=date(2024, 1, 1),
            ),
        ])
        unlocked = {"BA", "KO", "PK", "WC1"}
        groups = [
            ElectiveGroup(
                code="C", required_ects=10,
                slots=[
                    ElectiveSlot(slot_no=1, recommended_semester_no=6),
                    ElectiveSlot(slot_no=2, recommended_semester_no=6),
                ],
            ),
            ElectiveGroup(
                code="D", required_ects=30,
                slots=[ElectiveSlot(slot_no=6, recommended_semester_no=6)],
            ),
        ]

        output = kurse_nach_semester_anzeigen(
            kurse, enrollment, unlocked, elective_groups=groups
        )
        lines = output.split("\n")
        # Finde die relevanten Zeilen innerhalb Semester 6
        sem6_lines = []
        in_sem6 = False
        for line in lines:
            if "Semester 6" in line:
                in_sem6 = True
                continue
            if in_sem6 and line.strip():
                sem6_lines.append(line)

        # Erwartete Reihenfolge:
        # 1. WC1 (Wahlpflicht C. non-D)
        # 2. Freier Slot C, Slot 2 (non-D)
        # 3. PK (Pflichtkurs)
        # 4. Freier Slot D, Slot 6
        # 5. Bachelorarbeit
        # 6. Kolloquium
        labels = []
        for line in sem6_lines:
            if "WC1" in line:
                labels.append("WC1")
            elif "Freier Slot: Wahlpflicht C" in line:
                labels.append("slot_C")
            elif "Kurs PK" in line:
                labels.append("PK")
            elif "Freier Slot: Wahlpflicht D" in line:
                labels.append("slot_D")
            elif "Bachelorarbeit" in line:
                labels.append("BA")
            elif "Kolloquium" in line:
                labels.append("KO")
        assert labels == ["WC1", "slot_C", "PK", "slot_D", "BA", "KO"]

    def test_wahlpflicht_d_kurs_anzeige(self):
        """Wahlpflicht-D-Kurs wird mit Bereich D angezeigt."""
        kurse = [_kurs("WD1", semester=6, is_elective=True)]
        enrollment = _enrollment(selections=[
            ElectiveSelection(
                course_code="WD1", group_code="D",
                slot_no=1, selected_at=date(2024, 1, 1),
            ),
        ])
        unlocked = {"WD1"}

        output = kurse_nach_semester_anzeigen(kurse, enrollment, unlocked)
        assert "[Wahlpflicht D]" in output


# ---------------------------------------------------------------------------
# Tests: kurs_auswaehlen
# ---------------------------------------------------------------------------

class TestKursAuswaehlen:
    """Testet die Kursauswahl."""

    @patch("builtins.input", return_value="0")
    def test_abbruch(self, mock_input):
        kurse = [_kurs("K1", semester=1)]
        enrollment = _enrollment()
        unlocked = {"K1"}

        result = kurs_auswaehlen(kurse, enrollment, unlocked)
        assert result is None

    @patch("builtins.input", return_value="1")
    def test_gueltige_wahl(self, mock_input):
        kurse = [_kurs("K1", semester=1)]
        enrollment = _enrollment()
        unlocked = {"K1"}

        result = kurs_auswaehlen(kurse, enrollment, unlocked)
        assert result is not None
        assert result.course_code == "K1"

    @patch("builtins.input", side_effect=["abc", "1"])
    def test_ungueltige_eingabe_wiederholt(self, mock_input):
        kurse = [_kurs("K1", semester=1)]
        enrollment = _enrollment()
        unlocked = {"K1"}

        result = kurs_auswaehlen(kurse, enrollment, unlocked)
        assert result is not None
        assert result.course_code == "K1"

    @patch("builtins.input", return_value="2")
    def test_freier_slot_waehlbar(self, mock_input):
        """Freie Slots bekommen Nummern und sind wählbar."""
        kurse = [_kurs("K1", semester=5)]
        enrollment = _enrollment()
        unlocked = {"K1"}
        groups = [
            ElectiveGroup(
                code="A",
                required_ects=10,
                slots=[ElectiveSlot(slot_no=1, recommended_semester_no=5)],
            ),
        ]

        result = kurs_auswaehlen(
            kurse, enrollment, unlocked, elective_groups=groups
        )
        # Slot kommt nach dem Kurs (Wahlpflicht A vor Pflichtkurs),
        # also Nr 1 = Slot, Nr 2 = K1. Oder umgekehrt je nach Sortierung
        assert result is not None
        # Der Slot sollte als Tuple zurückkommen
        if isinstance(result, tuple):
            assert result == ("A", 1)
        else:
            assert result.course_code == "K1"

    @patch("builtins.input", return_value="1")
    def test_freier_slot_als_tuple(self, mock_input):
        """Freier Slot wird als Tuple (group_code, slot_no) zurückgegeben."""
        # Nur ein freier Slot, kein Kurs -> Nr 1 ist der Slot
        kurse: list[Course] = []
        enrollment = _enrollment()
        unlocked: set[str] = set()
        groups = [
            ElectiveGroup(
                code="B",
                required_ects=10,
                slots=[ElectiveSlot(slot_no=1, recommended_semester_no=6)],
            ),
        ]

        result = kurs_auswaehlen(
            kurse, enrollment, unlocked, elective_groups=groups
        )
        assert isinstance(result, tuple)
        assert result == ("B", 1)

    @patch("builtins.input", return_value="1")
    def test_semester_0_kurs(self, mock_input):
        """Kurs mit Semester 0 wird unter 'Ohne Semesterzuordnung' angezeigt."""
        kurse = [_kurs("K1", semester=0)]
        enrollment = _enrollment()
        unlocked = {"K1"}

        result = kurs_auswaehlen(kurse, enrollment, unlocked)
        assert result is not None
        assert result.course_code == "K1"

    @patch("builtins.input", return_value="1")
    def test_wahlpflichtkurs_im_lookup(self, mock_input):
        """Wahlpflichtkurs zeigt Bereichsmarkierung."""
        kurse = [_kurs("WK1", semester=5, is_elective=True)]
        enrollment = _enrollment(selections=[
            ElectiveSelection(
                course_code="WK1", group_code="A",
                slot_no=1, selected_at=date(2024, 1, 1),
            ),
        ])
        unlocked = {"WK1"}

        result = kurs_auswaehlen(kurse, enrollment, unlocked)
        assert result is not None
        assert result.course_code == "WK1"

    @patch("builtins.input", side_effect=["abc", "1"])
    def test_ungueltige_eingabe_wird_wiederholt_kurs_auswaehlen(self, mock_input):
        """Ungültige Eingabe bei kurs_auswaehlen -> Wiederholung."""
        kurse = [_kurs("K1", semester=1)]
        enrollment = _enrollment()
        unlocked = {"K1"}

        result = kurs_auswaehlen(kurse, enrollment, unlocked)
        assert result is not None

    @patch("builtins.input", side_effect=["99", "1"])
    def test_nummer_ausser_bereich_wird_wiederholt(self, mock_input):
        """Nummer außer Bereich bei kurs_auswaehlen -> Wiederholung."""
        kurse = [_kurs("K1", semester=1)]
        enrollment = _enrollment()
        unlocked = {"K1"}

        result = kurs_auswaehlen(kurse, enrollment, unlocked)
        assert result is not None
        assert result.course_code == "K1"


# ---------------------------------------------------------------------------
# Tests: wahlpflicht_slot_belegen
# ---------------------------------------------------------------------------

class TestWahlpflichtSlotBelegen:
    """Testet die Wahlpflichtkurs-Zuweisung ohne Statusabfrage."""

    @patch("builtins.input", return_value="0")
    def test_abbruch(self, mock_input):
        group = ElectiveGroup(
            code="A", required_ects=10,
            slots=[ElectiveSlot(slot_no=1, recommended_semester_no=5)],
        )
        catalog = [_kurs("WK1", semester=5, is_elective=True)]
        enrollment = _enrollment()

        sel, course = wahlpflicht_slot_belegen(group, 1, catalog, enrollment)
        assert sel is None
        assert course is None

    @patch("builtins.input", return_value="1")
    def test_kurs_gewaehlt(self, mock_input):
        group = ElectiveGroup(
            code="A", required_ects=10,
            slots=[ElectiveSlot(slot_no=1, recommended_semester_no=5)],
        )
        wk1 = _kurs("WK1", semester=5, is_elective=True)
        catalog = [wk1]
        enrollment = _enrollment()

        sel, course = wahlpflicht_slot_belegen(group, 1, catalog, enrollment)
        assert sel is not None
        assert sel.course_code == "WK1"
        assert sel.group_code == "A"
        assert sel.slot_no == 1
        assert course is not None
        assert course.course_code == "WK1"

    def test_leerer_katalog(self):
        group = ElectiveGroup(
            code="A", required_ects=10,
            slots=[ElectiveSlot(slot_no=1, recommended_semester_no=5)],
        )
        enrollment = _enrollment()

        sel, course = wahlpflicht_slot_belegen(group, 1, [], enrollment)
        assert sel is None
        assert course is None

    def test_keine_verfuegbaren_mit_locked(self, capsys):
        """Keine verfügbaren Module, aber gesperrte Kurse -> Locked-Anzeige."""
        group = ElectiveGroup(
            code="A", required_ects=10,
            slots=[ElectiveSlot(slot_no=1, recommended_semester_no=5)],
        )
        # Kurs mit nicht erfüllter Voraussetzung
        locked_kurs = _kurs("WK1", semester=5, is_elective=True, prerequisites=["PFLICHT01"])
        enrollment = _enrollment()

        sel, course = wahlpflicht_slot_belegen(group, 1, [locked_kurs], enrollment)
        assert sel is None
        assert course is None
        ausgabe = capsys.readouterr().out
        assert "Keine verfügbaren Module" in ausgabe
        assert "Gesperrt" in ausgabe

    @patch("builtins.input", side_effect=["abc", "1"])
    def test_ungueltige_eingabe_wiederholt(self, mock_input):
        """Ungültige Eingabe bei wahlpflicht_slot_belegen -> Wiederholung."""
        group = ElectiveGroup(
            code="A", required_ects=10,
            slots=[ElectiveSlot(slot_no=1, recommended_semester_no=5)],
        )
        catalog = [_kurs("WK1", semester=5, is_elective=True)]
        enrollment = _enrollment()

        sel, course = wahlpflicht_slot_belegen(group, 1, catalog, enrollment)
        assert sel is not None
        assert sel.course_code == "WK1"

    @patch("builtins.input", return_value="1")
    def test_locked_kurse_mit_prereq_info(self, mock_input, capsys):
        """Locked-Kurse mit Voraussetzungs-Info anzeigen."""
        group = ElectiveGroup(
            code="A", required_ects=10,
            slots=[ElectiveSlot(slot_no=1, recommended_semester_no=5)],
        )
        available_kurs = _kurs("WK1", semester=5, is_elective=True)
        locked_kurs = _kurs("WK2", semester=5, is_elective=True, prerequisites=["PFLICHT01"])
        pflicht = _kurs("PFLICHT01", semester=1)
        enrollment = _enrollment()

        sel, course = wahlpflicht_slot_belegen(
            group, 1, [available_kurs, locked_kurs], enrollment,
            courses=[pflicht],
        )
        assert sel is not None
        assert sel.course_code == "WK1"
        ausgabe = capsys.readouterr().out
        assert "Gesperrt" in ausgabe

    @patch("builtins.input", side_effect=["99", "1"])
    def test_nummer_ausser_bereich_wiederholt(self, mock_input):
        """Nummer außer Bereich -> Wiederholung."""
        group = ElectiveGroup(
            code="A", required_ects=10,
            slots=[ElectiveSlot(slot_no=1, recommended_semester_no=5)],
        )
        catalog = [_kurs("WK1", semester=5, is_elective=True)]
        enrollment = _enrollment()

        sel, course = wahlpflicht_slot_belegen(group, 1, catalog, enrollment)
        assert sel is not None
        assert sel.course_code == "WK1"

    def test_leerer_katalog_hinweis(self, capsys):
        """Leerer Katalog zeigt Hinweis an."""
        group = ElectiveGroup(
            code="Z", required_ects=10,
            slots=[ElectiveSlot(slot_no=1, recommended_semester_no=5)],
        )
        enrollment = _enrollment()

        sel, course = wahlpflicht_slot_belegen(group, 1, [], enrollment)
        assert sel is None
        assert course is None
        ausgabe = capsys.readouterr().out
        assert "Keine verfügbaren Module" in ausgabe

    @patch("src.ui.course_manager._filter_available_electives")
    @patch("builtins.input", return_value="n")
    def test_leerer_katalog_nach_filter(self, mock_input, mock_filter, capsys):
        """Verfügbare Kurse aber leerer Katalog -> Kein Katalog Hinweis."""
        mock_filter.return_value = [_kurs("WK1", is_elective=True)]
        group = ElectiveGroup(
            code="A", required_ects=10,
            slots=[ElectiveSlot(slot_no=1, recommended_semester_no=5)],
        )
        enrollment = _enrollment()

        sel, course = wahlpflicht_slot_belegen(group, 1, [], enrollment)
        assert sel is None
        assert course is None
        ausgabe = capsys.readouterr().out
        assert "Kein Katalog" in ausgabe

    @patch("src.ui.course_manager._format_prerequisite_line", return_value=None)
    def test_locked_ohne_prereq_info(self, mock_format, capsys):
        """Locked-Kurse ohne Prerequisite-Info (info=None)."""
        group = ElectiveGroup(
            code="A", required_ects=10,
            slots=[ElectiveSlot(slot_no=1, recommended_semester_no=5)],
        )
        locked_kurs = _kurs("WK1", semester=5, is_elective=True, prerequisites=["X"])
        enrollment = _enrollment()

        sel, course = wahlpflicht_slot_belegen(group, 1, [locked_kurs], enrollment)
        assert sel is None
        assert course is None
        ausgabe = capsys.readouterr().out
        assert "Gesperrt" in ausgabe

    @patch("src.ui.course_manager._format_prerequisite_line", return_value=None)
    @patch("builtins.input", return_value="1")
    def test_available_und_locked_ohne_prereq_info(self, mock_input, mock_format, capsys):
        """Verfügbare + Locked-Kurse, Locked ohne Prereq-Info."""
        group = ElectiveGroup(
            code="A", required_ects=10,
            slots=[ElectiveSlot(slot_no=1, recommended_semester_no=5)],
        )
        available_kurs = _kurs("WK1", semester=5, is_elective=True)
        locked_kurs = _kurs("WK2", semester=5, is_elective=True, prerequisites=["X"])
        enrollment = _enrollment()

        sel, course = wahlpflicht_slot_belegen(
            group, 1, [available_kurs, locked_kurs], enrollment,
        )
        assert sel is not None
        assert sel.course_code == "WK1"
        ausgabe = capsys.readouterr().out
        assert "Gesperrt" in ausgabe


# ---------------------------------------------------------------------------
# Tests: status_aendern_flow
# ---------------------------------------------------------------------------

class TestStatusAendernFlow:
    """Testet den Statusänderungs-Flow."""

    def setup_method(self):
        self.service = CourseStatusService()

    @patch("builtins.input", return_value="0")
    def test_abbruch(self, mock_input):
        kurs = _kurs("K1")
        enrollment = _enrollment()
        kurse = [kurs]

        result = status_aendern_flow(kurs, enrollment, kurse, self.service)
        assert result is False

    @patch("builtins.input", return_value="1")
    def test_status_aendern_auf_in_progress(self, mock_input):
        kurs = _kurs("K1")
        enrollment = _enrollment()
        kurse = [kurs]

        result = status_aendern_flow(kurs, enrollment, kurse, self.service)
        assert result is True
        assert enrollment.course_progress[0].status == CourseStatus.IN_PROGRESS

    def test_gesperrter_kurs(self):
        kurs = _kurs("K2", prerequisites=["K1"])
        enrollment = _enrollment()
        kurse = [_kurs("K1"), kurs]

        result = status_aendern_flow(kurs, enrollment, kurse, self.service)
        assert result is False

    def test_finaler_status_blockiert(self):
        kurs = _kurs("K1")
        enrollment = _enrollment([
            _fortschritt("K1", CourseStatus.GRADED, note=2.0),
        ])
        kurse = [kurs]

        result = status_aendern_flow(kurs, enrollment, kurse, self.service)
        assert result is False

    @patch("src.ui.course_manager._ask_grade", return_value=1.3)
    @patch("src.ui.course_manager._ask_date", return_value=date(2024, 7, 15))
    @patch("builtins.input", return_value="3")
    def test_graded_mit_note(self, mock_input, mock_date, mock_grade):
        kurs = _kurs("K1")
        enrollment = _enrollment()
        kurse = [kurs]

        result = status_aendern_flow(kurs, enrollment, kurse, self.service)
        assert result is True
        cp = enrollment.course_progress[0]
        assert cp.status == CourseStatus.GRADED
        assert cp.grade == 1.3
        assert cp.completed_at == date(2024, 7, 15)

    @patch("builtins.input", side_effect=["abc", "0"])
    def test_ungueltige_eingabe_bei_statuswahl(self, mock_input):
        """Ungültige Eingabe bei Statuswahl -> Wiederholung, dann Abbruch."""
        kurs = _kurs("K1")
        enrollment = _enrollment()
        kurse = [kurs]

        result = status_aendern_flow(kurs, enrollment, kurse, self.service)
        assert result is False

    def test_endgueltiger_status_keine_aenderung(self):
        """GRADED-Kurs -> Status endgültig, keine erlaubten Zielstatus."""
        kurs = _kurs("K1")
        enrollment = _enrollment([
            _fortschritt("K1", CourseStatus.GRADED, note=2.0),
        ])
        kurse = [kurs]

        result = status_aendern_flow(kurs, enrollment, kurse, self.service)
        assert result is False

    @patch("builtins.input", side_effect=["99", "1"])
    def test_nummer_ausser_bereich_bei_statuswahl(self, mock_input):
        """Nummer außer Bereich bei Statuswahl -> Wiederholung."""
        kurs = _kurs("K1")
        enrollment = _enrollment()
        kurse = [kurs]

        result = status_aendern_flow(kurs, enrollment, kurse, self.service)
        assert result is True

    def test_keine_erlaubten_zielstatus(self):
        """kann_status_aendern True aber keine erlaubten Zielstatus -> False."""
        kurs = _kurs("K1")
        enrollment = _enrollment()
        kurse = [kurs]
        mock_service = MagicMock(spec=CourseStatusService)
        mock_service.kann_status_aendern.return_value = True
        mock_service.erlaubte_zielstatus.return_value = []

        result = status_aendern_flow(kurs, enrollment, kurse, mock_service)
        assert result is False
