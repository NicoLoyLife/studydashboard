"""Enum: Prüfungsform."""

from enum import Enum


class AssessmentType(Enum):
    """Prüfungsform."""

    EXAM = "EXAM"  # Klausur
    ADVANCED_WORKBOOK = "ADVANCED_WORKBOOK"  # Advanced Workbook
    PORTFOLIO = "PORTFOLIO"  # Portfolio
    PROJECT_PRESENTATION = "PROJECT_PRESENTATION"  # Projektpräsentation
    CASE_STUDY = "CASE_STUDY"  # Fallstudie
    TERM_PAPER = "TERM_PAPER"  # Seminararbeit
    PROJECT_REPORT = "PROJECT_REPORT"  # Projektbericht
    THESIS = "THESIS"  # Abschlussarbeit/Bachelor-/Masterarbeit
    COLLOQUIUM = "COLLOQUIUM"  # Kolloquium
    CREATIVE_WORKBOOK = "CREATIVE_WORKBOOK"  # Creative Workbook
    ESSAY = "ESSAY"  # Hausarbeit
    SUBJECT_PRESENTATION = "SUBJECT_PRESENTATION"  # Fachpräsentation
    OTHER = "OTHER"  # Sonstige, z.B. bei Studium Generale
