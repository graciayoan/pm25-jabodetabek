"""Grafik Matplotlib untuk dasbor.

Warna risiko memakai deret oranye yang sama dengan grafik di notebook (satu rona, terang ke gelap).
Grafik pembanding memakai gaya sorotan: model SVM berwarna, sisanya abu-abu.
Nilai selalu dicetak di grafik atau tersedia di tabel, jadi warna tidak membawa arti sendirian.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import matplotlib as mpl
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.figure import Figure
from matplotlib.patches import PathPatch
from matplotlib.path import Path

INK, INK2, GRID, BASELINE = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
BLUE, BLUE_DARK, GRAY = "#257de0", "#0f4a96", "#b9b9b9"
RISK = ["#fdebe6", "#f6b39d", "#eb6834", "#b8401a", "#7a2508"]
RISK_CMAP = LinearSegmentedColormap.from_list("risk", RISK)
BLUE_CMAP = LinearSegmentedColormap.from_list("blue_seq", ["#cce3fd", "#84b9f3", "#257de0", "#1757ac", "#0e3d7e"])

_STYLE = {
    "figure.dpi": 110, "savefig.dpi": 150, "figure.facecolor": "white", "axes.facecolor": "white",
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": False,
    "axes.edgecolor": BASELINE, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "text.color": INK, "font.size": 9.5, "axes.titlesize": 10.5, "axes.titleweight": "bold",
    "axes.titlelocation": "left", "lines.linewidth": 1.8, "font.family": "sans-serif",
    "font.sans-serif": ["DejaVu Sans", "Arial", "Liberation Sans"],
}

_SINGKAT = {
    "Jakarta Barat": "Jkt Barat", "Jakarta Pusat": "Jkt Pusat", "Jakarta Selatan": "Jkt Selatan",
    "Jakarta Timur": "Jkt Timur", "Jakarta Utara": "Jkt Utara", "Tangerang Selatan": "Tangsel",
    "Jakarta Barat-Pusat-Utara": "Jkt Brt-Pst-Utr",
}


def _fmt(x: float, nd: int = 2) -> str:
    return f"{x:.{nd}f}".replace(".", ",")


def _tebal_garis(ax) -> None:
    ax.grid(axis="x", color=GRID, lw=0.7)
    ax.set_axisbelow(True)


# --------------------------------------------------------------------------- peta
def _bagian(geom: dict) -> list[list]:
    """Daftar bagian poligon; tiap bagian = [cincin_luar, lubang1, lubang2, ...]."""
    if geom.get("type") == "Polygon":
        return [geom["coordinates"]]
    if geom.get("type") == "MultiPolygon":
        return list(geom["coordinates"])
    return []


def _luas(ring) -> float:
    pts = np.asarray(ring, dtype=float)[:, :2]
    x, y = pts[:, 0], pts[:, 1]
    return float((x * np.roll(y, -1) - np.roll(x, -1) * y).sum() / 2)


def _patch(bagian: list, warna) -> PathPatch:
    """Poligon dengan lubang (mis. Kota Bogor di dalam Kabupaten Bogor). Arah lubang dibalik dari cincin luar."""
    verts, kode = [], []
    for i, ring in enumerate(bagian):
        pts = np.asarray(ring, dtype=float)[:, :2]
        if (_luas(pts) > 0) != (i == 0):
            pts = pts[::-1]
        verts.extend(pts.tolist())
        kode.extend([Path.MOVETO] + [Path.LINETO] * (len(pts) - 2) + [Path.CLOSEPOLY])
    return PathPatch(Path(verts, kode), facecolor=warna, edgecolor="white", lw=1.0)


def _titik_label(bagian: list) -> tuple[float, float]:
    """Titik di dalam poligon yang paling jauh dari tepi (dan dari lubang), untuk menaruh label."""
    luar = np.asarray(bagian[0], dtype=float)[:, :2]
    lubang = [np.asarray(h, dtype=float)[:, :2] for h in bagian[1:]]
    (x0, y0), (x1, y1) = luar.min(0), luar.max(0)
    gx, gy = np.meshgrid(np.linspace(x0, x1, 60), np.linspace(y0, y1, 60))
    pts = np.column_stack([gx.ravel(), gy.ravel()])
    dalam = Path(luar).contains_points(pts)
    for h in lubang:
        dalam &= ~Path(h).contains_points(pts)
    if not dalam.any():
        return _pusat(luar)
    tepi = np.vstack([luar] + lubang)
    tepi = tepi[:: max(1, len(tepi) // 1500)]
    cand = pts[dalam]
    jarak = np.sqrt(((cand[:, None, :] - tepi[None, :, :]) ** 2).sum(-1)).min(1)
    return float(cand[jarak.argmax(), 0]), float(cand[jarak.argmax(), 1])


def _pusat(ring) -> tuple[float, float]:
    """Titik tengah cincin poligon (rumus shoelace); jatuh ke rata-rata titik bila luasnya nol."""
    pts = np.asarray(ring, dtype=float)[:, :2]
    x, y = pts[:, 0], pts[:, 1]
    x2, y2 = np.roll(x, -1), np.roll(y, -1)
    cross = x * y2 - x2 * y
    a = cross.sum() / 2
    if abs(a) < 1e-12:
        return float(x.mean()), float(y.mean())
    return float(((x + x2) * cross).sum() / (6 * a)), float(((y + y2) * cross).sum() / (6 * a))


def nama_wilayah_geojson(geojson: dict) -> list[str]:
    return [f.get("properties", {}).get("KabKota", "") for f in geojson.get("features", [])]


def fig_peta(geojson: dict, nilai: dict[str, float], ambang: float, aktual: dict[str, float] | None = None) -> Figure:
    """Peta probabilitas Bahaya. Lingkaran penuh = aktual Bahaya, kosong = aktual Aman (bila ada)."""
    with mpl.rc_context(_STYLE):
        fig = Figure(figsize=(6.6, 6.0))
        ax = fig.add_subplot(111)
        norm = mpl.colors.Normalize(0, 1)
        xs, ys = [], []
        for f in geojson.get("features", []):
            nama = f.get("properties", {}).get("KabKota", "")
            p = nilai.get(nama)
            warna = RISK_CMAP(norm(p)) if p is not None else "#f0f0f0"
            bagian = _bagian(f["geometry"])
            for bg in bagian:
                ax.add_patch(_patch(bg, warna))
                luar = np.asarray(bg[0], dtype=float)[:, :2]
                xs += list(luar[:, 0]); ys += list(luar[:, 1])
            if bagian and p is not None:
                terbesar = max(bagian, key=lambda bg: abs(_luas(bg[0])))
                cx, cy = _titik_label(terbesar)
                tanda = ""
                if aktual is not None and nama in aktual and not np.isnan(aktual[nama]):
                    tanda = " ●" if aktual[nama] == 1 else " ○"
                ax.text(cx, cy, f"{_SINGKAT.get(nama, nama)}\n{_fmt(p)}{tanda}", ha="center", va="center",
                        fontsize=6.8, color="white" if p > 0.6 else INK)
        if xs:
            ax.set_xlim(min(xs), max(xs)); ax.set_ylim(min(ys), max(ys))
        ax.set_aspect("equal"); ax.set_axis_off()
        sm = mpl.cm.ScalarMappable(norm=norm, cmap=RISK_CMAP)
        cb = fig.colorbar(sm, ax=ax, fraction=0.035, pad=0.02)
        cb.set_label(f"Probabilitas Bahaya (garis putus-putus = ambang {_fmt(ambang)})")
        cb.outline.set_visible(False)
        cb.ax.axhline(ambang, color=INK, lw=1.2, ls="--")
        fig.tight_layout()
        return fig


# ------------------------------------------------------------------ peringkat hari
def fig_peringkat(hari: pd.DataFrame, ambang: float) -> Figure:
    """Batang horizontal probabilitas per wilayah pada satu tanggal, diurutkan dari tertinggi."""
    d = hari.sort_values("P_Bahaya", ascending=True)
    with mpl.rc_context(_STYLE):
        fig = Figure(figsize=(6.0, max(2.6, 0.34 * len(d) + 0.8)))
        ax = fig.add_subplot(111)
        ax.barh(d["KabKota"], d["P_Bahaya"], height=0.62, color=[RISK_CMAP(v) for v in d["P_Bahaya"]])
        ax.axvline(ambang, color=INK, lw=1.0, ls="--")
        ax.text(ambang, len(d) - 0.4, f" ambang {_fmt(ambang)}", fontsize=7.5, color=INK2, va="bottom")
        for i, v in enumerate(d["P_Bahaya"]):
            ax.text(min(v + 0.012, 1.0), i, _fmt(v), va="center", fontsize=8, color=INK)
        ax.set_xlim(0, 1.12); ax.set_xlabel("Probabilitas Bahaya")
        ax.spines["left"].set_visible(False); ax.tick_params(axis="y", length=0)
        _tebal_garis(ax)
        fig.tight_layout()
        return fig


# ------------------------------------------------------------------------ kalender
def fig_kalender(pred: pd.DataFrame) -> Figure:
    """Heatmap probabilitas Bahaya: baris wilayah (rata-rata tertinggi di atas), kolom tanggal."""
    pv = pred.pivot(index="KabKota", columns="Tanggal", values="P_Bahaya")
    pv = pv.loc[pv.mean(axis=1).sort_values(ascending=False).index]
    tgl = pv.columns
    with mpl.rc_context(_STYLE):
        fig = Figure(figsize=(11.5, max(3.0, 0.32 * len(pv) + 1.4)))
        ax = fig.add_subplot(111)
        im = ax.imshow(pv.values, aspect="auto", cmap=RISK_CMAP, vmin=0, vmax=1, interpolation="nearest")
        ax.set_yticks(range(len(pv))); ax.set_yticklabels(pv.index)
        bulan = pd.Series(range(len(tgl)), index=tgl).groupby([tgl.year, tgl.month]).first()
        langkah = max(1, len(bulan) // 14)
        pos = list(bulan.values[::langkah])
        ax.set_xticks(pos)
        ax.set_xticklabels([tgl[i].strftime("%b %Y") for i in pos], rotation=0, fontsize=8)
        for s in ax.spines.values():
            s.set_visible(False)
        ax.tick_params(length=0)
        cb = fig.colorbar(im, ax=ax, fraction=0.025, pad=0.01)
        cb.set_label("Probabilitas Bahaya"); cb.outline.set_visible(False)
        fig.tight_layout()
        return fig


# -------------------------------------------------------------------------- tren
def fig_tren(pred: pd.DataFrame, ambang: float, pm25_ambang: float = 55.0, kolom_pm25: str | None = None) -> Figure:
    """Dua panel terpisah (bukan sumbu ganda): probabilitas rata-rata dan, bila ada, PM2.5 aktual."""
    harian = pred.groupby("Tanggal")["P_Bahaya"].mean()
    ada = kolom_pm25 is not None and kolom_pm25 in pred.columns and pred[kolom_pm25].notna().any()
    with mpl.rc_context(_STYLE):
        fig = Figure(figsize=(11.5, 5.0 if ada else 2.8))
        axes = fig.subplots(2 if ada else 1, 1, sharex=True)
        axes = np.atleast_1d(axes)
        a = axes[0]
        a.plot(harian.index, harian.values, color=BLUE)
        a.axhline(ambang, color=INK2, lw=1.0, ls="--")
        a.text(harian.index[0], ambang, f" ambang {_fmt(ambang)}", va="bottom", fontsize=7.5, color=INK2)
        a.set_ylim(0, 1.02); a.set_title("Rata-rata probabilitas Bahaya, semua wilayah")
        a.grid(axis="y", color=GRID, lw=0.7)
        if ada:
            b = axes[1]
            pm = pred.groupby("Tanggal")[kolom_pm25].mean()
            b.plot(pm.index, pm.values, color=BLUE_DARK)
            b.axhline(pm25_ambang, color=INK2, lw=1.0, ls="--")
            b.text(pm.index[0], pm25_ambang, f" baku mutu {pm25_ambang:g} µg/m³", va="bottom", fontsize=7.5, color=INK2)
            b.set_title("PM2.5 aktual, rata-rata semua wilayah (µg/m³)")
            b.grid(axis="y", color=GRID, lw=0.7)
        fig.tight_layout()
        return fig


# ------------------------------------------------------------- matriks kebingungan
def fig_confusion(cm: np.ndarray) -> Figure:
    with mpl.rc_context(_STYLE):
        fig = Figure(figsize=(3.9, 3.4))
        ax = fig.add_subplot(111)
        ax.imshow(cm, cmap=BLUE_CMAP, vmin=0, vmax=max(cm.max(), 1))
        for i in range(2):
            for j in range(2):
                v = cm[i, j]
                ax.text(j, i, f"{v:,}".replace(",", "."), ha="center", va="center", fontsize=12,
                        color="white" if v > cm.max() * 0.3 else INK)
        ax.set_xticks([0, 1]); ax.set_xticklabels(["Aman", "Bahaya"])
        ax.set_yticks([0, 1]); ax.set_yticklabels(["Aman", "Bahaya"])
        ax.set_xlabel("Prediksi"); ax.set_ylabel("Aktual")
        for s in ax.spines.values():
            s.set_visible(False)
        ax.tick_params(length=0)
        fig.tight_layout()
        return fig


# ------------------------------------------------------------ hasil penelitian
def fig_model_mcc(df: pd.DataFrame) -> Figure:
    """Sorotan: SVM-RBF berwarna biru, pembanding lain abu-abu. Baris tanpa MCC dilewati."""
    d = df.dropna(subset=["MCC"]).sort_values("MCC")
    warna = {"SVM-RBF A": BLUE, "SVM-RBF B": BLUE_DARK}
    with mpl.rc_context(_STYLE):
        fig = Figure(figsize=(6.4, 0.5 * len(d) + 1.1))
        ax = fig.add_subplot(111)
        ax.barh(d["Model"], d["MCC"], height=0.6, color=[warna.get(m, GRAY) for m in d["Model"]])
        for i, v in enumerate(d["MCC"]):
            ax.text(v + 0.01, i, _fmt(v, 3), va="center", fontsize=8.5)
        ax.set_xlim(0, 1.0); ax.set_xlabel("MCC pada data uji (makin tinggi makin baik)")
        ax.spines["left"].set_visible(False); ax.tick_params(axis="y", length=0)
        _tebal_garis(ax)
        fig.tight_layout()
        return fig


def fig_wilayah_mcc(df: pd.DataFrame, sorot: str = "Bekasi") -> Figure:
    d = df.sort_values("MCC")
    with mpl.rc_context(_STYLE):
        fig = Figure(figsize=(6.4, 0.34 * len(d) + 1.0))
        ax = fig.add_subplot(111)
        ax.barh(d["Wilayah"], d["MCC"], height=0.62, color=[BLUE_DARK if w == sorot else GRAY for w in d["Wilayah"]])
        for i, v in enumerate(d["MCC"]):
            ax.text(v + 0.01, i, _fmt(v, 3), va="center", fontsize=8)
        ax.set_xlim(0, 1.0); ax.set_xlabel("MCC SVM-RBF A per wilayah")
        ax.spines["left"].set_visible(False); ax.tick_params(axis="y", length=0)
        _tebal_garis(ax)
        fig.tight_layout()
        return fig


def fig_importance(df: pd.DataFrame, top: int = 15) -> Figure:
    """Dari kepentingan_fitur.csv hasil notebook (kolom: fitur, penurunan_AUC, std)."""
    d = df.sort_values("penurunan_AUC").tail(top)
    with mpl.rc_context(_STYLE):
        fig = Figure(figsize=(6.4, 0.32 * len(d) + 1.0))
        ax = fig.add_subplot(111)
        ax.barh(d["fitur"], d["penurunan_AUC"], height=0.62, color=BLUE,
                xerr=d["std"] if "std" in d.columns else None, error_kw={"lw": 0.8, "ecolor": INK2})
        ax.set_xlabel("Penurunan ROC-AUC saat fitur diacak")
        ax.spines["left"].set_visible(False); ax.tick_params(axis="y", length=0)
        _tebal_garis(ax)
        fig.tight_layout()
        return fig
