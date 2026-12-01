"""Builds notebooks/ai_datacentre_siting.ipynb.

    python src/build_notebook.py
Then open the notebook in VS Code (or Jupyter) and Run All.
"""
from pathlib import Path
import nbformat as nbf

cells = []
md = lambda s: cells.append(nbf.v4.new_markdown_cell(s.strip()))
code = lambda s: cells.append(nbf.v4.new_code_cell(s.strip()))

md(r"""
# Where should the next AI data centre go?
### Forecasting grid carbon intensity to site AI data centres with the least climate harm, with Ireland as a warning case
**Module:** BDA25701 Data Science Concepts

## 1. Business problem
AI is the main driver of a surge in data-centre electricity demand: the IEA estimates data centres used about **415 TWh in
2024 (1.5% of world electricity)** and projects around **945 TWh by 2030** in its Base Case. Where that electricity comes from
decides how much CO₂ AI emits, because the same data centre emits many times more on a coal-heavy grid than on a hydro or
nuclear grid. Concentration also strains local grids: in **Ireland, data centres used 22% of metered electricity in 2024, up from
5% in 2015** (CSO).

**Decision supported:** *In which country should a developer build its next large AI data-centre campus so that it causes the
least CO₂ over its first years of operation without overloading the local grid?*
**Decision-makers:** data-centre developers, hyperscale cloud providers and infrastructure investors (and, secondarily,
governments competing to attract data centres).

**What the solution does**
1. Forecasts every country's **grid carbon intensity (gCO₂/kWh) to 2030** with machine learning.
2. Groups countries into **siting clusters** (unsupervised learning).
3. Simulates a new AI campus under the IEA's **AI-growth scenarios** and ranks candidate countries.
4. Uses **Ireland** as a case study of what happens when one grid attracts too many data centres.

**KPIs**
1. **Forecast accuracy:** mean absolute error (MAE) on years the model never saw, beating a "no change" baseline.
2. **Ranking quality:** Spearman correlation between forecast and actual country rankings ≥ 0.9 (siting is a ranking decision).
3. **Business value:** tonnes of CO₂ avoided per year by siting at the recommended country instead of the median candidate.
""")

code(r"""
import json, warnings
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib.pyplot as plt, seaborn as sns
from scipy import stats
from scipy.optimize import curve_fit
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
from sklearn.ensemble import RandomForestRegressor, HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, silhouette_score
from sklearn.inspection import permutation_importance
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from statsmodels.tsa.holtwinters import ExponentialSmoothing
warnings.filterwarnings('ignore')

SEED = 42
ROOT = Path.cwd().parent if Path.cwd().name == 'notebooks' else Path.cwd()
RAW, OUT, FIG = ROOT / 'data' / 'raw', ROOT / 'outputs', ROOT / 'reports' / 'figures'
OUT.mkdir(exist_ok=True); FIG.mkdir(parents=True, exist_ok=True)
sns.set_theme(style='whitegrid', context='notebook')
GREEN, BLUE, ORANGE, RED, GREY, NAVY = '#2E8B57', '#2E62C9', '#D98B1E', '#B23B3B', '#6B7686', '#1F3864'
def savefig(name):
    plt.tight_layout(); plt.savefig(FIG / f'{name}.png', dpi=160, bbox_inches='tight'); plt.show()
print('Project root:', ROOT)
""")

md(r"""
## 2. Data understanding
| Source | What it gives | Granularity |
|---|---|---|
| **Our World in Data, energy dataset** (built from Ember and the Energy Institute) | electricity demand, carbon intensity of electricity, generation mix (coal, gas, nuclear, hydro, wind, solar), net imports | country × year, 1900–2025 |
| **IEA *Energy and AI* (2025) and *Key questions on energy and AI* (2026)** | global data-centre electricity demand: 2024, 2025 and four scenarios to 2035 | world × scenario × year |
| **Central Statistics Office (CSO), Ireland** | metered electricity used by data centres, quarterly 2015–2024, plus annual 2025 | Ireland × quarter |
""")

code(r"""
energy = pd.read_csv(RAW / 'owid-energy-data.csv')
codebook = pd.read_csv(RAW / 'owid-energy-codebook.csv')
print('OWID energy:', energy.shape, '| years', energy.year.min(), '–', energy.year.max())
COLS = ['electricity_demand', 'carbon_intensity_elec', 'renewables_share_elec', 'low_carbon_share_elec', 'fossil_share_elec',
        'coal_share_elec', 'gas_share_elec', 'nuclear_share_elec', 'hydro_share_elec', 'solar_share_elec', 'wind_share_elec',
        'net_elec_imports_share_demand', 'electricity_demand_per_capita']
display(codebook[codebook.column.isin(COLS)][['column', 'description', 'unit']].reset_index(drop=True))
""")

md(r"""
## 3. Data preparation
**Steps and the reason for each**
1. **Keep real countries only.** OWID also contains regions and income groups (codes starting `OWID_`), which would double-count.
2. **Keep 2000–2025.** Earlier generation-mix data is sparse and less relevant to grids today.
3. **Hold out 2025.** Only 90 countries have 2025 values yet. They are kept aside as a genuine "future" check of the final model.
4. **Fill short gaps** (at most 2 missing years) by linear interpolation *within* each country. Never extrapolate, never across countries.
5. **Keep grids of at least 5 TWh/year** (2024) for modelling. Tiny island grids are noisy and cannot host a large AI campus.
6. **Engineered features:** past changes in carbon intensity (1, 3 and 5 years), 5-year change in renewables share, solar + wind
   share, and 5-year demand growth. These describe the *direction* a grid is moving, not just where it is.
""")

