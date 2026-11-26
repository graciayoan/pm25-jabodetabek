"""Membuat berkas data untuk situs statis dasbor PM2.5 di web/site/.

Model SVM dijalankan sekali di sini untuk semua wilayah dan tanggal. Hasilnya, bersama data
cuaca, satelit, dan batas wilayah, ditulis ke web/site/data/data.js. Font ditanam ke
web/site/assets/fonts.css. Berkas lain di web/site (index.html, style.css, app.js) ditulis
tangan dan tidak diubah oleh skrip ini.

Keduanya dimuat lewat <script> dan <link> biasa, jadi index.html tetap bisa dibuka dengan
klik dua kali tanpa server.

Pemakaian (dari folder pm25_dashboard):
    python web/build_site.py                  # pakai models/ dan data/
    python web/build_site.py --root demo      # pakai folder lain
"""
from __future__ import annotations

import argparse
import base64
import json
import math
import sys
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from pm25 import features, model, research  # noqa: E402
from pm25.viz import _titik_label  # noqa: E402

TGL_UJI = "2025-07-01"  # awal periode uji di notebook


def _r(arr, nd):
    """Bulatkan dan ubah NaN menjadi None agar bisa ditulis sebagai JSON null."""
    out = []
    for v in arr:
        if v is None or (isinstance(v, float) and math.isnan(v)):
            out.append(None)
        else:
            out.append(round(float(v), nd) if nd else int(round(float(v))))
    return out


def baca_data(root: Path) -> pd.DataFrame:
    data_dir = root / "data"
    gab = data_dir / "Jabodetabek_harian_13wilayah_2023_2026.csv"
    files = [gab] if gab.exists() else sorted(data_dir.glob("*Jabodetabek_harian_20[0-9][0-9].csv"))
    if not files:
        raise SystemExit(f"Data tidak ditemukan di {data_dir}")
    raw = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
    raw["Tanggal"] = pd.to_datetime(raw["Tanggal"])
    return raw.drop_duplicates(["Tanggal", "KabKota"]).sort_values(["KabKota", "Tanggal"]).reset_index(drop=True)


def proyeksi_geo(geo: dict, lebar: float = 800.0) -> dict:
    """GeoJSON (lon/lat) menjadi path SVG. Proyeksi equirectangular dengan koreksi cos(lintang)."""
    pts = []
    for f in geo["features"]:
        g = f["geometry"]
        polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
        for poly in polys:
            for ring in poly:
                pts.extend(ring)
    arr = np.asarray(pts, dtype=float)[:, :2]
    lon0, lat0 = arr[:, 0].min(), arr[:, 1].max()
    kx = math.cos(math.radians(arr[:, 1].mean()))
    w_deg = (arr[:, 0].max() - lon0) * kx
    s = lebar / w_deg
    tinggi = (lat0 - arr[:, 1].min()) * s

    def xy(lon, lat):
        return (lon - lon0) * kx * s, (lat0 - lat) * s

    regions = []
    for f in geo["features"]:
        nama = f["properties"].get("KabKota", "")
        g = f["geometry"]
        polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
        d = []
        for poly in polys:
            for ring in poly:
                last = None
                seg = []
                for lon, lat, *_ in ring:
                    x, y = xy(lon, lat)
                    if last is None or abs(x - last[0]) + abs(y - last[1]) > 0.9:
                        seg.append(f"{x:.1f},{y:.1f}")
                        last = (x, y)
                if len(seg) >= 3:
                    d.append("M" + "L".join(seg) + "Z")
        terbesar = max(polys, key=lambda p: abs(_luas(p[0])))
        lx, ly = _titik_label(terbesar)
        x, y = xy(lx, ly)
        regions.append({"name": nama, "d": "".join(d), "lx": round(x, 1), "ly": round(y, 1)})
    return {"w": round(lebar, 1), "h": round(tinggi, 1), "regions": regions}


def _luas(ring) -> float:
    p = np.asarray(ring, dtype=float)[:, :2]
    return float((p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]).sum() / 2)


