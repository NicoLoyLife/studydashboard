"""Entität: Student."""

from dataclasses import dataclass


@dataclass
class Student:
    """Studierender."""

    matrikelnummer: str
    name: str
    email: str
    grade_target: float = 2.5
