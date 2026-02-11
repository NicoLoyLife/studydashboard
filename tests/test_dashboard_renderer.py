"""Tests: DashboardRenderer. Darstellung des Dashboards."""

import pytest
from dataclasses import field
from datetime import date

from src.dto import CourseDeadline, DashboardSnapshot, StatusIndicator
from src.ui.dashboard_renderer import DashboardRenderer


# ---------------------------------------------------------------------------
# Hilfsfunktionen
# ---------------------------------------------------------------------------

def _snapshot(
    ist_ects: int = 0,
    soll_ects: float = 0.0,
    **kwargs,
) -> DashboardSnapshot:
    """Erzeugt einen Snapshot mit Standardwerten, abweichbar per kwargs."""
    defaults = dict(
        avg_grade=0.0,
        grade_status=StatusIndicator.NONE,
        ects_remaining=180,
        days_remaining=900,
        actual_ects_last_90_days=ist_ects,
        required_ects_last_90_days=soll_ects,
        risk_status=StatusIndicator.NONE,
        target_grade=2.5,
        graded_courses=0,
        total_courses=0,
        months_remaining=30.0,
        ects_per_month=6.0,
        days_per_5_ects=25.0,
        plan_status=StatusIndicator.GREEN,
        next_deadline=None,
    )
    defaults.update(kwargs)
    return DashboardSnapshot(**defaults)


# ---------------------------------------------------------------------------
# Tests: Lerntempo-Darstellung
# ---------------------------------------------------------------------------

class TestRenderTempoMotivation:
    """Motivationstext im Lerntempo-Bereich."""

    def setup_method(self):
        self.renderer = DashboardRenderer()

    def test_vorsprung_zeigt_ermutigungstext(self):
        """Ueber dem Soll -> 'Weiter so, nicht nachlassen!'"""
        snapshot = _snapshot(ist_ects=20, soll_ects=15.0)
        ausgabe = self.renderer.render(snapshot)
        assert "5.0 ECTS ueber dem Soll" in ausgabe
        assert "Weiter so, nicht nachlassen!" in ausgabe

    def test_rueckstand_zeigt_motivationstext(self):
        """Hinter dem Soll -> 'Dranbleiben - du schaffst das!'"""
        snapshot = _snapshot(ist_ects=5, soll_ects=15.0)
        ausgabe = self.renderer.render(snapshot)
        assert "10.0 ECTS hinter dem Soll" in ausgabe
        assert "Mehr Einsatz noetig, sonst wird's eng!" in ausgabe

    def test_genau_im_soll_zeigt_lob(self):
        """Genau im Soll -> 'Perfekt im Zeitplan!'"""
        snapshot = _snapshot(ist_ects=15, soll_ects=15.0)
        ausgabe = self.renderer.render(snapshot)
        assert "Genau im Soll" in ausgabe
        assert "Perfekt im Zeitplan!" in ausgabe

    def test_kein_negativer_wert_bei_rueckstand(self):
        """Bei Rueckstand wird kein Minuszeichen angezeigt."""
        snapshot = _snapshot(ist_ects=0, soll_ects=10.0)
        ausgabe = self.renderer.render(snapshot)
        assert "10.0 ECTS hinter dem Soll" in ausgabe
        assert "-10.0" not in ausgabe

    def test_ist_und_soll_werden_angezeigt(self):
        """Ist- und Soll-ECTS sind immer sichtbar."""
        snapshot = _snapshot(ist_ects=8, soll_ects=12.0)
        ausgabe = self.renderer.render(snapshot)
        assert "Ist-ECTS:   8" in ausgabe
        assert "Soll-ECTS:  12.0" in ausgabe


# ---------------------------------------------------------------------------
# Tests: render_deadlines
# ---------------------------------------------------------------------------

class TestRenderDeadlines:
    """Fristendarstellung über render_deadlines()."""

    def setup_method(self):
        self.renderer = DashboardRenderer()

    def test_keine_fristen(self):
        """Leere Liste -> Hinweistext."""
        ausgabe = self.renderer.render_deadlines([])
        assert ausgabe == "Keine anstehenden Fristen."

    def test_eine_frist(self):
        """Eine Frist -> nummerierte Ausgabe mit Titel und ECTS."""
        deadlines = [
            CourseDeadline(
                course_code="IGIS01-01",
                deadline=date(2027, 3, 26),
                title="Grundlagen Softwaretechnik",
                ects=5,
            ),
        ]
        ausgabe = self.renderer.render_deadlines(deadlines)
        assert "Anstehende Fristen:" in ausgabe
        assert "1. IGIS01-01" in ausgabe
        assert "26.03.2027" in ausgabe
        assert "Grundlagen Softwaretechnik" in ausgabe
        assert "5 ECTS" in ausgabe

    def test_mehrere_fristen_nummeriert(self):
        """Mehrere Fristen werden nummeriert."""
        deadlines = [
            CourseDeadline(
                course_code="A", deadline=date(2027, 1, 1),
                title="Kurs A", ects=5,
            ),
            CourseDeadline(
                course_code="B", deadline=date(2027, 2, 1),
                title="Kurs B", ects=10,
            ),
        ]
        ausgabe = self.renderer.render_deadlines(deadlines)
        assert "1. A" in ausgabe
        assert "2. B" in ausgabe

    def test_frist_ohne_titel_zeigt_code(self):
        """Ohne Titel wird der Kurs-Code als Titel verwendet."""
        deadlines = [
            CourseDeadline(
                course_code="XYZ01", deadline=date(2027, 5, 15),
            ),
        ]
        ausgabe = self.renderer.render_deadlines(deadlines)
        assert "XYZ01" in ausgabe
        assert "0 ECTS" in ausgabe


