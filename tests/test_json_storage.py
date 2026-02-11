"""Tests: JsonStorage. JSON-basierte Persistenz."""

import json
import pytest
from datetime import date
from pathlib import Path

from src.entities import (
    Assessment, AssessmentType, Course, CourseProgress, CourseStatus,
    DegreeProgram, ElectiveGroup, ElectiveSelection, Enrollment, Student,
)
from src.entities.elective_slot import ElectiveSlot
from src.persistence.json_storage import (
    JsonStorage,
    _date_to_str,
    _str_to_date,
    _enrollment_to_dict,
    _dict_to_enrollment,
)


# ---------------------------------------------------------------------------
# Tests: Hilfsfunktionen
# ---------------------------------------------------------------------------

class TestDateConversion:
    """Datum-String-Konvertierung."""

    def test_date_to_str(self):
        assert _date_to_str(date(2024, 10, 1)) == "2024-10-01"

    def test_str_to_date(self):
        assert _str_to_date("2024-10-01") == date(2024, 10, 1)

    def test_roundtrip(self):
        d = date(2024, 2, 29)
        assert _str_to_date(_date_to_str(d)) == d


# ---------------------------------------------------------------------------
# Tests: Serialisierung
# ---------------------------------------------------------------------------

class TestEnrollmentToDict:
    """Enrollment -> Dict-Serialisierung."""

    def test_leeres_enrollment(self):
        enrollment = Enrollment(start_date=date(2024, 1, 1))
        data = _enrollment_to_dict(enrollment)
        assert data["start_date"] == "2024-01-01"
        assert data["course_progress"] == []
        assert data["elective_selections"] == []

    def test_mit_assessment(self):
        enrollment = Enrollment(
            start_date=date(2024, 1, 1),
            course_progress=[
                CourseProgress(
                    course_code="K01",
                    status=CourseStatus.GRADED,
                    assessment=Assessment(
                        completed_at=date(2024, 6, 1), grade=2.0,
                    ),
                ),
            ],
        )
        data = _enrollment_to_dict(enrollment)
        cp = data["course_progress"][0]
        assert cp["course_code"] == "K01"
        assert cp["status"] == "GRADED"
        assert cp["assessment"]["completed_at"] == "2024-06-01"
        assert cp["assessment"]["grade"] == 2.0

    def test_ohne_assessment(self):
        enrollment = Enrollment(
            start_date=date(2024, 1, 1),
            course_progress=[
                CourseProgress(
                    course_code="K01",
                    status=CourseStatus.CREDITED,
                    assessment=None,
                ),
            ],
        )
        data = _enrollment_to_dict(enrollment)
        cp = data["course_progress"][0]
        assert cp["assessment"] is None

    def test_mit_elective_selections(self):
        enrollment = Enrollment(
            start_date=date(2024, 1, 1),
            elective_selections=[
                ElectiveSelection(
                    course_code="WK01",
                    group_code="A",
                    slot_no=1,
                    selected_at=date(2024, 3, 15),
                ),
            ],
        )
        data = _enrollment_to_dict(enrollment)
        sel = data["elective_selections"][0]
        assert sel["course_code"] == "WK01"
        assert sel["group_code"] == "A"
        assert sel["slot_no"] == 1
        assert sel["selected_at"] == "2024-03-15"

    def test_assessment_ohne_completed_at(self):
        """Assessment mit completed_at=None -> None im Dict."""
        enrollment = Enrollment(
            start_date=date(2024, 1, 1),
            course_progress=[
                CourseProgress(
                    course_code="K01",
                    status=CourseStatus.GRADED,
                    assessment=Assessment(completed_at=None, grade=2.0),
                ),
            ],
        )
        data = _enrollment_to_dict(enrollment)
        cp = data["course_progress"][0]
        assert cp["assessment"]["completed_at"] is None


# ---------------------------------------------------------------------------
# Tests: Deserialisierung
# ---------------------------------------------------------------------------

