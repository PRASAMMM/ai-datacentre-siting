# Where should the next AI data centre go?
**Forecasting grid carbon intensity to site AI data centres with the least climate harm, with Ireland as a warning case.**
BDA25701 Data Science Concepts, project artefact.

## Business problem
AI is the main driver of rising data-centre electricity demand: about **415 TWh in 2024**, heading for **around 945 TWh by
2030** in the IEA's Base Case. How much CO₂ that causes depends mostly on **where** the data centres are built, because grids
range from under 30 to over 700 gCO₂ per kWh. Local grids also feel the strain: data centres used **22% of Ireland's metered
electricity in 2024** (5% in 2015).

**Decision supported:** in which country should a developer build its next large AI campus to cause the least CO₂ in its
first five years without overloading the grid?
**Users:** data-centre developers, hyperscale cloud providers and infrastructure investors.

## What the project does
| Step | Method |
|---|---|
| Data preparation | Our World in Data energy data (133 countries, 2000–2024), cleaning, gap filling, feature engineering, 2025 held out |
| EDA and statistics | distributions, trends, Spearman correlations, Wilcoxon test (2014 vs 2024) |
| Forecasting | carbon intensity 1–6 years ahead: no-change and linear-trend baselines vs ridge, random forest and gradient boosting, with time-based validation, a locked test (2019–2024) and a live check on real 2025 data; quantile models for 80% intervals; permutation importance |
| Clustering | K-means siting groups (silhouette), PCA view |
| Scenarios | IEA Lift-Off, Base, High Efficiency and Headwinds paths; CO₂ in 2030 by siting strategy; campus siting score |
| Case study | Ireland quarterly data-centre demand: four growth models, tested on 2023–24 and checked against 2025 |
| Prototype | static website (Vercel) with siting calculator, country explorer, scenarios and Ireland pages |

## Project structure
```
data/raw/            OWID energy + CO2 data, CSO Ireland tables, IEA scenario anchors (sources inside each file)
notebooks/           ai_datacentre_siting.ipynb   (the full analysis; run top to bottom)
src/                 build_notebook.py (notebook source), export_site.py, download_data.py
outputs/             forecasts, metrics, siting ranking, scenario emissions (created by the notebook)
reports/figures/     all charts (created by the notebook); reports/reference_run.html (an executed copy)
site/                the website: index.html, styles.css, js/app.js, data/data.json
```

## Run it
```bash
python3 -m venv ~/venvs/aidc && source ~/venvs/aidc/bin/activate
pip install -r requirements.txt
# open the folder in VS Code, open notebooks/ai_datacentre_siting.ipynb, choose the ~/venvs/aidc kernel, Run All
python src/export_site.py               # copy results into the website
cd site && python3 -m http.server 8000  # preview at http://localhost:8000
```
Deploy: import this GitHub repo on vercel.com with **Root Directory = `site`** (no build step).

## Data sources and licences
* Our World in Data, *Energy dataset* (Ember; Energy Institute *Statistical Review of World Energy*), CC BY 4.0.
* IEA (2025) *Energy and AI*; IEA (2026) *Key questions on energy and AI*. Published scenario values are quoted.
* Central Statistics Office, Ireland, *Data Centres Metered Electricity Consumption 2024* (2025 figure from the 2026 release), CC BY 4.0.
