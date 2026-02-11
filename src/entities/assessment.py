"""Entität: Prüfung/Leistungsnachweis."""

from dataclasses import dataclass
from datetime import date


@dataclass
class Assessment:
    """Prüfung oder Leistungsnachweis."""

    completed_at: date | None
    grade: float | None

    def is_passed(self) -> bool:
        """Bestanden, wenn Note vergeben und <= 4.0."""
        return self.grade is not None and self.grade <= 4.0
