"""Entitäten des Studiendashboards."""

from .course_status import CourseStatus
from .assessment_type import AssessmentType
from .student import Student
from .degree_program import DegreeProgram
from .enrollment import Enrollment
from .course import Course
from .course_progress import CourseProgress
from .assessment import Assessment
from .elective_group import ElectiveGroup
from .elective_slot import ElectiveSlot
from .elective_selection import ElectiveSelection

__all__ = [
    "CourseStatus",
    "AssessmentType",
    "Student",
    "DegreeProgram",
    "Enrollment",
    "Course",
    "CourseProgress",
    "Assessment",
    "ElectiveGroup",
    "ElectiveSlot",
    "ElectiveSelection",
]
