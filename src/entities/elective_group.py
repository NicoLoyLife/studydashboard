"""Entität: Wahlpflichtgruppe."""

from dataclasses import dataclass, field

from .elective_slot import ElectiveSlot


@dataclass
class ElectiveGroup:
    """Wahlpflichtgruppe mit erforderlichen ECTS."""

    code: str
    required_ects: int
    slots: list[ElectiveSlot] = field(default_factory=list)
