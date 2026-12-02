# PM2.5 hazard status, Jabodetabek

Daily PM2.5 hazard classification for Greater Jakarta (Jabodetabek) using a Support Vector Machine with
an RBF kernel, from satellite and weather data only. The 13 regencies and cities are modelled as 11 units:
Jakarta Barat, Pusat, and Utara are merged because their PM2.5 reference values are identical. A day is labelled **Bahaya** (hazardous) when daily
PM2.5 exceeds **55 µg/m³**, the daily standard in Indonesian Government Regulation PP No. 22/2021,
and **Aman** (safe) otherwise.

**Live dashboard:** https://graciayoan.github.io/pm25-jabodetabek/ (interface in Indonesian)

Baca dalam Bahasa Indonesia: [README.id.md](README.id.md)

![Dashboard: map of the 11 units with observed status](docs/screenshot.png)

## What the dashboard shows

- **Map** of the 11 units, coloured by observed status or by the model's hazard probability.
- **Daily ranking** of regions by PM2.5, with observed status, model probability, and whether the model was right, missed a hazardous day, or raised a false alarm.
- **Region detail**: weather (temperature, humidity, rain, wind, boundary layer height), satellite observations against that region's median, a 60-day history, and a monthly calendar.
- **Trends** over the whole period: share of hazardous days per region per month, a day-by-day strip for every region, monthly averages, and how often days were hazardous under different wind, rain, and boundary layer conditions.
- **Model accuracy** on the test period: recall, precision, MCC, ROC-AUC, confusion matrix, probability distributions, monthly and per-region accuracy, comparison with baseline models, and feature importance.
- **Data table** with filters and CSV download.

Any view can be linked directly, for example
`?tanggal=2026-03-27&wilayah=Bekasi&peta=prediksi`.

## Data

| Item | Source |
| --- | --- |
| PM2.5 (target) | CAMS Global Near-Real-Time (Copernicus), not ground stations |
| NO₂, CO, O₃, HCHO, aerosol index | Sentinel-5P |
| Aerosol optical depth | MODIS MAIAC |
| Temperature, humidity, rain, wind, pressure, boundary layer | ERA5-Land, ERA5 |
| Fire hotspots | NASA FIRMS |

All variables were extracted through Google Earth Engine for 13 regencies and cities, daily from
1 June 2023 to 29 June 2026. After merging Jakarta Barat, Pusat, and Utara and dropping the first day
(no previous-day values), the modelling data has 11 units, 1,121 days, and 12,331 unit-days; 65.2% are hazardous.

## Method

The final notebook is `klasifikasi_pm25_svm_final.ipynb` (final package, Scenario A).

- **Scenario A, main model** (31 features): satellite and weather variables, derived features (wind direction as sine and cosine, dry days, 3-day rainfall, dry spell length, missing-AOD flag), and the previous day's value of eight variables. It needs no PM2.5 input, so it can be used where no PM2.5 measurement exists.
- **Scenario B, upper bound** (34 features): Scenario A plus PM2.5 from the previous day, two days before, and the mean of the last three days. Reported only for comparison.

The data were split by time, never shuffled: training 2 June 2023 to 30 June 2025 (8,327 unit-days),
testing 1 July 2025 to 29 June 2026 (4,004 unit-days, 68.6% hazardous). C and gamma were tuned with
time-blocked cross-validation on the training data (best C = 100, gamma = 0.001). SVM scores were
calibrated to probabilities with a separate Platt model, and the decision threshold on the score
(-0.625, a probability of about 0.51) was chosen to maximise MCC on the training folds. Logistic
regression and random forest were tuned and thresholded the same way.

## Results (test period, 11 units, 4,004 unit-days)