code(r"""
c = energy[energy.iso_code.str.len().eq(3) & ~energy.iso_code.str.startswith('OWID', na=True) & energy.year.between(2000, 2025)].copy()
c = c[['country', 'iso_code', 'year', 'population'] + COLS].sort_values(['country', 'year'])
print('Countries:', c.country.nunique())
miss = c[c.year <= 2024][COLS].isna().mean().mul(100).round(1).rename('% missing (2000–2024)')
display(miss.to_frame())

actual_2025 = c[c.year == 2025].set_index('country')['carbon_intensity_elec'].dropna()   # held out
hist = c[c.year <= 2024].copy()
hist[COLS] = hist.groupby('country')[COLS].transform(lambda s: s.interpolate(limit=2, limit_area='inside'))
hist['solarwind_share_elec'] = hist.solar_share_elec.fillna(0) + hist.wind_share_elec.fillna(0)

demand24 = hist[hist.year == 2024].set_index('country').electricity_demand
panel_countries = demand24[demand24 >= 5].index
hist = hist[hist.country.isin(panel_countries)]
print(f'Modelling set: {hist.country.nunique()} countries with ≥ 5 TWh demand in 2024 | rows {len(hist)}')
print(f'2025 hold-out: {actual_2025.index.isin(panel_countries).sum()} of these countries already report 2025')
print('Carbon intensity range (gCO2/kWh):', hist.carbon_intensity_elec.min().round(1), '–', hist.carbon_intensity_elec.max().round(1))
""")

md("## 4. Exploratory data analysis")

code(r"""
fig, ax = plt.subplots(1, 3, figsize=(18, 4.8))
y24 = hist[hist.year == 2024]
sns.histplot(y24.carbon_intensity_elec, bins=30, color=NAVY, ax=ax[0])
ax[0].axvline(y24.carbon_intensity_elec.median(), color=ORANGE, ls='--', label=f'median {y24.carbon_intensity_elec.median():.0f}')
ax[0].set(title='Grid carbon intensity, 2024 (each bar = countries)', xlabel='gCO₂ per kWh'); ax[0].legend()

focus = ['United States', 'China', 'India', 'Germany', 'United Kingdom', 'Ireland', 'France', 'Norway', 'Sweden']
pal = dict(zip(focus, sns.color_palette('tab10', len(focus))))
for k in focus:
    d = hist[hist.country == k]; ax[1].plot(d.year, d.carbon_intensity_elec, label=k, color=pal[k], lw=2 if k == 'Ireland' else 1.4)
ax[1].set(title='Main data-centre markets: carbon intensity 2000–2024', ylabel='gCO₂/kWh'); ax[1].legend(fontsize=8, ncol=2)

sns.scatterplot(data=y24, x='low_carbon_share_elec', y='carbon_intensity_elec', size='electricity_demand', sizes=(15, 600),
                alpha=.55, color=BLUE, legend=False, ax=ax[2])
for k in ['Ireland', 'United States', 'China', 'Norway', 'India', 'France']:
    r = y24[y24.country == k].iloc[0]; ax[2].annotate(k, (r.low_carbon_share_elec, r.carbon_intensity_elec), fontsize=8)
ax[2].set(title='Low-carbon share vs carbon intensity, 2024 (size = demand)', xlabel='Low-carbon share of electricity (%)', ylabel='gCO₂/kWh')
savefig('fig01_eda_overview')
""")

code(r"""
# Statistical tests
rho, p = stats.spearmanr(y24.low_carbon_share_elec, y24.carbon_intensity_elec, nan_policy='omit')
print(f'Spearman correlation, low-carbon share vs carbon intensity (2024): rho = {rho:.2f}, p = {p:.1e}')

pair = hist[hist.year.isin([2014, 2024])].pivot(index='country', columns='year', values='carbon_intensity_elec').dropna()
w = stats.wilcoxon(pair[2014], pair[2024])
print(f'Median carbon intensity 2014 → 2024: {pair[2014].median():.0f} → {pair[2024].median():.0f} gCO2/kWh '
      f'(Wilcoxon signed-rank p = {w.pvalue:.1e}, n = {len(pair)} countries)')
print(f'Countries whose grid got cleaner: {(pair[2024] < pair[2014]).mean():.0%}')

chg = (pair[2024] - pair[2014]).sort_values()
fig, ax = plt.subplots(figsize=(10, 4.5))
show = pd.concat([chg.head(10), chg.tail(6)])
ax.barh(show.index, show.values, color=[GREEN if v < 0 else RED for v in show.values])
ax.set(title='Change in carbon intensity 2014–2024: fastest-cleaning and worsening grids', xlabel='Change in gCO₂/kWh')
savefig('fig02_change_2014_2024')
""")

code(r"""
plt.figure(figsize=(9, 6.5))
corr_cols = ['carbon_intensity_elec', 'low_carbon_share_elec', 'renewables_share_elec', 'coal_share_elec', 'gas_share_elec',
             'nuclear_share_elec', 'hydro_share_elec', 'solarwind_share_elec', 'electricity_demand_per_capita', 'net_elec_imports_share_demand']
sns.heatmap(y24[corr_cols].corr(method='spearman'), annot=True, fmt='.2f', cmap='RdBu_r', center=0, vmin=-1, vmax=1,
            xticklabels=[c.replace('_elec', '').replace('_share', '') for c in corr_cols],
            yticklabels=[c.replace('_elec', '').replace('_share', '') for c in corr_cols])
plt.title('Spearman correlation matrix (2024, one row per country)'); savefig('fig03_correlations')
""")

