"""Testdaten verwalten: Mock-Daten einfügen oder Nutzerdaten leeren.

Aufruf:
    python setup_testdata.py mock    # Beispieldaten einfügen
    python setup_testdata.py clear   # Nutzerdaten komplett leeren
"""

import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent
_USER_DIR = _ROOT / "data" / "user"

# ── Mock-Daten (anonymisiert) ──────────────────────────────────────

MOCK_STUDENT = {
    "matrikelnummer": "IU12345678",
    "name": "Max Mustermann",
    "email": "max@example.org",
    "grade_target": 2.0,
}

MOCK_ENROLLMENT = {
    "start_date": "2024-09-01",
    "course_progress": [
        # ── Semester 1 ──
        {
            "course_code": "IGIS01-01",
            "status": "GRADED",
            "assessment": {"completed_at": "2025-06-01", "grade": 2.7},
        },
        {
            "course_code": "DLBWIRITT01",
            "status": "GRADED",
            "assessment": {"completed_at": "2025-09-01", "grade": 1.3},
        },
        {
            "course_code": "IREN01",
            "status": "GRADED",
            "assessment": {"completed_at": "2025-08-18", "grade": 2.3},
        },
        {
            "course_code": "DLBDSIPWP01_D",
            "status": "GRADED",
            "assessment": {"completed_at": "2025-04-01", "grade": 1.3},
        },
        {
            "course_code": "DLBIHK",
            "status": "SUBMITTED",
            "assessment": None,
        },
        # ── Semester 2 ──
        {
            "course_code": "IPWA01-01",
            "status": "GRADED",
            "assessment": {"completed_at": "2025-05-11", "grade": 1.7},
        },
        {
            "course_code": "DLBCSOOPJ01_D",
            "status": "GRADED",
            "assessment": {"completed_at": "2025-05-02", "grade": 2.7},
        },
        {
            "course_code": "IDBS01",
            "status": "GRADED",
            "assessment": {"completed_at": "2025-03-23", "grade": 2.3},
        },
        {
            "course_code": "ISPE01",
            "status": "GRADED",
            "assessment": {"completed_at": "2025-07-31", "grade": 2.3},
        },
        {
            "course_code": "DLBITPEWP01",
            "status": "GRADED",
            "assessment": {"completed_at": "2025-11-25", "grade": 1.0},
        },
        {
            "course_code": "DLBKA",
            "status": "CREDITED",
            "assessment": None,
        },
        # ── Semester 3 ──
        {
            "course_code": "DLBIADPS01-01",
            "status": "GRADED",
            "assessment": {"completed_at": "2025-10-17", "grade": 1.0},
        },
        {
            "course_code": "DLBSEPDOCD01_D",
            "status": "GRADED",
            "assessment": {"completed_at": "2025-11-27", "grade": 1.0},
        },
        {
            "course_code": "DLBMINPAPCC01",
            "status": "IN_PROGRESS",
            "assessment": None,
        },
        # ── Semester 4 ──
        {
            "course_code": "DLBSEPENIT01_D",
            "status": "SUBMITTED",
            "assessment": None,
        },
        # ── Semester 5 (Wahlpflicht A) ──
        {
            "course_code": "DLBDSOOFPP_D",
            "status": "IN_PROGRESS",
            "assessment": None,
        },
    ],
    "elective_selections": [
        {
            "group_code": "D",
            "slot_no": 1,
            "course_code": "DLBIHK",
            "selected_at": "2026-02-11",
        },
        {
            "group_code": "D",
            "slot_no": 2,
            "course_code": "DLBKA",
            "selected_at": "2026-02-11",
        },
        {
            "group_code": "A",
            "slot_no": 1,
            "course_code": "DLBDSOOFPP_D",
            "selected_at": "2026-02-11",
        },
    ],
}


# ── Aktionen ───────────────────────────────────────────────────────

def mock() -> None:
    """Schreibt anonymisierte Beispieldaten nach data/user/."""
    _USER_DIR.mkdir(parents=True, exist_ok=True)

    student_path = _USER_DIR / "student.json"
    enrollment_path = _USER_DIR / "enrollment.json"

    with open(student_path, "w", encoding="utf-8") as f:
        json.dump(MOCK_STUDENT, f, indent=2, ensure_ascii=False)

    with open(enrollment_path, "w", encoding="utf-8") as f:
        json.dump(MOCK_ENROLLMENT, f, indent=2, ensure_ascii=False)

    print(f"  Mock-Daten geschrieben:")
    print(f"    {student_path}")
    print(f"    {enrollment_path}")
    print()
    print(f"  Student:  {MOCK_STUDENT['name']} ({MOCK_STUDENT['matrikelnummer']})")
    print(f"  Zielnote: {MOCK_STUDENT['grade_target']}")
    print(f"  Start:    {MOCK_ENROLLMENT['start_date']}")
    print(f"  Kurse:    {len(MOCK_ENROLLMENT['course_progress'])} Einträge")
    print(f"  Wahl:     {len(MOCK_ENROLLMENT['elective_selections'])} Auswahlen")


def clear() -> None:
    """Löscht student.json und enrollment.json aus data/user/."""
    student_path = _USER_DIR / "student.json"
    enrollment_path = _USER_DIR / "enrollment.json"

    geloescht = []
    for path in (student_path, enrollment_path):
        if path.exists():
            path.unlink()
            geloescht.append(path.name)

    if geloescht:
        print(f"  Gelöscht: {', '.join(geloescht)}")
        print("  Beim nächsten Start wird das Onboarding ausgeführt.")
    else:
        print("  Keine Nutzerdaten vorhanden. Nichts zu löschen.")


# ── Hauptprogramm ──────────────────────────────────────────────────

def main() -> None:
    if len(sys.argv) < 2 or sys.argv[1] not in ("mock", "clear"):
        print(__doc__)
        sys.exit(1)

    aktion = sys.argv[1]
    print()
    if aktion == "mock":
        mock()
    elif aktion == "clear":
        clear()
    print()


if __name__ == "__main__":
    main()
