"""DTO: Status-Ampel (z. B. für Note oder Risiko)."""

from enum import Enum


class StatusIndicator(Enum):
    """Ampel-Status für Noten- und Risiko-Anzeige (GRÜN/GELB/ROT)."""

    GREEN = "GREEN"
    YELLOW = "YELLOW"
    ORANGE = "ORANGE"
    RED = "RED"
    NONE = "NONE"
