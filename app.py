"""Dasbor status bahaya PM2.5 harian Jabodetabek (SVM kernel RBF).

Jalankan:  streamlit run app.py
Butuh berkas model dari tahap 16 notebook di folder models/ dan data harian di folder data/
(atau unggah CSV lewat bilah samping). Lihat README.md.
"""
from __future__ import annotations

import io
import json
import os
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

from pm25 import features, model, research, viz

ROOT = Path(os.environ.get("PM25_ROOT", Path(__file__).resolve().parent))
MODEL_DIR, DATA_DIR = ROOT / "models", ROOT / "data"
SKENARIO = {
    "B: satelit + cuaca + PM2.5 hari sebelumnya": "model_svm_skenarioB.joblib",
    "A: satelit + cuaca saja": "model_svm_skenarioA.joblib",
}
GEOJSON_DEFAULT = DATA_DIR / "jabodetabek_13_kabkota.geojson"
TGL_UJI_MULAI = date(2025, 7, 1)  # awal data uji di notebook
BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus",
         "September", "Oktober", "November", "Desember"]

st.set_page_config(page_title="Status bahaya PM2.5 Jabodetabek", page_icon=None, layout="wide")
st.markdown(
    """
    <style>
    .block-container {padding-top: 2.2rem; max-width: 1280px;}
    [data-testid="stMetricValue"] {font-size: 1.75rem;}
    [data-testid="stMetricLabel"] p {color: #666666;}
    h1 {font-size: 1.9rem; margin-bottom: 0.2rem;}
    </style>
    """,
    unsafe_allow_html=True,
)


def fmt(x: float, nd: int = 2) -> str:
    return f"{x:.{nd}f}".replace(".", ",")


def tgl_id(d: date) -> str:
    return f"{d.day} {BULAN[d.month - 1]} {d.year}"


def tabel(df: pd.DataFrame, nd: int = 3, **kw) -> None:
    """Tampilkan tabel; kolom desimal diberi format tetap supaya angka tidak membengkak."""
    cfg = {c: st.column_config.NumberColumn(format=f"%.{nd}f") for c in df.columns
           if pd.api.types.is_float_dtype(df[c])}
    st.dataframe(df, hide_index=True, column_config=cfg, use_container_width=True, **kw)


# ------------------------------------------------------------------ pemuatan data
@st.cache_resource(show_spinner="Memuat model…")
def muat_model(path: str, mtime: float) -> dict:
    return model.load_bundle(path)


@st.cache_data(show_spinner="Membaca data dan menyiapkan fitur…")
def hitung(sumber: tuple, path_model: str, mtime: float):
    raw = pd.concat([pd.read_csv(io.BytesIO(b)) for _, b in sumber], ignore_index=True)
    bundle = muat_model(path_model, mtime)
    feats = features.build_features(raw, bundle["target"])
    peringatan = features.cek_kontinuitas(feats)
    pred = model.prediksi(feats, bundle)
    return pred, peringatan


def cari_data(unggahan) -> tuple:
    if unggahan:
        return tuple((u.name, u.getvalue()) for u in unggahan)
    gabungan = DATA_DIR / "Jabodetabek_harian_13wilayah_2023_2026.csv"
    if gabungan.exists():
        return ((gabungan.name, gabungan.read_bytes()),)
    return tuple((p.name, p.read_bytes()) for p in sorted(DATA_DIR.glob("*Jabodetabek_harian_20[0-9][0-9].csv")))


def cari_geojson(unggahan) -> dict | None:
    if unggahan is not None:
        return json.loads(unggahan.getvalue().decode("utf-8"))
    if GEOJSON_DEFAULT.exists():
        return json.loads(GEOJSON_DEFAULT.read_text(encoding="utf-8"))
    return None


# --------------------------------------------------------------------- bilah samping
with st.sidebar:
    st.subheader("Model")
    pilihan = st.radio("Skenario", list(SKENARIO), index=0,
                       help="B memakai PM2.5 kemarin, dua hari lalu, dan rata-rata tiga hari terakhir; "
                            "karena itu CSV harus memuat kolom PM25_CAMS_ugm3.")
    st.subheader("Data harian")
    unggahan = st.file_uploader("CSV hasil ekspor GEE", type="csv", accept_multiple_files=True,
                                help="Boleh beberapa berkas (satu per tahun). Bila kosong, dipakai berkas di folder data/.")
    geo_up = st.file_uploader("GeoJSON batas wilayah (opsional)", type=["geojson", "json"])

# ------------------------------------------------------------------- hitung prediksi
sumber = cari_data(unggahan)
path_model = MODEL_DIR / SKENARIO[pilihan]
pred, peringatan, bundle, kendala = None, [], None, None

if not path_model.exists():
    kendala = (f"Berkas model belum ada: models/{path_model.name}. Salin dari folder output_13wilayah "
               "yang dibuat notebook (tahap 16).")
elif not sumber:
    kendala = "Belum ada data. Unggah CSV di bilah samping atau letakkan berkasnya di folder data/."
