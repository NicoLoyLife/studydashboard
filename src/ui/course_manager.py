"""UI: Kursverwaltung. Anzeige, Statusänderung, Wahlpflichtmodule."""

from datetime import date

from ..entities.assessment import Assessment
from ..entities.assessment_type import AssessmentType
from ..entities.course import Course
from ..entities.course_progress import CourseProgress
from ..entities.course_status import CourseStatus
from ..entities.elective_group import ElectiveGroup
from ..entities.elective_selection import ElectiveSelection
from ..entities.enrollment import Enrollment
from ..services.course_status_service import CourseStatusService
from .onboarding import (
    _ask_date,
    _ask_grade,
    _filter_available_electives,
    _format_prerequisite_line,
)


_STATUS_TEXTE: dict[CourseStatus, str] = {
    CourseStatus.OPEN: "Offen",
    CourseStatus.IN_PROGRESS: "In Bearbeitung",
    CourseStatus.SUBMITTED: "Abgegeben",
    CourseStatus.GRADED: "Benotet",
    CourseStatus.CREDITED: "Anerkannt",
}


def _status_text(status: CourseStatus) -> str:
    """Deutsche Bezeichnung für einen Kursstatus."""
    return _STATUS_TEXTE.get(status, status.value)


def _aktueller_status(course_code: str, enrollment: Enrollment) -> CourseStatus:
    """Aktuellen Status eines Kurses aus dem Enrollment ermitteln."""
    for cp in enrollment.course_progress:
        if cp.course_code == course_code:
            return cp.status
    return CourseStatus.OPEN


def _note_text(course_code: str, enrollment: Enrollment) -> str:
    """Notentext für einen Kurs (leer wenn nicht benotet)."""
    for cp in enrollment.course_progress:
        if cp.course_code == course_code and cp.grade is not None:
            return f"  Note: {cp.grade:.1f}"
    return ""


def _wahlpflicht_lookup(
    enrollment: Enrollment,
) -> dict[str, str]:
    """Baut ein Lookup course_code -> group_code aus den ElectiveSelections."""
    return {
        sel.course_code: sel.group_code
        for sel in enrollment.elective_selections
    }


def _offene_slots_pro_semester(
    enrollment: Enrollment,
    elective_groups: list[ElectiveGroup],
) -> dict[int, list[tuple[str, int]]]:
    """Ermittelt offene Wahlpflicht-Slots gruppiert nach empfohlenem Semester.

    Gibt {semester_no: [(group_code, slot_no), ...]} zurück.
    """
    result: dict[int, list[tuple[str, int]]] = {}
    for group in elective_groups:
        belegte = {
            s.slot_no for s in enrollment.elective_selections
            if s.group_code == group.code
        }
        for slot in group.slots:
            if slot.slot_no not in belegte:
                sem = slot.recommended_semester_no
                result.setdefault(sem, []).append((group.code, slot.slot_no))
    return result


def _semester_sortkey(
    item: tuple,
    wahl_lookup: dict[str, str],
) -> tuple[int, str, int, str]:
    """Sortierkey für Kurs/Slot innerhalb eines Semesters.

    Reihenfolge:
      0  Wahlpflicht A/B/C (Kurse, dann freie Slots)
      1  Reguläre Pflichtkurse
      2  Wahlpflicht D (Kurse, dann freie Slots)
      3  Bachelorarbeit (THESIS)
      4  Kolloquium (COLLOQUIUM)
    """
    if item[0] == "kurs":
        course: Course = item[1]
        group = wahl_lookup.get(course.course_code, "")

        if course.assessment_type == AssessmentType.COLLOQUIUM:
            return (4, "", 0, course.title)
        if course.assessment_type == AssessmentType.THESIS:
            return (3, "", 0, course.title)
        if group == "D":
            return (2, "D", 0, course.title)
        if group:  # A, B, C
            return (0, group, 0, course.title)
        # Regulärer Pflichtkurs
        return (1, "", 0, course.title)
    else:
        # Freier Slot
        _, group_code, slot_no = item
        if group_code == "D":
            return (2, "D", 1, str(slot_no))
        return (0, group_code, 1, str(slot_no))


