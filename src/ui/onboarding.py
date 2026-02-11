"""UI: Onboarding-Flow für neue Studierende."""

from datetime import date

from ..entities.assessment import Assessment
from ..entities.assessment_type import AssessmentType
from ..entities.course import Course
from ..entities.course_progress import CourseProgress
from ..entities.course_status import CourseStatus
from ..entities.degree_program import DegreeProgram
from ..entities.elective_group import ElectiveGroup
from ..entities.elective_selection import ElectiveSelection
from ..entities.enrollment import Enrollment
from ..entities.student import Student
from ..services.prerequisite_service import PrerequisiteService


def _ask_non_empty(prompt: str) -> str:
    """Fragt den Nutzer nach einer nicht-leeren Eingabe (wiederholt bei Fehler)."""
    while True:
        value = input(prompt).strip()
        if value:
            return value
        print("  Eingabe darf nicht leer sein. Bitte erneut versuchen.")


def _ask_date(prompt: str) -> date:
    """Fragt den Nutzer nach einem Datum im Format TT.MM.JJJJ (wiederholt bei Fehler)."""
    while True:
        value = input(prompt).strip()
        try:
            parts = value.split(".")
            if len(parts) != 3:
                raise ValueError
            day, month, year = int(parts[0]), int(parts[1]), int(parts[2])
            return date(year, month, day)
        except (ValueError, IndexError):
            print("  Ungültiges Datum. Bitte im Format TT.MM.JJJJ eingeben.")


def _ask_grade_target() -> float:
    """Fragt den Nutzer nach einer Zielnote (1.0–4.0, Default 2.5)."""
    while True:
        value = input("  Zielnote (1.0–4.0, Enter für 2.5): ").strip()
        if not value:
            return 2.5
        try:
            grade = float(value)
            if 1.0 <= grade <= 4.0:
                return grade
            print("  Bitte einen Wert zwischen 1.0 und 4.0 eingeben.")
        except ValueError:
            print("  Ungültige Eingabe. Bitte eine Zahl eingeben.")


def _ask_ja_nein(prompt: str, default_nein: bool = True) -> bool:
    """Fragt eine Ja/Nein-Frage. Gibt True bei 'j', False bei 'n'/Enter zurück."""
    while True:
        value = input(prompt).strip().lower()
        if not value and default_nein:
            return False
        if value == "j":
            return True
        if value == "n":
            return False
        print("    Bitte j oder n eingeben.")


def _ask_grade(prompt: str) -> float:
    """Fragt eine Note ab (1.0–5.0)."""
    while True:
        value = input(prompt).strip()
        try:
            grade = float(value)
            if 1.0 <= grade <= 5.0:
                return grade
            print("    Bitte einen Wert zwischen 1.0 und 5.0 eingeben.")
        except ValueError:
            print("    Ungültige Eingabe. Bitte eine Zahl eingeben.")


def _find_course_by_code(
    code: str,
    courses: list[Course],
    elective_catalogs: dict[str, list[Course]],
) -> tuple[Course | None, str | None]:
    """Sucht einen Kurs-Code in Pflicht- und Wahlpflichtkursen.

    Gibt (Course, group_code) zurück. group_code ist None bei Pflichtkursen.
    """
    for c in courses:
        if c.course_code == code:
            return c, None
    for group_code, catalog in elective_catalogs.items():
        for c in catalog:
            if c.course_code == code:
                return c, group_code
    return None, None


def _format_prerequisite_line(
    course: Course,
    courses: list[Course],
    elective_catalogs: dict[str, list[Course]],
) -> str | None:
    """Formatiert die Voraussetzungs-Info für einen Kurs (ohne Status).

    Gibt None zurück wenn der Kurs keine Voraussetzungen hat.
    Beispiel: '    Voraussetzungen: (OOP + Einf.) oder DB'
    """
    prereqs = getattr(course, "prerequisites", []) or []
    if not prereqs:
        return None

    or_parts: list[str] = []
    for branch in prereqs:
        if isinstance(branch, list):
            titles = []
            for code in branch:
                found, _ = _find_course_by_code(code, courses, elective_catalogs)
                titles.append(found.title if found else code)
            or_parts.append(" + ".join(titles))
        else:
            found, _ = _find_course_by_code(branch, courses, elective_catalogs)
            or_parts.append(found.title if found else branch)

    if len(or_parts) > 1:
        formatted_parts = []
        for i, part in enumerate(or_parts):
            branch = prereqs[i]
            if isinstance(branch, list) and len(branch) > 1:
                formatted_parts.append(f"({part})")
            else:
                formatted_parts.append(part)
        text = " oder ".join(formatted_parts)
    else:
        text = or_parts[0]

    return f"    Voraussetzungen: {text}"


