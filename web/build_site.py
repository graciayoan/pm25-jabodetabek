"""Membuat berkas data untuk situs statis dasbor PM2.5 di web/site/.

Sumbernya paket notebook final (SVM-RBF Skenario A, 11 unit): data/paket_final/ berisi
hasil_untuk_website.csv, jabodetabek_11_unit.geojson, dan tabel_4_*.csv. Model tidak dijalankan
ulang di sini; peluang dan prediksi diambil apa adanya dari notebook. Data satelit tambahan diambil
dari data/Jabodetabek_harian_13wilayah_2023_2026.csv. Semuanya ditulis ke web/site/data/data.js. Font ditanam ke
web/site/assets/fonts.css. Berkas lain di web/site (index.html, style.css, app.js) ditulis
tangan dan tidak diubah oleh skrip ini.

Keduanya dimuat lewat <script> dan <link> biasa, jadi index.html tetap bisa dibuka dengan
klik dua kali tanpa server.

Pemakaian (dari folder pm25_dashboard):
    python web/build_site.py                  # pakai data/ dan data/paket_final/
    python web/build_site.py --root demo      # pakai folder lain
"""
from __future__ import annotations

import argparse
import base64
import json
import math
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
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


PAKET = "paket_final"  # data/paket_final/: salinan output_final/ dari paket notebook final
GABUNG = {"Jakarta Barat-Pusat-Utara": ["Jakarta Barat", "Jakarta Pusat", "Jakarta Utara"]}


def baca_data(root: Path) -> pd.DataFrame:
    """Data GEE mentah 13 kab/kota, dengan Jakarta Barat, Pusat, Utara digabung (rata-rata) seperti di notebook final."""
    gab = root / "data" / "Jabodetabek_harian_13wilayah_2023_2026.csv"
    if not gab.exists():
        raise SystemExit(f"Data tidak ditemukan: {gab}")
    raw = pd.read_csv(gab)
    raw["Tanggal"] = pd.to_datetime(raw["Tanggal"])
    raw = raw.drop_duplicates(["Tanggal", "KabKota"])
    for baru, anggota in GABUNG.items():
        num = raw.select_dtypes("number").columns
        g = raw[raw.KabKota.isin(anggota)].groupby("Tanggal")[num].mean().reset_index()
        g["KabKota"] = baru
        raw = pd.concat([raw[~raw.KabKota.isin(anggota)], g], ignore_index=True)
    return raw.sort_values(["KabKota", "Tanggal"]).reset_index(drop=True)


def baca_hasil(root: Path) -> pd.DataFrame:
    """Prediksi model final (SVM-RBF Skenario A, kalibrasi Platt) dari hasil_untuk_website.csv."""
    f = root / "data" / PAKET / "hasil_untuk_website.csv"
    if not f.exists():
        raise SystemExit(f"Hasil model tidak ditemukan: {f}")
    d = pd.read_csv(f, parse_dates=["Tanggal"])
    return d.drop_duplicates(["Tanggal", "KabKota"]).sort_values(["KabKota", "Tanggal"]).reset_index(drop=True)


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


def _tabel_csv(path: Path) -> dict:
    df = pd.read_csv(path)
    df = df.rename(columns={df.columns[0]: "Baris"}) if df.columns[0].startswith("Unnamed") else df
    return {"cols": list(df.columns),
            "rows": [[None if (isinstance(v, float) and math.isnan(v)) else (v.item() if hasattr(v, "item") else v) for v in r]
                     for r in df.itertuples(index=False)]}


def _pembanding(pk: Path) -> dict:
    """Model pembanding dari Tabel 4.5 dan 4.7 paket final."""
    t5 = pd.read_csv(pk / "tabel_4_5_kinerja_data_uji.csv", index_col=0)
    t7 = pd.read_csv(pk / "tabel_4_7_pembanding_batas_atas.csv", index_col=0)
    baris = [
        ("SVM-RBF Skenario A", t5.loc["SVM-RBF"], "utama"),
        ("Regresi logistik", t5.loc["Regresi logistik"], "dasar"),
        ("RF (ambang terkalibrasi)", t5.loc["Random Forest"], "dasar"),
        ("RF (ambang 0,5)", t5.loc["Random Forest (ambang bawaan 0,5)*"], "dasar"),
        ("Selalu Bahaya", t5.loc["Selalu Bahaya"], "dasar"),
        ("Persistensi H-1", t7.loc["Persistensi H-1"], "lag"),
        ("SVM-RBF Skenario B", t7.loc["SVM-RBF Skenario B"], "lag"),
    ]
    cols = ["Model", "MCC", "ROC-AUC", "Recall", "Precision", "Peran"]
    rows = []
    for n, r, peran in baris:
        auc = r.get("ROC-AUC")
        rows.append([n, float(r["MCC"]), None if pd.isna(auc) else float(auc), float(r["Recall"]), float(r["Precision"]), peran])
    return {"cols": cols, "rows": rows}


