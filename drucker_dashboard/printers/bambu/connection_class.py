"""Bambu-Lab-Anbindung, Teil: connection_class."""

from drucker_dashboard.printers.bambu.connection import PrinterConnectionConnectionMixin
from drucker_dashboard.printers.bambu.mqtt import PrinterConnectionMqttMixin
from drucker_dashboard.printers.bambu.printing import PrinterConnectionPrintingMixin
from drucker_dashboard.printers.bambu.report import PrinterConnectionReportMixin


class PrinterConnection(
    PrinterConnectionConnectionMixin,
    PrinterConnectionMqttMixin,
    PrinterConnectionReportMixin,
    PrinterConnectionPrintingMixin,
):
    """Haelt die MQTT-Verbindung zu einem Bambu Lab Drucker und den
    zuletzt empfangenen, aufbereiteten Status."""