def _unfulfilled_prerequisite_codes(
    course: Course,
    temp_enrollment: Enrollment,
    courses: list[Course],
    elective_catalogs: dict[str, list[Course]],
) -> list[str]:
    """Gibt fehlende Prerequisite-Codes zurück (leere Liste wenn erfüllt).

    Wählt den besten OR-Zweig: bevorzugt vollständig auflösbare Zweige,
    dann den mit den wenigsten fehlenden Codes.
    """
    prereq_service = PrerequisiteService()
    if prereq_service.prerequisites_fulfilled(course, temp_enrollment):
        return []

    prereqs = getattr(course, "prerequisites", []) or []
    if not prereqs:
        return []

    completed = temp_enrollment.completed_course_codes()

    best_missing: list[str] | None = None
    best_resolvable = False

    for branch in prereqs:
        if isinstance(branch, list):
            missing = [code for code in branch if code not in completed]
        else:
            missing = [branch] if branch not in completed else []

        if not missing:
            return []

        all_resolvable = all(
            _find_course_by_code(code, courses, elective_catalogs)[0] is not None
            for code in missing
        )

        if best_missing is None:
            best_missing = missing
            best_resolvable = all_resolvable
        elif all_resolvable and not best_resolvable:
            best_missing = missing
            best_resolvable = all_resolvable
        elif all_resolvable == best_resolvable and len(missing) < len(best_missing):
            best_missing = missing
            best_resolvable = all_resolvable

    return best_missing or []


def _register_elective_for_prerequisite(
    course: Course,
    group_code: str,
    elective_groups: list[ElectiveGroup],
    selections: list[ElectiveSelection],
    chosen_codes: set[str],
) -> ElectiveSelection | None:
    """Findet einen freien Slot in der passenden Wahlpflichtgruppe und registriert den Kurs."""
    group = None
    for g in elective_groups:
        if g.code == group_code:
            group = g
            break
    if group is None:
        return None

    used_slots = {s.slot_no for s in selections if s.group_code == group_code}

    for slot in group.slots:
        if slot.slot_no not in used_slots:
            return ElectiveSelection(
                course_code=course.course_code,
                group_code=group_code,
                slot_no=slot.slot_no,
                selected_at=date.today(),
            )

    return None


def _resolve_prerequisites(
    course: Course,
    courses: list[Course],
    elective_catalogs: dict[str, list[Course]],
    elective_groups: list[ElectiveGroup],
    temp_enrollment: Enrollment,
    progress_list: list[CourseProgress],
    selections: list[ElectiveSelection],
    chosen_codes: set[str],
    handled_codes: set[str],
) -> bool:
    """Versucht fehlende Voraussetzungen aufzulösen.

    Zeigt fehlende Voraussetzungen an und fragt ob Fortschritt nachgetragen werden soll.
    Gibt True zurück wenn der Kurs danach freigeschaltet ist.
    """
    missing = _unfulfilled_prerequisite_codes(
        course, temp_enrollment, courses, elective_catalogs
    )
    if not missing:
        return True

    namen = []
    for code in missing:
        found, _ = _find_course_by_code(code, courses, elective_catalogs)
        if found:
            namen.append(f"{found.title} ({code})")
        else:
            namen.append(f"{code} (nicht im System)")

    print(f"    Voraussetzungen nicht erfüllt: {', '.join(namen)}")

    all_resolvable = all(
        _find_course_by_code(code, courses, elective_catalogs)[0] is not None
        for code in missing
    )

    if not all_resolvable:
        print("    Einige Voraussetzungen können nicht aufgelöst werden.")
        return False

    nachtragen = _ask_ja_nein("    Fortschritt nachtragen? (j/n, Enter=n): ")
    if not nachtragen:
        return False

    for code in missing:
        if code in handled_codes:
            continue
        handled_codes.add(code)

        found_course, group_code = _find_course_by_code(
            code, courses, elective_catalogs
        )
        if found_course is None:
            continue

        if found_course.prerequisites:
            _resolve_prerequisites(
                found_course, courses, elective_catalogs, elective_groups,
                temp_enrollment, progress_list, selections, chosen_codes,
                handled_codes,
            )

        if group_code is not None:
            selection = _register_elective_for_prerequisite(
                found_course, group_code, elective_groups, selections,
                chosen_codes,
            )
            if selection is not None:
                selections.append(selection)
                chosen_codes.add(found_course.course_code)

        progress = _collect_course_progress(found_course)
        if progress is not None:
            progress_list.append(progress)

    prereq_service = PrerequisiteService()
    return prereq_service.prerequisites_fulfilled(course, temp_enrollment)