def _format_kurszeile(
    course: Course,
    enrollment: Enrollment,
    unlocked_codes: set[str],
    wahl_lookup: dict[str, str],
) -> str:
    """Formatiert eine einzelne Kurszeile mit Status, Note, Bereich und Sperrung."""
    status = _aktueller_status(course.course_code, enrollment)
    status_str = _status_text(status)
    note = _note_text(course.course_code, enrollment)
    gesperrt = "" if course.course_code in unlocked_codes else " [GESPERRT]"
    bereich = ""
    if course.course_code in wahl_lookup:
        bereich = f" [Wahlpflicht {wahl_lookup[course.course_code]}]"
    return (
        f"  {course.title} [{course.course_code}] ({course.ects} ECTS) "
        f" {status_str}{note}{bereich}{gesperrt}"
    )


def kurse_nach_semester_anzeigen(
    courses: list[Course],
    enrollment: Enrollment,
    unlocked_codes: set[str],
    elective_groups: list[ElectiveGroup] | None = None,
) -> str:
    """Zeigt alle Kurse gruppiert nach empfohlenem Semester.

    Gewählte Wahlpflichtkurse werden mit Bereich markiert.
    Offene Wahlpflicht-Slots werden als Platzhalter angezeigt.
    Gibt einen formatierten String zurück (kein print, dadurch testbar).
    """
    wahl_lookup = _wahlpflicht_lookup(enrollment)

    # Offene Slots pro Semester ermitteln
    offene_slots: dict[int, list[tuple[str, int]]] = {}
    if elective_groups:
        offene_slots = _offene_slots_pro_semester(enrollment, elective_groups)

    # Kurse nach Semester gruppieren
    semester_kurse: dict[int, list[Course]] = {}
    for c in courses:
        sem = c.recommended_semester if c.recommended_semester > 0 else 0
        semester_kurse.setdefault(sem, []).append(c)

    # Alle Semester sammeln (Kurse + offene Slots)
    alle_semester = set(semester_kurse.keys()) | set(offene_slots.keys())

    zeilen: list[str] = []
    zeilen.append("")
    zeilen.append("=" * 60)
    zeilen.append("  Kursübersicht")
    zeilen.append("=" * 60)

    for semester in sorted(alle_semester):
        if semester == 0:
            zeilen.append("")
            zeilen.append("-- Ohne Semesterzuordnung --")
        else:
            zeilen.append("")
            zeilen.append(f"-- Semester {semester} --")

        # Kurse und Slots zu einheitlicher Liste zusammenführen
        items: list[tuple] = []
        for c in semester_kurse.get(semester, []):
            items.append(("kurs", c))
        for group_code, slot_no in offene_slots.get(semester, []):
            items.append(("slot", group_code, slot_no))
        items.sort(key=lambda item: _semester_sortkey(item, wahl_lookup))

        for item in items:
            if item[0] == "kurs":
                zeilen.append(
                    _format_kurszeile(item[1], enrollment, unlocked_codes, wahl_lookup)
                )
            else:
                _, group_code, slot_no = item
                zeilen.append(
                    f"  --- Freier Slot: Wahlpflicht {group_code}, "
                    f"Slot {slot_no} ---"
                )

    zeilen.append("")
    return "\n".join(zeilen)


