"""Membuat data, GeoJSON, dan model SINTETIS untuk menguji dasbor tanpa data asli.

Hasilnya bukan data nyata dan tidak boleh dilaporkan sebagai hasil penelitian.
Pemakaian:  python tools/buat_demo.py [folder_tujuan]
Lalu jalankan dasbor:  PM25_ROOT=<folder_tujuan> streamlit run app.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pm25 import features  # noqa: E402

WILAYAH = ["Bekasi", "Bogor", "Depok", "Jakarta Barat", "Jakarta Pusat", "Jakarta Selatan", "Jakarta Timur",
           "Jakarta Utara", "Kota Bekasi", "Kota Bogor", "Kota Tangerang", "Tangerang", "Tangerang Selatan"]


def data_sintetis(mulai="2024-06-01", hari=420, seed=7) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    tgl = pd.date_range(mulai, periods=hari)
    musim = np.sin(2 * np.pi * (tgl.dayofyear.values - 150) / 365)  # kemarau tinggi
    rows = []
    for i, w in enumerate(WILAYAH):
        ar = np.zeros(hari)
        for t in range(1, hari):
            ar[t] = 0.8 * ar[t - 1] + rng.normal(0, 7)
        wind = np.clip(1.7 - 0.5 * musim + rng.normal(0, 0.4, hari), 0.4, None)
        pm = np.clip(62 + 28 * musim - 14 * (wind - 1.7) + ar + i, 6, None)
        d = pd.DataFrame({
            "Tanggal": tgl, "KabKota": w,
            "AOD_Mean": np.where(rng.random(hari) < 0.45, np.nan, 0.3 + 0.004 * pm + rng.normal(0, 0.05, hari)),
            "NO2_Mean": np.where(rng.random(hari) < 0.4, np.nan, 5e-5 + 1e-6 * pm + rng.normal(0, 1e-5, hari)),
            "AER_AI_Mean": -0.6 + 0.01 * (pm - 60) + rng.normal(0, 0.3, hari),
            "CO_Mean": np.where(rng.random(hari) < 0.3, np.nan, 0.033 + 1e-4 * pm + rng.normal(0, 0.002, hari)),
            "O3_Mean": 0.116 + rng.normal(0, 0.003, hari),
            "HCHO_Mean": np.where(rng.random(hari) < 0.3, np.nan, 2.7e-4 + rng.normal(0, 3e-5, hari)),
            "Temp_C": 26.5 + 1.5 * musim + rng.normal(0, 0.6, hari),
            "RH_pct": 81 - 7 * musim + rng.normal(0, 3, hari),
            "Precip_mm": np.clip(6 - 6 * musim + rng.normal(0, 6, hari), 0, None),
            "Pressure_hPa": 999 + rng.normal(0, 2, hari),
            "u_Wind_ms": rng.normal(0.2, 1.0, hari), "v_Wind_ms": rng.normal(0, 0.8, hari),
            "WindSpeed_ms": wind, "WindDir_deg": rng.uniform(0, 360, hari),
            "BLH_mean_m": 400 + 40 * musim + rng.normal(0, 40, hari),
            "BLH_max_m": 1080 + 100 * musim + rng.normal(0, 100, hari),
            "Fire_count": rng.poisson(0.05, hari).astype(float),
            "Fire_count_regional": rng.poisson(13, hari).astype(float),
            "PM25_CAMS_ugm3": pm,
        })
        rows.append(d)
    return pd.concat(rows, ignore_index=True)


def geojson_sintetis() -> dict:
    """Kotak-kotak sederhana, satu per wilayah. Bukan batas administrasi asli."""
    feats = []
    for i, w in enumerate(WILAYAH):
        r, c = divmod(i, 4)
        x0, y0 = 106.5 + c * 0.2, -6.0 - r * 0.2
        ring = [[x0, y0], [x0 + 0.19, y0], [x0 + 0.19, y0 - 0.19], [x0, y0 - 0.19], [x0, y0]]
        feats.append({"type": "Feature", "properties": {"KabKota": w},
                      "geometry": {"type": "Polygon", "coordinates": [ring]}})
    return {"type": "FeatureCollection", "features": feats}


def latih(df: pd.DataFrame, kolom: list[str], ambang: float, seed=42) -> dict:
    """Latih SVM-RBF dengan pipeline yang sama seperti notebook (C dan gamma contoh)."""
    f = features.build_features(df)
    f = f.dropna(subset=["PM25_lag1"])
    f = f.iloc[:: 2]  # kurangi baris agar cepat
    y = (f["PM25_CAMS_ugm3"] > 55).astype(int)
    pipe = Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler()),
                     ("svm", SVC(kernel="rbf", C=100, gamma=0.001, class_weight="balanced",
                                 probability=True, random_state=seed))])
    pipe.fit(f[kolom], y)
    return {"model": pipe, "features": kolom, "threshold_ugm3": 55.0, "decision_threshold": ambang,
            "params": {"svm__C": 100, "svm__gamma": 0.001}, "target": "PM25_CAMS_ugm3"}


def buat(tujuan: Path) -> None:
    (tujuan / "models").mkdir(parents=True, exist_ok=True)
    (tujuan / "data").mkdir(parents=True, exist_ok=True)
    df = data_sintetis()
    df.to_csv(tujuan / "data" / "Jabodetabek_harian_13wilayah_2023_2026.csv", index=False)
    (tujuan / "data" / "jabodetabek_13_kabkota.geojson").write_text(json.dumps(geojson_sintetis()), encoding="utf-8")

    # Susun daftar fitur persis seperti notebook (31 fitur A, 34 fitur B).
    feat_a = (["AOD_Mean", "AOD_missing", "NO2_Mean", "AER_AI_Mean", "CO_Mean", "O3_Mean", "HCHO_Mean",
               "Temp_C", "RH_pct", "Precip_mm", "Pressure_hPa", "u_Wind_ms", "v_Wind_ms", "WindSpeed_ms",
               "WindDir_sin", "WindDir_cos", "BLH_mean_m", "BLH_max_m", "Fire_count", "Fire_count_regional",
               "DryDay", "Precip_3d", "DrySpell"] + [f"{c}_lag1" for c in features.LAG_COLS])
    feat_b = feat_a + ["PM25_lag1", "PM25_lag2", "PM25_roll3"]
    assert len(feat_a) == 31 and len(feat_b) == 34
    joblib.dump(latih(df, feat_a, 0.57), tujuan / "models" / "model_svm_skenarioA.joblib")
    joblib.dump(latih(df, feat_b, 0.48), tujuan / "models" / "model_svm_skenarioB.joblib")
    print("Demo sintetis dibuat di", tujuan)


if __name__ == "__main__":
    buat(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("demo"))
