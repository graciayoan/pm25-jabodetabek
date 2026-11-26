"""Memuat model dari notebook, memprediksi, memberi zona risiko, dan mengevaluasi."""
from __future__ import annotations

from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import (accuracy_score, confusion_matrix, f1_score, matthews_corrcoef,
                             precision_score, recall_score, roc_auc_score)

from .features import TARGET_COL

ZONA = ["Rendah", "Waspada", "Tinggi"]
BATAS_RENDAH = 0.33  # sama dengan peta zona risiko di notebook


class ModelError(RuntimeError):
    """File model tidak bisa dipakai."""


def load_bundle(path: str | Path) -> dict:
    """Muat berkas .joblib yang disimpan tahap 16 notebook.

    Catatan keamanan: joblib memakai pickle, jadi hanya muat berkas dari sumber tepercaya.
    """
    try:
        b = joblib.load(path)
    except Exception as e:  # versi scikit-learn berbeda, berkas rusak, dll.
        raise ModelError(
            f"Model gagal dimuat ({type(e).__name__}: {e}). Pastikan versi scikit-learn "
            "sama dengan yang dipakai saat melatih di notebook."
        ) from e
    perlu = {"model", "features", "decision_threshold"}
    if not isinstance(b, dict) or perlu - set(b):
        raise ModelError("Isi berkas model tidak dikenali. Gunakan berkas dari tahap 16 notebook.")
    b.setdefault("threshold_ugm3", 55.0)
    b.setdefault("target", TARGET_COL)
    return b


def butuh_pm25(bundle: dict) -> bool:
    return any(f.startswith("PM25_") for f in bundle["features"])


def zona(p: np.ndarray, ambang: float) -> np.ndarray:
    """Rendah < 0,33 | Waspada 0,33 sampai ambang | Tinggi >= ambang (diprediksi Bahaya)."""
    p = np.asarray(p, dtype=float)
    return np.select([p >= ambang, p >= min(BATAS_RENDAH, ambang)], ["Tinggi", "Waspada"], default="Rendah")


def prediksi(feats: pd.DataFrame, bundle: dict) -> pd.DataFrame:
    kolom = list(bundle["features"])
    hilang = [c for c in kolom if c not in feats.columns]
    if hilang:
        if any(c.startswith("PM25_") for c in hilang):
            raise ModelError(
                "Skenario B butuh kolom PM25_CAMS_ugm3 di CSV (nilai PM2.5 hari-hari sebelumnya). "
                "Pilih Skenario A atau tambahkan kolom itu."
            )
        raise ModelError("Fitur berikut tidak terbentuk: " + ", ".join(hilang))

    d = feats.copy()
    if butuh_pm25(bundle):
        # PM2.5 kemarin yang kosong tidak boleh diisi median: hasilnya menyesatkan.
        d = d.dropna(subset=["PM25_lag1"])
    if d.empty:
        raise ModelError("Tidak ada baris yang bisa diprediksi (data terlalu pendek).")

    p = bundle["model"].predict_proba(d[kolom])[:, 1]
    amb = float(bundle["decision_threshold"])
    out = d[["Tanggal", "KabKota"]].copy()
    out["P_Bahaya"] = p
    out["Pred"] = (p >= amb).astype(int)
    out["Zona"] = zona(p, amb)
    tgt = bundle["target"]
    if tgt in d.columns:
        out[tgt] = d[tgt].values
        out["Label"] = np.where(d[tgt].isna(), np.nan, (d[tgt] > bundle["threshold_ugm3"]).astype(float))
    return out.reset_index(drop=True)


def evaluasi(pred: pd.DataFrame) -> dict | None:
    """Metrik pada baris yang punya label aktual. None bila tidak ada label."""
    if "Label" not in pred.columns:
        return None
    d = pred.dropna(subset=["Label"])
    if d.empty:
        return None
    y, yp = d["Label"].astype(int).values, d["Pred"].values
    cm = confusion_matrix(y, yp, labels=[0, 1])
    ada_dua_kelas = len(np.unique(y)) > 1
    return {
        "n": len(d),
        "Akurasi": accuracy_score(y, yp),
        "Precision": precision_score(y, yp, zero_division=0),
        "Recall": recall_score(y, yp, zero_division=0),
        "F1": f1_score(y, yp, zero_division=0),
        "MCC": matthews_corrcoef(y, yp) if ada_dua_kelas else float("nan"),
        "ROC-AUC": roc_auc_score(y, d["P_Bahaya"]) if ada_dua_kelas else float("nan"),
        "cm": cm,
        "pct_bahaya": float(y.mean() * 100),
    }


def per_wilayah(pred: pd.DataFrame) -> pd.DataFrame | None:
    if "Label" not in pred.columns:
        return None
    rows = []
    for w, g in pred.dropna(subset=["Label"]).groupby("KabKota"):
        y, yp = g["Label"].astype(int).values, g["Pred"].values
        rows.append({
            "Wilayah": w, "Hari": len(g), "% Bahaya aktual": y.mean() * 100,
            "% diprediksi Bahaya": yp.mean() * 100,
            "Precision": precision_score(y, yp, zero_division=0),
            "Recall": recall_score(y, yp, zero_division=0),
            "MCC": matthews_corrcoef(y, yp) if len(np.unique(y)) > 1 else np.nan,
        })
    return pd.DataFrame(rows).sort_values("MCC", ascending=False).reset_index(drop=True)
