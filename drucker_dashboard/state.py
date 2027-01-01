"""Die eine Dashboard-Instanz, die sich alle Module teilen."""

from drucker_dashboard import console  # noqa: F401  (Protokollpuffer vor allem anderen)
from drucker_dashboard.dashboard.app_class import DashboardApp
from drucker_dashboard.restore import apply_pending_restore

apply_pending_restore()  # vor dem Laden der Daten

dash = DashboardApp()
