"""Tests: CliApp. Kommandozeilen-Anwendung."""

import pytest
from datetime import date
from unittest.mock import MagicMock, patch, PropertyMock

from src.entities import (
    Assessment, AssessmentType, Course, CourseProgress, CourseStatus,
    DegreeProgram, ElectiveGroup, Enrollment, Student,
)
from src.entities.elective_slot import ElectiveSlot
from src.entities.elective_selection import ElectiveSelection
from src.dto import CourseDeadline, DashboardSnapshot, StatusIndicator
from src.persistence import JsonStorage
from src.services import CourseStatusService, DashboardService
from src.ui.cli_app import CliApp
from src.ui.dashboard_renderer import DashboardRenderer


# ---------------------------------------------------------------------------
# Hilfsfunktionen
# ---------------------------------------------------------------------------

def _kurs(code: str = "K01", ects: int = 5, semester: int = 1) -> Course:
    return Course(
        course_code=code,
        title=f"Kurs {code}",
        ects=ects,
        assessment_type=AssessmentType.EXAM,
        is_elective=False,
        recommended_semester=semester,
    )


def _enrollment(
    progress: list[CourseProgress] | None = None,
) -> Enrollment:
    return Enrollment(
        start_date=date(2024, 1, 1),
        degree_program=DegreeProgram("Test B.Sc.", 180, 6),
        course_progress=progress or [],
    )


def _snapshot() -> DashboardSnapshot:
    return DashboardSnapshot(
        avg_grade=0.0,
        grade_status=StatusIndicator.NONE,
        ects_remaining=180,
        days_remaining=900,
        actual_ects_last_90_days=0,
        required_ects_last_90_days=0.0,
        risk_status=StatusIndicator.NONE,
        next_deadline=None,
        months_remaining=30.0,
        ects_per_month=6.0,
        days_per_5_ects=25.0,
        plan_status=StatusIndicator.GREEN,
        target_grade=2.5,
        graded_courses=0,
        total_courses=0,
    )


def _mock_storage(
    user_exists: bool = True,
    courses: list[Course] | None = None,
    student: Student | None = None,
    elective_groups: list[ElectiveGroup] | None = None,
    elective_catalogs: dict | None = None,
) -> MagicMock:
    """Erstellt einen Mock für JsonStorage."""
    storage = MagicMock(spec=JsonStorage)
    storage.user_data_exists.return_value = user_exists
    enrollment = _enrollment()
    storage.load.return_value = enrollment

    type(storage).courses = PropertyMock(return_value=courses or [_kurs()])
    type(storage).student = PropertyMock(
        return_value=student or Student("12345", "Max", "max@test.de", 2.5)
    )
    type(storage).elective_groups = PropertyMock(
        return_value=elective_groups or []
    )
    type(storage).elective_catalogs = PropertyMock(
        return_value=elective_catalogs or {}
    )
    return storage


def _mock_dashboard_service() -> MagicMock:
    """Erstellt einen Mock für DashboardService."""
    service = MagicMock(spec=DashboardService)
    service.build_snapshot.return_value = _snapshot()
    return service


def _mock_renderer() -> MagicMock:
    """Erstellt einen Mock für DashboardRenderer."""
    renderer = MagicMock(spec=DashboardRenderer)
    renderer.render.return_value = "DASHBOARD-AUSGABE"
    renderer.render_deadlines.return_value = "FRISTEN-AUSGABE"
    return renderer


# ---------------------------------------------------------------------------
# Tests: __init__
# ---------------------------------------------------------------------------

class TestCliAppInit:
    """Initialisierung der CliApp."""

    def test_defaults_werden_erstellt(self):
        """Ohne Argumente werden Default-Services erstellt."""
        app = CliApp()
        assert app._storage is not None
        assert app._dashboard_service is not None
        assert app._renderer is not None
        assert app._course_status_service is not None
        assert app._data_path == "data"

    def test_injizierte_werte_uebernommen(self):
        """Injizierte Services werden übernommen."""
        storage = MagicMock()
        dashboard = MagicMock()
        renderer = MagicMock()
        css = MagicMock()

        app = CliApp(
            storage=storage,
            dashboard_service=dashboard,
            renderer=renderer,
            course_status_service=css,
            data_path="custom",
        )
        assert app._storage is storage
        assert app._dashboard_service is dashboard
        assert app._renderer is renderer
        assert app._course_status_service is css
        assert app._data_path == "custom"