class TestDictToEnrollment:
    """Dict -> Enrollment-Deserialisierung."""

    def test_mit_assessment(self):
        data = {
            "start_date": "2024-01-01",
            "course_progress": [
                {
                    "course_code": "K01",
                    "status": "GRADED",
                    "assessment": {
                        "completed_at": "2024-06-01",
                        "grade": 2.0,
                    },
                },
            ],
        }
        enrollment = _dict_to_enrollment(data)
        assert enrollment.start_date == date(2024, 1, 1)
        assert len(enrollment.course_progress) == 1
        cp = enrollment.course_progress[0]
        assert cp.course_code == "K01"
        assert cp.status == CourseStatus.GRADED
        assert cp.assessment.completed_at == date(2024, 6, 1)
        assert cp.assessment.grade == 2.0

    def test_ohne_assessment(self):
        data = {
            "start_date": "2024-01-01",
            "course_progress": [
                {
                    "course_code": "K01",
                    "status": "CREDITED",
                },
            ],
        }
        enrollment = _dict_to_enrollment(data)
        cp = enrollment.course_progress[0]
        assert cp.assessment is None

    def test_submitted_at_fallback(self):
        """submitted_at als Fallback für completed_at."""
        data = {
            "start_date": "2024-01-01",
            "course_progress": [
                {
                    "course_code": "K01",
                    "status": "GRADED",
                    "assessment": {
                        "submitted_at": "2024-06-01",
                        "grade": 2.0,
                    },
                },
            ],
        }
        enrollment = _dict_to_enrollment(data)
        cp = enrollment.course_progress[0]
        assert cp.assessment.completed_at == date(2024, 6, 1)

    def test_ohne_course_progress_key(self):
        """Fehlender course_progress-Key -> leere Liste."""
        data = {"start_date": "2024-01-01"}
        enrollment = _dict_to_enrollment(data)
        assert enrollment.course_progress == []

    def test_ohne_elective_selections_key(self):
        """Fehlender elective_selections-Key -> leere Liste."""
        data = {"start_date": "2024-01-01"}
        enrollment = _dict_to_enrollment(data)
        assert enrollment.elective_selections == []

    def test_mit_elective_selections(self):
        data = {
            "start_date": "2024-01-01",
            "elective_selections": [
                {
                    "course_code": "WK01",
                    "group_code": "A",
                    "slot_no": 1,
                    "selected_at": "2024-03-15",
                },
            ],
        }
        enrollment = _dict_to_enrollment(data)
        assert len(enrollment.elective_selections) == 1
        sel = enrollment.elective_selections[0]
        assert sel.course_code == "WK01"
        assert sel.group_code == "A"
        assert sel.slot_no == 1

    def test_mit_degree_program(self):
        data = {"start_date": "2024-01-01"}
        dp = DegreeProgram("Test", 180, 6)
        enrollment = _dict_to_enrollment(data, dp)
        assert enrollment.degree_program == dp

    def test_assessment_ohne_beide_datumsfelder(self):
        """Assessment ohne completed_at und submitted_at -> completed_at=None."""
        data = {
            "start_date": "2024-01-01",
            "course_progress": [
                {
                    "course_code": "K01",
                    "status": "GRADED",
                    "assessment": {"grade": 2.0},
                },
            ],
        }
        enrollment = _dict_to_enrollment(data)
        cp = enrollment.course_progress[0]
        assert cp.assessment.completed_at is None


# ---------------------------------------------------------------------------
# Tests: JsonStorage. __init__ und Properties
# ---------------------------------------------------------------------------

class TestJsonStorageInit:
    """Initialisierung und Property-Guards."""

    def test_alle_felder_none(self):
        storage = JsonStorage()
        assert storage._courses is None
        assert storage._student is None
        assert storage._elective_groups is None
        assert storage._elective_catalogs is None

    def test_courses_vor_load_wirft_fehler(self):
        storage = JsonStorage()
        with pytest.raises(RuntimeError, match="courses"):
            _ = storage.courses

    def test_student_vor_load_wirft_fehler(self):
        storage = JsonStorage()
        with pytest.raises(RuntimeError, match="student"):
            _ = storage.student

    def test_elective_groups_vor_load_wirft_fehler(self):
        storage = JsonStorage()
        with pytest.raises(RuntimeError, match="elective_groups"):
            _ = storage.elective_groups

    def test_elective_catalogs_vor_load_wirft_fehler(self):
        storage = JsonStorage()
        with pytest.raises(RuntimeError, match="elective_catalogs"):
            _ = storage.elective_catalogs


