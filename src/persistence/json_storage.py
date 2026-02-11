"""Persistenz: JSON-basierte Speicherung."""

import json
from pathlib import Path
from datetime import date

from ..entities.assessment import Assessment
from ..entities.assessment_type import AssessmentType
from ..entities.course import Course
from ..entities.course_progress import CourseProgress
from ..entities.course_status import CourseStatus
from ..entities.degree_program import DegreeProgram
from ..entities.elective_group import ElectiveGroup
from ..entities.elective_selection import ElectiveSelection
from ..entities.elective_slot import ElectiveSlot
from ..entities.enrollment import Enrollment
from ..entities.student import Student


def _date_to_str(d: date) -> str:
    """Datum als ISO-String."""
    return d.isoformat()


def _str_to_date(s: str) -> date:
    """ISO-String zu Datum."""
    return date.fromisoformat(s)


def _enrollment_to_dict(enrollment: Enrollment) -> dict:
    """Enrollment in ein JSON-serialisierbares Dict umwandeln (nur user-Daten)."""
    progress_list = []
    for entry in enrollment.course_progress:
        cp: dict = {
            "course_code": entry.course_code,
            "status": entry.status.value,
        }
        if entry.assessment is not None:
            cp["assessment"] = {
                "completed_at": (
                    _date_to_str(entry.assessment.completed_at)
                    if entry.assessment.completed_at
                    else None
                ),
                "grade": entry.assessment.grade,
            }
        else:
            cp["assessment"] = None
        progress_list.append(cp)

    selections_list = []
    for sel in enrollment.elective_selections:
        selections_list.append({
            "group_code": sel.group_code,
            "slot_no": sel.slot_no,
            "course_code": sel.course_code,
            "selected_at": _date_to_str(sel.selected_at),
        })

    return {
        "start_date": _date_to_str(enrollment.start_date),
        "course_progress": progress_list,
        "elective_selections": selections_list,
    }


def _dict_to_enrollment(
    data: dict, degree_program: DegreeProgram | None = None
) -> Enrollment:
    """Dict aus JSON in Enrollment umwandeln."""
    start_date = _str_to_date(data["start_date"])

    course_progress: list[CourseProgress] = []
    for entry in data.get("course_progress", []):
        assessment: Assessment | None = None
        raw_assessment = entry.get("assessment")
        if raw_assessment is not None:
            completed_str = (
                raw_assessment.get("completed_at")
                or raw_assessment.get("submitted_at")
            )
            assessment = Assessment(
                completed_at=_str_to_date(completed_str) if completed_str else None,
                grade=raw_assessment.get("grade"),
            )
        course_progress.append(
            CourseProgress(
                course_code=entry["course_code"],
                status=CourseStatus(entry["status"]),
                assessment=assessment,
            )
        )

    elective_selections: list[ElectiveSelection] = []
    for sel in data.get("elective_selections", []):
        elective_selections.append(
            ElectiveSelection(
                course_code=sel["course_code"],
                group_code=sel["group_code"],
                slot_no=int(sel["slot_no"]),
                selected_at=_str_to_date(sel["selected_at"]),
            )
        )

    return Enrollment(
        start_date=start_date,
        degree_program=degree_program,
        course_progress=course_progress,
        elective_selections=elective_selections,
    )


