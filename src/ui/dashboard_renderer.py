"""UI: Darstellung des Dashboards (z. B. in der Konsole)."""

import re
import textwrap

from ..dto import CourseDeadline, DashboardSnapshot, StatusIndicator

# Breite der einzelnen Spalten und Gesamtbreite
COL_WIDTH = 42
SEPARATOR = " | "
TOTAL_WIDTH = COL_WIDTH * 2 + len(SEPARATOR)

# ANSI-Farbcodes für die Statusampel
_ANSI_RESET = "\033[0m"
_ANSI_PATTERN = re.compile(r"\033\[[0-9;]*m")
_STATUS_COLORS: dict[StatusIndicator, str] = {
    StatusIndicator.GREEN: "\033[32m",
    StatusIndicator.YELLOW: "\033[33m",
    StatusIndicator.ORANGE: "\033[38;5;208m",
    StatusIndicator.RED: "\033[31m",
    StatusIndicator.NONE: "",
}


def _colorize(text: str, indicator: StatusIndicator) -> str:
    """Text mit ANSI-Farbcode des StatusIndicators einfärben."""
    color = _STATUS_COLORS.get(indicator, "")
    if not color:
        return text
    return f"{color}{text}{_ANSI_RESET}"


def _visible_len(text: str) -> int:
    """Sichtbare Zeichenlänge ohne ANSI-Escape-Codes."""
    return len(_ANSI_PATTERN.sub("", text))


def _visible_ljust(text: str, width: int) -> str:
    """Links-Ausrichtung basierend auf sichtbarer Breite."""
    pad = width - _visible_len(text)
    if pad <= 0:
        return text
    return text + " " * pad


def _visible_truncate(text: str, width: int) -> str:
    """Kürzt Text auf sichtbare Breite, ANSI-Codes bleiben intakt."""
    if _visible_len(text) <= width:
        return text
    result: list[str] = []
    visible_count = 0
    i = 0
    has_color = False
    while i < len(text) and visible_count < width:
        match = _ANSI_PATTERN.match(text, i)
        if match:
            result.append(match.group())
            if match.group() != _ANSI_RESET:
                has_color = True
            i = match.end()
        else:
            result.append(text[i])
            visible_count += 1
            i += 1
    joined = "".join(result)
    if has_color and not joined.endswith(_ANSI_RESET):
        joined += _ANSI_RESET
    return joined


def _status_to_german(indicator: StatusIndicator) -> str:
    """Status-Indikator als deutschen Anzeigetext."""
    mapping = {
        StatusIndicator.GREEN: "GRUEN",
        StatusIndicator.YELLOW: "GELB",
        StatusIndicator.ORANGE: "ORANGE",
        StatusIndicator.RED: "ROT",
        StatusIndicator.NONE: "---",
    }
    return mapping.get(indicator, indicator.value)


def _status_badge(indicator: StatusIndicator) -> str:
    """Status als farbiger Badge-Text in eckigen Klammern."""
    return _colorize(f"[{_status_to_german(indicator)}]", indicator)


def _risk_description(indicator: StatusIndicator) -> str:
    """Beschreibender Text zum Risiko-Status."""
    mapping = {
        StatusIndicator.GREEN: "Im Plan - Studienfortschritt genügend.",
        StatusIndicator.YELLOW: "Achtung - Fortschritt unter Soll.",
        StatusIndicator.RED: "Kritisch - deutlich hinter dem Zeitplan!",
        StatusIndicator.NONE: "Noch zu früh für eine Einschätzung.",
    }
    return mapping.get(indicator, "")


def _pad_lines(lines: list[str], target: int) -> list[str]:
    """Füllt eine Zeilenliste auf die Ziellänge auf."""
    while len(lines) < target:
        lines.append("")
    return lines