md(r"""
### 4.1 AI growth scenarios (IEA)
The IEA publishes anchor points rather than full paths. **Base** and **Headwinds** are filled by constant annual growth
(geometric interpolation) between published values. **Lift-Off** and **High Efficiency** only have a 2035 value, so they are
modelled as the Base path scaled by a factor that grows linearly from 1 in 2025 to their published 2035 ratio to Base
(1,700/1,200 and 970/1,200). This keeps every scenario consistently above or below Base, and the assumption is stated in the report.
""")

code(r"""
iea = pd.read_csv(RAW / 'iea_datacentre_scenarios.csv')
display(iea)
anchors = {'Base': {2024: 415, 2025: 485, 2030: 945, 2035: 1200},
           'Headwinds': {2024: 415, 2025: 485, 2030: 700, 2035: 700}}
def geo_path(a):
    yrs = sorted(a); out = {}
    for y0, y1 in zip(yrs[:-1], yrs[1:]):
        g = (a[y1] / a[y0]) ** (1 / (y1 - y0))
        for y in range(y0, y1 + 1): out[y] = a[y0] * g ** (y - y0)
    return out
scen = pd.DataFrame({k: geo_path(v) for k, v in anchors.items()})
for name, v2035 in {'Lift-Off': 1700, 'High Efficiency': 970}.items():
    ratio = v2035 / 1200
    scen[name] = [scen.loc[y, 'Base'] * (1 + (ratio - 1) * max(0, y - 2025) / 10) for y in scen.index]
scen = scen[['Lift-Off', 'Base', 'High Efficiency', 'Headwinds']].round(0)
display(scen.loc[[2024, 2025, 2027, 2030, 2035]])
SC_COL = {'Lift-Off': RED, 'Base': NAVY, 'High Efficiency': GREEN, 'Headwinds': GREY}
fig, ax = plt.subplots(figsize=(8, 4.5))
for k in scen: ax.plot(scen.index, scen[k], lw=2.2, label=k, color=SC_COL[k])
ax.scatter([2024, 2025], [415, 485], color='k', zorder=5, label='Reported (IEA)')
ax.set(title='Global data-centre electricity demand: IEA scenarios', ylabel='TWh per year'); ax.legend()
savefig('fig04_iea_scenarios')
""")

md(r"""
## 5. Forecasting grid carbon intensity (supervised learning)
**Set-up.** Each training example is a *(country, origin year t, horizon h)*. The features describe the grid in year *t* and
how it has been changing, and the target is the **change** in carbon intensity from *t* to *t + h* (h = 1–6 years). Predicting the
change, not the level, lets one model learn "how fast grids decarbonise" across countries.

**Leakage-free, time-based evaluation** (random splits would leak the future into training):
| Purpose | Trained on targets up to | Forecast origin | Years forecast |
|---|---|---|---|
| Validation (model choice) | 2015 | 2015 | 2016–2021 |
| **Test (locked)** | 2018 | 2018 | **2019–2024** |
| **Live check** | 2024 | 2024 | **2025** (real 2025 data) |
| Deployment | 2024 | 2024 | 2025–2030 |
""")

code(r"""
FEATS = ['ci', 'ci_d1', 'ci_d3', 'ci_d5', 'lowc', 'lowc_d5', 'ren', 'ren_d5', 'coal', 'gas', 'nuclear', 'hydro',
         'solarwind', 'solarwind_d5', 'dem_log', 'dem_g5', 'imports', 'h']
W = hist.set_index(['country', 'year'])
def origin_features(t):
    g = lambda col, y: W[col].xs(y, level='year') if y in W.index.levels[1] else pd.Series(dtype=float)
    f = pd.DataFrame({'ci': g('carbon_intensity_elec', t), 'lowc': g('low_carbon_share_elec', t), 'ren': g('renewables_share_elec', t),
                      'coal': g('coal_share_elec', t), 'gas': g('gas_share_elec', t), 'nuclear': g('nuclear_share_elec', t),
                      'hydro': g('hydro_share_elec', t), 'solarwind': g('solarwind_share_elec', t),
                      'dem_log': np.log1p(g('electricity_demand', t)), 'imports': g('net_elec_imports_share_demand', t)})
    for k in (1, 3, 5): f[f'ci_d{k}'] = f.ci - g('carbon_intensity_elec', t - k)
    f['lowc_d5'] = f.lowc - g('low_carbon_share_elec', t - 5); f['ren_d5'] = f.ren - g('renewables_share_elec', t - 5)
    f['solarwind_d5'] = f.solarwind - g('solarwind_share_elec', t - 5)
    f['dem_g5'] = (g('electricity_demand', t) / g('electricity_demand', t - 5)) ** (1 / 5) - 1
    f['origin'] = t
    return f.dropna(subset=['ci'])
def make_panel(origins, horizons=range(1, 7), max_target=2024):
    rows = []
    for t in origins:
        f = origin_features(t)
        for h in horizons:
            if t + h > max_target: continue
            tgt = W['carbon_intensity_elec'].xs(t + h, level='year')
            d = f.join(tgt.rename('ci_target'), how='inner').dropna(subset=['ci_target']).assign(h=h, target_year=t + h)
            rows.append(d)
    p = pd.concat(rows).reset_index().rename(columns={'index': 'country'})
    p['y'] = p.ci_target - p.ci
    return p
full = make_panel(range(2005, 2024))
print('Panel rows:', len(full), '| countries:', full.country.nunique())
display(full.head())
""")