# ---------------------------------------------------------------------------
# Tests: run() mit Onboarding-Pfad
# ---------------------------------------------------------------------------

class TestRunOnboarding:
    """run() mit Onboarding (user_data_exists=False)."""

    @patch("src.ui.cli_app.run_onboarding")
    @patch("builtins.input", return_value="0")
    def test_onboarding_pfad(self, mock_input, mock_onboarding):
        """Ohne Nutzerdaten -> Onboarding wird aufgerufen."""
        storage = _mock_storage(user_exists=False)
        dashboard = _mock_dashboard_service()
        renderer = _mock_renderer()

        student = Student("12345", "Max", "max@test.de", 2.5)
        enrollment = _enrollment()
        mock_onboarding.return_value = (student, enrollment)

        app = CliApp(
            storage=storage,
            dashboard_service=dashboard,
            renderer=renderer,
            data_path="data",
        )
        app.run()

        mock_onboarding.assert_called_once()
        storage.save_student.assert_called_once()
        storage.save.assert_called_once()


# ---------------------------------------------------------------------------
# Tests: run() mit existierenden Nutzerdaten
# ---------------------------------------------------------------------------

class TestRunExistierend:
    """run() mit vorhandenen Nutzerdaten."""

    @patch("builtins.input", return_value="0")
    def test_existierender_nutzer(self, mock_input):
        """Mit Nutzerdaten -> load() + Dashboard + Menü."""
        storage = _mock_storage(user_exists=True)
        dashboard = _mock_dashboard_service()
        renderer = _mock_renderer()

        app = CliApp(
            storage=storage,
            dashboard_service=dashboard,
            renderer=renderer,
            data_path="data",
        )
        app.run()

        storage.load.assert_called_once()
        dashboard.build_snapshot.assert_called_once()
        renderer.render.assert_called_once()


# ---------------------------------------------------------------------------
# Tests: run() mit Menüoptionen
# ---------------------------------------------------------------------------

class TestRunMenueOptionen:
    """Einzelne Menüoptionen durchspielen."""

    @patch("src.ui.cli_app.kurse_nach_semester_anzeigen", return_value="KURSE")
    @patch("builtins.input", side_effect=["1", "0"])
    def test_option_1_kurse_anzeigen(self, mock_input, mock_kurse):
        """Option 1 -> Kurse nach Semester anzeigen."""
        storage = _mock_storage()
        dashboard = _mock_dashboard_service()
        renderer = _mock_renderer()

        app = CliApp(
            storage=storage,
            dashboard_service=dashboard,
            renderer=renderer,
            data_path="data",
        )
        app.run()

        mock_kurse.assert_called_once()

    @patch("src.ui.cli_app.kurs_auswaehlen", return_value=None)
    @patch("builtins.input", side_effect=["2", "0"])
    def test_option_2_kursstatus_aendern_abbruch(self, mock_input, mock_auswahl):
        """Option 2, Abbruch -> keine Änderung."""
        storage = _mock_storage()
        dashboard = _mock_dashboard_service()
        renderer = _mock_renderer()

        app = CliApp(
            storage=storage,
            dashboard_service=dashboard,
            renderer=renderer,
            data_path="data",
        )
        app.run()

        mock_auswahl.assert_called_once()

    @patch("builtins.input", side_effect=["3", "0"])
    def test_option_3_dashboard_anzeigen(self, mock_input):
        """Option 3 -> Dashboard erneut anzeigen."""
        storage = _mock_storage()
        dashboard = _mock_dashboard_service()
        renderer = _mock_renderer()

        app = CliApp(
            storage=storage,
            dashboard_service=dashboard,
            renderer=renderer,
            data_path="data",
        )
        app.run()

        # Dashboard wird 2x aufgerufen: initial + Option 3
        assert dashboard.build_snapshot.call_count == 2

    @patch("builtins.input", side_effect=["4", "0"])
    def test_option_4_fristen_anzeigen(self, mock_input):
        """Option 4 -> Fristen anzeigen."""
        storage = _mock_storage()
        dashboard = _mock_dashboard_service()
        renderer = _mock_renderer()

        app = CliApp(
            storage=storage,
            dashboard_service=dashboard,
            renderer=renderer,
            data_path="data",
        )
        app.run()

        renderer.render_deadlines.assert_called_once()