def _collect_course_progress(
    course: Course,
    extra_info: str | None = None,
    show_title: bool = True,
) -> CourseProgress | None:
    """Fragt Status für einen einzelnen Kurs ab. Gibt None bei OPEN zurück."""
    if show_title:
        print(f"  {course.title} [{course.course_code}] ({course.ects} ECTS)")
        if extra_info:
            print(extra_info)
    print("    0 = Offen  1 = In Bearbeitung  2 = Abgegeben  3 = Benotet  4 = Anerkannt")
    while True:
        value = input("    Status (0–4, Enter=0): ").strip()
        if not value or value == "0":
            return None
        if value == "1":
            return CourseProgress(
                course_code=course.course_code,
                status=CourseStatus.IN_PROGRESS,
            )
        if value == "2":
            return CourseProgress(
                course_code=course.course_code,
                status=CourseStatus.SUBMITTED,
            )
        if value == "3":
            grade = _ask_grade("    Note: ")
            completed_at = _ask_date("    Abschlussdatum (TT.MM.JJJJ): ")
            return CourseProgress(
                course_code=course.course_code,
                status=CourseStatus.GRADED,
                assessment=Assessment(
                    completed_at=completed_at,
                    grade=grade,
                ),
            )
        if value == "4":
            return CourseProgress(
                course_code=course.course_code,
                status=CourseStatus.CREDITED,
            )
        print("    Bitte 0, 1, 2, 3 oder 4 eingeben.")


def _filter_available_electives(
    catalog: list[Course],
    chosen_codes: set[str],
    temp_enrollment: Enrollment,
) -> list[Course]:
    """Filtert Katalog: entfernt bereits gewählte Codes und prüft Prerequisites."""
    prereq_service = PrerequisiteService()
    return [
        c for c in catalog
        if c.course_code not in chosen_codes
        and prereq_service.prerequisites_fulfilled(c, temp_enrollment)
    ]


def _ask_elective_slot(
    group: ElectiveGroup,
    slot_no: int,
    catalog: list[Course],
    chosen_codes: set[str],
    temp_enrollment: Enrollment,
    courses: list[Course] | None = None,
    elective_catalogs: dict[str, list[Course]] | None = None,
) -> tuple[ElectiveSelection | None, CourseProgress | None]:
    """Fragt einen einzelnen Wahlpflicht-Slot ab.

    Gibt (ElectiveSelection, CourseProgress|None) oder (None, None) zurück.
    """
    available = _filter_available_electives(catalog, chosen_codes, temp_enrollment)
    all_courses = courses or []
    all_catalogs = elective_catalogs or {}

    # Gesperrte Kurse ermitteln (nicht gewählt, Voraussetzungen nicht erfüllt)
    prereq_service = PrerequisiteService()
    locked = [
        c for c in catalog
        if c.course_code not in chosen_codes
        and c not in available
        and not prereq_service.prerequisites_fulfilled(c, temp_enrollment)
    ]

    if not available:
        if locked:
            print(f"    Keine verfügbaren Module in Bereich {group.code}.")
            print()
            print("      Gesperrt (Voraussetzungen nicht erfüllt):")
            for c in locked:
                print(f"       --  {c.title} ({c.ects} ECTS) [Gesperrt]")
                info = _format_prerequisite_line(
                    c, all_courses, all_catalogs
                )
                if info:
                    print(f"       {info.strip()}")
            print()
        else:
            print(f"    Keine verfügbaren Module in Bereich {group.code}.")
        return None, None

    while True:
        answer = input(
            f"  Möchtest du ein Wahlpflichtmodul aus Bereich {group.code} wählen? (j/n): "
        ).strip().lower()
        if answer in ("j", "n"):
            break
        print("    Bitte j oder n eingeben.")

    if answer == "n":
        return None, None

    # Verfügbare Kurse anzeigen
    print()
    print("      Verfügbar:")
    for idx, course in enumerate(available, start=1):
        print(f"       {idx:>2}. {course.title} ({course.ects} ECTS)")

    # Gesperrte Kurse anzeigen (falls vorhanden)
    if locked:
        print()
        print("      Gesperrt (Voraussetzungen nicht erfüllt):")
        for c in locked:
            print(f"       --  {c.title} ({c.ects} ECTS) [Gesperrt]")
            info = _format_prerequisite_line(
                c, all_courses, all_catalogs
            )
            if info:
                print(f"       {info.strip()}")

    print()

    # Auswahl
    while True:
        value = input("    Nummer wählen: ").strip()
        try:
            choice = int(value)
            if 1 <= choice <= len(available):
                break
            print(f"    Bitte eine Nummer zwischen 1 und {len(available)} eingeben.")
        except ValueError:
            print("    Ungültige Eingabe. Bitte eine Nummer eingeben.")

    chosen_course = available[choice - 1]
    selection = ElectiveSelection(
        course_code=chosen_course.course_code,
        group_code=group.code,
        slot_no=slot_no,
        selected_at=date.today(),
    )

    # Status/Note für den gewählten Kurs abfragen
    progress = _collect_course_progress(chosen_course)

    return selection, progress