else:
    try:
        pred, peringatan = hitung(sumber, str(path_model), path_model.stat().st_mtime)
        bundle = muat_model(str(path_model), path_model.stat().st_mtime)
    except (features.DataError, model.ModelError) as e:
        kendala = str(e)

# ---------------------------------------------------------------------------- judul
st.title("Status bahaya PM2.5 harian Jabodetabek")
st.caption("SVM kernel RBF · Bahaya berarti PM2.5 di atas 55 µg/m³ (PP No. 22 Tahun 2021) · "
           "PM2.5 acuan berasal dari model CAMS, bukan stasiun · Model menilai status hari yang sama dari "
           "data hari itu, bukan prakiraan hari esok.")

if pred is not None:
    amb = float(bundle["decision_threshold"])
    tgt, thr_ugm3 = bundle["target"], float(bundle["threshold_ugm3"])
    tersedia = sorted(pred["Tanggal"].dt.date.unique())
    with st.sidebar:
        st.subheader("Tanggal")
        dipilih = st.date_input("Tampilkan tanggal", value=tersedia[-1], min_value=tersedia[0], max_value=tersedia[-1])
    tgl = min(tersedia, key=lambda d: abs((d - dipilih).days))
    hari = pred[pred["Tanggal"].dt.date == tgl].copy()
    n_tinggi = int((hari["Zona"] == "Tinggi").sum())

    for p in peringatan:
        st.warning(p)
    st.subheader(f"{tgl_id(tgl)}: {n_tinggi} dari {len(hari)} wilayah diprediksi Bahaya")

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Zona Tinggi", f"{n_tinggi} dari {len(hari)}")
    k2.metric("Rata-rata probabilitas Bahaya", fmt(hari["P_Bahaya"].mean()))
    k3.metric("Ambang keputusan", fmt(amb), help="Probabilitas minimum agar hari dinyatakan Bahaya. "
              "Dikalibrasi di notebook dari data latih.")
    if "Label" in hari.columns and hari["Label"].notna().any():
        k4.metric("Aktual Bahaya", f"{int(hari['Label'].sum())} dari {int(hari['Label'].notna().sum())}")
    else:
        k4.metric("Rentang data", f"{tersedia[0]:%d/%m/%Y} – {tersedia[-1]:%d/%m/%Y}")

tab_peta, tab_kal, tab_eval, tab_tabel, tab_riset = st.tabs(
    ["Peta harian", "Kalender risiko", "Evaluasi", "Tabel data", "Hasil penelitian"])

# ------------------------------------------------------------------------ peta harian
with tab_peta:
    if pred is None:
        st.info(kendala)
    else:
        geo = cari_geojson(geo_up)
        kiri, kanan = st.columns([1.05, 1])
        with kiri:
            if geo is None:
                st.info("Peta butuh berkas GeoJSON (jabodetabek_13_kabkota.geojson) di folder data/ atau diunggah "
                        "lewat bilah samping. Properti nama wilayahnya harus bernama KabKota.")
            else:
                aktual = None
                if "Label" in hari.columns:
                    aktual = dict(zip(hari["KabKota"], hari["Label"]))
                cocok = set(viz.nama_wilayah_geojson(geo)) & set(hari["KabKota"])
                if not cocok:
                    st.warning("Nama wilayah di GeoJSON tidak cocok dengan kolom KabKota di data.")
                st.pyplot(viz.fig_peta(geo, dict(zip(hari["KabKota"], hari["P_Bahaya"])), amb, aktual))
                if aktual is not None:
                    st.caption("● aktual Bahaya, ○ aktual Aman")
        with kanan:
            st.pyplot(viz.fig_peringkat(hari, amb))
        st.caption(f"Zona: Rendah (probabilitas < 0,33), Waspada (0,33 sampai < {fmt(amb)}), "
                   f"Tinggi (≥ {fmt(amb)}, diprediksi Bahaya).")

# ---------------------------------------------------------------------- kalender risiko
with tab_kal:
    if pred is None:
        st.info(kendala)
    else:
        a, b = st.slider("Rentang tanggal", min_value=tersedia[0], max_value=tersedia[-1],
                         value=(tersedia[0], tersedia[-1]), format="DD/MM/YYYY")
        sub = pred[(pred["Tanggal"].dt.date >= a) & (pred["Tanggal"].dt.date <= b)]
        if sub.empty:
            st.info("Tidak ada data pada rentang itu.")
        else:
            st.markdown("**Probabilitas Bahaya per wilayah per hari.** Wilayah dengan rata-rata tertinggi ada di atas.")
            st.pyplot(viz.fig_kalender(sub))
            st.markdown("**Tren harian**")
            st.pyplot(viz.fig_tren(sub, amb, thr_ugm3, tgt))