class DashboardRenderer:
    """
    Formatiert Dashboard-Daten als viergeteiltes Layout
    für die Konsolenausgabe; keine Fachlogik, nur Darstellung.
    """

    def __init__(self) -> None:
        pass

    def render(self, snapshot: DashboardSnapshot) -> str:
        """Erzeugt die viergeteilte Dashboard-Ausgabe."""
        top_left = self._render_grade(snapshot)
        top_right = self._render_progress(snapshot)
        bottom_left = self._render_risk(snapshot)
        bottom_right = self._render_tempo(snapshot)

        lines: list[str] = []
        lines.append("=" * TOTAL_WIDTH)
        lines.append(
            "STUDIEN-DASHBOARD".center(TOTAL_WIDTH)
        )
        lines.append("=" * TOTAL_WIDTH)

        # Obere Hälfte
        lines.extend(self._merge_columns(top_left, top_right))
        lines.append("-" * TOTAL_WIDTH)

        # Untere Hälfte
        lines.extend(self._merge_columns(bottom_left, bottom_right))
        lines.append("=" * TOTAL_WIDTH)

        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Quadrant-Renderer
    # ------------------------------------------------------------------

    @staticmethod
    def _render_grade(snapshot: DashboardSnapshot) -> list[str]:
        """Oben links: Notendurchschnitt."""
        badge = _status_badge(snapshot.grade_status)
        lines = [
            "NOTENDURCHSCHNITT",
            "",
            f"  Schnitt:  {snapshot.avg_grade:.2f}  {badge}",
            f"  Zielnote: {snapshot.target_grade:.1f}",
            f"  Benotet:  {snapshot.graded_courses} Kurse",
        ]
        return lines

    @staticmethod
    def _render_progress(snapshot: DashboardSnapshot) -> list[str]:
        """Oben rechts: Studienfortschritt & Deadlines."""
        plan_badge = _status_badge(snapshot.plan_status)
        lines = [
            "STUDIENFORTSCHRITT & DEADLINES",
            "",
            f"  ECTS offen:    {snapshot.ects_remaining}",
            f"  Monate übrig: {snapshot.months_remaining:.1f}",
            f"  ECTS/Monat:    {snapshot.ects_per_month:.1f}",
            f"  Tage/5 ECTS:   {snapshot.days_per_5_ects:.0f}  {plan_badge}",
            "",
        ]
        if snapshot.all_deadlines:
            lines.append("  Naechste Deadlines:")
            for dl in snapshot.all_deadlines[:5]:
                date_str = dl.deadline.strftime("%d.%m.%Y")
                title = dl.title or dl.course_code
                kursinfo = f"{title} ({dl.course_code})"
                lines.append(f"    {date_str}")
                for zeile in textwrap.wrap(
                    kursinfo, width=COL_WIDTH - 6
                ):
                    lines.append(f"      {zeile}")
        else:
            lines.append("  Keine Deadlines berechnet.")
        return lines

    @staticmethod
    def _render_risk(snapshot: DashboardSnapshot) -> list[str]:
        """Unten links: Risiko-Ampel."""
        badge = _status_badge(snapshot.risk_status)
        desc = _risk_description(snapshot.risk_status)
        lines = [
            "RISIKO-AMPEL",
            "",
            f"  Status: {badge}",
            f"  {desc}",
        ]
        return lines

    @staticmethod
    def _render_tempo(snapshot: DashboardSnapshot) -> list[str]:
        """Unten rechts: Lerntempo 90 Tage."""
        diff = snapshot.actual_ects_last_90_days - snapshot.required_ects_last_90_days
        if diff > 0:
            diff_text = f"  {diff:.1f} ECTS ueber dem Soll"
            motivation = "  Weiter so, nicht nachlassen!"
        elif diff < 0:
            diff_text = f"  {abs(diff):.1f} ECTS hinter dem Soll"
            motivation = "  Mehr Einsatz noetig, sonst wird's eng!"
        else:
            diff_text = "  Genau im Soll"
            motivation = "  Perfekt im Zeitplan!"
        lines = [
            "LERNTEMPO 90 TAGE",
            "",
            f"  Ist-ECTS:   {snapshot.actual_ects_last_90_days}",
            f"  Soll-ECTS:  {snapshot.required_ects_last_90_days:.1f}",
            diff_text,
            motivation,
            "",
        ]
        if snapshot.completed_courses_in_period:
            lines.append("  Abgeschlossen:")
            for ci in snapshot.completed_courses_in_period:
                title = ci.title or ci.course_code
                if len(title) > 18:
                    title = title[:15] + "..."
                lines.append(
                    f"    {ci.course_code}: {ci.grade:.1f} ({ci.ects} ECTS)"
                )
        else:
            lines.append("  Keine Abschluesse im Zeitraum.")
        return lines

    # ------------------------------------------------------------------
    # Layout-Hilfen
    # ------------------------------------------------------------------

    @staticmethod
    def _merge_columns(
        left: list[str], right: list[str]
    ) -> list[str]:
        """Zwei Spalten nebeneinander zusammenführen."""
        height = max(len(left), len(right))
        left = _pad_lines(left, height)
        right = _pad_lines(right, height)
        merged: list[str] = []
        for l_line, r_line in zip(left, right):
            l_padded = _visible_truncate(
                _visible_ljust(l_line, COL_WIDTH), COL_WIDTH
            )
            r_padded = _visible_truncate(
                _visible_ljust(r_line, COL_WIDTH), COL_WIDTH
            )
            merged.append(f"{l_padded}{SEPARATOR}{r_padded}")
        return merged

    def render_deadlines(self, deadlines: list[CourseDeadline]) -> str:
        """Formatiert eine Liste von Fristen für die Ausgabe."""
        if not deadlines:
            return "Keine anstehenden Fristen."
        lines = ["Anstehende Fristen:"]
        for i, d in enumerate(deadlines, start=1):
            date_str = d.deadline.strftime("%d.%m.%Y")
            title = d.title or d.course_code
            lines.append(
                f"  {i}. {d.course_code}  {date_str}  {title} ({d.ects} ECTS)"
            )
        return "\n".join(lines)
