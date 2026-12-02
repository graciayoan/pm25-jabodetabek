# Dasbor status bahaya PM2.5 Jabodetabek

Read in English: [README.md](README.md)

Folder ini berisi dua cara menampilkan model:

| | Situs web (`web/`) | Aplikasi Streamlit (`app.py`) |
| --- | --- | --- |
| Bentuk | Folder `web/site/` (HTML, CSS, JavaScript), tanpa server | Aplikasi Python yang berjalan di server |
| Model | SVM-RBF Skenario A final; prediksi diambil dari notebook final dan disimpan di `web/site/data/data.js` | Model versi pertama (13 wilayah), dijalankan setiap kali data diunggah |
| Cocok untuk | Dibuka langsung, dibagikan, GitHub Pages atau Netlify | Mencoba CSV baru tanpa build ulang |

## Situs web (`web/`)

Halaman bergaya situs pemantau kualitas udara: peta 11 unit wilayah (Jakarta Barat, Pusat, Utara digabung), peringkat wilayah per hari, rincian satu
wilayah (cuaca, satelit, riwayat 60 hari, kalender bulanan), tren seluruh periode, ketepatan model, dan
tabel data yang bisa disaring dan diunduh. Status memakai target Y penelitian: Bahaya bila PM2.5 > 55 µg/m³.

**Membuka:** klik dua kali `web/site/index.html`. Tidak perlu internet atau server.
Tautan bisa menunjuk tanggal dan wilayah tertentu, misalnya `index.html?tanggal=2026-03-27&wilayah=Bekasi`.

**Isi folder `web/`:**

```
web/site/index.html          struktur halaman          (ditulis tangan)
web/site/assets/style.css    tampilan                  (ditulis tangan)
web/site/assets/app.js       peta, tabel, grafik       (ditulis tangan)
web/site/assets/fonts.css    font Inter                (dibuat build_site.py)
web/site/data/data.js        data dan prediksi model   (dibuat build_site.py)
web/build_site.py            mengemas hasil notebook final, menulis dua berkas di atas
web/fonts/                   sumber font dan lisensinya
web/tests/                   uji klik dan uji ponsel
```

Mengubah tampilan cukup di `style.css` atau `app.js`. Berkas yang dibuat build_site.py jangan diubah manual.

**Membangun ulang data** (setelah notebook final dijalankan ulang): salin isi `output_final/` ke `data/paket_final/`, lalu dari folder `pm25_dashboard`:

```bash
pip install -r requirements.txt
python web/build_site.py            # membaca data/ dan data/paket_final/, menulis data.js dan fonts.css
```

**Uji** (butuh Google Chrome):

```bash
bash web/tests/run_tests.sh web/site /tmp/hasil_uji
# macOS: CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" bash web/tests/run_tests.sh web/site /tmp/hasil_uji
```

Skrip itu mencocokkan angka kinerja dengan Tabel 4.5 dan 4.12, mengklik setiap kontrol (tanggal, peta, urutan tabel, kalender, saringan, unduh CSV, menu ponsel),
memeriksa tidak ada galat JavaScript, tidak ada luapan horizontal di layar 390 px, dan target sentuh minimal 44 px,
lalu menyimpan tangkapan layar desktop, tablet, dan ponsel.

**Keputusan desain dan alasannya**

| Keputusan | Alasan |
| --- | --- |
| Latar abu kebiruan `#E8EDEF` | Warna langit mendung berkabut, subjek halaman ini; netral sehingga warna status menonjol |
| Merah `#B3261E` Bahaya, hijau `#007E5A` Aman | Arti yang langsung dikenali; pasangan ini lolos uji buta warna (ΔE 7,8) dengan syarat ada penanda kedua |
| Bentuk ▲ Bahaya dan ● Aman di setiap status | Penanda kedua itu, supaya status tidak bergantung pada warna saja |
| Garis putus-putus 55 µg/m³ di setiap grafik | Ambang target penelitian; menjadi motif yang mengikat semua grafik |
| Deret merah satu rona untuk probabilitas | Probabilitas adalah besaran berurutan, jadi satu rona dari terang ke gelap |
| Skala bertingkat 6 kelas di heatmap bulanan | Sel memuat angka; deret kontinu pasti punya titik tengah dengan kontras di bawah 4,5:1 |
| Inter Display untuk angka besar, Inter untuk teks | Potongan Display dirancang untuk ukuran besar; Inter punya angka tabular untuk kolom tabel |
| Hanya tema terang | Dipakai untuk presentasi di proyektor dan dibaca seperti papan informasi; warna status paling jelas di latar terang |
| Label peta menyesuaikan lebar | Nama + nilai di layar lebar, nilai saja di tablet, tanpa label di ponsel (tabel peringkat tepat di bawahnya) |
| Saran kesehatan bersifat umum | Tidak ada sumber resmi yang diverifikasi untuk teks per kategori; teks diberi catatan agar memeriksa stasiun terdekat |

