"""Entität: Wahlslot (Platz in einer Wahlpflichtgruppe)."""

from dataclasses import dataclass


@dataclass
class ElectiveSlot:
    """Slot in einer Wahlpflichtgruppe mit empfohlenem Semester."""

    slot_no: int
    recommended_semester_no: int