code(r"""
def split(origin):
    tr = full[full.target_year <= origin]
    te = full[(full.origin == origin) & (full.h <= 6)]
    return tr, te

def trend_baseline(df_te):
    # per-country straight line through the last 6 years of carbon intensity, extended to the target year
    out = []
    for _, r in df_te.iterrows():
        s = W['carbon_intensity_elec'].loc[r.country].loc[r.origin - 5:r.origin].dropna()
        if len(s) >= 3:
            b = np.polyfit(s.index, s.values, 1); out.append(max(0, np.polyval(b, r.target_year)))
        else: out.append(r.ci)
    return np.array(out)

MODELS = {
    'Ridge regression': make_pipeline(SimpleImputer(strategy='median'), StandardScaler(), Ridge(alpha=10)),
    'Random forest': make_pipeline(SimpleImputer(strategy='median'), RandomForestRegressor(n_estimators=400, min_samples_leaf=5, random_state=SEED, n_jobs=-1)),
    'Gradient boosting': HistGradientBoostingRegressor(max_depth=3, learning_rate=0.05, max_iter=400, min_samples_leaf=20, random_state=SEED),
}
def evaluate(origin):
    tr, te = split(origin); rows, preds = [], {}
    preds['No-change baseline'] = te.ci.values
    preds['Linear trend baseline'] = trend_baseline(te)
    for name, m in MODELS.items():
        m.fit(tr[FEATS], tr.y); preds[name] = np.clip(te.ci.values + m.predict(te[FEATS]), 0, None)
    for name, p in preds.items():
        rows.append({'model': name, 'MAE (gCO2/kWh)': mean_absolute_error(te.ci_target, p),
                     'RMSE': mean_squared_error(te.ci_target, p) ** 0.5,
                     'Spearman rank (final year)': stats.spearmanr(te[te.h == te.h.max()].ci_target, p[te.h == te.h.max()]).statistic})
    return pd.DataFrame(rows).set_index('model'), te.assign(**{k: v for k, v in preds.items()})

val, _ = evaluate(2015)
print('VALIDATION: origin 2015, forecasting 2016–2021'); display(val.round(3))
""")

code(r"""
# Light tuning of gradient boosting on the validation window only
grid = [(d, lr) for d in (2, 3, 4) for lr in (0.03, 0.05, 0.1)]
tr, te = split(2015); scores = []
for d, lr in grid:
    m = HistGradientBoostingRegressor(max_depth=d, learning_rate=lr, max_iter=400, min_samples_leaf=20, random_state=SEED).fit(tr[FEATS], tr.y)
    scores.append((d, lr, mean_absolute_error(te.ci_target, np.clip(te.ci + m.predict(te[FEATS]), 0, None))))
best_d, best_lr, best_mae = min(scores, key=lambda s: s[2])
print(f'Best gradient boosting on validation: max_depth={best_d}, learning_rate={best_lr} (MAE {best_mae:.2f})')
MODELS['Gradient boosting'] = HistGradientBoostingRegressor(max_depth=best_d, learning_rate=best_lr, max_iter=400, min_samples_leaf=20, random_state=SEED)
val, _ = evaluate(2015)
BEST = val.drop(['No-change baseline', 'Linear trend baseline']).sort_values('MAE (gCO2/kWh)').index[0]
print('Model chosen on validation:', BEST)
""")

md("### 5.1 Locked test: forecasting 2019–2024 from 2018")

code(r"""
test, te_pred = evaluate(2018)
display(test.round(3))
improve = 1 - test.loc[BEST, 'MAE (gCO2/kWh)'] / test.loc['No-change baseline', 'MAE (gCO2/kWh)']
print(f'{BEST} reduces error by {improve:.0%} vs the no-change baseline on the locked test.')

by_h = te_pred.groupby('h').apply(lambda d: pd.Series({m: mean_absolute_error(d.ci_target, d[m]) for m in ['No-change baseline', 'Linear trend baseline', BEST]}))
fig, ax = plt.subplots(1, 2, figsize=(14, 4.6))
for m, col in zip(by_h.columns, [GREY, ORANGE, NAVY]): ax[0].plot(by_h.index + 2018, by_h[m], marker='o', label=m, color=col)
ax[0].set(title='Test error by forecast year (origin 2018)', xlabel='Year forecast', ylabel='MAE (gCO₂/kWh)'); ax[0].legend()
last = te_pred[te_pred.h == 6]
ax[1].scatter(last.ci_target, last[BEST], s=18, color=NAVY, alpha=.7)
mx = last.ci_target.max() * 1.05; ax[1].plot([0, mx], [0, mx], 'k:')
ax[1].set(title=f'2024 actual vs forecast made in 2018 ({BEST})', xlabel='Actual 2024 (gCO₂/kWh)', ylabel='Forecast')
savefig('fig05_forecast_test')
test.to_csv(OUT / 'forecast_test_metrics.csv')
""")