Font Inter (SIL Open Font License 1.1) ada di `web/fonts/`, lengkap dengan lisensinya.

## Deploy ke GitHub Pages

Repo publik di akun GitHub gratis. Setiap push ke `main` yang mengubah `web/site/` menerbitkan ulang situs
lewat `.github/workflows/pages.yml`. Di sisi GitHub tidak ada build Python; `data.js` dibuat di komputer lalu
di-commit.

Langkah pertama kali, dari folder `pm25_dashboard`:

```bash
mkdir -p .github/workflows && mv deploy/pages.yml .github/workflows/pages.yml && rmdir deploy
git init -b main
git add .
git commit -m "Dasbor PM2.5 Jabodetabek"
```

1. Repositori sudah dibuat: https://github.com/graciayoan/pm25-jabodetabek
2. Hubungkan dan kirim:
   ```bash
   git remote add origin https://github.com/graciayoan/pm25-jabodetabek.git
   git push -u origin main
   ```
3. Di repositori: **Settings, Pages, Build and deployment, Source: GitHub Actions**.
4. Buka tab **Actions**, pilih "Terbitkan situs ke GitHub Pages", lalu **Run workflow** (atau jalankan ulang
   bila run pertama gagal karena Pages belum diaktifkan).
5. Situs terbit di https://graciayoan.github.io/pm25-jabodetabek/

Alur sehari-hari setelah itu:

```bash
python web/build_site.py        # hanya bila hasil notebook final berubah
git add .
git commit -m "Jelaskan perubahan"
git push                        # situs terbit ulang otomatis dalam 1-2 menit
```

Repo publik berarti data CSV, model `.joblib`, dan kode bisa dilihat siapa saja.

## Aplikasi Streamlit (`app.py`)

> **Catatan:** aplikasi Streamlit ini masih memakai model versi pertama (13 wilayah, notebook `klasifikasi_pm25_svm_jabodetabek.ipynb`) dan disimpan sebagai arsip. Angka resmi penelitian ada di paket final dan di situs web. Untuk memprediksi data GEE baru dengan model final, pakai `prediksi_website.py` dari paket final.

Aplikasi web (Streamlit) untuk memakai model SVM kernel RBF dari notebook `klasifikasi_pm25_svm_jabodetabek.ipynb`.
Ia membaca berkas model hasil tahap 16 notebook, memprediksi status Bahaya (PM2.5 > 55 µg/m³) per kab/kota per hari,
lalu menampilkannya sebagai peta, kalender risiko, evaluasi, tabel yang bisa diunduh, dan ringkasan hasil penelitian.

Model menilai status **hari yang sama** dari data satelit dan cuaca hari itu. Ia bukan prakiraan hari esok.

## 1. Siapkan berkas dari notebook

Jalankan notebook sampai tahap 16, lalu salin:

| Dari notebook | Ke folder dasbor |
| --- | --- |
| `output_13wilayah/model_svm_skenarioA.joblib` | `models/` |
| `output_13wilayah/model_svm_skenarioB.joblib` | `models/` |
| `Jabodetabek_harian_13wilayah_2023_2026.csv` (atau 4 berkas per tahun) | `data/` |
| `jabodetabek_13_kabkota.geojson` | `data/` |
| `output_13wilayah/kepentingan_fitur.csv` (opsional, untuk grafik fitur penting) | `data/` |

Data dan GeoJSON juga bisa diunggah lewat bilah samping tanpa disalin ke `data/`.

**Versi scikit-learn harus sama** dengan yang dipakai di notebook. Di notebook jalankan
`import sklearn; print(sklearn.__version__)`, lalu kunci versinya di `requirements.txt` (misalnya `scikit-learn==1.6.1`).
Bila berbeda, model bisa gagal dimuat atau memberi hasil yang berbeda.