# ---------------------------------------------------------------------------
# Tests: _zeige_hauptmenue
# ---------------------------------------------------------------------------

class TestZeigeHauptmenue:
    """Hauptmenü-Interaktion."""

    @patch("builtins.input", return_value="1")
    def test_gueltige_eingabe(self, mock_input):
        app = CliApp()
        result = app._zeige_hauptmenue()
        assert result == "1"

    @patch("builtins.input", side_effect=["abc", "9", "0"])
    def test_ungueltige_eingabe_wiederholt(self, mock_input):
        app = CliApp()
        result = app._zeige_hauptmenue()
        assert result == "0"
        assert mock_input.call_count == 3


# ---------------------------------------------------------------------------
# Tests: _zeige_dashboard
# ---------------------------------------------------------------------------

class TestZeigeDashboard:
    """Dashboard anzeigen."""

    def test_snapshot_gebaut_und_gerendert(self, capsys):
        dashboard = _mock_dashboard_service()
        renderer = _mock_renderer()
        app = CliApp(dashboard_service=dashboard, renderer=renderer)

        enrollment = _enrollment()
        courses = [_kurs()]
        app._zeige_dashboard(enrollment, 2.5, courses)

        dashboard.build_snapshot.assert_called_once()
        renderer.render.assert_called_once()
        ausgabe = capsys.readouterr().out
        assert "DASHBOARD-AUSGABE" in ausgabe


# ---------------------------------------------------------------------------
# Tests: _zeige_fristen
# ---------------------------------------------------------------------------

class TestZeigeFristen:
    """Fristen anzeigen."""

    def test_snapshot_und_render_deadlines(self, capsys):
        dashboard = _mock_dashboard_service()
        renderer = _mock_renderer()
        app = CliApp(dashboard_service=dashboard, renderer=renderer)

        enrollment = _enrollment()
        courses = [_kurs()]
        app._zeige_fristen(enrollment, 2.5, courses)

        dashboard.build_snapshot.assert_called_once()
        renderer.render_deadlines.assert_called_once()
        ausgabe = capsys.readouterr().out
        assert "FRISTEN-AUSGABE" in ausgabe


# ---------------------------------------------------------------------------
# Tests: _kurse_anzeigen
# ---------------------------------------------------------------------------

class TestKurseAnzeigen:
    """Kursübersicht anzeigen."""

    @patch("src.ui.cli_app.kurse_nach_semester_anzeigen", return_value="KURSE")
    def test_prerequisite_und_anzeige(self, mock_kurse, capsys):
        storage = _mock_storage()
        app = CliApp(storage=storage)

        enrollment = _enrollment()
        courses = [_kurs()]
        app._kurse_anzeigen(courses, enrollment)

        mock_kurse.assert_called_once()
        ausgabe = capsys.readouterr().out
        assert "KURSE" in ausgabe


# ---------------------------------------------------------------------------
# Tests: _kursstatus_aendern
# ---------------------------------------------------------------------------

