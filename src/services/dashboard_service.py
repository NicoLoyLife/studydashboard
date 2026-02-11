"""Service: Dashboard-Zusammenstellung."""

from datetime import date, timedelta

from ..dto import CompletedCourseInfo, DashboardSnapshot, StatusIndicator
from ..entities import Course, CourseStatus, Enrollment
from .deadline_service import DeadlineService
from .grade_service import GradeService
from .prerequisite_service import PrerequisiteService
from .progress_service import ProgressService


class DashboardService:
    """
    Stellt den Dashboard-Zustand aus Noten-, Fortschritts-,
    Fristen- und Voraussetzungs-Services zusammen.
    """

    def __init__(
        self,
        grade_service: GradeService | None = None,
        progress_service: ProgressService | None = None,
        deadline_service: DeadlineService | None = None,
        prerequisite_service: PrerequisiteService | None = None,
    ) -> None:
        self._grade = grade_service or GradeService()
        self._progress = progress_service or ProgressService()
        self._deadline = deadline_service or DeadlineService()
        self._prerequisite = prerequisite_service or PrerequisiteService()

    def build_snapshot(
        self,
        enrollment: Enrollment,
        grade_target: float,
        today: date,
        courses: list[Course],
    ) -> DashboardSnapshot:
        """Erstellt einen vollständigen Dashboard-Snapshot."""
        avg_grade = self._grade.calculate_weighted_average(enrollment, courses)
        grade_status = self._grade.evaluate_grade_status(avg_grade, grade_target)
        ects_remaining = enrollment.ects_remaining(courses)
        days_remaining = enrollment.days_remaining(today)
        actual_90 = self._progress.ects_completed_in_period(
            enrollment, 90, today, courses
        )
        required_90 = self._progress.required_ects_in_period(
            enrollment, 90, today, courses
        )
        risk_status = self._progress.evaluate_risk(enrollment, today, courses)

        # Freigeschaltete Kurse ermitteln
        unlocked_codes = self._prerequisite.unlocked_codes(courses, enrollment)

        deadlines = self._deadline.calculate_deadlines(
            enrollment, today, courses, unlocked_codes
        )
        next_deadline = self._deadline.next_deadline(deadlines)

        # Zusätzliche Kennzahlen
        months_remaining = days_remaining / 30.0 if days_remaining > 0 else 0.0
        ects_per_month = (
            ects_remaining / months_remaining if months_remaining > 0 else 0.0
        )
        days_per_ects = self._deadline.calculate_days_per_ects(
            enrollment, today, courses
        )
        days_per_5_ects = days_per_ects * 5

        plan_status = self._evaluate_plan_status(days_per_5_ects)

        # Benotete Kurse zählen
        graded_courses = sum(
            1 for e in enrollment.course_progress
            if e.status == CourseStatus.GRADED and e.grade is not None
        )
        total_courses = len(courses)

        # Kürzlich abgeschlossene Kurse
        completed_in_period = self._completed_in_period(
            enrollment, 90, today, courses
        )

        return DashboardSnapshot(
            avg_grade=avg_grade,
            grade_status=grade_status,
            ects_remaining=ects_remaining,
            days_remaining=days_remaining,
            actual_ects_last_90_days=actual_90,
            required_ects_last_90_days=required_90,
            risk_status=risk_status,
            next_deadline=next_deadline,
            months_remaining=months_remaining,
            ects_per_month=ects_per_month,
            days_per_5_ects=days_per_5_ects,
            plan_status=plan_status,
            target_grade=grade_target,
            graded_courses=graded_courses,
            total_courses=total_courses,
            all_deadlines=deadlines,
            completed_courses_in_period=completed_in_period,
        )

    @staticmethod
    def _evaluate_plan_status(days_per_5_ects: float) -> StatusIndicator:
        """Bewertet die Machbarkeit des Studienplans anhand Tage pro 5 ECTS."""
        if days_per_5_ects <= 0:
            return StatusIndicator.NONE
        if days_per_5_ects >= 25:
            return StatusIndicator.GREEN
        if days_per_5_ects >= 15:
            return StatusIndicator.YELLOW
        return StatusIndicator.RED

    @staticmethod
    def _completed_in_period(
        enrollment: Enrollment,
        days: int,
        today: date,
        courses: list[Course],
    ) -> list[CompletedCourseInfo]:
        """Kurse, die in den letzten [days] Tagen abgeschlossen wurden."""
        period_start = today - timedelta(days=days)
        course_map = {c.course_code: c for c in courses}

        result: list[CompletedCourseInfo] = []
        for entry in enrollment.course_progress:
            if entry.status != CourseStatus.GRADED:
                continue
            if entry.grade is None or entry.completed_at is None:
                continue
            if not (period_start <= entry.completed_at <= today):
                continue
            course = course_map.get(entry.course_code)
            title = course.title if course else ""
            ects = course.ects if course else 0
            result.append(
                CompletedCourseInfo(
                    course_code=entry.course_code,
                    title=title,
                    completed_at=entry.completed_at,
                    grade=entry.grade,
                    ects=ects,
                )
            )
        return result
