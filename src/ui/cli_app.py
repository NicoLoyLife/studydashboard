"""UI: Kommandozeilen-Anwendung."""

from datetime import date

from ..persistence import JsonStorage
from ..services import CourseStatusService, DashboardService
from ..services.prerequisite_service import PrerequisiteService
from .course_manager import (
    kurs_auswaehlen,
    kurse_nach_semester_anzeigen,
    status_aendern_flow,
    wahlpflicht_slot_belegen,
)
from .dashboard_renderer import DashboardRenderer
from .onboarding import run_onboarding


class CliApp:
    """
    Einstieg der CLI: lädt Daten, baut Dashboard-Snapshot,
    gibt Ausgabe über den Renderer aus und bietet ein Hauptmenü.
    """

    def __init__(
        self,
        storage: JsonStorage | None = None,
        dashboard_service: DashboardService | None = None,
        renderer: DashboardRenderer | None = None,
        course_status_service: CourseStatusService | None = None,
        data_path: str = "data",
    ) -> None:
        self._storage = storage or JsonStorage()
        self._dashboard_service = dashboard_service or DashboardService()
        self._renderer = renderer or DashboardRenderer()
        self._course_status_service = course_status_service or CourseStatusService()
        self._data_path = data_path

    def run(self) -> None:
        """Startet die CLI: lädt Daten, zeigt Dashboard, öffnet Hauptmenü."""
        path = self._data_path

        # 1. Onboarding oder vorhandene Daten laden
        if not self._storage.user_data_exists(path):
            enrollment = self._storage.load(path)
            courses = self._storage.courses
            student, enrollment = run_onboarding(
                enrollment.degree_program,
                courses,
                elective_groups=self._storage.elective_groups,
                elective_catalogs=self._storage.elective_catalogs,
            )
            self._storage.save_student(path, student)
            self._storage.save(path, enrollment)
            courses = self._storage.courses
            grade_target = student.grade_target
        else:
            enrollment = self._storage.load(path)
            courses = self._storage.courses
            grade_target = self._storage.student.grade_target

        # 2. Dashboard initial anzeigen
        self._zeige_dashboard(enrollment, grade_target, courses)

        # 3. Hauptmenü-Schleife
        while True:
            wahl = self._zeige_hauptmenue()
            if wahl == "1":
                self._kurse_anzeigen(courses, enrollment)
            elif wahl == "2":
                geaendert = self._kursstatus_aendern(courses, enrollment)
                if geaendert:
                    self._storage.save(path, enrollment)
                    courses = self._storage.courses
            elif wahl == "3":
                self._zeige_dashboard(enrollment, grade_target, courses)
            elif wahl == "4":
                self._zeige_fristen(enrollment, grade_target, courses)
            elif wahl == "0":
                print("\n  Auf Wiedersehen!")
                break

    def _zeige_hauptmenue(self) -> str:
        """Zeigt das Hauptmenü und gibt die Nutzerwahl zurück."""
        print()
        print("=" * 40)
        print("  Hauptmenü")
        print("=" * 40)
        print("  [1] Kurse anzeigen")
        print("  [2] Kursstatus ändern")
        print("  [3] Dashboard anzeigen")
        print("  [4] Fristen anzeigen")
        print("  [0] Beenden")
        print()
        while True:
            value = input("  Auswahl: ").strip()
            if value in ("0", "1", "2", "3", "4"):
                return value
            print("  Bitte 0, 1, 2, 3 oder 4 eingeben.")

    def _zeige_dashboard(
        self,
        enrollment,
        grade_target: float,
        courses: list,
    ) -> None:
        """Baut und zeigt das Dashboard an."""
        today = date.today()
        snapshot = self._dashboard_service.build_snapshot(
            enrollment, grade_target, today, courses
        )
        output = self._renderer.render(snapshot)
        print(output)

    def _zeige_fristen(
        self,
        enrollment,
        grade_target: float,
        courses: list,
    ) -> None:
        """Baut den Snapshot und zeigt die Fristenliste an."""
        today = date.today()
        snapshot = self._dashboard_service.build_snapshot(
            enrollment, grade_target, today, courses
        )
        output = self._renderer.render_deadlines(snapshot.all_deadlines)
        print(output)

    def _kurse_anzeigen(self, courses: list, enrollment) -> None:
        """Zeigt die Kursübersicht nach Semester."""
        prereq = PrerequisiteService()
        unlocked = prereq.unlocked_codes(courses, enrollment)
        output = kurse_nach_semester_anzeigen(
            courses, enrollment, unlocked,
            elective_groups=self._storage.elective_groups,
        )
        print(output)

    def _kursstatus_aendern(self, courses: list, enrollment) -> bool:
        """Kurs oder freien Slot auswählen und Status ändern.

        Gibt True bei Änderung zurück.
        """
        prereq = PrerequisiteService()
        unlocked = prereq.unlocked_codes(courses, enrollment)
        auswahl = kurs_auswaehlen(
            courses, enrollment, unlocked,
            elective_groups=self._storage.elective_groups,
        )
        if auswahl is None:
            return False

        # Freier Slot gewählt -> erst Kurs zuweisen
        if isinstance(auswahl, tuple):
            group_code, slot_no = auswahl
            group = next(
                g for g in self._storage.elective_groups
                if g.code == group_code
            )
            catalog = self._storage.elective_catalogs.get(group_code, [])
            result = wahlpflicht_slot_belegen(
                group, slot_no, catalog, enrollment,
                courses=courses,
                elective_catalogs=self._storage.elective_catalogs,
            )
            if result[0] is None:
                return False
            selection, course = result
            enrollment.elective_selections.append(selection)
            # Speichern & Courses neu laden damit der Kurs im System ist
            self._storage.save(self._data_path, enrollment)
            courses = self._storage.courses
            # Jetzt Status ändern für den neuen Kurs
            return status_aendern_flow(
                course, enrollment, courses, self._course_status_service
            )

        # Bestehender Kurs gewählt -> normaler Flow
        return status_aendern_flow(
            auswahl, enrollment, courses, self._course_status_service
        )
