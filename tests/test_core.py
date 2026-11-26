"""Uji logika inti dengan model dan data sintetis (jalankan: python tests/test_core.py [folder_demo])."""
from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pm25 import features, model, research, viz  # noqa: E402

warnings.filterwarnings("ignore")
ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/tmp/demo_root")
OUT = Path("/tmp/demo_figs")
OUT.mkdir(exist_ok=True)


def muat():
    raw = pd.read_csv(ROOT / "data" / "Jabodetabek_harian_13wilayah_2023_2026.csv")
    return raw


def test_fitur_meniru_notebook():
    raw = muat()
    f = features.build_features(raw)
    # lag harus berasal dari hari sebelumnya di wilayah yang sama
    w = f[f.KabKota == "Depok"].reset_index(drop=True)
    assert np.isclose(w.loc[5, "PM25_lag1"], w.loc[4, "PM25_CAMS_ugm3"])
    assert np.isclose(w.loc[5, "PM25_lag2"], w.loc[3, "PM25_CAMS_ugm3"])
    assert np.isclose(w.loc[5, "PM25_roll3"], w.loc[2:4, "PM25_CAMS_ugm3"].mean())
    assert np.isnan(w.loc[0, "PM25_lag1"])
    # hari pertama tiap wilayah tidak bocor dari wilayah sebelumnya
    pertama = f.groupby("KabKota").head(1)
    assert pertama["PM25_lag1"].isna().all()
    # hari kering berturut-turut
    assert (w["DrySpell"] >= 0).all()
    kering = (w["Precip_mm"] < 1).astype(int).values
    run = 0
    for i, v in enumerate(kering):
        run = run + 1 if v else 0
        assert w.loc[i, "DrySpell"] == run
    # arah angin: sin^2 + cos^2 = 1
    assert np.allclose(f["WindDir_sin"] ** 2 + f["WindDir_cos"] ** 2, 1)
    # SO2 dibuang
    assert "SO2_Mean" not in f.columns
    print("ok  fitur")


def test_ffill_maks_3_hari():
    raw = muat()
    d = raw[raw.KabKota == "Depok"].copy().reset_index(drop=True)
    d.loc[10:20, "AOD_Mean"] = np.nan  # 11 hari kosong berturut-turut
    d.loc[9, "AOD_Mean"] = 0.5
    f = features.build_features(d)
    f = f.reset_index(drop=True)
    assert (f.loc[10:12, "AOD_Mean"] == 0.5).all()
    assert f.loc[13:20, "AOD_Mean"].isna().all()
    print("ok  ffill maksimum 3 hari")


def test_prediksi_dan_zona():
    raw = muat()
    f = features.build_features(raw)
    for nama, ambang in [("A", 0.57), ("B", 0.48)]:
        b = model.load_bundle(ROOT / "models" / f"model_svm_skenario{nama}.joblib")
        p = model.prediksi(f, b)
        assert p["P_Bahaya"].between(0, 1).all()
        assert set(p["Zona"]) <= set(model.ZONA)
        assert ((p["P_Bahaya"] >= ambang).astype(int) == p["Pred"]).all()
        assert (p.loc[p["Pred"] == 1, "Zona"] == "Tinggi").all()
        assert (p.loc[p["Pred"] == 0, "Zona"] != "Tinggi").all()
        if nama == "B":
            assert len(p) == len(f) - raw["KabKota"].nunique()  # hari pertama tiap wilayah dibuang
        h = model.evaluasi(p)
        assert h["cm"].sum() == h["n"]
        assert 0 <= h["MCC"] <= 1 or np.isnan(h["MCC"])
    print("ok  prediksi dan zona")


def test_zona_ambang_kecil():
    z = model.zona(np.array([0.05, 0.2, 0.4]), 0.3)  # ambang di bawah batas rendah
    assert list(z) == ["Rendah", "Rendah", "Tinggi"]
    print("ok  zona dengan ambang < 0,33")


def test_skenario_b_tanpa_target_ditolak():
    raw = muat().drop(columns=["PM25_CAMS_ugm3"])
    f = features.build_features(raw)
    b = model.load_bundle(ROOT / "models" / "model_svm_skenarioB.joblib")
    try:
        model.prediksi(f, b)
    except model.ModelError as e:
        assert "PM25_CAMS_ugm3" in str(e)
    else:
        raise AssertionError("seharusnya ModelError")
    # Skenario A tetap jalan tanpa kolom PM2.5, dan tanpa evaluasi
    a = model.load_bundle(ROOT / "models" / "model_svm_skenarioA.joblib")
    p = model.prediksi(f, a)
    assert "Label" not in p.columns and model.evaluasi(p) is None
    print("ok  skenario B tanpa PM2.5 ditolak, A tanpa PM2.5 jalan")


def test_kolom_hilang_dan_lompatan():
    raw = muat().drop(columns=["Temp_C"])
    try:
        features.build_features(raw)
    except features.DataError as e:
        assert "Temp_C" in str(e)
    else:
        raise AssertionError("seharusnya DataError")
    d = muat()
    d = d[d.Tanggal != d.Tanggal.unique()[50]]
    f = features.build_features(d)
    assert features.cek_kontinuitas(f)
    print("ok  kolom hilang dan lompatan tanggal terdeteksi")


def test_model_rusak():
    p = OUT / "rusak.joblib"
    p.write_bytes(b"bukan model")
    try:
        model.load_bundle(p)
    except model.ModelError:
        pass
    else:
        raise AssertionError("seharusnya ModelError")
    print("ok  berkas model rusak ditolak dengan pesan")


def test_grafik():
    raw = muat()
    f = features.build_features(raw)
    b = model.load_bundle(ROOT / "models" / "model_svm_skenarioB.joblib")
    p = model.prediksi(f, b)
    geo = json.loads((ROOT / "data" / "jabodetabek_13_kabkota.geojson").read_text())
    hari = p[p.Tanggal == p.Tanggal.max()]
    viz.fig_peta(geo, dict(zip(hari.KabKota, hari.P_Bahaya)), 0.48, dict(zip(hari.KabKota, hari.Label))).savefig(OUT / "peta.png")
    viz.fig_peringkat(hari, 0.48).savefig(OUT / "peringkat.png")
    viz.fig_kalender(p).savefig(OUT / "kalender.png")
    viz.fig_tren(p, 0.48, 55.0, "PM25_CAMS_ugm3").savefig(OUT / "tren.png")
    viz.fig_confusion(model.evaluasi(p)["cm"]).savefig(OUT / "confusion.png")
    viz.fig_model_mcc(research.model_pembanding()).savefig(OUT / "model_mcc.png")
    viz.fig_wilayah_mcc(research.per_wilayah()).savefig(OUT / "wilayah_mcc.png")
    imp = pd.DataFrame({"fitur": ["WindSpeed_ms", "u_Wind_ms", "Pressure_hPa"], "penurunan_AUC": [0.065, 0.025, 0.021],
                        "std": [0.004, 0.003, 0.002]})
    viz.fig_importance(imp).savefig(OUT / "importance.png")
    print("ok  grafik ->", OUT)


if __name__ == "__main__":
    for nama, fn in list(globals().items()):
        if nama.startswith("test_") and callable(fn):
            fn()
    print("semua uji lolos")