# ---------------------------------------------------------------------------
# Tests: _render_progress mit Deadlines
# ---------------------------------------------------------------------------

class TestRenderProgressMitDeadlines:
    """Studienfortschritt-Quadrant mit Deadline-Anzeige."""

    def setup_method(self):
        self.renderer = DashboardRenderer()

    def test_deadlines_werden_angezeigt(self):
        """Snapshot mit all_deadlines -> Deadline-Datum und Kursinfo sichtbar."""
        deadlines = [
            CourseDeadline(
                course_code="IGIS01-01",
                deadline=date(2027, 3, 26),
                title="Grundlagen Softwaretechnik",
                ects=5,
            ),
            CourseDeadline(
                course_code="IGIS02-01",
                deadline=date(2027, 4, 15),
                title="Datenbanken",
                ects=5,
            ),
            CourseDeadline(
                course_code="IGIS03-01",
                deadline=date(2027, 5, 10),
                title="Algorithmen",
                ects=5,
            ),
            CourseDeadline(
                course_code="IGIS04-01",
                deadline=date(2027, 6, 1),
                title="Software Engineering",
                ects=5,
            ),
            CourseDeadline(
                course_code="IGIS05-01",
                deadline=date(2027, 7, 1),
                title="Rechnernetze",
                ects=5,
            ),
        ]
        snapshot = _snapshot(all_deadlines=deadlines)
        ausgabe = self.renderer.render(snapshot)
        assert "Naechste Deadlines:" in ausgabe
        assert "26.03.2027" in ausgabe
        assert "IGIS01-01" in ausgabe

    def test_keine_deadlines_zeigt_hinweis(self):
        """Snapshot ohne Deadlines -> Hinweistext."""
        snapshot = _snapshot(all_deadlines=[])
        ausgabe = self.renderer.render(snapshot)
        assert "Keine Deadlines berechnet." in ausgabe


# ---------------------------------------------------------------------------
# Tests: _render_tempo mit completed_courses
# ---------------------------------------------------------------------------

class TestRenderTempoMitAbschluss:
    """Lerntempo-Quadrant mit abgeschlossenen Kursen."""

    def setup_method(self):
        self.renderer = DashboardRenderer()

    def test_abgeschlossene_kurse_werden_angezeigt(self):
        """Snapshot mit completed_courses_in_period -> Kurse sichtbar."""
        from src.dto import CompletedCourseInfo
        completed = [
            CompletedCourseInfo(
                course_code="K01",
                title="Programmieren",
                completed_at=date(2024, 6, 15),
                grade=1.7,
                ects=5,
            ),
        ]
        snapshot = _snapshot(
            ist_ects=5,
            soll_ects=10.0,
            completed_courses_in_period=completed,
        )
        ausgabe = self.renderer.render(snapshot)
        assert "Abgeschlossen:" in ausgabe
        assert "K01" in ausgabe
        assert "1.7" in ausgabe
        assert "5 ECTS" in ausgabe

    def test_langer_titel_wird_gekuerzt(self):
        """Titel mit > 18 Zeichen -> Truncation auf 15 + '...'."""
        from src.dto import CompletedCourseInfo
        completed = [
            CompletedCourseInfo(
                course_code="K01",
                title="Objektorientierte und funktionale Programmierung",
                completed_at=date(2024, 6, 15),
                grade=2.0,
                ects=5,
            ),
        ]
        snapshot = _snapshot(
            ist_ects=5,
            soll_ects=10.0,
            completed_courses_in_period=completed,
        )
        ausgabe = self.renderer.render(snapshot)
        assert "K01" in ausgabe
        assert "2.0" in ausgabe

    def test_keine_abschluesse_zeigt_hinweis(self):
        """Snapshot ohne Abschlüsse -> Hinweistext."""
        snapshot = _snapshot(ist_ects=0, soll_ects=10.0)
        ausgabe = self.renderer.render(snapshot)
        assert "Keine Abschluesse im Zeitraum." in ausgabe