code(r"""
# Uncertainty: 10th–90th percentile intervals with quantile gradient boosting
tr, te = split(2018)
q = {a: HistGradientBoostingRegressor(loss='quantile', quantile=a, max_depth=best_d, learning_rate=best_lr, max_iter=400,
                                      min_samples_leaf=20, random_state=SEED).fit(tr[FEATS], tr.y) for a in (0.1, 0.9)}
lo, hi = te.ci + q[0.1].predict(te[FEATS]), te.ci + q[0.9].predict(te[FEATS])
coverage = ((te.ci_target >= lo) & (te.ci_target <= hi)).mean()
print(f'80% prediction interval covers {coverage:.0%} of actual test values (target 80%). Median width: {(hi - lo).median():.0f} gCO2/kWh')

# Explainability: which features drive the forecast?
m = MODELS[BEST].fit(tr[FEATS], tr.y)
pi = permutation_importance(m, te[FEATS], te.y, n_repeats=20, random_state=SEED, scoring='neg_mean_absolute_error')
imp = pd.Series(pi.importances_mean, index=FEATS).sort_values()
plt.figure(figsize=(7, 5)); imp.plot.barh(color=NAVY)
plt.title('Permutation importance (increase in MAE when a feature is shuffled)'); plt.xlabel('gCO₂/kWh'); savefig('fig06_feature_importance')
""")

md("### 5.2 Final model: live check on 2025 and forecasts to 2030")

code(r"""
final = MODELS[BEST].fit(full[FEATS], full.y)
qf = {a: HistGradientBoostingRegressor(loss='quantile', quantile=a, max_depth=best_d, learning_rate=best_lr, max_iter=400,
                                       min_samples_leaf=20, random_state=SEED).fit(full[FEATS], full.y) for a in (0.1, 0.9)}
f24 = origin_features(2024)
fc = []
for h in range(1, 7):
    X = f24.assign(h=h)[FEATS]
    fc.append(pd.DataFrame({'country': f24.index, 'year': 2024 + h, 'ci_2024': f24.ci.values,
                            'forecast': np.clip(f24.ci.values + final.predict(X), 0, None),
                            'p10': np.clip(f24.ci.values + qf[0.1].predict(X), 0, None),
                            'p90': np.clip(f24.ci.values + qf[0.9].predict(X), 0, None)}))
fc = pd.concat(fc, ignore_index=True)
fc['p10'] = fc[['p10', 'forecast']].min(axis=1); fc['p90'] = fc[['p90', 'forecast']].max(axis=1)

live = fc[fc.year == 2025].set_index('country').join(actual_2025.rename('actual_2025'), how='inner')
live_mae, naive_mae = mean_absolute_error(live.actual_2025, live.forecast), mean_absolute_error(live.actual_2025, live.ci_2024)
print(f'LIVE CHECK on real 2025 data ({len(live)} countries): model MAE {live_mae:.1f} vs no-change {naive_mae:.1f} gCO2/kWh; '
      f'inside 80% interval: {((live.actual_2025 >= live.p10) & (live.actual_2025 <= live.p90)).mean():.0%}')
f30 = fc[fc.year == 2030].set_index('country')
display(f30.sort_values('forecast')[['ci_2024', 'forecast', 'p10', 'p90']].round(0).head(10))
fc.to_csv(OUT / 'carbon_intensity_forecasts_2025_2030.csv', index=False)
""")

md(r"""
## 6. Siting clusters (unsupervised learning)
Countries are grouped on five standardised features that matter for siting: forecast 2030 carbon intensity, current low-carbon
share, speed of decarbonisation (5-year change), demand growth (grid pressure) and grid size. The number of clusters *k* is
chosen with the silhouette score.
""")

code(r"""
cand = hist[hist.year == 2024].set_index('country')
cand = cand[cand.electricity_demand >= 20]                                  # big enough grid for a large AI campus
X = pd.DataFrame({'ci_2030': f30.forecast, 'lowc_2024': cand.low_carbon_share_elec, 'ci_change_5y': f24.ci_d5,
                  'demand_growth_5y': f24.dem_g5, 'log_demand': np.log(cand.electricity_demand)}).loc[cand.index].dropna()
Xs = StandardScaler().fit_transform(X)
sil = {k: silhouette_score(Xs, KMeans(k, n_init=20, random_state=SEED).fit_predict(Xs)) for k in range(2, 8)}
print('Silhouette by k:', {k: round(v, 3) for k, v in sil.items()})
# k = 2 only splits "clean vs not", which is too coarse for a siting decision, so k is chosen among 3-6
K = max(range(3, 7), key=sil.get); print('Chosen k (best silhouette with at least 3 actionable groups):', K)
km = KMeans(K, n_init=20, random_state=SEED).fit(Xs); X['cluster'] = km.labels_
prof = X.groupby('cluster').agg(countries=('ci_2030', 'size'), ci_2030=('ci_2030', 'median'), lowc_2024=('lowc_2024', 'median'),
                                ci_change_5y=('ci_change_5y', 'median'), demand_growth_5y=('demand_growth_5y', 'median'),
                                log_demand=('log_demand', 'median'))
def name_cluster(r):          # names come from each cluster's profile, not from hand-picking countries
    if r.ci_2030 < 200 and r.demand_growth_5y <= 0.03: return 'Clean & stable grids'
    if r.ci_2030 < 350 and r.demand_growth_5y > 0.05: return 'Clean but fast-growing grids'
    if r.ci_change_5y < -100: return 'Fast decarbonisers'
    if r.log_demand > 5: return 'Large fossil-heavy grids'
    return 'Small fossil-dependent grids'
NAME = {}
for cl, r in prof.sort_values('ci_2030').iterrows():
    n = name_cluster(r); NAME[cl] = n if n not in NAME.values() else f'{n} ({cl})'
X['cluster_name'] = X.cluster.map(NAME); prof.index = prof.index.map(NAME)
names = list(prof.sort_values('ci_2030').index)
display(prof.loc[names].drop(columns='log_demand').round(2))
for n in names: print(f'{n}:', ', '.join(X[X.cluster_name == n].sort_values("ci_2030").index[:12]))

pcs = PCA(2, random_state=SEED).fit_transform(Xs)
plt.figure(figsize=(8, 5.5)); cmap = dict(zip(names, [GREEN, '#8BC34A', BLUE, ORANGE, RED, GREY][:K]))
for n in names:
    m_ = X.cluster_name.values == n; plt.scatter(pcs[m_, 0], pcs[m_, 1], label=n, color=cmap[n], s=40, alpha=.8)
for k in ['Ireland', 'United States', 'China', 'Norway', 'India', 'France', 'Germany', 'Sweden', 'Poland']:
    if k in X.index: i = X.index.get_loc(k); plt.annotate(k, pcs[i], fontsize=8)
plt.title(f'Siting clusters (K-means, k = {K}) shown on two principal components'); plt.xlabel('PC1'); plt.ylabel('PC2'); plt.legend()
savefig('fig07_clusters')
""")