# --------------------------------------------------------------------------- evaluasi
with tab_eval:
    if pred is None:
        st.info(kendala)
    elif "Label" not in pred.columns or not pred["Label"].notna().any():
        st.info("CSV tidak memuat kolom PM25_CAMS_ugm3, jadi prediksi tidak bisa dibandingkan dengan kenyataan.")
    else:
        awal = max(tersedia[0], TGL_UJI_MULAI) if tersedia[-1] >= TGL_UJI_MULAI else tersedia[0]
        a2, b2 = st.slider("Rentang evaluasi", min_value=tersedia[0], max_value=tersedia[-1],
                           value=(awal, tersedia[-1]), format="DD/MM/YYYY", key="rentang_eval")
        sub = pred[(pred["Tanggal"].dt.date >= a2) & (pred["Tanggal"].dt.date <= b2)]
        if a2 < TGL_UJI_MULAI:
            st.warning("Rentang ini mencakup periode latih model (sebelum 1 Juli 2025), jadi angkanya terlalu optimis. "
                       "Untuk menilai model, pakai rentang uji: 1 Juli 2025 dan sesudahnya.")
        hasil = model.evaluasi(sub)
        if hasil is None:
            st.info("Tidak ada baris berlabel pada rentang itu.")
        else:
            m = st.columns(6)
            for kol, nama in zip(m, ["Precision", "Recall", "F1", "MCC", "ROC-AUC", "Akurasi"]):
                kol.metric(nama, fmt(hasil[nama], 3))
            st.caption(f"{hasil['n']:,} baris wilayah-hari, {fmt(hasil['pct_bahaya'], 1)}% aktual Bahaya.".replace(",", "."))
            c1, c2 = st.columns([1, 1.6])
            with c1:
                st.markdown("**Matriks kebingungan**")
                st.pyplot(viz.fig_confusion(hasil["cm"]))
                st.caption("Kiri bawah: hari Bahaya yang terlewat. Kanan atas: alarm palsu.")
            with c2:
                st.markdown("**Per wilayah**")
                pw = model.per_wilayah(sub)
                if pw is not None:
                    tabel(pw.round(3))

# ------------------------------------------------------------------------ tabel data
with tab_tabel:
    if pred is None:
        st.info(kendala)
    else:
        f1, f2 = st.columns(2)
        zona_pilih = f1.multiselect("Zona", model.ZONA, default=model.ZONA)
        wil_pilih = f2.multiselect("Wilayah", sorted(pred["KabKota"].unique()), placeholder="Semua wilayah")
        d = pred[pred["Zona"].isin(zona_pilih)]
        if wil_pilih:
            d = d[d["KabKota"].isin(wil_pilih)]
        tampil = d.assign(Tanggal=d["Tanggal"].dt.strftime("%Y-%m-%d")).rename(
            columns={"KabKota": "Wilayah", "P_Bahaya": "Probabilitas Bahaya", "Pred": "Prediksi (1 = Bahaya)"})
        st.caption(f"{len(tampil):,} baris".replace(",", "."))
        tabel(tampil.round({"Probabilitas Bahaya": 4}), nd=3)
        st.download_button("Unduh CSV", tampil.to_csv(index=False).encode("utf-8"),
                           file_name="prediksi_pm25.csv", mime="text/csv")

# ------------------------------------------------------------------ hasil penelitian
with tab_riset:
    st.markdown("Angka di tab ini disalin dari output notebook. Aplikasi tidak menghitungnya ulang.")
    st.subheader("Perbandingan model pada data uji")
    mp = research.model_pembanding()
    c1, c2 = st.columns([1, 1])
    with c1:
        st.pyplot(viz.fig_model_mcc(mp))
    with c2:
        tabel(mp)
    st.caption(research.SUMBER_T11 + ". Regresi logistik dan Random Forest hanya diuji pada Skenario A, "
               "tidak di-tuning, dan memakai ambang 0,5. Nilai MCC regresi logistik tidak tampil di output notebook.")
    for c in research.CATATAN:
        st.markdown(f"- {c}")

    st.subheader("Uji signifikansi (bootstrap blok tanggal, 1.000 ulangan)")
    tabel(research.uji_signifikansi())
    st.caption(research.SUMBER_T17)

    st.subheader("Kinerja per wilayah")
    pw = research.per_wilayah()
    c1, c2 = st.columns([1, 1.2])
    with c1:
        st.pyplot(viz.fig_wilayah_mcc(pw))
    with c2:
        tabel(pw)
    st.caption(research.SUMBER_T12 + ". Jakarta Barat, Pusat, dan Utara punya PM2.5 CAMS identik karena grid yang kasar.")

    st.subheader("Kestabilan per kuartal")
    tabel(research.per_kuartal())
    st.caption(research.SUMBER_T13 + ". MCC rendah pada kuartal dengan hampir semua hari Bahaya (2025Q3, 2026Q2) "
               "karena hari Aman sangat sedikit.")

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Sensitivitas ambang")
        tabel(research.sensitivitas_ambang())
    with c2:
        st.subheader("Musim hujan dan kemarau")
        tabel(research.per_musim())
    st.caption(research.SUMBER_T17)

    imp_csv = DATA_DIR / "kepentingan_fitur.csv"
    if imp_csv.exists():
        st.subheader("Fitur yang paling berpengaruh (Skenario A)")
        st.pyplot(viz.fig_importance(pd.read_csv(imp_csv)))
        st.caption("Dari kepentingan_fitur.csv hasil notebook tahap 14.")
