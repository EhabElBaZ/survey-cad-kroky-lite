# Survey CAD & Kroky Exporter (Lite) — QGIS 3.28 – 4.x

Free, lightweight PyQGIS plugin to export polygon parcel layers directly from QGIS into CAD, spreadsheet schedules, and printable cadastral sheets — zero external dependencies.

## Features (Lite — Free, GPL-2.0-or-later)
- **4-Layer AutoCAD R2000 `.DXF`** (`PARCEL_BOUNDARY`, `CORNER_POINTS`, `EDGE_LENGTH_M`, `PARCEL_ID`)
- **Coordinate & Edge Schedule `.CSV`** (projected `X/Y`, `WGS84 Lat/Lon`, edge length, azimuth, area)
- **Printable A4 Cadastral Survey Sheets `.HTML`** (`m²`, `ha`, and `Feddan | Qirat | Sahm`)

## Installation & Usage Inside QGIS
1. Install from the official QGIS Plugin Repository (**Plugins → Manage and Install Plugins → Survey CAD & Kroky Exporter Lite**), or install from ZIP.
2. Open **`Vector → Survey CAD & Kroky Exporter Lite`**.
3. Choose your parcel polygon layer, configure output folder and parcel ID field, then export `.DXF`, `.CSV`, or printable `.HTML`.

*Lite Edition exports up to 3 parcels per run.*

## Upgrade to Pro (Unlimited Batch Export + KML + DMS)
- Unlimited batch parcel export across large cadastral layers
- Google Earth `.KML` export with parcel labels
- Full `WGS84` Degrees-Minutes-Seconds (`DMS`) coordinate schedules
- Automated A4 cadastral sheet generation

- **[Survey CAD & Kroky Exporter Pro ($29 on Gumroad)](https://thequantomist.gumroad.com/l/survey-cad-kroky-pro)**
- **[GIS & Survey Automation Mega Bundle — 4 Tools in 1 ($49, Save 54%)](https://thequantomist.gumroad.com/l/gis-automation-mega-bundle)**
- **[PyQGIS & Geospatial Automation Scripts Pack — 40 Qt6-Safe Scripts ($19)](https://thequantomist.gumroad.com/l/pyqgis-automation-pack)**
- **[Full Engineering Portfolio & Tools](https://ehabelbaz.github.io/)**

## License
GNU General Public License v2.0 or later (`GPL-2.0-or-later`).

---
**Direct Download (Clean Release):** [v1.0.0 ZIP](https://github.com/EhabElBaZ/survey-cad-kroky-lite/releases/tag/v1.0.0) — Launch offer: use code **`QUANTOMIST20`** for 20% off Pro on Gumroad.