md(r"""
## 7. Scenario simulation and siting ranking
**Campus assumptions** (editable in the web app): 100 MW of IT load, power usage effectiveness (PUE) 1.2 and 80% average
utilisation, so annual electricity = 100 MW × 8,760 h × 0.8 × 1.2 ≈ 841 GWh. Emissions = electricity × forecast grid carbon
intensity (location-based accounting) for **2026–2030**.

**Siting score** (0–100, higher is better): 70% cumulative emissions, 20% grid pressure (campus demand as a share of national
demand) and 10% forecast uncertainty (width of the 80% interval).
""")

code(r"""
IT_MW, PUE, UTIL = 100, 1.2, 0.8
campus_gwh = IT_MW * 8760 * UTIL * PUE / 1000
yrs = range(2026, 2031)
em = fc[fc.year.isin(yrs) & fc.country.isin(X.index)].groupby('country').forecast.sum() * campus_gwh / 1000   # kt CO2 over 5 years
site = X.join(pd.DataFrame({'emissions_kt_2026_30': em, 'grid_share_pct': campus_gwh / 1000 / cand.electricity_demand * 100,
                            'uncertainty': (f30.p90 - f30.p10)}), how='left')
rank_pct = lambda s: s.rank(pct=True)
site['score'] = (100 * (1 - (0.7 * rank_pct(site.emissions_kt_2026_30) + 0.2 * rank_pct(site.grid_share_pct) + 0.1 * rank_pct(site.uncertainty)))).round(1)
site = site.sort_values('score', ascending=False)
display(site[['cluster_name', 'ci_2030', 'emissions_kt_2026_30', 'grid_share_pct', 'score']].round(1).head(15))
med = site.emissions_kt_2026_30.median(); best = site.iloc[0]
saved_per_year = (med - best.emissions_kt_2026_30) / 5
print(f'Campus electricity: {campus_gwh:.0f} GWh/yr. Best site: {site.index[0]} ({best.emissions_kt_2026_30:.0f} kt CO2 over 2026–30) '
      f'vs median candidate {med:.0f} kt → avoids ~{saved_per_year:.0f} kt CO2 per year.')
for k in ['Ireland', 'United States', 'United Kingdom', 'Germany']:
    if k in site.index: print(f'  {k}: rank {site.index.get_loc(k) + 1}/{len(site)}, {site.loc[k, "emissions_kt_2026_30"]:.0f} kt, grid share {site.loc[k, "grid_share_pct"]:.1f}%')
site.to_csv(OUT / 'siting_ranking.csv')

top = pd.concat([site.head(12), site.loc[[k for k in ['Ireland', 'United States', 'China', 'India'] if k in site.index and k not in site.head(12).index]]])
plt.figure(figsize=(10, 6)); plt.barh(top.index[::-1], top.emissions_kt_2026_30[::-1] / 5, color=[cmap[n] for n in top.cluster_name[::-1]])
plt.axvline(med / 5, color='k', ls=':', label='median candidate'); plt.legend()
plt.title(f'Annual CO₂ of a {IT_MW} MW AI campus by country (2026–30 average)'); plt.xlabel('kt CO₂ per year'); savefig('fig08_siting_ranking')
""")