## 2. Jalankan di komputer sendiri

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Buka alamat yang tampil di terminal (biasanya http://localhost:8501).

## 3. Deploy

**Streamlit Community Cloud (gratis, paling mudah):**
1. Unggah folder ini ke repositori GitHub (boleh privat), termasuk `models/` dan `data/`.
2. Di share.streamlit.io pilih repositori, cabang, dan berkas utama `app.py`.
3. Pastikan `requirements.txt` sudah mengunci versi scikit-learn yang sama dengan notebook.

Alternatif: server kampus atau VPS dengan `streamlit run app.py --server.port 8501`, atau Docker.

**Keamanan.** Berkas `.joblib` memakai pickle, yang bisa menjalankan kode saat dimuat. Karena itu aplikasi sengaja
tidak menerima unggahan model dari pengguna: model hanya dibaca dari folder `models/`. Jangan menaruh berkas `.joblib`
dari sumber yang tidak Anda percaya. Bila data memuat informasi sensitif, jangan deploy ke repositori publik.

## 4. Cara memakai

- **Bilah samping:** pilih skenario (A atau B), unggah CSV bila perlu, pilih tanggal.
- **Skenario B** butuh kolom `PM25_CAMS_ugm3` di CSV karena memakai PM2.5 kemarin, dua hari lalu, dan rata-rata tiga hari terakhir.
  Hari pertama tiap wilayah dilewati karena belum punya nilai kemarin. **Skenario A** tidak membutuhkan kolom itu.
- **Peta harian:** probabilitas Bahaya per wilayah pada tanggal terpilih, dengan peringkat wilayah.
- **Kalender risiko:** heatmap wilayah × tanggal dan tren harian.
- **Evaluasi:** muncul bila CSV punya `PM25_CAMS_ugm3`. Rentang bawaan adalah periode uji notebook (mulai 1 Juli 2025).
  Rentang yang mencakup periode latih memberi angka terlalu optimis, dan aplikasi memberi peringatan.
- **Hasil penelitian:** angka disalin dari output notebook (tahap 11, 12, 13, 17) ke `pm25/research.py`.
  Aplikasi tidak menghitungnya ulang. Bila Anda menjalankan ulang notebook dan angkanya berubah, perbarui berkas itu.

Zona risiko mengikuti notebook: Rendah (probabilitas < 0,33), Waspada (0,33 sampai ambang), Tinggi (≥ ambang, diprediksi Bahaya).
Ambang diambil dari berkas model (0,57 untuk A, 0,48 untuk B pada notebook ini).

## 5. Pengujian tanpa data asli

```bash
python tools/buat_demo.py demo                  # data, GeoJSON, dan model SINTETIS
python tests/test_core.py demo                  # uji fitur, prediksi, zona, penanganan galat
python tests/smoke_app.py demo                  # uji asap app.py dengan Streamlit tiruan
PM25_ROOT=demo streamlit run app.py             # lihat dasbor dengan data sintetis
```

Data demo hanya untuk menguji tampilan dan alur. Jangan dilaporkan sebagai hasil penelitian.

## 6. Keterbatasan

- Fitur dihitung ulang di `pm25/features.py` agar meniru tahap 5 sampai 6 notebook. Bila Anda mengubah fitur di notebook,
  ubah juga berkas itu, kalau tidak model menerima kolom yang berbeda.
- Fitur lag mengandaikan tanggal berurutan. Aplikasi memberi peringatan bila ada tanggal yang terlewat.
- Target PM2.5 berasal dari model CAMS (grid sekitar 40 km), bukan stasiun. Jakarta Barat, Pusat, dan Utara bernilai identik.
- Grafik dibuat dengan Matplotlib (gambar statis), tanpa tooltip saat kursor diarahkan. Nilai tercetak di grafik dan tersedia di tabel.
- Model dilatih pada 13 wilayah. Wilayah di luar daftar itu tidak didukung.

## Struktur

```
app.py                  tampilan Streamlit
pm25/features.py        penyiapan fitur (tahap 5-6 notebook)
pm25/model.py           muat model, prediksi, zona risiko, evaluasi
pm25/viz.py             grafik
pm25/research.py        angka hasil penelitian dari notebook
models/  data/          model dan data dari notebook
web/                    situs statis (lihat bagian Situs web)
.github/workflows/      deploy otomatis ke GitHub Pages
tools/buat_demo.py      pembuat data dan model sintetis untuk uji
tests/                  uji logika dan uji asap
.streamlit/config.toml  tema
```