# ---------------------------------------------------------------------------
# Tests: JsonStorage. Datei-basierte Operationen
# ---------------------------------------------------------------------------

def _create_reference_data(base: Path) -> None:
    """Erstellt minimale Referenzdaten für Tests."""
    ref = base / "reference"
    ref.mkdir(parents=True, exist_ok=True)

    (ref / "degree_program.json").write_text(
        json.dumps({
            "program_name": "Test B.Sc.",
            "ects_total": 180,
            "semesters_regular": 6,
        }),
        encoding="utf-8",
    )

    (ref / "courses.json").write_text(
        json.dumps([
            {
                "course_code": "K01",
                "title": "Kurs Eins",
                "ects": 5,
                "assessment_type": "EXAM",
                "recommended_semester": 1,
            },
        ]),
        encoding="utf-8",
    )

    # Leere Wahlpflichtkataloge
    for name in ("electives_a.json", "electives_b.json",
                 "electives_c.json", "electives_d.json"):
        (ref / name).write_text("[]", encoding="utf-8")


class TestJsonStorageLoad:
    """load(). Daten laden mit tmp_path."""

    def test_load_ohne_userdaten(self, tmp_path):
        """Ohne user-Ordner -> leeres Enrollment mit degree_program."""
        _create_reference_data(tmp_path)
        storage = JsonStorage()
        enrollment = storage.load(str(tmp_path))
        assert enrollment.degree_program is not None
        assert enrollment.degree_program.program_name == "Test B.Sc."
        assert enrollment.course_progress == []

    def test_load_mit_userdaten(self, tmp_path):
        """Mit user/enrollment.json -> Enrollment wird geladen."""
        _create_reference_data(tmp_path)
        user = tmp_path / "user"
        user.mkdir()

        (user / "student.json").write_text(
            json.dumps({
                "matrikelnummer": "12345",
                "name": "Max",
                "email": "max@test.de",
                "grade_target": 1.7,
            }),
            encoding="utf-8",
        )

        (user / "enrollment.json").write_text(
            json.dumps({
                "start_date": "2024-01-01",
                "course_progress": [
                    {
                        "course_code": "K01",
                        "status": "IN_PROGRESS",
                    },
                ],
            }),
            encoding="utf-8",
        )

        storage = JsonStorage()
        enrollment = storage.load(str(tmp_path))
        assert enrollment.start_date == date(2024, 1, 1)
        assert len(enrollment.course_progress) == 1
        assert storage.student.name == "Max"
        assert storage.student.grade_target == 1.7

    def test_courses_nach_load_verfuegbar(self, tmp_path):
        """Nach load() ist courses-Property verfügbar."""
        _create_reference_data(tmp_path)
        storage = JsonStorage()
        storage.load(str(tmp_path))
        assert len(storage.courses) >= 1
        assert storage.courses[0].course_code == "K01"

    def test_elective_groups_nach_load(self, tmp_path):
        """Nach load() sind elective_groups verfügbar (4 Gruppen)."""
        _create_reference_data(tmp_path)
        storage = JsonStorage()
        storage.load(str(tmp_path))
        assert len(storage.elective_groups) == 4

    def test_elective_catalogs_nach_load(self, tmp_path):
        """Nach load() sind elective_catalogs verfügbar (4 Schlüssel)."""
        _create_reference_data(tmp_path)
        storage = JsonStorage()
        storage.load(str(tmp_path))
        assert set(storage.elective_catalogs.keys()) == {"A", "B", "C", "D"}


class TestJsonStorageSave:
    """save(). Enrollment speichern."""

    def test_save_und_lesen(self, tmp_path):
        """Gespeichertes Enrollment kann gelesen werden."""
        _create_reference_data(tmp_path)
        storage = JsonStorage()
        storage.load(str(tmp_path))

        enrollment = Enrollment(
            start_date=date(2024, 1, 1),
            degree_program=DegreeProgram("Test", 180, 6),
            course_progress=[
                CourseProgress(
                    course_code="K01",
                    status=CourseStatus.GRADED,
                    assessment=Assessment(
                        completed_at=date(2024, 6, 1), grade=1.7,
                    ),
                ),
            ],
        )
        storage.save(str(tmp_path), enrollment)

        p = tmp_path / "user" / "enrollment.json"
        assert p.exists()
        data = json.loads(p.read_text(encoding="utf-8"))
        assert data["start_date"] == "2024-01-01"
        assert len(data["course_progress"]) == 1
        assert data["course_progress"][0]["status"] == "GRADED"