class TestKursstatusAendern:
    """Kursstatus ändern. Verschiedene Pfade."""

    @patch("src.ui.cli_app.kurs_auswaehlen", return_value=None)
    def test_abgebrochen(self, mock_auswahl):
        """Auswahl None -> abgebrochen."""
        storage = _mock_storage()
        app = CliApp(storage=storage)

        enrollment = _enrollment()
        courses = [_kurs()]
        result = app._kursstatus_aendern(courses, enrollment)
        assert result is False

    @patch("src.ui.cli_app.status_aendern_flow", return_value=True)
    @patch("src.ui.cli_app.kurs_auswaehlen")
    def test_normaler_kurs(self, mock_auswahl, mock_flow):
        """Normaler Kurs gewählt -> status_aendern_flow wird aufgerufen."""
        kurs = _kurs()
        mock_auswahl.return_value = kurs

        storage = _mock_storage()
        app = CliApp(storage=storage)

        enrollment = _enrollment()
        courses = [kurs]
        result = app._kursstatus_aendern(courses, enrollment)
        assert result is True
        mock_flow.assert_called_once()

    @patch("src.ui.cli_app.wahlpflicht_slot_belegen", return_value=(None, None))
    @patch("src.ui.cli_app.kurs_auswaehlen", return_value=("A", 1))
    def test_freier_slot_abgebrochen(self, mock_auswahl, mock_belegen):
        """Freier Slot gewählt, aber Belegung abgebrochen."""
        groups = [
            ElectiveGroup(
                code="A", required_ects=10,
                slots=[ElectiveSlot(slot_no=1, recommended_semester_no=5)],
            ),
        ]
        storage = _mock_storage(elective_groups=groups)

        app = CliApp(storage=storage)

        enrollment = _enrollment()
        courses = [_kurs()]
        result = app._kursstatus_aendern(courses, enrollment)
        assert result is False

    @patch("src.ui.cli_app.status_aendern_flow", return_value=True)
    @patch("src.ui.cli_app.wahlpflicht_slot_belegen")
    @patch("src.ui.cli_app.kurs_auswaehlen", return_value=("A", 1))
    def test_freier_slot_belegt(self, mock_auswahl, mock_belegen, mock_flow):
        """Freier Slot gewählt und belegt -> status_aendern_flow."""
        wk = _kurs("WK01")
        selection = ElectiveSelection(
            course_code="WK01", group_code="A",
            slot_no=1, selected_at=date(2024, 1, 1),
        )
        mock_belegen.return_value = (selection, wk)

        groups = [
            ElectiveGroup(
                code="A", required_ects=10,
                slots=[ElectiveSlot(slot_no=1, recommended_semester_no=5)],
            ),
        ]
        storage = _mock_storage(elective_groups=groups)

        app = CliApp(storage=storage)

        enrollment = _enrollment()
        courses = [_kurs()]
        result = app._kursstatus_aendern(courses, enrollment)
        assert result is True
        storage.save.assert_called_once()
        mock_flow.assert_called_once()


# ---------------------------------------------------------------------------
# Tests: run() mit Statusänderung und Speichern
# ---------------------------------------------------------------------------

class TestRunMitStatusAenderung:
    """run() mit erfolgreicher Statusänderung -> save wird aufgerufen."""

    @patch("src.ui.cli_app.status_aendern_flow", return_value=True)
    @patch("src.ui.cli_app.kurs_auswaehlen")
    @patch("builtins.input", side_effect=["2", "0"])
    def test_aenderung_speichert(self, mock_input, mock_auswahl, mock_flow):
        """Erfolgreiche Statusänderung -> save() aufgerufen."""
        kurs = _kurs()
        mock_auswahl.return_value = kurs

        storage = _mock_storage()
        dashboard = _mock_dashboard_service()
        renderer = _mock_renderer()

        app = CliApp(
            storage=storage,
            dashboard_service=dashboard,
            renderer=renderer,
            data_path="data",
        )
        app.run()

        storage.save.assert_called()


# ---------------------------------------------------------------------------
# Tests: run() mit unbekannter Menü-Wahl
# ---------------------------------------------------------------------------

class TestRunUnbekannteMenueWahl:
    """Unbekannte Menüauswahl -> Schleife läuft weiter."""

    def test_unbekannte_wahl_ignoriert(self):
        """Wert der keiner Option entspricht -> Schleife wiederholt."""
        storage = _mock_storage()
        dashboard = _mock_dashboard_service()
        renderer = _mock_renderer()

        app = CliApp(
            storage=storage,
            dashboard_service=dashboard,
            renderer=renderer,
            data_path="data",
        )

        with patch.object(
            app, "_zeige_hauptmenue", side_effect=["x", "0"]
        ):
            app.run()
