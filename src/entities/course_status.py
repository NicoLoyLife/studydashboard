"""Enum: Status eines Kursfortschritts."""

from enum import Enum


class CourseStatus(Enum):
    """Status der Bearbeitung eines Kurses."""

    OPEN = "OPEN"
    IN_PROGRESS = "IN_PROGRESS"
    SUBMITTED = "SUBMITTED"
    GRADED = "GRADED"
    CREDITED = "CREDITED"