class TestJsonStorageUserDataExists:
    """user_data_exists(). Prüft vorhandene Nutzerdaten."""

    def test_beide_vorhanden(self, tmp_path):
        user = tmp_path / "user"
        user.mkdir()
        (user / "student.json").write_text("{}", encoding="utf-8")
        (user / "enrollment.json").write_text("{}", encoding="utf-8")
        storage = JsonStorage()
        assert storage.user_data_exists(str(tmp_path)) is True

    def test_nur_student(self, tmp_path):
        user = tmp_path / "user"
        user.mkdir()
        (user / "student.json").write_text("{}", encoding="utf-8")
        storage = JsonStorage()
        assert storage.user_data_exists(str(tmp_path)) is False

    def test_nur_enrollment(self, tmp_path):
        user = tmp_path / "user"
        user.mkdir()
        (user / "enrollment.json").write_text("{}", encoding="utf-8")
        storage = JsonStorage()
        assert storage.user_data_exists(str(tmp_path)) is False

    def test_keine_dateien(self, tmp_path):
        storage = JsonStorage()
        assert storage.user_data_exists(str(tmp_path)) is False


class TestJsonStorageSaveStudent:
    """save_student(). Student speichern."""

    def test_save_und_json_pruefen(self, tmp_path):
        storage = JsonStorage()
        student = Student(
            matrikelnummer="12345",
            name="Max Mustermann",
            email="max@test.de",
            grade_target=1.7,
        )
        storage.save_student(str(tmp_path), student)

        p = tmp_path / "user" / "student.json"
        assert p.exists()
        data = json.loads(p.read_text(encoding="utf-8"))
        assert data["name"] == "Max Mustermann"
        assert data["matrikelnummer"] == "12345"
        assert data["email"] == "max@test.de"
        assert data["grade_target"] == 1.7


# ---------------------------------------------------------------------------
# Tests: Private Hilfsmethoden
# ---------------------------------------------------------------------------

class TestLoadDegreeProgram:
    """_load_degree_program. Studiengang laden."""

    def test_laden(self, tmp_path):
        _create_reference_data(tmp_path)
        storage = JsonStorage()
        dp = storage._load_degree_program(tmp_path)
        assert dp.program_name == "Test B.Sc."
        assert dp.ects_total == 180
        assert dp.semesters_regular == 6

    def test_datei_nicht_vorhanden(self, tmp_path):
        storage = JsonStorage()
        with pytest.raises(FileNotFoundError):
            storage._load_degree_program(tmp_path)


class TestLoadCourses:
    """_load_courses. Kurse laden."""

    def test_assessment_type_als_liste(self, tmp_path):
        """assessment_type als Liste -> erster Wert wird genommen."""
        ref = tmp_path / "reference"
        ref.mkdir(parents=True)
        (ref / "courses.json").write_text(
            json.dumps([{
                "course_code": "K01",
                "title": "Test",
                "ects": 5,
                "assessment_type": ["EXAM", "PORTFOLIO"],
                "recommended_semester": 1,
            }]),
            encoding="utf-8",
        )
        storage = JsonStorage()
        courses = storage._load_courses(tmp_path)
        assert courses[0].assessment_type == AssessmentType.EXAM

    def test_invalider_assessment_type(self, tmp_path):
        """Invalider assessment_type -> OTHER-Fallback."""
        ref = tmp_path / "reference"
        ref.mkdir(parents=True)
        (ref / "courses.json").write_text(
            json.dumps([{
                "course_code": "K01",
                "title": "Test",
                "ects": 5,
                "assessment_type": "UNBEKANNT",
            }]),
            encoding="utf-8",
        )
        storage = JsonStorage()
        courses = storage._load_courses(tmp_path)
        assert courses[0].assessment_type == AssessmentType.OTHER

    def test_datei_nicht_vorhanden(self, tmp_path):
        storage = JsonStorage()
        with pytest.raises(FileNotFoundError):
            storage._load_courses(tmp_path)

    def test_leere_assessment_type_liste(self, tmp_path):
        """Leere Liste als assessment_type -> OTHER-Fallback."""
        ref = tmp_path / "reference"
        ref.mkdir(parents=True)
        (ref / "courses.json").write_text(
            json.dumps([{
                "course_code": "K01",
                "title": "Test",
                "ects": 5,
                "assessment_type": [],
            }]),
            encoding="utf-8",
        )
        storage = JsonStorage()
        courses = storage._load_courses(tmp_path)
        assert courses[0].assessment_type == AssessmentType.OTHER