class JsonStorage:
    """
    Lädt und speichert Studien-Daten im JSON-Format.

    UML-Schnittstelle:
        +load(path: str) -> Enrollment
        +save(path: str, enrollment: Enrollment) -> None
    """

    def __init__(self) -> None:
        self._courses: list[Course] | None = None
        self._mandatory_courses: list[Course] | None = None
        self._student: Student | None = None
        self._elective_groups: list[ElectiveGroup] | None = None
        self._elective_catalogs: dict[str, list[Course]] | None = None

    # ── Öffentliche UML-Methoden ──────────────────────────────

    def load(self, path: str) -> Enrollment:
        """Lädt Referenzdaten + Enrollment aus dem angegebenen Pfad.

        Falls noch kein user/enrollment.json existiert, wird ein leeres
        Enrollment (nur mit degree_program) zurückgegeben.
        Cacht intern courses und student.
        """
        base = Path(path)
        degree_program = self._load_degree_program(base)
        self._mandatory_courses = self._load_courses(base)
        self._elective_groups = self._build_elective_groups()
        self._elective_catalogs = self._load_all_elective_catalogs(base)
        degree_program.elective_groups = self._elective_groups

        user_path = base / "user"
        student_file = user_path / "student.json"
        if student_file.exists():
            self._student = self._load_student(base)

        enrollment_file = user_path / "enrollment.json"
        if enrollment_file.exists():
            with open(enrollment_file, encoding="utf-8") as f:
                data = json.load(f)
            enrollment = _dict_to_enrollment(data, degree_program)
        else:
            enrollment = Enrollment(
                start_date=date.today(),
                degree_program=degree_program,
                course_progress=[],
            )

        self._courses = self._merge_courses(enrollment)
        return enrollment

    def save(self, path: str, enrollment: Enrollment) -> None:
        """Speichert Enrollment nach {path}/user/enrollment.json."""
        user_path = Path(path) / "user"
        user_path.mkdir(parents=True, exist_ok=True)
        p = user_path / "enrollment.json"
        data = _enrollment_to_dict(enrollment)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        self._courses = self._merge_courses(enrollment)

    # ── Zusätzliche öffentliche Hilfsmethoden ─────────────────

    def user_data_exists(self, path: str) -> bool:
        """Prüft, ob Nutzerdaten (student.json + enrollment.json) vorhanden sind."""
        user_path = Path(path) / "user"
        return (
            (user_path / "student.json").exists()
            and (user_path / "enrollment.json").exists()
        )

    def save_student(self, path: str, student: Student) -> None:
        """Speichert Student in {path}/user/student.json."""
        user_path = Path(path) / "user"
        user_path.mkdir(parents=True, exist_ok=True)
        p = user_path / "student.json"
        data = {
            "matrikelnummer": student.matrikelnummer,
            "name": student.name,
            "email": student.email,
            "grade_target": student.grade_target,
        }
        with open(p, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    @property
    def courses(self) -> list[Course]:
        """Zugriff auf die von load() gecachten Kurse."""
        if self._courses is None:
            raise RuntimeError("courses nicht verfügbar. Zuerst load() aufrufen.")
        return self._courses

    @property
    def student(self) -> Student:
        """Zugriff auf den von load() gecachten Student."""
        if self._student is None:
            raise RuntimeError("student nicht verfügbar. Zuerst load() aufrufen.")
        return self._student

    @property
    def elective_groups(self) -> list[ElectiveGroup]:
        """Zugriff auf die von load() gecachten Wahlpflichtgruppen."""
        if self._elective_groups is None:
            raise RuntimeError("elective_groups nicht verfügbar. Zuerst load() aufrufen.")
        return self._elective_groups

    @property
    def elective_catalogs(self) -> dict[str, list[Course]]:
        """Zugriff auf die von load() gecachten Wahlpflichtkataloge (group_code -> Kurse)."""
        if self._elective_catalogs is None:
            raise RuntimeError("elective_catalogs nicht verfügbar. Zuerst load() aufrufen.")
        return self._elective_catalogs

    # ── Private Hilfsmethoden ─────────────────────────────────

    def _load_degree_program(self, base: Path) -> DegreeProgram:
        """Lädt den Studiengang aus reference/degree_program.json."""
        p = base / "reference" / "degree_program.json"
        if not p.exists():
            raise FileNotFoundError(f"Studiengang-Datei nicht gefunden: {p}")
        with open(p, encoding="utf-8") as f:
            data = json.load(f)
        return DegreeProgram(
            program_name=data["program_name"],
            ects_total=int(data["ects_total"]),
            semesters_regular=int(data["semesters_regular"]),
        )

    def _load_courses(self, base: Path) -> list[Course]:
        """Lädt Kurse aus reference/courses.json."""
        p = base / "reference" / "courses.json"
        if not p.exists():
            raise FileNotFoundError(f"Kursdatei nicht gefunden: {p}")
        with open(p, encoding="utf-8") as f:
            data = json.load(f)
        courses: list[Course] = []
        for entry in data:
            raw_type = entry.get("assessment_type", "OTHER")
            if isinstance(raw_type, list):
                raw_type = raw_type[0] if raw_type else "OTHER"
            try:
                assessment_type = AssessmentType(raw_type)
            except ValueError:
                assessment_type = AssessmentType.OTHER
            courses.append(
                Course(
                    course_code=entry["course_code"],
                    title=entry["title"],
                    ects=int(entry["ects"]),
                    assessment_type=assessment_type,
                    is_elective=bool(entry.get("is_elective", False)),
                    prerequisites=entry.get("prerequisites", []),
                    recommended_semester=int(entry.get("recommended_semester", 0)),
                )
            )
        return courses

    def _load_student(self, base: Path) -> Student:
        """Lädt Student aus user/student.json."""
        p = base / "user" / "student.json"
        if not p.exists():
            raise FileNotFoundError(f"Student-Datei nicht gefunden: {p}")
        with open(p, encoding="utf-8") as f:
            data = json.load(f)
        return Student(
            matrikelnummer=data["matrikelnummer"],
            name=data["name"],
            email=data["email"],
            grade_target=float(data.get("grade_target", 2.5)),
        )

    def _build_elective_groups(self) -> list[ElectiveGroup]:
        """Erstellt die 4 Wahlpflichtgruppen A–D mit Slots."""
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
                    ElectiveSlot(slot_no=1, recommended_semester_no=5),
                    ElectiveSlot(slot_no=2, recommended_semester_no=5),
                ],
            ),
            ElectiveGroup(
                code="C",
                required_ects=10,
                slots=[
                    ElectiveSlot(slot_no=1, recommended_semester_no=6),
                    ElectiveSlot(slot_no=2, recommended_semester_no=6),
                ],
            ),
            ElectiveGroup(
                code="D",
                required_ects=30,
                slots=[
                    ElectiveSlot(slot_no=1, recommended_semester_no=1),
                    ElectiveSlot(slot_no=2, recommended_semester_no=2),
                    ElectiveSlot(slot_no=3, recommended_semester_no=3),
                    ElectiveSlot(slot_no=4, recommended_semester_no=4),
                    ElectiveSlot(slot_no=5, recommended_semester_no=5),
                    ElectiveSlot(slot_no=6, recommended_semester_no=6),
                ],
            ),
        ]

    def _load_elective_catalog(self, base: Path, filename: str) -> list[Course]:
        """Lädt einen einzelnen Wahlpflichtkatalog aus einer JSON-Datei."""
        p = base / "reference" / filename
        if not p.exists():
            return []
        with open(p, encoding="utf-8") as f:
            data = json.load(f)
        courses: list[Course] = []
        for entry in data:
            raw_type = entry.get("assessment_type", "OTHER")
            if isinstance(raw_type, list):
                raw_type = raw_type[0] if raw_type else "OTHER"
            try:
                assessment_type = AssessmentType(raw_type)
            except ValueError:
                assessment_type = AssessmentType.OTHER
            courses.append(
                Course(
                    course_code=entry["course_code"],
                    title=entry["title"],
                    ects=int(entry["ects"]),
                    assessment_type=assessment_type,
                    is_elective=True,
                    prerequisites=entry.get("prerequisites", []),
                    recommended_semester=0,
                )
            )
        return courses

    def _load_all_elective_catalogs(self, base: Path) -> dict[str, list[Course]]:
        """Lädt alle Wahlpflichtkataloge (A–D)."""
        return {
            "A": self._load_elective_catalog(base, "electives_a.json"),
            "B": self._load_elective_catalog(base, "electives_b.json"),
            "C": self._load_elective_catalog(base, "electives_c.json"),
            "D": self._load_elective_catalog(base, "electives_d.json"),
        }

    def _merge_courses(self, enrollment: Enrollment) -> list[Course]:
        """Kombiniert Pflichtkurse mit gewählten Wahlpflichtkursen."""
        if self._mandatory_courses is None:
            return []
        merged = list(self._mandatory_courses)

        if self._elective_catalogs is None or self._elective_groups is None:
            return merged

        # Slot-Lookup: (group_code, slot_no) -> recommended_semester_no
        slot_lookup: dict[tuple[str, int], int] = {}
        for group in self._elective_groups:
            for slot in group.slots:
                slot_lookup[(group.code, slot.slot_no)] = slot.recommended_semester_no

        for sel in enrollment.elective_selections:
            catalog = self._elective_catalogs.get(sel.group_code, [])
            for course in catalog:
                if course.course_code == sel.course_code:
                    semester = slot_lookup.get(
                        (sel.group_code, sel.slot_no), 0
                    )
                    merged.append(
                        Course(
                            course_code=course.course_code,
                            title=course.title,
                            ects=course.ects,
                            assessment_type=course.assessment_type,
                            is_elective=True,
                            prerequisites=course.prerequisites,
                            recommended_semester=semester,
                        )
                    )
                    break

        return merged