def _onboarding_sortkey(item: tuple) -> tuple[int, str, int, str]:
    """Sortierkey für Kurs/Slot im Onboarding.

    Reihenfolge:
      0  Wahlpflicht A/B/C (freie Slots)
      1  Reguläre Pflichtkurse
      2  Wahlpflicht D (freie Slots)
      3  Bachelorarbeit (THESIS)
      4  Kolloquium (COLLOQUIUM)
    """
    if item[0] == "kurs":
        course: Course = item[1]
        if course.assessment_type == AssessmentType.COLLOQUIUM:
            return (4, "", 0, course.title)
        if course.assessment_type == AssessmentType.THESIS:
            return (3, "", 0, course.title)
        return (1, "", 0, course.title)
    else:
        # ("slot", ElectiveGroup, slot_no)
        _, group, slot_no = item
        if group.code == "D":
            return (2, "D", 1, str(slot_no))
        return (0, group.code, 1, str(slot_no))


def _ask_semester_progress(
    courses: list[Course],
    elective_groups: list[ElectiveGroup],
    elective_catalogs: dict[str, list[Course]],
) -> tuple[list[CourseProgress], list[ElectiveSelection]]:
    """Semesterweiser Onboarding-Flow: Pflichtkurse + Wahlpflicht-Slots pro Semester."""
    print("-- Kursfortschritt --")
    print()

    progress_list: list[CourseProgress] = []
    selections: list[ElectiveSelection] = []
    chosen_codes: set[str] = set()

    # Slot-Lookup: sammle pro Semester welche (group, slot_no) es gibt
    semester_slots: dict[int, list[tuple[ElectiveGroup, int]]] = {}
    for group in elective_groups:
        for slot in group.slots:
            sem = slot.recommended_semester_no
            semester_slots.setdefault(sem, []).append((group, slot.slot_no))

    # Temporäres Enrollment für Prerequisite-Checks
    temp_enrollment = Enrollment(
        start_date=date.today(),
        course_progress=progress_list,
    )

    for semester in range(1, 7):
        print(f"-- Semester {semester} --")

        skip = _ask_ja_nein("  Semester überspringen? (j/n, Enter=n): ")
        if skip:
            print()
            continue

        print()

        # Kurse und Wahlpflicht-Slots zusammenführen und sortieren
        items: list[tuple] = []
        semester_courses = [
            c for c in courses if c.recommended_semester == semester
        ]
        for c in semester_courses:
            items.append(("kurs", c))
        for group, slot_no in semester_slots.get(semester, []):
            items.append(("slot", group, slot_no))
        items.sort(key=_onboarding_sortkey)

        kurs_items = [item for item in items if item[0] == "kurs"]
        total_kurse = len(kurs_items)
        kurs_nr = 0

        for item in items:
            if item[0] == "kurs":
                course = item[1]
                kurs_nr += 1
                print(f"  [{kurs_nr}/{total_kurse}]")

                prereq_info = _format_prerequisite_line(
                    course, courses, elective_catalogs
                )
                if prereq_info:
                    prereq_service = PrerequisiteService()
                    fulfilled = prereq_service.prerequisites_fulfilled(
                        course, temp_enrollment
                    )
                    status = " [Freigeschaltet]" if fulfilled else " [Gesperrt]"
                    print(f"  {course.title} [{course.course_code}] ({course.ects} ECTS){status}")
                    print(prereq_info)
                else:
                    print(f"  {course.title} [{course.course_code}] ({course.ects} ECTS)")

                # Prerequisite-Check
                if course.prerequisites:
                    prereq_service = PrerequisiteService()
                    if not prereq_service.prerequisites_fulfilled(
                        course, temp_enrollment
                    ):
                        handled_codes: set[str] = set()
                        resolved = _resolve_prerequisites(
                            course, courses, elective_catalogs, elective_groups,
                            temp_enrollment, progress_list, selections,
                            chosen_codes, handled_codes,
                        )
                        if not resolved:
                            print(
                                f"    {course.title} wird übersprungen "
                                f"(Voraussetzungen fehlen)."
                            )
                            print()
                            continue

                progress = _collect_course_progress(course, show_title=False)
                if progress is not None:
                    progress_list.append(progress)
            else:
                # Wahlpflicht-Slot
                _, group, slot_no = item
                catalog = elective_catalogs.get(group.code, [])
                if not catalog:
                    continue

                selection, progress = _ask_elective_slot(
                    group, slot_no, catalog, chosen_codes, temp_enrollment,
                    courses=courses, elective_catalogs=elective_catalogs,
                )
                if selection is not None:
                    selections.append(selection)
                    chosen_codes.add(selection.course_code)
                if progress is not None:
                    progress_list.append(progress)

        print()

    return progress_list, selections