| Model | Precision | Recall | MCC | ROC-AUC |
| --- | --- | --- | --- | --- |
| Always hazardous | 0.686 | 1.000 | 0.000 | n/a |
| Random forest (calibrated threshold) | 0.974 | 0.491 | 0.451 | 0.928 |
| Random forest (threshold 0.5) | 0.946 | 0.822 | 0.680 | 0.928 |
| Logistic regression | 0.924 | 0.869 | 0.690 | 0.921 |
| **SVM-RBF, Scenario A (main)** | 0.936 | 0.856 | **0.698** | 0.931 |
| Persistence (same as yesterday) | 0.926 | 0.926 | 0.763 | 0.962 |
| SVM-RBF, Scenario B (uses past PM2.5) | 0.957 | 0.931 | 0.827 | 0.979 |

A block bootstrap over test dates gives an MCC difference of +0.248 (95% CI 0.211 to 0.280) for the SVM
over the calibrated random forest, and +0.008 (95% CI -0.008 to 0.025) over logistic regression, which
is not significant. With satellite and weather data alone the SVM ranks risk well (ROC-AUC 0.93) but
stays below the "same as yesterday" baseline, which needs yesterday's PM2.5. Scenario B beats that
baseline, so most of its gain comes from past PM2.5.

Wind speed, maximum boundary layer height, surface pressure, east-west wind, and mean boundary layer
height are the strongest predictors. Accuracy is much lower in the dry season (MCC 0.20, May to October,
when 95% of days are hazardous) than in the wet season (MCC 0.65). Kabupaten Bekasi is the hardest
unit (MCC 0.40, recall 0.59).

## Limitations

- The target is CAMS model output on a grid of about 40 km, not measured concentrations. Jakarta Barat, Pusat, and Utara share one grid cell and therefore identical values.
- The model classifies the status of the same day from that day's data. It is not a next-day forecast, and the dashboard shows historical data, not live readings.
- The random forest result depends strongly on its threshold (MCC 0.45 with the calibrated threshold, 0.68 at 0.5).
- The health advice shown in the dashboard is general guidance, not text from an official index.

## Repository layout

```
web/site/            static dashboard published to GitHub Pages
  index.html, assets/style.css, assets/app.js    written by hand
  assets/fonts.css, data/data.js                 generated by web/build_site.py
web/build_site.py    packs the final notebook's predictions and tables into the generated files
web/fonts/           Inter font subsets and licence
web/tests/           click-through, mobile, and screenshot tests (headless Chrome)
data/paket_final/    final notebook outputs: hasil_untuk_website.csv, 11-unit boundaries, tables 4.1 to 4.13
data/                daily GEE data (13 regencies and cities)
pm25/, app.py,       earlier Streamlit app with the first-version models (13 regions); kept for
models/              reference, not used by the dashboard
tests/, tools/       tests and a synthetic-data generator for the Python code
docs/                README image
```

## Running locally

Open `web/site/index.html` in a browser. It works from disk, without a server or internet connection.

To regenerate the dashboard data after re-running the final notebook, copy its `output_final/` files
into `data/paket_final/` and run:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python web/build_site.py
```

The build does not run the model; it uses the probabilities and predictions from the notebook as they are.

To run the dashboard tests (requires Google Chrome):

```bash
bash web/tests/run_tests.sh web/site /tmp/pm25_test
# macOS: CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" bash web/tests/run_tests.sh web/site /tmp/pm25_test
```

The Streamlit app (`streamlit run app.py`) still uses the first-version models. To score new GEE data
with the final model, use `prediksi_website.py` from the final package.

## Deployment

`.github/workflows/pages.yml` publishes `web/site/` to GitHub Pages on every push to `main` that touches
that folder. Nothing is built on GitHub: `data.js` is generated locally and committed. In the repository
settings, **Pages → Source** must be set to **GitHub Actions**.

## Credits

Data from Copernicus CAMS, ESA Sentinel-5P, NASA MODIS and FIRMS, and ECMWF ERA5, accessed through
Google Earth Engine. The dashboard uses the Inter typeface (SIL Open Font License 1.1, see
`web/fonts/LICENSE-Inter.txt`). No licence has been chosen yet for the code in this repository.