def kemas(root: Path) -> dict:
    raw = baca_data(root)
    hasil = baca_hasil(root)
    pk = root / "data" / PAKET

    tgl = pd.date_range(hasil["Tanggal"].min(), hasil["Tanggal"].max(), freq="D")
    kota = sorted(hasil["KabKota"].unique())
    idx = pd.MultiIndex.from_product([kota, tgl], names=["KabKota", "Tanggal"])
    H = hasil.set_index(["KabKota", "Tanggal"]).reindex(idx)
    R = raw.set_index(["KabKota", "Tanggal"]).reindex(idx)

    # ambang peluang: batas antara Prediksi 0 dan 1 di hasil model (skor SVM -0,625 setelah kalibrasi Platt)
    p0 = hasil.loc[hasil.Prediksi == 0, "Peluang_Tidak_Sehat"].max()
    p1 = hasil.loc[hasil.Prediksi == 1, "Peluang_Tidak_Sehat"].min()
    if not p0 < p1:
        raise SystemExit("Prediksi dan peluang di hasil_untuk_website.csv tidak konsisten")
    thr = round((p0 + p1) / 2, 5)

    def per_kota(series, nd, skala=1.0):
        return [_r((series.loc[k].values * skala).tolist(), nd) for k in kota]

    kolom = {
        "pm": (H["PM25_CAMS_ugm3"], 1, 1), "lab": (H["Label_Aktual"], 0, 1), "pa": (H["Peluang_Tidak_Sehat"], 0, 10000), "ispu": (H["ISPU_PM25"], 0, 1),
        "t": (H["Temp_C"], 1, 1), "rh": (H["RH_pct"], 0, 1), "rain": (H["Precip_mm"], 1, 1),
        "ws": (H["WindSpeed_ms"], 2, 1), "wd": (H["WindDir_deg"], 0, 1), "blh": (H["BLH_mean_m"], 0, 1),
        "no2": (R["NO2_Mean"], 1, 1e6), "co": (R["CO_Mean"], 2, 1e3), "o3": (R["O3_Mean"], 1, 1e3),
        "hcho": (R["HCHO_Mean"], 0, 1e6), "aod": (H["AOD_Mean"], 3, 1),
        "fire": (R["Fire_count_regional"], 0, 1),
    }
    series = {k: per_kota(s, nd, sk) for k, (s, nd, sk) in kolom.items()}

    geo_path = pk / "jabodetabek_11_unit.geojson"
    geo = proyeksi_geo(json.loads(geo_path.read_text(encoding="utf-8"))) if geo_path.exists() else None

    imp = None
    imp_csv = pk / "gambar_4_8_data_kepentingan_fitur.csv"
    if imp_csv.exists():
        d = pd.read_csv(imp_csv).sort_values("Penurunan ROC-AUC", ascending=False).head(12)
        imp = [{"f": r.Fitur, "v": round(float(r["Penurunan ROC-AUC"]), 4), "sd": round(float(r["Simpangan"]), 4)} for _, r in d.iterrows()]

    return {
        "meta": {
            "start": tgl[0].strftime("%Y-%m-%d"), "n": len(tgl), "cities": kota,
            "test": int((tgl < pd.Timestamp(TGL_UJI)).sum()),
            "thr": thr, "ugm3": 55.0, "built": datetime.now().strftime("%Y-%m-%d"),
        },
        "s": series,
        "geo": geo,
        "imp": imp,
        "research": {
            "models": _pembanding(pk),
            "boot": _tabel_csv(pk / "tabel_4_6_uji_signifikansi.csv"),
            "season": _tabel_csv(pk / "tabel_4_10_kinerja_per_musim.csv"),
            "ambang": _tabel_csv(pk / "tabel_4_8_sensitivitas_ambang.csv"),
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
