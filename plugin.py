# -*- coding: utf-8 -*-
from __future__ import annotations

from pathlib import Path

from qgis.core import QgsWkbTypes
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QAction, QFileDialog, QMessageBox

from .export_core import export_bundle

PRO_URL = "https://thequantomist.gumroad.com/l/survey-cad-kroky-pro"


class SurveyCadKrokyLitePlugin:
    def __init__(self, iface):
        self.iface = iface
        self.action = None
        self.plugin_dir = Path(__file__).resolve().parent

    def initGui(self) -> None:
        icon = QIcon(str(self.plugin_dir / "icon.png"))
        self.action = QAction(icon, "Survey CAD & Kroky Exporter (Lite)", self.iface.mainWindow())
        self.action.triggered.connect(self.run)
        self.iface.addPluginToVectorMenu("&Survey CAD & Kroky Lite", self.action)
        self.iface.addToolBarIcon(self.action)

    def unload(self) -> None:
        if self.action:
            self.iface.removePluginVectorMenu("&Survey CAD & Kroky Lite", self.action)
            self.iface.removeToolBarIcon(self.action)
            self.action = None

    def run(self) -> None:
        layer = self.iface.activeLayer()
        if not layer or layer.geometryType() != QgsWkbTypes.GeometryType.PolygonGeometry:
            QMessageBox.warning(
                self.iface.mainWindow(),
                "Survey CAD & Kroky Lite",
                "Please select a polygon vector layer first.",
            )
            return

        out_dir = QFileDialog.getExistingDirectory(
            self.iface.mainWindow(),
            "Select Output Folder for DXF / CSV / Survey Sheet",
        )
        if not out_dir:
            return

        try:
            res = export_bundle(
                layer,
                Path(out_dir),
                max_features=3,
                include_kml=False,
                include_dms=False,
                edition_label="Lite (Max 3 Parcels)",
            )
            QMessageBox.information(
                self.iface.mainWindow(),
                "Export Complete — Lite Edition",
                f"Exported {res['count']} parcel(s) to:\n"
                f"• {res['dxf'].name}\n• {res['csv'].name}\n• {res['html'].name}\n\n"
                f"Need unlimited batch DXF, Google Earth KML & WGS84 DMS schedules?\nUpgrade to Pro ($29): {PRO_URL}",
            )
        except Exception as exc:
            QMessageBox.critical(self.iface.mainWindow(), "Export Error", str(exc))
