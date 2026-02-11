"""DTO: Snapshot der Dashboard-Daten."""

from __future__ import annotations

from dataclasses import dataclass, field

from .completed_course_info import CompletedCourseInfo
from .course_deadline import CourseDeadline
from .status_indicator import StatusIndicator


@dataclass
class DashboardSnapshot:
    """Snapshot aller Kennzahlen und Status für die Dashboard-Ansicht."""

    avg_grade: float
    grade_status: StatusIndicator
    ects_remaining: int
    days_remaining: int
    actual_ects_last_90_days: int
    required_ects_last_90_days: float
    risk_status: StatusIndicator
    next_deadline: CourseDeadline | None
    months_remaining: float = 0.0
    ects_per_month: float = 0.0
    days_per_5_ects: float = 0.0
    plan_status: StatusIndicator = StatusIndicator.NONE
    target_grade: float = 0.0
    graded_courses: int = 0
    total_courses: int = 0
    all_deadlines: list[CourseDeadline] = field(default_factory=list)
    completed_courses_in_period: list[CompletedCourseInfo] = field(
        default_factory=list
    )
