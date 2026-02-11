"""UI-Schicht des Studiendashboards."""

from .cli_app import CliApp
from .dashboard_renderer import DashboardRenderer
from .onboarding import run_onboarding

__all__ = ["CliApp", "DashboardRenderer", "run_onboarding"]