class TestLoadStudent:
    """_load_student. Student laden."""

    def test_mit_grade_target(self, tmp_path):
        user = tmp_path / "user"
        user.mkdir()
        (user / "student.json").write_text(
            json.dumps({
                "matrikelnummer": "12345",
                "name": "Max",
                "email": "max@test.de",
                "grade_target": 1.7,
            }),
            encoding="utf-8",
        )
        storage = JsonStorage()
        student = storage._load_student(tmp_path)
        assert student.name == "Max"
        assert student.grade_target == 1.7

    def test_ohne_grade_target(self, tmp_path):
        """Ohne grade_target -> Default 2.5."""
        user = tmp_path / "user"
        user.mkdir()
        (user / "student.json").write_text(
            json.dumps({
                "matrikelnummer": "12345",
                "name": "Max",
                "email": "max@test.de",
            }),
            encoding="utf-8",
        )
        storage = JsonStorage()
        student = storage._load_student(tmp_path)
        assert student.grade_target == 2.5

    def test_datei_nicht_vorhanden(self, tmp_path):
        """Fehlende student.json -> FileNotFoundError."""
        storage = JsonStorage()
        with pytest.raises(FileNotFoundError):
            storage._load_student(tmp_path)


class TestBuildElectiveGroups:
    """_build_elective_groups. 4 Wahlpflichtgruppen erstellen."""

    def test_vier_gruppen(self):
        storage = JsonStorage()
        groups = storage._build_elective_groups()
        assert len(groups) == 4
        codes = {g.code for g in groups}
        assert codes == {"A", "B", "C", "D"}

    def test_korrekte_slots(self):
        storage = JsonStorage()
        groups = storage._build_elective_groups()
        group_d = next(g for g in groups if g.code == "D")
        assert len(group_d.slots) == 6


class TestLoadElectiveCatalog:
    """_load_elective_catalog. Einzelnen Katalog laden."""

    def test_fehlende_datei_ergibt_leere_liste(self, tmp_path):
        storage = JsonStorage()
        result = storage._load_elective_catalog(tmp_path, "nicht_da.json")
        assert result == []

    def test_valider_katalog(self, tmp_path):
        ref = tmp_path / "reference"
        ref.mkdir(parents=True)
        (ref / "test.json").write_text(
            json.dumps([{
                "course_code": "WK01",
                "title": "Wahlkurs",
                "ects": 5,
                "assessment_type": "EXAM",
            }]),
            encoding="utf-8",
        )
        storage = JsonStorage()
        courses = storage._load_elective_catalog(tmp_path, "test.json")
        assert len(courses) == 1
        assert courses[0].course_code == "WK01"
        assert courses[0].is_elective is True

    def test_invalider_assessment_type(self, tmp_path):
        """Invalider assessment_type -> OTHER-Fallback."""
        ref = tmp_path / "reference"
        ref.mkdir(parents=True)
        (ref / "test.json").write_text(
            json.dumps([{
                "course_code": "WK01",
                "title": "Wahlkurs",
                "ects": 5,
                "assessment_type": "UNBEKANNT",
            }]),
            encoding="utf-8",
        )
        storage = JsonStorage()
        courses = storage._load_elective_catalog(tmp_path, "test.json")
        assert courses[0].assessment_type == AssessmentType.OTHER

    def test_assessment_type_als_liste(self, tmp_path):
        """assessment_type als Liste im Katalog."""
        ref = tmp_path / "reference"
        ref.mkdir(parents=True)
        (ref / "test.json").write_text(
            json.dumps([{
                "course_code": "WK01",
                "title": "Wahlkurs",
                "ects": 5,
                "assessment_type": ["PORTFOLIO"],
            }]),
            encoding="utf-8",
        )
        storage = JsonStorage()
        courses = storage._load_elective_catalog(tmp_path, "test.json")
        assert courses[0].assessment_type == AssessmentType.PORTFOLIO