def kurs_auswaehlen(
    courses: list[Course],
    enrollment: Enrollment,
    unlocked_codes: set[str],
    elective_groups: list[ElectiveGroup] | None = None,
) -> Course | tuple[str, int] | None:
    """Nummerierte Kursliste nach Semester. Nutzer wählt per Nummer, 0 = zurück.

    Rückgabe:
      - Course: bestehender Kurs gewählt
      - tuple[str, int]: freier Slot gewählt (group_code, slot_no)
      - None: abgebrochen
    """
    wahl_lookup = _wahlpflicht_lookup(enrollment)

    offene_slots: dict[int, list[tuple[str, int]]] = {}
    if elective_groups:
        offene_slots = _offene_slots_pro_semester(enrollment, elective_groups)

    # Flache nummerierte Liste aufbauen
    nummeriert: list[Course | tuple[str, int]] = []
    semester_kurse: dict[int, list[Course]] = {}
    for c in courses:
        sem = c.recommended_semester if c.recommended_semester > 0 else 0
        semester_kurse.setdefault(sem, []).append(c)

    alle_semester = set(semester_kurse.keys()) | set(offene_slots.keys())

    print()
    print("=" * 60)
    print("  Kurs auswählen")
    print("=" * 60)

    nr = 1
    for semester in sorted(alle_semester):
        if semester == 0:
            print()
            print("-- Ohne Semesterzuordnung --")
        else:
            print()
            print(f"-- Semester {semester} --")

        # Kurse und Slots zu einheitlicher Liste zusammenführen
        items: list[tuple] = []
        for c in semester_kurse.get(semester, []):
            items.append(("kurs", c))
        for group_code, slot_no in offene_slots.get(semester, []):
            items.append(("slot", group_code, slot_no))
        items.sort(key=lambda item: _semester_sortkey(item, wahl_lookup))

        for item in items:
            if item[0] == "kurs":
                c = item[1]
                status = _aktueller_status(c.course_code, enrollment)
                status_str = _status_text(status)
                note = _note_text(c.course_code, enrollment)
                gesperrt = "" if c.course_code in unlocked_codes else " [GESPERRT]"
                bereich = ""
                if c.course_code in wahl_lookup:
                    bereich = f" [Wahlpflicht {wahl_lookup[c.course_code]}]"
                print(
                    f"  {nr:>3}. {c.title} [{c.course_code}] ({c.ects} ECTS) "
                    f" {status_str}{note}{bereich}{gesperrt}"
                )
                nummeriert.append(c)
                nr += 1
            else:
                _, group_code, slot_no = item
                print(
                    f"  {nr:>3}. --- Freier Slot: Wahlpflicht {group_code}, "
                    f"Slot {slot_no} ---"
                )
                nummeriert.append((group_code, slot_no))
                nr += 1

    print()
    while True:
        value = input("  Nummer wählen (0 = zurück): ").strip()
        try:
            choice = int(value)
            if choice == 0:
                return None
            if 1 <= choice <= len(nummeriert):
                return nummeriert[choice - 1]
            print(f"  Bitte eine Nummer zwischen 0 und {len(nummeriert)} eingeben.")
        except ValueError:
            print("  Ungültige Eingabe. Bitte eine Nummer eingeben.")


def status_aendern_flow(
    course: Course,
    enrollment: Enrollment,
    courses: list[Course],
    course_status_service: CourseStatusService,
) -> bool:
    """Interaktiver Flow zur Statusänderung eines Kurses.

    Gibt True zurück wenn eine Änderung vorgenommen wurde.
    """
    # Voraussetzungsprüfung
    if not course_status_service.kann_status_aendern(course, enrollment):
        aktueller = _aktueller_status(course.course_code, enrollment)
        if not course_status_service.erlaubte_zielstatus(aktueller):
            print(f"\n  {course.title}: Status ist endgültig ({_status_text(aktueller)}).")
        else:
            print(f"\n  {course.title}: Voraussetzungen nicht erfüllt. [GESPERRT]")
        return False

    aktueller = _aktueller_status(course.course_code, enrollment)
    erlaubte = sorted(
        course_status_service.erlaubte_zielstatus(aktueller),
        key=lambda s: list(CourseStatus).index(s),
    )

    if not erlaubte:
        print(f"\n  {course.title}: Keine Statusänderung möglich.")
        return False

    print(f"\n  {course.title} [{course.course_code}]")
    print(f"  Aktueller Status: {_status_text(aktueller)}")
    print()
    print("  Neuer Status:")
    for i, status in enumerate(erlaubte, start=1):
        print(f"    {i}. {_status_text(status)}")
    print(f"    0. Abbrechen")
    print()

    while True:
        value = input("  Wahl: ").strip()
        try:
            choice = int(value)
            if choice == 0:
                return False
            if 1 <= choice <= len(erlaubte):
                break
            print(f"  Bitte eine Nummer zwischen 0 und {len(erlaubte)} eingeben.")
        except ValueError:
            print("  Ungültige Eingabe. Bitte eine Nummer eingeben.")

    neuer_status = erlaubte[choice - 1]
    assessment: Assessment | None = None

    # Bei GRADED: Note und Datum abfragen
    if neuer_status == CourseStatus.GRADED:
        grade = _ask_grade("  Note (1.0–5.0): ")
        completed_at = _ask_date("  Abschlussdatum (TT.MM.JJJJ): ")
        assessment = Assessment(completed_at=completed_at, grade=grade)

    course_status_service.status_aendern(
        course.course_code, neuer_status, enrollment, assessment
    )

    print(f"\n  Status geändert: {_status_text(neuer_status)}")
    return True


