# PM2.5 hazard status, Jabodetabek

Daily PM2.5 hazard classification for the 13 regencies and cities of Greater Jakarta (Jabodetabek),
using a Support Vector Machine with an RBF kernel. A day is labelled **Bahaya** (hazardous) when daily
PM2.5 exceeds **55 µg/m³**, the daily standard in Indonesian Government Regulation PP No. 22/2021,
and **Aman** (safe) otherwise.

**Live dashboard:** https://graciayoan.github.io/pm25-jabodetabek/ (interface in Indonesian)

Baca dalam Bahasa Indonesia: [README.id.md](README.id.md)

![Dashboard on 27 March 2026: map of 13 regions, 8 of them above 55 µg/m³](docs/screenshot.png)

## What the dashboard shows

- **Map** of the 13 regions, coloured by observed status or by the model's hazard probability.
- **Daily ranking** of regions by PM2.5, with observed status, model probability, and whether the model was right, missed a hazardous day, or raised a false alarm.
- **Region detail**: weather (temperature, humidity, rain, wind, boundary layer height), satellite observations against that region's median, a 60-day history, and a monthly calendar.
- **Trends** over the whole period: share of hazardous days per region per month, a day-by-day strip for every region, monthly averages, and how often days were hazardous under different wind, rain, and boundary layer conditions.
- **Model accuracy** on the test period: recall, precision, MCC, ROC-AUC, confusion matrix, probability distributions, monthly and per-region accuracy, comparison with baseline models, and feature importance.
- **Data table** with filters and CSV download.

Any view can be linked directly, for example
`?tanggal=2026-03-27&wilayah=Bekasi&model=A&peta=prediksi`.

## Data

| Item | Source |
| --- | --- |
| PM2.5 (target) | CAMS Global Near-Real-Time (Copernicus), not ground stations |
| NO₂, CO, O₃, HCHO, aerosol index | Sentinel-5P |
| Aerosol optical depth | MODIS MAIAC |
| Temperature, humidity, rain, wind, pressure, boundary layer | ERA5-Land, ERA5 |
| Fire hotspots | NASA FIRMS |

All variables were extracted through Google Earth Engine for 13 regencies and cities, daily from
1 June 2023 to 29 June 2026 (14,625 rows). 64.5% of region-days are labelled hazardous.

## Method

Two feature sets were compared:

- **Scenario A** (31 features): satellite and weather variables, derived features (wind direction as sine and cosine, dry days, 3-day rainfall, dry spell length), and the previous day's value of eight variables.
- **Scenario B** (34 features): Scenario A plus PM2.5 from the previous day, two days before, and the mean of the last three days.

The data were split by time, never shuffled: training from June 2023 to June 2025, testing from
1 July 2025 to 29 June 2026. C and gamma were tuned with time-blocked cross-validation on the training
data only, and the decision threshold on the predicted probability was chosen to maximise MCC on the
training folds (0.57 for A, 0.48 for B). Missing satellite values were forward-filled for at most three
days and then imputed with the training median inside the pipeline.

## Results (test period, 13 regions, 4,732 region-days)

| Model | Precision | Recall | F1 | MCC | ROC-AUC |
| --- | --- | --- | --- | --- | --- |
| Always hazardous | 0.666 | 1.000 | 0.800 | 0.000 | n/a |
| Persistence (same as yesterday) | 0.918 | 0.918 | 0.918 | 0.753 | 0.958 |
| Logistic regression, A | 0.941 | 0.771 | 0.848 | not printed | 0.921 |
| Random forest, A | 0.938 | 0.785 | 0.855 | 0.647 | 0.928 |
| **SVM-RBF, A** | 0.942 | 0.802 | 0.866 | 0.669 | 0.933 |
| **SVM-RBF, B** | 0.946 | 0.931 | 0.938 | 0.818 | 0.976 |

A block bootstrap over test dates (1,000 resamples, Jakarta Barat, Pusat, and Utara merged) gives an MCC
difference of **+0.063** (95% CI 0.034 to 0.093) for Scenario B over persistence, and **-0.064**
(95% CI -0.110 to -0.018) for Scenario A. In short, the model beats the "same as yesterday" baseline
only when yesterday's PM2.5 is available. With satellite and weather data alone it ranks risk well
(ROC-AUC 0.93) but does not beat persistence.

Wind speed and boundary layer height are the strongest predictors in Scenario A. Kabupaten Bekasi is the
hardest region (recall 0.48 in Scenario A); its hazardous days became far more frequent from about
April 2025, after most of the training period.

## Limitations

- The target is CAMS model output on a grid of about 40 km, not measured concentrations. Jakarta Barat, Pusat, and Utara share one grid cell and therefore identical values.
- The model classifies the status of the same day from that day's data. It is not a next-day forecast, and the dashboard shows historical data, not live readings.
- Logistic regression and random forest were not tuned and used a fixed 0.5 threshold, so the comparison slightly favours the SVM.
- The health advice shown in the dashboard is general guidance, not text from an official index.

## Repository layout

```
web/site/            static dashboard published to GitHub Pages
  index.html, assets/style.css, assets/app.js    written by hand
  assets/fonts.css, data/data.js                 generated by web/build_site.py
web/build_site.py    runs both models on all region-days and writes the generated files
web/fonts/           Inter font subsets and licence
web/tests/           click-through, mobile, and screenshot tests (headless Chrome)
pm25/                feature engineering, model loading, evaluation, research figures
app.py               optional Streamlit app for scoring a new CSV
models/              trained SVM pipelines from the notebook (.joblib)
data/                daily data, region boundaries, feature importance
tests/, tools/       tests and a synthetic-data generator for the Python code
docs/                README image
```

## Running locally

Open `web/site/index.html` in a browser. It works from disk, without a server or internet connection.

To regenerate the dashboard data after changing the models or the CSV:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python web/build_site.py
```

Use the same scikit-learn version that trained the models in the notebook, or the `.joblib` files may
fail to load or give different results.

To run the dashboard tests (requires Google Chrome):

```bash
bash web/tests/run_tests.sh web/site /tmp/pm25_test
# macOS: CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" bash web/tests/run_tests.sh web/site /tmp/pm25_test
```

The optional Streamlit app scores a new CSV on demand: `streamlit run app.py`.

## Deployment

`.github/workflows/pages.yml` publishes `web/site/` to GitHub Pages on every push to `main` that touches
that folder. Nothing is built on GitHub: `data.js` is generated locally and committed. In the repository
settings, **Pages → Source** must be set to **GitHub Actions**.

## Credits

Data from Copernicus CAMS, ESA Sentinel-5P, NASA MODIS and FIRMS, and ECMWF ERA5, accessed through
Google Earth Engine. The dashboard uses the Inter typeface (SIL Open Font License 1.1, see
`web/fonts/LICENSE-Inter.txt`). No licence has been chosen yet for the code in this repository.