class TestLoadAllElectiveCatalogs:
    """_load_all_elective_catalogs. Alle 4 Kataloge laden."""

    def test_vier_schluessel(self, tmp_path):
        _create_reference_data(tmp_path)
        storage = JsonStorage()
        catalogs = storage._load_all_elective_catalogs(tmp_path)
        assert set(catalogs.keys()) == {"A", "B", "C", "D"}


class TestMergeCourses:
    """_merge_courses. Pflicht- und Wahlpflichtkurse zusammenführen."""

    def test_none_mandatory(self):
        """Ohne Pflichtkurse -> leere Liste."""
        storage = JsonStorage()
        storage._mandatory_courses = None
        enrollment = Enrollment(start_date=date(2024, 1, 1))
        result = storage._merge_courses(enrollment)
        assert result == []

    def test_none_catalogs(self):
        """Ohne Kataloge -> nur Pflichtkurse."""
        storage = JsonStorage()
        storage._mandatory_courses = [
            Course(
                course_code="K01", title="Test", ects=5,
                assessment_type=AssessmentType.EXAM, is_elective=False,
            ),
        ]
        storage._elective_catalogs = None
        enrollment = Enrollment(start_date=date(2024, 1, 1))
        result = storage._merge_courses(enrollment)
        assert len(result) == 1
        assert result[0].course_code == "K01"

    def test_mit_elective_selections(self, tmp_path):
        """Wahlpflichtkurs-Auswahl wird zum Merge hinzugefügt."""
        _create_reference_data(tmp_path)
        storage = JsonStorage()
        storage.load(str(tmp_path))

        # Wahlpflichtkurs zum Katalog A hinzufügen
        wk = Course(
            course_code="WK01", title="Wahlkurs", ects=5,
            assessment_type=AssessmentType.EXAM, is_elective=True,
        )
        storage._elective_catalogs["A"] = [wk]

        enrollment = Enrollment(
            start_date=date(2024, 1, 1),
            elective_selections=[
                ElectiveSelection(
                    course_code="WK01", group_code="A",
                    slot_no=1, selected_at=date(2024, 3, 15),
                ),
            ],
        )
        result = storage._merge_courses(enrollment)
        wk_codes = [c.course_code for c in result if c.is_elective]
        assert "WK01" in wk_codes

    def test_selection_nicht_im_katalog(self, tmp_path):
        """Selection mit Code der nicht im Katalog ist -> wird übersprungen."""
        _create_reference_data(tmp_path)
        storage = JsonStorage()
        storage.load(str(tmp_path))

        storage._elective_catalogs["A"] = [
            Course(
                course_code="ANDERE", title="Andere", ects=5,
                assessment_type=AssessmentType.EXAM, is_elective=True,
            ),
        ]

        enrollment = Enrollment(
            start_date=date(2024, 1, 1),
            elective_selections=[
                ElectiveSelection(
                    course_code="NICHTDA", group_code="A",
                    slot_no=1, selected_at=date(2024, 3, 15),
                ),
            ],
        )
        result = storage._merge_courses(enrollment)
        wk_codes = [c.course_code for c in result if c.is_elective]
        assert "NICHTDA" not in wk_codes

    def test_selection_zweiter_kurs_im_katalog(self, tmp_path):
        """Zweiter Kurs im Katalog matched die Selection."""
        _create_reference_data(tmp_path)
        storage = JsonStorage()
        storage.load(str(tmp_path))

        wk_other = Course(
            course_code="OTHER", title="Other", ects=5,
            assessment_type=AssessmentType.EXAM, is_elective=True,
        )
        wk_match = Course(
            course_code="WK01", title="Match", ects=5,
            assessment_type=AssessmentType.EXAM, is_elective=True,
        )
        storage._elective_catalogs["A"] = [wk_other, wk_match]

        enrollment = Enrollment(
            start_date=date(2024, 1, 1),
            elective_selections=[
                ElectiveSelection(
                    course_code="WK01", group_code="A",
                    slot_no=1, selected_at=date(2024, 3, 15),
                ),
            ],
        )
        result = storage._merge_courses(enrollment)
        assert any(c.course_code == "WK01" for c in result)