def wahlpflicht_slot_belegen(
    group: ElectiveGroup,
    slot_no: int,
    catalog: list[Course],
    enrollment: Enrollment,
    courses: list[Course] | None = None,
    elective_catalogs: dict[str, list[Course]] | None = None,
) -> tuple[ElectiveSelection, Course] | tuple[None, None]:
    """Wahlpflichtkurs für einen Slot wählen (ohne Statusabfrage).

    Zeigt verfügbare und gesperrte Kurse an. Gibt (ElectiveSelection, Course)
    oder (None, None) zurück.
    """
    chosen_codes = {s.course_code for s in enrollment.elective_selections}
    available = _filter_available_electives(catalog, chosen_codes, enrollment)
    all_courses = courses or []
    all_catalogs = elective_catalogs or {}

    # Gesperrte Kurse ermitteln
    from ..services.prerequisite_service import PrerequisiteService
    prereq_service = PrerequisiteService()
    locked = [
        c for c in catalog
        if c.course_code not in chosen_codes
        and c not in available
        and not prereq_service.prerequisites_fulfilled(c, enrollment)
    ]

    if not available:
        if locked:
            print(f"\n  Keine verfügbaren Module in Bereich {group.code}.")
            print()
            print("    Gesperrt (Voraussetzungen nicht erfüllt):")
            for c in locked:
                print(f"     --  {c.title} ({c.ects} ECTS) [Gesperrt]")
                info = _format_prerequisite_line(c, all_courses, all_catalogs)
                if info:
                    print(f"     {info.strip()}")
            print()
        else:
            print(f"\n  Keine verfügbaren Module in Bereich {group.code}.")
        return None, None

    if not catalog:
        print(f"\n  Kein Katalog für Bereich {group.code} verfügbar.")
        return None, None

    # Verfügbare Kurse anzeigen
    print()
    print("=" * 60)
    print(f"  Wahlpflichtkurs wählen. Bereich {group.code}, Slot {slot_no}")
    print("=" * 60)
    print()
    print("    Verfügbar:")
    for idx, course in enumerate(available, start=1):
        print(f"     {idx:>2}. {course.title} ({course.ects} ECTS)")

    # Gesperrte Kurse anzeigen
    if locked:
        print()
        print("    Gesperrt (Voraussetzungen nicht erfüllt):")
        for c in locked:
            print(f"     --  {c.title} ({c.ects} ECTS) [Gesperrt]")
            info = _format_prerequisite_line(c, all_courses, all_catalogs)
            if info:
                print(f"     {info.strip()}")

    print()

    # Auswahl
    while True:
        value = input("    Nummer wählen (0 = zurück): ").strip()
        try:
            choice = int(value)
            if choice == 0:
                return None, None
            if 1 <= choice <= len(available):
                break
            print(f"    Bitte eine Nummer zwischen 0 und {len(available)} eingeben.")
        except ValueError:
            print("    Ungültige Eingabe. Bitte eine Nummer eingeben.")

    chosen_course = available[choice - 1]
    selection = ElectiveSelection(
        course_code=chosen_course.course_code,
        group_code=group.code,
        slot_no=slot_no,
        selected_at=date.today(),
    )

    return selection, chosen_course