def kemas(root: Path) -> dict:
    raw = baca_data(root)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        bA = model.load_bundle(root / "models" / "model_svm_skenarioA.joblib")
        bB = model.load_bundle(root / "models" / "model_svm_skenarioB.joblib")
        feats = features.build_features(raw, bA["target"])
        pA = model.prediksi(feats, bA)
        pB = model.prediksi(feats, bB)

    tgl = pd.date_range(raw["Tanggal"].min(), raw["Tanggal"].max(), freq="D")
    kota = sorted(raw["KabKota"].unique())
    idx = pd.MultiIndex.from_product([kota, tgl], names=["KabKota", "Tanggal"])
    full = raw.set_index(["KabKota", "Tanggal"]).reindex(idx)
    PA = pA.set_index(["KabKota", "Tanggal"])["P_Bahaya"].reindex(idx)
    PB = pB.set_index(["KabKota", "Tanggal"])["P_Bahaya"].reindex(idx)

    def per_kota(series, nd, skala=1.0):
        return [_r((series.loc[k].values * skala).tolist(), nd) for k in kota]

    tgt = bA["target"]
    kolom = {
        "pm": (full[tgt], 1, 1), "pa": (PA, 0, 1000), "pb": (PB, 0, 1000),
        "t": (full["Temp_C"], 1, 1), "rh": (full["RH_pct"], 0, 1), "rain": (full["Precip_mm"], 1, 1),
        "ws": (full["WindSpeed_ms"], 2, 1), "wd": (full["WindDir_deg"], 0, 1), "blh": (full["BLH_mean_m"], 0, 1),
        "no2": (full["NO2_Mean"], 1, 1e6), "co": (full["CO_Mean"], 2, 1e3), "o3": (full["O3_Mean"], 1, 1e3),
        "hcho": (full["HCHO_Mean"], 0, 1e6), "aod": (full["AOD_Mean"], 3, 1),
        "fire": (full["Fire_count_regional"], 0, 1),
    }
    series = {k: per_kota(s, nd, sk) for k, (s, nd, sk) in kolom.items()}

    geo_path = root / "data" / "jabodetabek_13_kabkota.geojson"
    geo = proyeksi_geo(json.loads(geo_path.read_text(encoding="utf-8"))) if geo_path.exists() else None

    imp = None
    imp_csv = root / "data" / "kepentingan_fitur.csv"
    if imp_csv.exists():
        d = pd.read_csv(imp_csv).sort_values("penurunan_AUC", ascending=False).head(12)
        imp = [{"f": r.fitur, "v": round(float(r.penurunan_AUC), 4), "sd": round(float(r["std"]), 4)} for _, r in d.iterrows()]

    def tabel(df):
        return {"cols": list(df.columns), "rows": [[None if (isinstance(v, float) and math.isnan(v)) else v for v in r]
                                                   for r in df.itertuples(index=False)]}

    return {
        "meta": {
            "start": tgl[0].strftime("%Y-%m-%d"), "n": len(tgl), "cities": kota,
            "test": int((tgl < pd.Timestamp(TGL_UJI)).sum()),
            "thrA": float(bA["decision_threshold"]), "thrB": float(bB["decision_threshold"]),
            "ugm3": float(bA["threshold_ugm3"]), "built": datetime.now().strftime("%Y-%m-%d"),
        },
        "s": series,
        "geo": geo,
        "imp": imp,
        "research": {
            "models": tabel(research.model_pembanding()),
            "boot": tabel(research.uji_signifikansi()),
            "ambang": tabel(research.sensitivitas_ambang()),
        },
    }


def font_css() -> str:
    """Font Inter (subset, OFL 1.1) ditanam sebagai data URI: peramban menolak memuat font dari file://."""
    fonts = HERE / "fonts"
    out = ["/* Dibuat oleh web/build_site.py dari web/fonts/. Jangan diubah manual. Lisensi: web/fonts/LICENSE-Inter.txt */"]
    for fam, berkas, w in [("Inter", "Inter-Regular.woff", 400), ("Inter", "Inter-SemiBold.woff", 600),
                           ("Inter Display", "InterDisplay-SemiBold.woff", 600),
                           ("Inter Display", "InterDisplay-ExtraBold.woff", 800)]:
        p = fonts / berkas
        if p.exists():
            b64 = base64.b64encode(p.read_bytes()).decode()
            out.append(f"@font-face{{font-family:'{fam}';font-weight:{w};font-style:normal;font-display:swap;"
                       f"src:url(data:font/woff;base64,{b64}) format('woff')}}")
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(HERE.parent))
    ap.add_argument("--site", default=str(HERE / "site"), help="folder situs (berisi index.html)")
    a = ap.parse_args()
    site = Path(a.site)
    if not (site / "index.html").exists():
        raise SystemExit(f"{site / 'index.html'} tidak ditemukan")
    paket = kemas(Path(a.root))
    data = json.dumps(paket, separators=(",", ":"), ensure_ascii=False)
    (site / "data").mkdir(parents=True, exist_ok=True)
    (site / "assets").mkdir(parents=True, exist_ok=True)
    out = site / "data" / "data.js"
    out.write_text("/* Dibuat oleh web/build_site.py. Jangan diubah manual. */\nwindow.PM25_DATA=" + data + ";\n", encoding="utf-8")
    (site / "assets" / "fonts.css").write_text(font_css() + "\n", encoding="utf-8")
    print(f"Selesai: {out} ({out.stat().st_size / 1e6:.1f} MB), {paket['meta']['n']} hari x {len(paket['meta']['cities'])} wilayah")


if __name__ == "__main__":
    main()
