# -*- coding: utf-8 -*-
"""Shared core exporters for Survey CAD & Kroky Exporter (Lite + Pro)."""
from __future__ import annotations

import csv
import html
import math
from pathlib import Path
from typing import Any

from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsProject,
    QgsVectorLayer,
)


def _utm_zone_from_lon(lon: float) -> int:
    return int((lon + 180.0) / 6.0) + 1


def _to_dms(deg: float, is_lat: bool) -> str:
    hemi = ("N" if deg >= 0 else "S") if is_lat else ("E" if deg >= 0 else "W")
    a = abs(deg)
    d = int(a)
    m_full = (a - d) * 60.0
    m = int(m_full)
    s = (m_full - m) * 60.0
    return f"{d:02d}°{m:02d}'{s:04.1f}\"{hemi}"


def _m2_to_egypt_fqs(area_m2: float) -> tuple[int, int, float]:
    sahm_m2 = 175.035 / 24.0  # 1 feddan = 4200.83 m², 1 qirat = 175.035 m², 1 sahm = 7.293 m²
    total_sahm = area_m2 / sahm_m2
    fed = int(total_sahm // (24 * 24))
    rem = total_sahm - fed * 576
    qir = int(rem // 24)
    sah = rem - qir * 24
    return fed, qir, round(sah, 2)


def _extract_parcels(layer: QgsVectorLayer, max_features: int | None = None) -> list[dict[str, Any]]:
    crs_src = layer.crs()
    wgs84 = QgsCoordinateReferenceSystem("EPSG:4326")
    to_wgs = QgsCoordinateTransform(crs_src, wgs84, QgsProject.instance())

    # Choose metric CRS: keep source if projected, else pick UTM from first feature centroid
    if crs_src.isGeographic():
        first_feat = next(layer.getFeatures(), None)
        lon = first_feat.geometry().centroid().asPoint().x() if first_feat and not first_feat.geometry().isEmpty() else 31.0
        epsg = 32600 + _utm_zone_from_lon(lon)
        metric_crs = QgsCoordinateReferenceSystem(f"EPSG:{epsg}")
        to_metric = QgsCoordinateTransform(crs_src, metric_crs, QgsProject.instance())
        metric_to_wgs = QgsCoordinateTransform(metric_crs, wgs84, QgsProject.instance())
    else:
        metric_crs = crs_src
        to_metric = None
        metric_to_wgs = to_wgs

    id_field = None
    for fld in layer.fields():
        if fld.name().lower() in ("parcel_id", "id", "name", "plot_id", "no", "code"):
            id_field = fld.name()
            break

    parcels: list[dict[str, Any]] = []
    feats = layer.selectedFeatures() if layer.selectedFeatureCount() > 0 else list(layer.getFeatures())
    for idx, f in enumerate(feats):
        if max_features is not None and len(parcels) >= max_features:
            break
        geom = f.geometry()
        if geom.isNull() or geom.isEmpty():
            continue
        g_m = geom
        if to_metric is not None:
            g_m = g_m.__class__(geom)
            g_m.transform(to_metric)

        if g_m.isMultipart():
            polys = g_m.asMultiPolygon()
            ring = polys[0][0] if polys and polys[0] else []
        else:
            poly = g_m.asPolygon()
            ring = poly[0] if poly else []
        if len(ring) < 4:
            continue
        # Remove closing duplicate vertex
        pts_m = [(float(p.x()), float(p.y())) for p in ring[:-1]]
        pts_wgs = []
        for x, y in pts_m:
            gp = geom.__class__.fromPointXY(ring[0].__class__(x, y))
            gp.transform(metric_to_wgs)
            pt = gp.asPoint()
            pts_wgs.append((float(pt.x()), float(pt.y())))

        edges = []
        n = len(pts_m)
        for k in range(n):
            x1, y1 = pts_m[k]
            x2, y2 = pts_m[(k + 1) % n]
            length = math.hypot(x2 - x1, y2 - y1)
            az = (math.degrees(math.atan2(x2 - x1, y2 - y1)) + 360.0) % 360.0
            edges.append((length, az))

        area_m2 = float(abs(g_m.area()))
        pid = str(f[id_field]) if id_field and f[id_field] is not None else f"P-{idx+1:03d}"
        parcels.append({
            "id": pid,
            "crs": metric_crs.authid(),
            "pts_m": pts_m,
            "pts_wgs": pts_wgs,
            "edges": edges,
            "area_m2": area_m2,
            "perimeter_m": sum(e[0] for e in edges),
            "fqs": _m2_to_egypt_fqs(area_m2),
        })
    return parcels


def _write_dxf(parcels: list[dict[str, Any]], out_path: Path) -> None:
    lines = [
        "0", "SECTION", "2", "HEADER", "9", "$ACADVER", "1", "AC1009", "0", "ENDSEC",
        "0", "SECTION", "2", "TABLES", "0", "TABLE", "2", "LAYER", "70", "4",
        "0", "LAYER", "2", "PARCEL_BOUNDARY", "70", "0", "62", "5", "6", "CONTINUOUS",
        "0", "LAYER", "2", "CORNER_POINTS", "70", "0", "62", "1", "6", "CONTINUOUS",
        "0", "LAYER", "2", "EDGE_LENGTH_M", "70", "0", "62", "3", "6", "CONTINUOUS",
        "0", "LAYER", "2", "PARCEL_ID", "70", "0", "62", "2", "6", "CONTINUOUS",
        "0", "ENDTAB", "0", "ENDSEC",
        "0", "SECTION", "2", "ENTITIES",
    ]
    for p in parcels:
        pts = p["pts_m"]
        n = len(pts)
        # Closed polyline on PARCEL_BOUNDARY
        lines += ["0", "POLYLINE", "8", "PARCEL_BOUNDARY", "66", "1", "70", "1"]
        for x, y in pts:
            lines += ["0", "VERTEX", "8", "PARCEL_BOUNDARY", "10", f"{x:.3f}", "20", f"{y:.3f}", "30", "0.0"]
        lines += ["0", "SEQEND"]
        # Corner markers & edge lengths
        for k, (x, y) in enumerate(pts):
            lines += ["0", "CIRCLE", "8", "CORNER_POINTS", "10", f"{x:.3f}", "20", f"{y:.3f}", "30", "0.0", "40", "0.45"]
            lines += ["0", "TEXT", "8", "CORNER_POINTS", "10", f"{x+0.5:.3f}", "20", f"{y+0.5:.3f}", "30", "0.0", "40", "0.9", "1", f"C{k+1}"]
            x2, y2 = pts[(k + 1) % n]
            mx, my = 0.5 * (x + x2), 0.5 * (y + y2)
            elen = p["edges"][k][0]
            lines += ["0", "TEXT", "8", "EDGE_LENGTH_M", "10", f"{mx:.3f}", "20", f"{my:.3f}", "30", "0.0", "40", "0.85", "1", f"{elen:.2f} m"]
        cx = sum(pt[0] for pt in pts) / n
        cy = sum(pt[1] for pt in pts) / n
        lines += ["0", "TEXT", "8", "PARCEL_ID", "10", f"{cx:.3f}", "20", f"{cy:.3f}", "30", "0.0", "40", "1.4", "1", p["id"]]
    lines += ["0", "ENDSEC", "0", "EOF"]
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_kml(parcels: list[dict[str, Any]], out_path: Path) -> None:
    pms = []
    for p in parcels:
        coords = " ".join(f"{lon:.7f},{lat:.7f},0" for lon, lat in p["pts_wgs"] + [p["pts_wgs"][0]])
        fed, qir, sah = p["fqs"]
        desc = f"Area: {p['area_m2']:,.2f} m2 ({fed}F {qir}Q {sah:.2f}S) | Perimeter: {p['perimeter_m']:.2f} m"
        pms.append(
            f"<Placemark><name>{html.escape(p['id'])}</name>"
            f"<description>{html.escape(desc)}</description>"
            f"<Polygon><outerBoundaryIs><LinearRing><coordinates>{coords}</coordinates></LinearRing></outerBoundaryIs></Polygon></Placemark>"
        )
    kml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<kml xmlns="http://www.opengis.net/kml/2.2"><Document><name>Survey CAD &amp; Kroky Export</name>'
        + "".join(pms)
        + "</Document></kml>"
    )
    out_path.write_text(kml, encoding="utf-8")


def _write_csv(parcels: list[dict[str, Any]], out_path: Path, include_dms: bool) -> None:
    with out_path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        hdr = ["Parcel_ID", "Corner", "Easting_X_m", "Northing_Y_m", "Lon_WGS84", "Lat_WGS84", "Edge_Length_m", "Azimuth_deg", "Area_m2"]
        if include_dms:
            hdr += ["Lon_DMS", "Lat_DMS", "Feddan", "Qirat", "Sahm"]
        w.writerow(hdr)
        for p in parcels:
            fed, qir, sah = p["fqs"]
            for k, ((x, y), (lon, lat), (elen, az)) in enumerate(zip(p["pts_m"], p["pts_wgs"], p["edges"]), 1):
                row = [p["id"], f"C{k}", f"{x:.3f}", f"{y:.3f}", f"{lon:.7f}", f"{lat:.7f}", f"{elen:.2f}", f"{az:.1f}", f"{p['area_m2']:.2f}"]
                if include_dms:
                    row += [_to_dms(lon, False), _to_dms(lat, True), fed, qir, f"{sah:.2f}"]
                w.writerow(row)


def _write_html_sheets(parcels: list[dict[str, Any]], out_path: Path, edition_label: str) -> None:
    sheets = []
    for p in parcels:
        pts = p["pts_m"]
        xs = [q[0] for q in pts]
        ys = [q[1] for q in pts]
        xmin, xmax = min(xs), max(xs)
        ymin, ymax = min(ys), max(ys)
        dw = max(xmax - xmin, 1.0)
        dh = max(ymax - ymin, 1.0)
        sw, sh, pad = 520, 300, 40
        sc = min((sw - 2 * pad) / dw, (sh - 2 * pad) / dh)
        cx, cy = 0.5 * (xmin + xmax), 0.5 * (ymin + ymax)
        svg_pts = [(sw * 0.5 + (x - cx) * sc, sh * 0.5 - (y - cy) * sc) for x, y in pts]
        poly_s = " ".join(f"{sx:.1f},{sy:.1f}" for sx, sy in svg_pts)
        ann = []
        n = len(svg_pts)
        for k, (sx, sy) in enumerate(svg_pts):
            ann.append(f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="4" fill="#dc2626"/>')
            ann.append(f'<text x="{sx+7:.1f}" y="{sy-5:.1f}" font-size="10" font-weight="bold" fill="#0f172a">C{k+1}</text>')
            nx, ny = svg_pts[(k + 1) % n]
            ann.append(f'<text x="{0.5*(sx+nx):.1f}" y="{0.5*(sy+ny):.1f}" font-size="9" text-anchor="middle" fill="#0369a1">{p["edges"][k][0]:.2f}m</text>')
        fed, qir, sah = p["fqs"]
        trows = "".join(
            f"<tr><td>C{k+1}</td><td>{x:.3f}</td><td>{y:.3f}</td><td>{elen:.2f} m</td><td>{az:.1f}°</td></tr>"
            for k, ((x, y), (elen, az)) in enumerate(zip(pts, p["edges"]))
        )
        sheets.append(
            f'<div class="sheet">'
            f'<h2>Survey Sheet — Parcel {html.escape(p["id"])} <span>{html.escape(p["crs"])}</span></h2>'
            f'<div class="svgbox"><svg viewBox="0 0 {sw} {sh}" style="width:100%;height:auto;">'
            f'<polygon points="{poly_s}" fill="#e0f2fe" stroke="#0369a1" stroke-width="2"/>'
            + "".join(ann)
            + "</svg></div>"
            f'<div class="meta">Area: <b>{p["area_m2"]:,.2f} m²</b> ({p["area_m2"]/10000:.4f} ha) | '
            f'Egyptian Measure: <b>{fed} F | {qir} Q | {sah:.2f} S</b> | Perimeter: <b>{p["perimeter_m"]:.2f} m</b></div>'
            f"<table><tr><th>Corner</th><th>Easting (X)</th><th>Northing (Y)</th><th>Edge</th><th>Azimuth</th></tr>{trows}</table>"
            f'<div class="foot">Exported by Survey CAD &amp; Kroky Exporter ({html.escape(edition_label)})</div>'
            f"</div>"
        )
    doc = (
        "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'/>"
        "<title>Survey CAD &amp; Kroky Sheets</title>"
        "<style>@page{size:A4;margin:12mm;}body{font-family:Arial,sans-serif;color:#0f172a;background:#f8fafc;}"
        ".sheet{background:#fff;border:2px double #0f172a;padding:16px;margin:0 auto 18px;max-width:740px;page-break-after:always;}"
        ".sheet h2{font-size:17px;border-bottom:2px solid #0f172a;padding-bottom:6px;display:flex;justify-content:space-between;}"
        ".svgbox{border:1px solid #94a3b8;margin:10px 0;background:#fbfcfe;}"
        ".meta{background:#f1f5f9;padding:8px 10px;font-size:12px;margin-bottom:10px;border-left:4px solid #0369a1;}"
        "table{width:100%;border-collapse:collapse;font-size:12px;}th,td{border:1px solid #cbd5e1;padding:5px;text-align:center;}"
        "th{background:#e2e8f0;}.foot{margin-top:10px;font-size:10px;color:#64748b;text-align:right;}</style></head><body>"
        + "".join(sheets)
        + "</body></html>"
    )
    out_path.write_text(doc, encoding="utf-8")


def export_bundle(
    layer: QgsVectorLayer,
    out_dir: Path,
    max_features: int | None = None,
    include_kml: bool = False,
    include_dms: bool = False,
    edition_label: str = "Lite",
) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    parcels = _extract_parcels(layer, max_features=max_features)
    if not parcels:
        raise ValueError("No valid polygon parcels found in layer.")
    dxf_p = out_dir / "survey_parcels.dxf"
    csv_p = out_dir / "survey_coordinates.csv"
    html_p = out_dir / "survey_kroky_sheets.html"
    _write_dxf(parcels, dxf_p)
    _write_csv(parcels, csv_p, include_dms=include_dms)
    _write_html_sheets(parcels, html_p, edition_label=edition_label)
    res: dict[str, Any] = {
        "count": len(parcels),
        "dxf": dxf_p,
        "csv": csv_p,
        "html": html_p,
    }
    if include_kml:
        kml_p = out_dir / "survey_parcels.kml"
        _write_kml(parcels, kml_p)
        res["kml"] = kml_p
    return res