code(r"""
# Global view: data-centre emissions in 2030 under each AI scenario and two siting strategies
w_bau = {'United States': .45, 'China': .25}                                   # IEA 2024 shares; Europe 15%, rest 15%
eu = [k for k in ['Germany', 'France', 'United Kingdom', 'Ireland', 'Netherlands', 'Sweden', 'Spain', 'Italy', 'Poland', 'Denmark', 'Norway', 'Finland', 'Belgium'] if k in f30.index]
dem = hist[hist.year == 2024].set_index('country').electricity_demand
wavg = lambda ks: np.average(f30.loc[ks, 'forecast'], weights=dem.loc[ks])
rest = [k for k in f30.index if k not in eu + list(w_bau)]
ci_bau = .45 * f30.loc['United States', 'forecast'] + .25 * f30.loc['China', 'forecast'] + .15 * wavg(eu) + .15 * wavg(rest)
ci_clean = site[site.cluster_name == 'Clean & stable grids'].ci_2030.median()
print(f'2030 carbon intensity: today\'s location mix {ci_bau:.0f} gCO2/kWh vs "Clean & stable" cluster {ci_clean:.0f} gCO2/kWh')
g = []
for s in scen:
    new = scen.loc[2030, s] - 415
    g.append({'scenario': s, 'DC demand 2030 (TWh)': scen.loc[2030, s], 'new demand vs 2024 (TWh)': new,
              'Mt CO2, new demand at current location mix': new * ci_bau / 1000, 'Mt CO2, new demand on clean grids': new * ci_clean / 1000})
g = pd.DataFrame(g).set_index('scenario'); g['Mt CO2 avoided by clean siting'] = g.iloc[:, 2] - g.iloc[:, 3]
display(g.round(0)); g.to_csv(OUT / 'scenario_emissions_2030.csv')
ax = g[['Mt CO2, new demand at current location mix', 'Mt CO2, new demand on clean grids']].plot.bar(figsize=(8, 4.5), color=[GREY, GREEN], rot=0)
ax.set(title='CO₂ from AI-driven growth in data-centre demand in 2030', ylabel='Mt CO₂ per year', xlabel=''); savefig('fig09_scenario_emissions')
""")

md(r"""
## 8. Case study: Ireland, a grid that attracted too many data centres
Quarterly data-centre electricity from the CSO. Four growth models are trained on **2015–2022** and tested on **2023–2024**;
the best is then checked against the **2025 annual figure (7,663 GWh)**, which was published after the data used for training.
""")

code(r"""
q = pd.read_csv(RAW / 'cso_ireland_datacentres_quarterly.csv'); ann = pd.read_csv(RAW / 'cso_ireland_annual.csv')
q['t'] = q.year + (q.quarter - 1) / 4; q['date'] = pd.PeriodIndex.from_fields(year=q.year, quarter=q.quarter, freq='Q').to_timestamp()
s = q.set_index('date').datacentre_gwh
growth = (ann.set_index('year').datacentre_gwh.pct_change() * 100).round(1)
print('Annual growth of Irish data-centre electricity (%):', growth.dropna().to_dict())
slope = stats.linregress(q.t, np.log(q.datacentre_gwh))
print(f'Log-linear trend 2015–2024: {np.expm1(slope.slope):.1%} per year (R² = {slope.rvalue**2:.3f}, p = {slope.pvalue:.1e})')

train, testq = q[q.year <= 2022], q[q.year >= 2023]
logistic = lambda t, K, r, t0: K / (1 + np.exp(-r * (t - t0)))
def fit_models(d):
    m = {}
    b = np.polyfit(d.t, d.datacentre_gwh, 1); m['Linear trend'] = lambda t, b=b: np.polyval(b, t)
    bl = np.polyfit(d.t, np.log(d.datacentre_gwh), 1); m['Exponential'] = lambda t, b=bl: np.exp(np.polyval(b, t))
    hw = ExponentialSmoothing(d.datacentre_gwh.values, trend='add', damped_trend=True).fit()
    m['Damped trend (Holt)'] = lambda t, hw=hw, t_end=d.t.max(): hw.forecast(int(round((np.max(t) - t_end) * 4)))[-len(np.atleast_1d(t)):]
    p, _ = curve_fit(logistic, d.t, d.datacentre_gwh, p0=[3000, 0.5, 2024], bounds=([500, 0.01, 2015], [20000, 3, 2045]), maxfev=20000)
    m['Logistic (saturating)'] = lambda t, p=p: logistic(t, *p)
    return m
mods = fit_models(train)
res = {k: np.mean(np.abs(f(testq.t.values) - testq.datacentre_gwh.values) / testq.datacentre_gwh.values) * 100 for k, f in mods.items()}
irl = pd.Series(res, name='test MAPE % (2023–24)').sort_values(); display(irl.round(1).to_frame())

full_m = fit_models(q)
t25 = 2025 + np.arange(4) / 4
pred25 = {k: float(np.sum(f(t25))) for k, f in full_m.items()}
check = pd.DataFrame({'2025 forecast (GWh)': pred25, 'error vs actual 7,663 GWh (%)': {k: (v / 7663 - 1) * 100 for k, v in pred25.items()}})
display(check.round(1))
""")

