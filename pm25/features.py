"""Penyiapan fitur dari data harian mentah.

Langkah-langkahnya meniru tahap 5-6 notebook supaya model yang dilatih di notebook
menerima kolom yang persis sama.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

TARGET_COL = "PM25_CAMS_ugm3"

SAT_COLS = ["AOD_Mean", "NO2_Mean", "AER_AI_Mean", "CO_Mean", "O3_Mean", "HCHO_Mean"]
LAG_COLS = ["AOD_Mean", "NO2_Mean", "CO_Mean", "Temp_C", "RH_pct", "Precip_mm",
            "WindSpeed_ms", "BLH_mean_m"]

# Kolom mentah yang wajib ada (hasil ekspor Google Earth Engine). PM2.5 tidak wajib:
# hanya dibutuhkan Skenario B (fitur PM2.5 hari sebelumnya) dan untuk evaluasi.
RAW_REQUIRED = [
    "Tanggal", "KabKota",
    "AOD_Mean", "NO2_Mean", "AER_AI_Mean", "CO_Mean", "O3_Mean", "HCHO_Mean",
    "Temp_C", "RH_pct", "Precip_mm", "Pressure_hPa",
    "u_Wind_ms", "v_Wind_ms", "WindSpeed_ms", "WindDir_deg",
    "BLH_mean_m", "BLH_max_m", "Fire_count", "Fire_count_regional",
]


class DataError(ValueError):
    """Data masukan tidak sesuai format yang diharapkan."""


def cek_kolom(raw: pd.DataFrame) -> None:
    hilang = [c for c in RAW_REQUIRED if c not in raw.columns]
    if hilang:
        raise DataError(
            "Kolom berikut tidak ada di CSV: " + ", ".join(hilang)
            + ". Gunakan file hasil ekspor Google Earth Engine yang sama dengan notebook."
        )


def cek_kontinuitas(df: pd.DataFrame) -> list[str]:
    """Peringatan bila ada tanggal yang terlewat; fitur lag mengandaikan hari berurutan."""
    pesan = []
    for wil, g in df.groupby("KabKota"):
        selisih = g["Tanggal"].sort_values().diff().dt.days.dropna()
        n_lompat = int((selisih > 1).sum())
        if n_lompat:
            pesan.append(f"{wil}: {n_lompat} lompatan tanggal")
    if pesan:
        return ["Ada tanggal yang terlewat, sehingga nilai 'kemarin' bisa keliru: " + "; ".join(pesan)]
    return []


def _dry_spell(s: pd.Series) -> pd.Series:
    out, run = [], 0
    for v in s:
        run = run + 1 if v == 1 else 0
        out.append(run)
    return pd.Series(out, index=s.index)


def build_features(raw: pd.DataFrame, target_col: str = TARGET_COL) -> pd.DataFrame:
    """Kembalikan tabel berisi semua fitur Skenario A dan B (tiap model memilih kolomnya sendiri)."""
    cek_kolom(raw)
    df = raw.copy()
    df["Tanggal"] = pd.to_datetime(df["Tanggal"])
    df = (df.drop_duplicates(["Tanggal", "KabKota"])
            .sort_values(["KabKota", "Tanggal"]).reset_index(drop=True))
    df = df.drop(columns=["SO2_Mean"], errors="ignore")

    # AOD kosong biasanya berarti berawan; kosongnya sendiri adalah informasi.
    df["AOD_missing"] = df["AOD_Mean"].isna().astype(int)

    # Isi nilai satelit kosong dengan nilai hari sebelumnya (maks. 3 hari), tidak pernah dari masa depan.
    df[SAT_COLS] = df.groupby("KabKota")[SAT_COLS].ffill(limit=3)

    rad = np.radians(df["WindDir_deg"])
    df["WindDir_sin"] = np.sin(rad)
    df["WindDir_cos"] = np.cos(rad)

    df["DryDay"] = (df["Precip_mm"] < 1).astype(int)
    g = df.groupby("KabKota")
    df["Precip_3d"] = g["Precip_mm"].transform(lambda s: s.rolling(3, min_periods=1).sum())
    df["DrySpell"] = g["DryDay"].transform(_dry_spell)

    for c in LAG_COLS:
        df[f"{c}_lag1"] = g[c].shift(1)

    if target_col in df.columns:
        gt = df.groupby("KabKota")[target_col]
        df["PM25_lag1"] = gt.shift(1)
        df["PM25_lag2"] = gt.shift(2)
        df["PM25_roll3"] = gt.transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean())
    return df
