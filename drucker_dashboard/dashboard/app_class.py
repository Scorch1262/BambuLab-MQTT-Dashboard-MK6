"""DashboardApp, Teil: app_class."""

from drucker_dashboard.dashboard.core import DashboardAppCoreMixin
from drucker_dashboard.dashboard.costs import CostsMixin
from drucker_dashboard.dashboard.extras import DashboardAppExtrasMixin
from drucker_dashboard.dashboard.farmbot import DashboardAppFarmbotMixin
from drucker_dashboard.dashboard.history import DashboardAppHistoryMixin
from drucker_dashboard.dashboard.organisation import DashboardAppOrganisationMixin
from drucker_dashboard.dashboard.power import DashboardAppPowerMixin
from drucker_dashboard.dashboard.printers import DashboardAppPrintersMixin
from drucker_dashboard.dashboard.printing import DashboardAppPrintingMixin
from drucker_dashboard.dashboard.queue import DashboardAppQueueMixin
from drucker_dashboard.dashboard.settings import DashboardAppSettingsMixin
from drucker_dashboard.dashboard.status import DashboardAppStatusMixin


class DashboardApp(
    DashboardAppCoreMixin,
    DashboardAppPrintersMixin,
    DashboardAppOrganisationMixin,
    DashboardAppSettingsMixin,
    DashboardAppExtrasMixin,
    DashboardAppFarmbotMixin,
    DashboardAppStatusMixin,
    DashboardAppPrintingMixin,
    DashboardAppHistoryMixin,
    DashboardAppQueueMixin,
    DashboardAppPowerMixin,
    CostsMixin,
):
    """DashboardApp, zusammengesetzt aus den Mixins."""
