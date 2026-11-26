"""Uji asap app.py memakai Streamlit TIRUAN (Streamlit asli tidak wajib terpasang).

Menjalankan seluruh skrip app.py dari atas ke bawah untuk beberapa keadaan dan memastikan
tidak ada galat serta jalur pesan (model hilang, data hilang) berjalan.
Ini bukan pengganti menjalankan `streamlit run app.py` di mesin yang punya Streamlit.
"""
from __future__ import annotations

import os
import runpy
import shutil
import sys
import tempfile
import warnings
from datetime import date
from pathlib import Path
from unittest.mock import MagicMock

warnings.filterwarnings("ignore")
APP_DIR = Path(__file__).resolve().parents[1]
DEMO = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/tmp/demo_root")
sys.path.insert(0, str(APP_DIR))


def streamlit_tiruan(skenario_awalan: str, unggahan=None):
    st = MagicMock(name="streamlit")

    def deco(*a, **k):
        if a and callable(a[0]) and not k:
            return a[0]
        return lambda f: f

    st.cache_resource.side_effect = deco
    st.cache_data.side_effect = deco
    st.columns.side_effect = lambda spec, **k: [MagicMock() for _ in range(spec if isinstance(spec, int) else len(spec))]
    st.tabs.side_effect = lambda labels: [MagicMock() for _ in labels]
    st.radio.side_effect = lambda label, options, **k: next(o for o in options if o.startswith(skenario_awalan))
    st.file_uploader.side_effect = lambda label, **k: (unggahan or []) if k.get("accept_multiple_files") else None
    st.date_input.side_effect = lambda label, value=None, **k: value
    st.slider.side_effect = lambda label, **k: k["value"]
    st.multiselect.side_effect = lambda label, options, default=None, **k: default if default is not None else []
    return st


def jalankan(root: Path, skenario: str, unggahan=None):
    st = streamlit_tiruan(skenario, unggahan)
    sys.modules["streamlit"] = st
    for m in [m for m in sys.modules if m.startswith("pm25") or m == "app"]:
        del sys.modules[m]
    os.environ["PM25_ROOT"] = str(root)
    runpy.run_path(str(APP_DIR / "app.py"), run_name="__main__")
    return st


def pesan(st, nama):
    return [c.args[0] for c in getattr(st, nama).call_args_list if c.args]


def main():
    # 1. normal, Skenario B dan A
    for sk in ("B", "A"):
        st = jalankan(DEMO, sk)
        n_grafik = st.pyplot.call_count
        harapan = 7 + int((DEMO / 'data' / 'kepentingan_fitur.csv').exists())  # peta, peringkat, kalender, tren, matriks, 2 hasil penelitian (+ fitur penting bila ada CSV-nya)
        assert n_grafik == harapan, (sk, n_grafik, harapan)
        assert st.download_button.call_count == 1
        print(f"ok  skenario {sk}: {n_grafik} grafik, {st.dataframe.call_count} tabel, "
              f"judul = {pesan(st, 'subheader')[0]!r}")

    # 2. data lewat unggahan CSV, bukan folder data/
    csv = (DEMO / "data" / "Jabodetabek_harian_13wilayah_2023_2026.csv")
    up = MagicMock(); up.name = csv.name; up.getvalue.return_value = csv.read_bytes()
    with tempfile.TemporaryDirectory() as t:
        t = Path(t); (t / "models").mkdir(); (t / "data").mkdir()
        shutil.copy(DEMO / "models" / "model_svm_skenarioB.joblib", t / "models")
        st = jalankan(t, "B", unggahan=[up])
        assert st.pyplot.call_count == 6, st.pyplot.call_count
        infos = pesan(st, "info")
        assert any("GeoJSON" in i for i in infos), infos  # peta butuh geojson, grafik lain tetap jalan
        print("ok  unggah CSV tanpa GeoJSON: peta memberi petunjuk, grafik lain jalan")

    # 3. model hilang
    with tempfile.TemporaryDirectory() as t:
        t = Path(t); (t / "models").mkdir(); (t / "data").mkdir()
        st = jalankan(t, "B")
        infos = pesan(st, "info")
        assert any("Berkas model belum ada" in i for i in infos), infos
        assert st.pyplot.call_count == 2  # hanya grafik tab Hasil penelitian
        print("ok  model hilang: pesan jelas, tab Hasil penelitian tetap tampil")

    # 4. data hilang
    with tempfile.TemporaryDirectory() as t:
        t = Path(t); (t / "models").mkdir(); (t / "data").mkdir()
        shutil.copy(DEMO / "models" / "model_svm_skenarioA.joblib", t / "models")
        st = jalankan(t, "A")
        assert any("Belum ada data" in i for i in pesan(st, "info"))
        print("ok  data hilang: pesan jelas")

    # 5. CSV tanpa kolom PM2.5 dengan Skenario B
    import pandas as pd
    with tempfile.TemporaryDirectory() as t:
        t = Path(t); (t / "models").mkdir(); (t / "data").mkdir()
        shutil.copy(DEMO / "models" / "model_svm_skenarioB.joblib", t / "models")
        pd.read_csv(csv).drop(columns=["PM25_CAMS_ugm3"]).to_csv(t / "data" / "Jabodetabek_harian_13wilayah_2023_2026.csv", index=False)
        st = jalankan(t, "B")
        assert any("PM25_CAMS_ugm3" in i for i in pesan(st, "info")), pesan(st, "info")
        print("ok  Skenario B tanpa kolom PM2.5: pesan jelas")

    print("uji asap lolos")


if __name__ == "__main__":
    main()