code(r"""
# Ireland to 2030: model trends vs IEA scenario growth, and the share of the grid
other_g = (ann.other_gwh.iloc[9] / ann.other_gwh.iloc[0]) ** (1 / 9) - 1             # other users' growth 2015-24
yrs_f = np.arange(2025, 2031)
paths = {k: [float(np.sum(f(y + np.arange(4) / 4))) for y in yrs_f] for k, f in full_m.items() if k in ['Damped trend (Holt)', 'Logistic (saturating)', 'Exponential']}
for sname in ['Base', 'Lift-Off', 'Headwinds']:
    paths[f'IEA {sname} growth'] = [7663 * scen.loc[y, sname] / scen.loc[2025, sname] for y in yrs_f]
irl_f = pd.DataFrame(paths, index=yrs_f)
other_f = pd.Series([ann.other_gwh.iloc[9] * (1 + other_g) ** (y - 2024) for y in yrs_f], index=yrs_f)
share_f = irl_f.div(irl_f.add(other_f, axis=0)) * 100
display(pd.concat({'GWh': irl_f.loc[[2025, 2030]].T, 'share of electricity %': share_f.loc[[2025, 2030]].T}, axis=1).round(0))
irl_ci = hist[(hist.country == 'Ireland') & (hist.year == 2024)].carbon_intensity_elec.iloc[0]
print(f'Irish data centres in 2024: 6.97 TWh × {irl_ci:.0f} g/kWh ≈ {6.969 * irl_ci / 1000:.2f} Mt CO2')

fig, ax = plt.subplots(1, 2, figsize=(15, 4.8))
ax[0].plot(q.t, q.datacentre_gwh * 4, 'o-', color=NAVY, ms=3, label='Actual (quarterly, annualised)')
ax[0].scatter([2025.5], [7663], color=RED, zorder=5, s=60, label='2025 actual (held out)')
for k, col in zip(irl_f.columns, [BLUE, GREEN, ORANGE, NAVY, RED, GREY]): ax[0].plot(irl_f.index + .5, irl_f[k], '--', color=col, label=k)
ax[0].set(title='Ireland: data-centre electricity, actual and forecast', ylabel='GWh per year'); ax[0].legend(fontsize=7)
share_hist = ann.dropna(subset=['total_gwh']).set_index('year').datacentre_share_pct
ax[1].plot(share_hist.index, share_hist, 'o-', color=NAVY, label='Actual (CSO)')
for k, col in zip(share_f.columns, [BLUE, GREEN, ORANGE, NAVY, RED, GREY]): ax[1].plot(share_f.index, share_f[k], '--', color=col, label=k)
ax[1].set(title='Share of Ireland’s metered electricity used by data centres', ylabel='%'); ax[1].legend(fontsize=7)
savefig('fig10_ireland')
""")

md(r"""
## 9. Save outputs for the web prototype
""")

code(r"""
hist_out = hist[['country', 'year', 'carbon_intensity_elec', 'low_carbon_share_elec', 'electricity_demand']].dropna(subset=['carbon_intensity_elec'])
web = {
    'meta': {'best_model': BEST, 'test_mae': round(float(test.loc[BEST, 'MAE (gCO2/kWh)']), 1),
             'naive_mae': round(float(test.loc['No-change baseline', 'MAE (gCO2/kWh)']), 1),
             'test_spearman': round(float(test.loc[BEST, 'Spearman rank (final year)']), 3),
             'live_mae': round(live_mae, 1), 'live_naive_mae': round(naive_mae, 1), 'live_n': int(len(live)),
             'coverage': round(float(coverage), 2), 'k': int(K), 'campus_default': {'it_mw': IT_MW, 'pue': PUE, 'util': UTIL}},
    'countries': {k: {'cluster': X.loc[k, 'cluster_name'] if k in X.index else None,
                      'demand_2024': round(float(dem.get(k, np.nan)), 2),
                      'hist': hist_out[hist_out.country == k][['year', 'carbon_intensity_elec']].round(1).values.tolist(),
                      'fc': fc[fc.country == k][['year', 'forecast', 'p10', 'p90']].round(1).values.tolist()}
                  for k in fc.country.unique()},
    'scenarios': {s: scen[s].round(0).to_dict() for s in scen},
    'scenario_emissions': g.round(1).reset_index().to_dict(orient='records'),
    'ireland': {'quarterly': q[['year', 'quarter', 'datacentre_gwh']].values.tolist(), 'annual': ann[['year', 'datacentre_gwh', 'total_gwh', 'datacentre_share_pct']].fillna(0).values.tolist(),
                'forecast_gwh': irl_f.round(0).to_dict(), 'forecast_share': share_f.round(1).to_dict(), 'test_mape': irl.round(1).to_dict()},
    'ci_bau_2030': round(float(ci_bau), 1), 'ci_clean_2030': round(float(ci_clean), 1),
}
(OUT / 'web_data.json').write_text(json.dumps(web, default=lambda o: None if (isinstance(o, float) and np.isnan(o)) else str(o)))
print('Saved outputs:', sorted(p.name for p in OUT.iterdir()))
""")

md(r"""
## 10. Conclusions (update the numbers from your own run)
* Grids differ by more than an order of magnitude in carbon intensity, so **location is the largest single lever** on AI's
  emissions; it is bigger than most efficiency measures.
* A gradient-boosting model forecasts carbon intensity more accurately than "no change" and straight-line trends on years it
  never saw (2019–2024) and on real 2025 data, and it ranks countries reliably, which is what a siting decision needs.
* The clean-grid cluster offers far lower emissions per campus; the scenario model shows how many Mt CO₂ could be avoided in 2030
  if AI growth were steered there.
* Ireland shows the other side of the trade-off: a mid-carbon grid where data centres already use nearly a quarter of
  electricity. Further growth there raises both emissions and grid risk.
* **Limits:** national averages hide regional grids (for example US states and Norwegian price zones); location-based
  accounting ignores power-purchase agreements; water use, land use and grid connection queues are not modelled; and IEA
  scenarios are themselves uncertain.
""")

nb = nbf.v4.new_notebook(); nb['cells'] = cells
nb['metadata']['kernelspec'] = {'name': 'python3', 'display_name': 'Python 3', 'language': 'python'}
out = Path(__file__).resolve().parents[1] / 'notebooks' / 'ai_datacentre_siting.ipynb'
nbf.write(nb, out); print('wrote', out)