def run_onboarding(
    degree_program: DegreeProgram,
    courses: list[Course],
    elective_groups: list[ElectiveGroup] | None = None,
    elective_catalogs: dict[str, list[Course]] | None = None,
) -> tuple[Student, Enrollment]:
    """
    Führt den Onboarding-Prozess durch und gibt (Student, Enrollment) zurück.
    Reine Funktion. Keine Persistenz-Aufrufe, der Aufrufer speichert.
    """
    print()
    print("=" * 50)
    print("  Willkommen zum Studiendashboard!")
    print("  Ersteinrichtung deines Studienfortschritts")
    print("=" * 50)
    print()

    # Persönliche Daten
    print("-- Persönliche Daten --")
    name = _ask_non_empty("  Name: ")
    matrikelnummer = _ask_non_empty("  Matrikelnummer: ")
    email = _ask_non_empty("  E-Mail: ")
    print()

    # Zielnote
    print("-- Zielnote --")
    grade_target = _ask_grade_target()
    print()

    # Studiengang-Info anzeigen
    print("-- Dein Studiengang --")
    print(f"  Programm:          {degree_program.program_name}")
    print(f"  ECTS gesamt:       {degree_program.ects_total}")
    print(f"  Regelstudienzeit:  {degree_program.semesters_regular} Semester")
    print()

    # Startdatum
    print("-- Studienbeginn --")
    start_date = _ask_date("  Startdatum (TT.MM.JJJJ): ")
    print()

    # Semesterweiser Fortschritt (Pflicht + Wahl)
    if elective_groups and elective_catalogs:
        course_progress, elective_selections = _ask_semester_progress(
            courses, elective_groups, elective_catalogs
        )
    else:
        course_progress, elective_selections = _ask_semester_progress(
            courses, [], {}
        )
    print()

    # Student + Enrollment erstellen
    student = Student(
        matrikelnummer=matrikelnummer,
        name=name,
        email=email,
        grade_target=grade_target,
    )
    enrollment = Enrollment(
        start_date=start_date,
        degree_program=degree_program,
        course_progress=course_progress,
        elective_selections=elective_selections,
    )

    # Zusammenfassung
    end_date = enrollment.planned_end_date()
    print("-- Zusammenfassung --")
    print(f"  Studienbeginn:     {start_date.strftime('%d.%m.%Y')}")
    print(f"  Geplantes Ende:    {end_date.strftime('%d.%m.%Y')}")
    print(f"  Zielnote:          {grade_target}")
    if course_progress:
        print(f"  Kurse erfasst:     {len(course_progress)}")
    if elective_selections:
        print(f"  Wahlmodule:        {len(elective_selections)}")
    print()
    print("  Einrichtung abgeschlossen!")
    print("=" * 50)
    print()

    return student, enrollment
