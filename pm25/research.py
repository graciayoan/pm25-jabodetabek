"""Angka hasil penelitian yang disalin dari output notebook (tahap 11, 12, 13, 17).

Semua nilai di sini bukan hasil hitung aplikasi. Bila notebook dijalankan ulang dan angkanya
berubah, perbarui berkas ini. None berarti nilai itu tidak tampil di output notebook.
"""
from __future__ import annotations

import pandas as pd

SUMBER_T11 = "Notebook tahap 11 (13 wilayah, 4.732 baris uji)"
SUMBER_T12 = "Notebook tahap 12 (SVM-RBF A, 13 wilayah)"
SUMBER_T13 = "Notebook tahap 13 (SVM-RBF A, dilatih ulang tiap kuartal)"
SUMBER_T17 = "Notebook tahap 17 (11 unit; Jakarta Barat, Pusat, Utara digabung)"


def model_pembanding() -> pd.DataFrame:
    rows = [
        ("Selalu Bahaya", 0.666, 1.000, 0.800, 0.000, None),
        ("Persistensi H-1", 0.918, 0.918, 0.918, 0.753, 0.958),
        ("Regresi logistik A", 0.941, 0.771, 0.848, None, 0.921),
        ("Random Forest A", 0.938, 0.785, 0.855, 0.647, 0.928),
        ("SVM-RBF A", 0.942, 0.802, 0.866, 0.669, 0.933),
        ("SVM-RBF B", 0.946, 0.931, 0.938, 0.818, 0.976),
    ]
    return pd.DataFrame(rows, columns=["Model", "Precision", "Recall", "F1", "MCC", "ROC-AUC"])


def per_wilayah() -> pd.DataFrame:
    rows = [
        ("Depok", 76.9, 1.000, 0.882, 0.796, 0.971),
        ("Kota Bogor", 74.2, 0.980, 0.885, 0.775, 0.971),
        ("Jakarta Selatan", 73.6, 0.996, 0.840, 0.753, 0.976),
        ("Tangerang Selatan", 76.4, 0.991, 0.838, 0.724, 0.962),
        ("Kota Tangerang", 57.1, 0.882, 0.865, 0.709, 0.929),
        ("Jakarta Timur", 70.6, 0.990, 0.790, 0.708, 0.974),
        ("Jakarta Pusat", 55.5, 0.865, 0.856, 0.689, 0.938),
        ("Jakarta Barat", 55.5, 0.865, 0.856, 0.689, 0.937),
        ("Tangerang", 54.7, 0.853, 0.844, 0.668, 0.906),
        ("Kota Bekasi", 75.8, 0.986, 0.783, 0.655, 0.963),
        ("Jakarta Utara", 55.5, 0.915, 0.743, 0.655, 0.932),
        ("Bogor", 69.5, 0.947, 0.779, 0.632, 0.939),
        ("Bekasi", 70.6, 0.912, 0.482, 0.349, 0.854),
    ]
    return pd.DataFrame(rows, columns=["Wilayah", "% Bahaya aktual", "Precision", "Recall", "MCC", "ROC-AUC"])


def per_kuartal() -> pd.DataFrame:
    rows = [
        ("2025Q3", 1196, 98.3, 0.999, 0.884, 0.938, 0.317, 0.972),
        ("2025Q4", 1196, 61.5, 0.968, 0.705, 0.816, 0.654, 0.940),
        ("2026Q1", 1170, 20.5, 0.717, 0.517, 0.600, 0.528, 0.884),
        ("2026Q2", 1170, 85.5, 0.893, 0.920, 0.906, 0.296, 0.796),
    ]
    return pd.DataFrame(rows, columns=["Kuartal", "Baris uji", "% Bahaya", "Precision", "Recall", "F1", "MCC", "ROC-AUC"])


def uji_signifikansi() -> pd.DataFrame:
    rows = [
        ("MCC SVM-RBF A", 0.699, 0.649, 0.743),
        ("MCC SVM-RBF B", 0.826, 0.789, 0.858),
        ("MCC Persistensi H-1", 0.763, 0.716, 0.804),
        ("Selisih MCC: B − Persistensi", 0.063, 0.034, 0.093),
        ("Selisih MCC: A − Persistensi", -0.064, -0.110, -0.018),
    ]
    return pd.DataFrame(rows, columns=["Ukuran", "Rata-rata", "Batas bawah 95%", "Batas atas 95%"])


def sensitivitas_ambang() -> pd.DataFrame:
    rows = [
        (35, 87.2, 0.608, 0.741, 0.700),
        (55, 68.6, 0.700, 0.827, 0.763),
        (75, 46.1, 0.545, 0.799, 0.786),
    ]
    return pd.DataFrame(rows, columns=["Ambang (µg/m³)", "% Bahaya uji", "MCC SVM A", "MCC SVM B", "MCC Persistensi"])


def per_musim() -> pd.DataFrame:
    rows = [
        ("Hujan (Nov–Apr)", 42.3, 0.903, 0.960, 0.931),
        ("Kemarau (Mei–Okt)", 94.6, 0.769, 0.964, 0.938),
    ]
    return pd.DataFrame(rows, columns=["Musim", "% Bahaya", "ROC-AUC SVM A", "ROC-AUC SVM B", "ROC-AUC Persistensi"])


CATATAN = [
    "SVM-RBF B (memakai PM2.5 hari sebelumnya) signifikan lebih baik daripada tebakan \"sama dengan kemarin\" "
    "(selisih MCC +0,063; selang 95% 0,034 sampai 0,093).",
    "SVM-RBF A (hanya satelit dan cuaca) signifikan lebih buruk daripada persistensi "
    "(selisih MCC −0,064; selang 95% −0,110 sampai −0,018), tetapi sedikit di atas regresi logistik dan Random Forest.",
    "Kabupaten Bekasi paling sulit ditebak (recall 0,48 pada 13 wilayah).",
    "Target PM2.5 berasal dari model CAMS (grid sekitar 40 km), bukan pengukuran stasiun.",
]
