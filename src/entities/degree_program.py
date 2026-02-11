"""Entität: Studiengang."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .elective_group import ElectiveGroup


@dataclass
class DegreeProgram:
    """Studiengang mit ECTS-Vorgabe und Regelstudienzeit."""

    program_name: str
    ects_total: int
    semesters_regular: int
    elective_groups: list[ElectiveGroup] = field(default_factory=list)
