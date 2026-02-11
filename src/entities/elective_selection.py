"""Entität: Wahl einer Wahlpflichtoption."""

from dataclasses import dataclass
from datetime import date


@dataclass
class ElectiveSelection:
    """Auswahl eines Wahlmoduls zu einem Zeitpunkt."""

    course_code: str
    group_code: str
    slot_no: int
    selected_at: date
