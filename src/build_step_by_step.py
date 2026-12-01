"""Builds notebooks/ai_datacentre_step_by_step.ipynb: the whole project in small, explained steps using plain Python.

    python src/build_step_by_step.py
"""
from pathlib import Path
import nbformat as nbf

cells = []
def md(s): cells.append(nbf.v4.new_markdown_cell(s.strip()))
def code(s): cells.append(nbf.v4.new_code_cell(s.strip()))

# =====================================================================================================================
md(r"""
# Where should the next AI data centre go? (step-by-step version)
**Module:** BDA25701 Data Science Concepts

Every step below has three parts:
* **What we are doing:** in plain words.
* **The code:** kept simple, using ordinary loops and named variables instead of shortcuts.
* **What to look for:** what the printout or chart tells you.

Run the cells **from top to bottom** (or press *Run All*). Each cell uses variables created by the cells above it.

## Part 0: The business problem
A company wants to build a large **AI data centre**. It will use a huge amount of electricity for many years.
How much CO₂ that electricity causes depends on the **country's power grid**:
* Norway or France: mostly hydro and nuclear power, so very little CO₂.
* Poland or India: mostly coal power, so a lot of CO₂.

The number that measures this is **carbon intensity** = grams of CO₂ released per kilowatt-hour of electricity (**gCO₂/kWh**).

**Question for the business:** *In which country should the company build, so the data centre causes the least CO₂ in
2026–2030 without putting too much pressure on the local grid?*

**The problem:** we only know carbon intensity **up to 2024**, but the data centre will run in **2026–2030**, so we must
**predict the future**. That is the machine-learning part.

**How we will judge success (KPIs)**
1. Our predictions must be **more accurate than simply assuming nothing changes**.
2. Our predictions must put countries in the **right order** (rank correlation of at least 0.9), because choosing a site is a ranking decision.
3. We report the **tonnes of CO₂ saved** by building in the best country instead of an average one.
""")

# =====================================================================================================================
md(r"""
## Part 1: Load the tools (libraries)
**What we are doing:** importing the Python libraries we need.
* `pandas`: tables (like Excel in Python)
* `numpy`: maths
* `matplotlib` and `seaborn`: charts
* `scipy`: statistical tests
* `sklearn` (scikit-learn): machine learning
* `statsmodels`: time-series forecasting (used for Ireland)
""")
code(r"""
import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from scipy import stats
from scipy.optimize import curve_fit

from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.linear_model import Ridge
from sklearn.ensemble import RandomForestRegressor, HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, silhouette_score
from sklearn.inspection import permutation_importance
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from statsmodels.tsa.holtwinters import ExponentialSmoothing

warnings.filterwarnings('ignore')
sns.set_theme(style='whitegrid')
print('All libraries loaded.')
""")

md(r"""
**What we are doing:** setting up folder paths, colours and a fixed random seed.

The **random seed** (42) makes the random parts of machine learning give the **same result every time** you run the
notebook, so your numbers can be compared with the reference run.
""")
code(r"""
SEED = 42

# The notebook lives in the 'notebooks' folder; the project folder is one level up
if Path.cwd().name == 'notebooks':
    ROOT = Path.cwd().parent
else:
    ROOT = Path.cwd()

RAW_FOLDER = ROOT / 'data' / 'raw'          # where the input data is
OUTPUT_FOLDER = ROOT / 'outputs'            # where we save results
FIGURE_FOLDER = ROOT / 'reports' / 'figures'
OUTPUT_FOLDER.mkdir(exist_ok=True)
FIGURE_FOLDER.mkdir(parents=True, exist_ok=True)

GREEN, BLUE, ORANGE, RED, GREY, NAVY = '#2E8B57', '#2E62C9', '#D98B1E', '#B23B3B', '#6B7686', '#1F3864'

def save_chart(name):
    # Save the current chart as a PNG (for the report) and show it
    plt.tight_layout()
    plt.savefig(FIGURE_FOLDER / (name + '.png'), dpi=160, bbox_inches='tight')
    plt.show()

print('Project folder:', ROOT)
print('Data files:', [f.name for f in RAW_FOLDER.iterdir()])
""")

# =====================================================================================================================
md(r"""
## Part 2: Load and look at the data
**What we are doing:** reading the main dataset, *Our World in Data – energy*. It has **one row per country per year**.

**What to look for:** the number of rows and columns, and what a row looks like.
""")
code(r"""
energy = pd.read_csv(RAW_FOLDER / 'owid-energy-data.csv')

print('Number of rows:   ', energy.shape[0])
print('Number of columns:', energy.shape[1])
print('First year:', energy['year'].min(), '  Last year:', energy['year'].max())
energy[['country', 'year', 'electricity_demand', 'carbon_intensity_elec', 'coal_share_elec', 'wind_share_elec']].tail()
""")

md(r"""
**What we are doing:** the dataset has 130 columns. We only need the 13 below. The **codebook** file explains each one.
""")
code(r"""
COLUMNS_WE_NEED = [
    'electricity_demand',            # total electricity used (TWh)
    'carbon_intensity_elec',         # gCO2 per kWh  <-- the thing we want to predict
    'renewables_share_elec',         # % of electricity from renewables
    'low_carbon_share_elec',         # % from renewables + nuclear
    'fossil_share_elec',             # % from coal + gas + oil
    'coal_share_elec',
    'gas_share_elec',
    'nuclear_share_elec',
    'hydro_share_elec',
    'solar_share_elec',
    'wind_share_elec',
    'net_elec_imports_share_demand', # % of electricity imported from neighbours
    'electricity_demand_per_capita',
]
codebook = pd.read_csv(RAW_FOLDER / 'owid-energy-codebook.csv')
codebook[codebook['column'].isin(COLUMNS_WE_NEED)][['column', 'description', 'unit']]
""")

md(r"""
Let's look at **one country** to understand the data: Ireland, every 4 years.
""")
code(r"""
ireland_rows = energy[(energy['country'] == 'Ireland') & (energy['year'] >= 2000)]
ireland_rows[['year', 'electricity_demand', 'carbon_intensity_elec', 'coal_share_elec', 'gas_share_elec', 'wind_share_elec']].iloc[::4]
""")

# =====================================================================================================================
md(r"""
## Part 3: Clean the data (data preparation)
We do this one step at a time, printing how many rows remain after each step.

### Step 3.1: Keep real countries only
The file also contains groups like *"World"*, *"Europe"* and *"High-income countries"*. Real countries have a
**3-letter ISO code** (IRL, FRA, USA). Groups have no code, or a code starting with `OWID_`. Keeping the groups would
count the same electricity twice.
""")
code(r"""
print('Rows before:', len(energy))

is_real_country = []
for code_value in energy['iso_code']:
    if isinstance(code_value, str) and len(code_value) == 3 and not code_value.startswith('OWID'):
        is_real_country.append(True)
    else:
        is_real_country.append(False)

countries = energy[is_real_country]
print('Rows after keeping real countries:', len(countries))
print('Number of countries:', countries['country'].nunique())
""")

md(r"""
### Step 3.2: Keep the years 2000–2025 and only the columns we need
""")
code(r"""
countries = countries[(countries['year'] >= 2000) & (countries['year'] <= 2025)]
countries = countries[['country', 'iso_code', 'year', 'population'] + COLUMNS_WE_NEED]
countries = countries.sort_values(['country', 'year'])
print('Rows:', len(countries))
""")

md(r"""
### Step 3.3: Put 2025 aside as a "surprise test"
Only some countries have reported **2025** yet. We **hide** 2025 from the model completely and use it at the very end to
check our forecasts against real numbers the model has never seen.
""")
code(r"""
rows_2025 = countries[countries['year'] == 2025]
actual_2025 = rows_2025.set_index('country')['carbon_intensity_elec'].dropna()
print('Countries with real 2025 carbon intensity (kept hidden):', len(actual_2025))

history = countries[countries['year'] <= 2024].copy()
print('Rows we will work with (2000–2024):', len(history))
""")

md(r"""
### Step 3.4: Check for missing values
**What to look for:** about 3–7% of values are missing. That is small, but we need to handle it.
""")
code(r"""
missing_percent = history[COLUMNS_WE_NEED].isna().mean() * 100
missing_percent.round(1).to_frame('% missing')
""")

md(r"""
### Step 3.5: Fill small gaps
If a country is missing **one or two years in the middle** of its data, we fill the gap with a straight line between the
year before and the year after (**linear interpolation**). We never fill the beginning or end of a series, and we never
copy values between countries.

Example: if Ireland had 300 in 2010, nothing in 2011 and 280 in 2012, the gap becomes 290.
""")
code(r"""
print('Missing values before filling:', int(history[COLUMNS_WE_NEED].isna().sum().sum()))

filled_parts = []
for country_name in history['country'].unique():
    one_country = history[history['country'] == country_name].copy()
    for column in COLUMNS_WE_NEED:
        one_country[column] = one_country[column].interpolate(limit=2, limit_area='inside')
    filled_parts.append(one_country)
history = pd.concat(filled_parts)

print('Missing values after filling: ', int(history[COLUMNS_WE_NEED].isna().sum().sum()))
""")

md(r"""
### Step 3.6: Create a new column: solar + wind share
Solar and wind are the fastest-growing kinds of clean power, so we add them together into one useful column.
""")
code(r"""
history['solarwind_share_elec'] = history['solar_share_elec'].fillna(0) + history['wind_share_elec'].fillna(0)
history[history['country'] == 'Ireland'][['year', 'solar_share_elec', 'wind_share_elec', 'solarwind_share_elec']].tail(3)
""")

md(r"""
### Step 3.7: Keep countries with at least 5 TWh of demand
Very small grids (tiny islands) jump around a lot and could never host a big AI data centre, so we remove them.
""")
code(r"""
demand_2024 = history[history['year'] == 2024].set_index('country')['electricity_demand']

big_enough_countries = []
for country_name, demand in demand_2024.items():
    if demand >= 5:
        big_enough_countries.append(country_name)

history = history[history['country'].isin(big_enough_countries)]
print('Countries kept:', len(big_enough_countries))
print('Rows kept:', len(history))
print('Smallest carbon intensity:', history['carbon_intensity_elec'].min(), '  Largest:', history['carbon_intensity_elec'].max())
""")

# =====================================================================================================================
md(r"""
## Part 4: Explore the data (EDA)
### 4.1 How clean is each country's electricity today?
**What to look for:** most countries are between 0 and 800 gCO₂/kWh. Half are below the median line.
""")
code(r"""
year_2024 = history[history['year'] == 2024]
median_2024 = year_2024['carbon_intensity_elec'].median()

plt.figure(figsize=(8, 4.5))
plt.hist(year_2024['carbon_intensity_elec'], bins=30, color=NAVY)
plt.axvline(median_2024, color=ORANGE, linestyle='--', label='median = ' + str(round(median_2024)))
plt.title('Carbon intensity of electricity in 2024 (one bar = a group of countries)')
plt.xlabel('gCO₂ per kWh')
plt.ylabel('Number of countries')
plt.legend()
save_chart('fig01a_histogram_2024')
""")

md(r"""
### 4.2 How has it changed over time in the big data-centre markets?
**What to look for:** most lines go **down** (grids are getting cleaner), but at different speeds.
""")
code(r"""
markets = ['United States', 'China', 'India', 'Germany', 'United Kingdom', 'Ireland', 'France', 'Norway', 'Sweden']

plt.figure(figsize=(9, 5))
for market in markets:
    rows = history[history['country'] == market]
    plt.plot(rows['year'], rows['carbon_intensity_elec'], label=market, linewidth=2.5 if market == 'Ireland' else 1.5)
plt.title('Carbon intensity 2000–2024 in the main data-centre markets')
plt.ylabel('gCO₂ per kWh')
plt.legend(ncol=2, fontsize=9)
save_chart('fig01b_trends')
""")

md(r"""
### 4.3 Does more clean power mean less CO₂? (with a statistical test)
**Spearman correlation** measures whether two things rise and fall together: +1 means perfectly together, −1 perfectly
opposite, 0 no relationship. The **p-value** is the probability of seeing a relationship this strong by pure chance; a
value below 0.05 means it is unlikely to be chance.
""")
code(r"""
result = stats.spearmanr(year_2024['low_carbon_share_elec'], year_2024['carbon_intensity_elec'], nan_policy='omit')
print('Spearman correlation:', round(result.statistic, 2))
print('p-value:', result.pvalue)

plt.figure(figsize=(8, 5))
plt.scatter(year_2024['low_carbon_share_elec'], year_2024['carbon_intensity_elec'], s=year_2024['electricity_demand'] / 10 + 10, alpha=.5, color=BLUE)
for name in ['Ireland', 'United States', 'China', 'Norway', 'India', 'France']:
    row = year_2024[year_2024['country'] == name].iloc[0]
    plt.annotate(name, (row['low_carbon_share_elec'], row['carbon_intensity_elec']))
plt.xlabel('Low-carbon share of electricity (%)')
plt.ylabel('gCO₂ per kWh')
plt.title('More low-carbon power = cleaner electricity (bubble size = demand)')
save_chart('fig01c_lowcarbon_vs_ci')
""")

md(r"""
**Interpretation:** the correlation is about **−0.96**, a very strong opposite relationship, and p is tiny, so it is not chance.

### 4.4 Did the world's grids really get cleaner between 2014 and 2024?
The **Wilcoxon signed-rank test** compares the same countries at two points in time (paired data). It does not assume a
bell-shaped distribution, which suits this data.
""")
code(r"""
values_2014 = history[history['year'] == 2014].set_index('country')['carbon_intensity_elec']
values_2024 = history[history['year'] == 2024].set_index('country')['carbon_intensity_elec']
both = pd.DataFrame({'2014': values_2014, '2024': values_2024}).dropna()

test = stats.wilcoxon(both['2014'], both['2024'])
print('Countries compared:', len(both))
print('Median 2014:', round(both['2014'].median()), '  Median 2024:', round(both['2024'].median()))
print('Wilcoxon p-value:', test.pvalue)

cleaner = 0
for country_name in both.index:
    if both.loc[country_name, '2024'] < both.loc[country_name, '2014']:
        cleaner = cleaner + 1
print('Countries that got cleaner:', cleaner, 'of', len(both), '=', round(100 * cleaner / len(both)), '%')

change = (both['2024'] - both['2014']).sort_values()
shown = pd.concat([change.head(10), change.tail(6)])
colours = []
for value in shown.values:
    colours.append(GREEN if value < 0 else RED)
plt.figure(figsize=(9, 5))
plt.barh(shown.index, shown.values, color=colours)
plt.title('Change in carbon intensity 2014–2024 (green = cleaner, red = dirtier)')
plt.xlabel('Change in gCO₂ per kWh')
save_chart('fig02_change_2014_2024')
""")

md(r"""
### 4.5 Correlation matrix
Each square shows how strongly two columns move together. **What to look for:** carbon intensity is strongly
**negative** with low-carbon, renewables and hydro, and **positive** with gas and coal.
""")
code(r"""
columns_to_compare = ['carbon_intensity_elec', 'low_carbon_share_elec', 'renewables_share_elec', 'coal_share_elec', 'gas_share_elec',
                      'nuclear_share_elec', 'hydro_share_elec', 'solarwind_share_elec', 'electricity_demand_per_capita',
                      'net_elec_imports_share_demand']
short_names = ['carbon_int', 'low_carbon', 'renewables', 'coal', 'gas', 'nuclear', 'hydro', 'solar+wind', 'demand/person', 'imports']
correlation = year_2024[columns_to_compare].corr(method='spearman')

plt.figure(figsize=(9, 7))
sns.heatmap(correlation, annot=True, fmt='.2f', cmap='RdBu_r', center=0, vmin=-1, vmax=1, xticklabels=short_names, yticklabels=short_names)
plt.title('Spearman correlation matrix, 2024')
save_chart('fig03_correlations')
""")

md(r"""
### 4.6 How fast will AI make data centres grow? (IEA scenarios)
The International Energy Agency (IEA) publishes a few numbers for 4 scenarios:
* **Lift-Off:** very fast AI growth
* **Base:** the expected path
* **High Efficiency:** AI chips become much more efficient
* **Headwinds:** AI growth slows down

The IEA gives values for some years only, so we **fill the years in between** by assuming a constant percentage growth
each year. For Lift-Off and High Efficiency (2035 value only), we scale the Base path so they are always above or below it.
""")
code(r"""
iea_table = pd.read_csv(RAW_FOLDER / 'iea_datacentre_scenarios.csv')
print(iea_table[['scenario', 'year', 'twh']])

def fill_between(known_points):
    # known_points is like {2024: 415, 2025: 485, 2030: 945}. Returns a value for every year in between.
    years = sorted(known_points.keys())
    result = {}
    for i in range(len(years) - 1):
        start_year, end_year = years[i], years[i + 1]
        start_value, end_value = known_points[start_year], known_points[end_year]
        yearly_growth = (end_value / start_value) ** (1 / (end_year - start_year))
        for year in range(start_year, end_year + 1):
            result[year] = start_value * yearly_growth ** (year - start_year)
    return result

base = fill_between({2024: 415, 2025: 485, 2030: 945, 2035: 1200})
headwinds = fill_between({2024: 415, 2025: 485, 2030: 700, 2035: 700})

lift_off, high_efficiency = {}, {}
for year in base:
    years_after_2025 = max(0, year - 2025)
    lift_off[year] = base[year] * (1 + (1700 / 1200 - 1) * years_after_2025 / 10)
    high_efficiency[year] = base[year] * (1 + (970 / 1200 - 1) * years_after_2025 / 10)

scenarios = pd.DataFrame({'Lift-Off': lift_off, 'Base': base, 'High Efficiency': high_efficiency, 'Headwinds': headwinds}).round(0)
print(scenarios.loc[[2024, 2025, 2030, 2035]])

plt.figure(figsize=(8, 4.5))
scenario_colours = {'Lift-Off': RED, 'Base': NAVY, 'High Efficiency': GREEN, 'Headwinds': GREY}
for name in scenarios.columns:
    plt.plot(scenarios.index, scenarios[name], label=name, color=scenario_colours[name], linewidth=2.2)
plt.scatter([2024, 2025], [415, 485], color='black', zorder=5, label='Reported by IEA')
plt.title('Global data-centre electricity demand: IEA scenarios')
plt.ylabel('TWh per year')
plt.legend()
save_chart('fig04_iea_scenarios')
""")

# =====================================================================================================================
md(r"""
## Part 5: Machine learning: predict future carbon intensity
### 5.1 The idea
We want to answer: *"If a country looks like this today, how much will its carbon intensity change in the next 1 to 6 years?"*

So every **example** for the model is:
* **Inputs (features):** facts about a country in some year (the "origin" year), such as its carbon intensity, % coal,
  % gas, % wind and solar, and how fast these have been changing.
* **Answer (target):** how much its carbon intensity **changed** *h* years later (*h* = 1 to 6).

The model learns from history. For example: *"countries adding lots of wind and solar usually get cleaner quickly"*.

First, a helper that reads **one value** for one country in one year (or *nothing*, NaN, if the data is missing):
""")
code(r"""
lookup_table = history.set_index(['country', 'year'])

def get_value(country_name, year, column):
    try:
        value = lookup_table.loc[(country_name, year), column]
        return float(value)
    except KeyError:
        return np.nan          # this country/year does not exist in the data

print('Example: Ireland carbon intensity in 2018 =', get_value('Ireland', 2018, 'carbon_intensity_elec'))
print('Example: Ireland wind share in 2018      =', get_value('Ireland', 2018, 'wind_share_elec'))
""")

md(r"""
### 5.2 Describe a country in a given year (the features)
| Feature | Meaning |
|---|---|
| `ci` | carbon intensity in that year |
| `ci_d1`, `ci_d3`, `ci_d5` | how much carbon intensity changed over the last 1, 3 and 5 years |
| `lowc`, `ren` | % low-carbon and % renewable electricity |
| `lowc_d5`, `ren_d5` | how those changed over the last 5 years |
| `coal`, `gas`, `nuclear`, `hydro`, `solarwind` | the electricity mix |
| `solarwind_d5` | how fast solar + wind grew over 5 years |
| `dem_log` | size of the grid (log of demand) |
| `dem_g5` | yearly growth of demand over 5 years |
| `imports` | % of electricity imported |
| `h` | how many years ahead we are predicting |
""")
code(r"""
def describe_country(country_name, year):
    ci = get_value(country_name, year, 'carbon_intensity_elec')
    features = {
        'ci': ci,
        'lowc': get_value(country_name, year, 'low_carbon_share_elec'),
        'ren': get_value(country_name, year, 'renewables_share_elec'),
        'coal': get_value(country_name, year, 'coal_share_elec'),
        'gas': get_value(country_name, year, 'gas_share_elec'),
        'nuclear': get_value(country_name, year, 'nuclear_share_elec'),
        'hydro': get_value(country_name, year, 'hydro_share_elec'),
        'solarwind': get_value(country_name, year, 'solarwind_share_elec'),
        'dem_log': np.log1p(get_value(country_name, year, 'electricity_demand')),
        'imports': get_value(country_name, year, 'net_elec_imports_share_demand'),
    }
    features['ci_d1'] = ci - get_value(country_name, year - 1, 'carbon_intensity_elec')
    features['ci_d3'] = ci - get_value(country_name, year - 3, 'carbon_intensity_elec')
    features['ci_d5'] = ci - get_value(country_name, year - 5, 'carbon_intensity_elec')
    features['lowc_d5'] = features['lowc'] - get_value(country_name, year - 5, 'low_carbon_share_elec')
    features['ren_d5'] = features['ren'] - get_value(country_name, year - 5, 'renewables_share_elec')
    features['solarwind_d5'] = features['solarwind'] - get_value(country_name, year - 5, 'solarwind_share_elec')
    demand_now = get_value(country_name, year, 'electricity_demand')
    demand_5_years_ago = get_value(country_name, year - 5, 'electricity_demand')
    features['dem_g5'] = (demand_now / demand_5_years_ago) ** (1 / 5) - 1
    return features

example = describe_country('Ireland', 2018)
for name, value in example.items():
    print(f'{name:>13}: {value:.3f}')
""")

md(r"""
### 5.3 One complete training example, worked by hand
**Question:** *"Ireland in 2018 looked like the above. How much did its carbon intensity change by 2021 (h = 3)?"*
""")
code(r"""
ci_2018 = get_value('Ireland', 2018, 'carbon_intensity_elec')
ci_2021 = get_value('Ireland', 2021, 'carbon_intensity_elec')
print('Carbon intensity 2018:', ci_2018)
print('Carbon intensity 2021:', ci_2021)
print('Answer the model must learn (change):', round(ci_2021 - ci_2018, 2))
""")

md(r"""
### 5.4 Build ALL the examples
For every **origin year** from 2005 to 2023, every **horizon** from 1 to 6 years and every **country**, we create one example,
as long as the answer is known (the target year is 2024 or earlier). This gives about **13,000 examples**.
""")
code(r"""
FEATURE_NAMES = ['ci', 'ci_d1', 'ci_d3', 'ci_d5', 'lowc', 'lowc_d5', 'ren', 'ren_d5', 'coal', 'gas', 'nuclear', 'hydro',
                 'solarwind', 'solarwind_d5', 'dem_log', 'dem_g5', 'imports', 'h']
all_countries = sorted(history['country'].unique())

examples = []
for origin_year in range(2005, 2024):
    for horizon in range(1, 7):
        target_year = origin_year + horizon
        if target_year > 2024:
            continue                                   # we don't know the answer yet
        for country_name in all_countries:
            features = describe_country(country_name, origin_year)
            ci_future = get_value(country_name, target_year, 'carbon_intensity_elec')
            if np.isnan(features['ci']) or np.isnan(ci_future):
                continue                               # skip if we don't have the data
            features['h'] = horizon
            features['country'] = country_name
            features['origin'] = origin_year
            features['target_year'] = target_year
            features['ci_target'] = ci_future
            features['y'] = ci_future - features['ci']  # the CHANGE we want to predict
            examples.append(features)

panel = pd.DataFrame(examples)
print('Number of examples:', len(panel))
print('Number of countries:', panel['country'].nunique())
panel[['country', 'origin', 'h', 'target_year', 'ci', 'coal', 'solarwind', 'ci_target', 'y']].head()
""")

md(r"""
### 5.5 Training data vs test data
To check if a model really works, we must test it on data it **has never seen**. Because this is about the **future**, we
split by **time**, not randomly. A random split would let the model peek at the future.

| | Model learns from | Model predicts | Purpose |
|---|---|---|---|
| **Validation** | examples whose answer is known by 2015 | 2016–2021 from 2015 | choose the best model |
| **Test** | examples whose answer is known by 2018 | **2019–2024 from 2018** | final, honest score (used only once) |
| **2025 check** | everything up to 2024 | 2025 | compare with real 2025 data |
""")
code(r"""
def make_split(cutoff_year):
    training = panel[panel['target_year'] <= cutoff_year]
    testing = panel[panel['origin'] == cutoff_year]
    return training, testing

train_val, valid = make_split(2015)
train_test, test = make_split(2018)
print('VALIDATION  training examples:', len(train_val), '| examples to predict:', len(valid), '(years', valid['target_year'].min(), '-', valid['target_year'].max(), ')')
print('TEST        training examples:', len(train_test), '| examples to predict:', len(test), '(years', test['target_year'].min(), '-', test['target_year'].max(), ')')
""")

md(r"""
### 5.6 The models we compare
1. **No-change baseline:** "next year = this year". The model must beat this, or it is useless.
2. **Linear-trend baseline:** draw a straight line through the last 6 years and extend it.
3. **Ridge regression:** a linear model with a penalty that stops it over-fitting.
4. **Random forest:** many decision trees that vote.
5. **Gradient boosting:** trees built one after another, each fixing the previous one's mistakes.

The models predict the **change**, so the final forecast is today's value + predicted change. Models 3 and 4 cannot
handle missing values, so a `SimpleImputer` fills them with the median first.

**Score:** **MAE** (mean absolute error) is the average size of the mistake in gCO₂/kWh; lower is better.
""")
code(r"""
def linear_trend_forecast(rows_to_predict):
    forecasts = []
    for _, row in rows_to_predict.iterrows():
        years, values = [], []
        for year in range(int(row['origin']) - 5, int(row['origin']) + 1):
            value = get_value(row['country'], year, 'carbon_intensity_elec')
            if not np.isnan(value):
                years.append(year); values.append(value)
        if len(years) >= 3:
            slope, intercept = np.polyfit(years, values, 1)
            forecasts.append(max(0, slope * row['target_year'] + intercept))
        else:
            forecasts.append(row['ci'])
    return np.array(forecasts)

def build_models():
    return {
        'Ridge regression': make_pipeline(SimpleImputer(strategy='median'), StandardScaler(), Ridge(alpha=10)),
        'Random forest': make_pipeline(SimpleImputer(strategy='median'),
                                       RandomForestRegressor(n_estimators=400, min_samples_leaf=5, random_state=SEED, n_jobs=-1)),
        'Gradient boosting': HistGradientBoostingRegressor(max_depth=3, learning_rate=0.05, max_iter=400, min_samples_leaf=20, random_state=SEED),
    }

def compare_models(training, testing, models):
    predictions = {}
    predictions['No-change baseline'] = testing['ci'].values
    predictions['Linear trend baseline'] = linear_trend_forecast(testing)
    for name, model in models.items():
        model.fit(training[FEATURE_NAMES], training['y'])                    # LEARN from training data
        predicted_change = model.predict(testing[FEATURE_NAMES])             # PREDICT unseen data
        predictions[name] = np.clip(testing['ci'].values + predicted_change, 0, None)
    scores = []
    last_year = testing['h'] == testing['h'].max()
    for name, forecast in predictions.items():
        scores.append({'model': name,
                       'MAE (gCO2/kWh)': mean_absolute_error(testing['ci_target'], forecast),
                       'RMSE': mean_squared_error(testing['ci_target'], forecast) ** 0.5,
                       'Spearman rank (final year)': stats.spearmanr(testing['ci_target'][last_year], forecast[last_year]).statistic})
    return pd.DataFrame(scores).set_index('model'), predictions

validation_scores, _ = compare_models(train_val, valid, build_models())
print('VALIDATION RESULTS (forecasting 2016–2021 from 2015). Lower MAE is better.')
validation_scores.round(3)
""")

md(r"""
### 5.7 Tune gradient boosting (on the validation data only)
**Tuning** means trying a few settings and keeping the best. We test 9 combinations of tree depth and learning rate.
We tune on **validation** data, never on test data, otherwise the test score would be unfairly optimistic.
""")
code(r"""
best_setting, best_error = None, None
for depth in [2, 3, 4]:
    for rate in [0.03, 0.05, 0.1]:
        model = HistGradientBoostingRegressor(max_depth=depth, learning_rate=rate, max_iter=400, min_samples_leaf=20, random_state=SEED)
        model.fit(train_val[FEATURE_NAMES], train_val['y'])
        forecast = np.clip(valid['ci'] + model.predict(valid[FEATURE_NAMES]), 0, None)
        error = mean_absolute_error(valid['ci_target'], forecast)
        print(f'depth={depth}, learning_rate={rate}: MAE = {error:.2f}')
        if best_error is None or error < best_error:
            best_setting, best_error = (depth, rate), error
best_depth, best_rate = best_setting
print('Best setting:', best_setting)

models = build_models()
models['Gradient boosting'] = HistGradientBoostingRegressor(max_depth=best_depth, learning_rate=best_rate, max_iter=400, min_samples_leaf=20, random_state=SEED)
validation_scores, _ = compare_models(train_val, valid, models)
machine_learning_models = validation_scores.drop(['No-change baseline', 'Linear trend baseline'])
BEST_MODEL = machine_learning_models['MAE (gCO2/kWh)'].idxmin()
print('Model with the lowest validation error ->', BEST_MODEL)
""")

md(r"""
### 5.8 The final test (2019–2024, never seen before)
Now we retrain on everything known by 2018 and predict 2019–2024. **This is the honest score we report.**
""")
code(r"""
models = build_models()
models['Gradient boosting'] = HistGradientBoostingRegressor(max_depth=best_depth, learning_rate=best_rate, max_iter=400, min_samples_leaf=20, random_state=SEED)
test_scores, test_predictions = compare_models(train_test, test, models)
print('TEST RESULTS (forecasting 2019–2024 from 2018)')
print(test_scores.round(3))

our_error = test_scores.loc[BEST_MODEL, 'MAE (gCO2/kWh)']
baseline_error = test_scores.loc['No-change baseline', 'MAE (gCO2/kWh)']
print(f'\n{BEST_MODEL}: average mistake {our_error:.1f} vs {baseline_error:.1f} for "no change" '
      f'-> {100 * (1 - our_error / baseline_error):.0f}% smaller error')
test_scores.to_csv(OUTPUT_FOLDER / 'forecast_test_metrics.csv')
""")

md(r"""
**What to look for in the charts:** on the left, the error grows the further ahead we predict (2024 is harder than 2019),
and the chosen model stays below the baselines. On the right, each dot is a country: if the forecast were perfect, every
dot would sit on the dotted line.
""")
code(r"""
test_with_forecasts = test.copy()
for name in ['No-change baseline', 'Linear trend baseline', BEST_MODEL]:
    test_with_forecasts[name] = test_predictions[name]

fig, axes = plt.subplots(1, 2, figsize=(14, 4.6))
for name, colour in [('No-change baseline', GREY), ('Linear trend baseline', ORANGE), (BEST_MODEL, NAVY)]:
    errors_by_year = []
    for horizon in range(1, 7):
        rows = test_with_forecasts[test_with_forecasts['h'] == horizon]
        errors_by_year.append(mean_absolute_error(rows['ci_target'], rows[name]))
    axes[0].plot(range(2019, 2025), errors_by_year, marker='o', label=name, color=colour)
axes[0].set_title('Test error by year (forecast made in 2018)'); axes[0].set_ylabel('MAE (gCO₂/kWh)'); axes[0].legend()

final_year = test_with_forecasts[test_with_forecasts['h'] == 6]
axes[1].scatter(final_year['ci_target'], final_year[BEST_MODEL], s=18, color=NAVY, alpha=.7)
top = final_year['ci_target'].max() * 1.05
axes[1].plot([0, top], [0, top], 'k:')
axes[1].set_title('2024: actual vs forecast made in 2018'); axes[1].set_xlabel('Actual 2024'); axes[1].set_ylabel('Forecast')
save_chart('fig05_forecast_test')
""")

md(r"""
### 5.9 How sure are we? (prediction intervals)
A single number hides uncertainty, so we also train two extra models that predict a **low** (10th percentile) and a
**high** (90th percentile) value. The true value should fall between them about **80%** of the time.
""")
code(r"""
low_model = HistGradientBoostingRegressor(loss='quantile', quantile=0.1, max_depth=best_depth, learning_rate=best_rate, max_iter=400, min_samples_leaf=20, random_state=SEED)
high_model = HistGradientBoostingRegressor(loss='quantile', quantile=0.9, max_depth=best_depth, learning_rate=best_rate, max_iter=400, min_samples_leaf=20, random_state=SEED)
low_model.fit(train_test[FEATURE_NAMES], train_test['y'])
high_model.fit(train_test[FEATURE_NAMES], train_test['y'])

low = test['ci'] + low_model.predict(test[FEATURE_NAMES])
high = test['ci'] + high_model.predict(test[FEATURE_NAMES])
inside = (test['ci_target'] >= low) & (test['ci_target'] <= high)
coverage = inside.mean()
print(f'The true value was inside the interval {coverage:.0%} of the time (target: 80%).')
print(f'Typical width of the interval: {(high - low).median():.0f} gCO2/kWh')
""")

md(r"""
### 5.10 Which features matter most? (explainability)
**Permutation importance:** shuffle one feature at a time and see how much worse the predictions get. A big increase in
error means the model relies heavily on that feature.
""")
code(r"""
model = build_models()[BEST_MODEL]
model.fit(train_test[FEATURE_NAMES], train_test['y'])
importance = permutation_importance(model, test[FEATURE_NAMES], test['y'], n_repeats=20, random_state=SEED, scoring='neg_mean_absolute_error')
importance_table = pd.Series(importance.importances_mean, index=FEATURE_NAMES).sort_values()

plt.figure(figsize=(7, 5))
importance_table.plot.barh(color=NAVY)
plt.title('Permutation importance (how much worse when shuffled)')
plt.xlabel('Increase in MAE (gCO₂/kWh)')
save_chart('fig06_feature_importance')
""")

md(r"""
### 5.11 The final model: train on ALL data up to 2024 and predict 2025–2030
Now that we trust the method, we retrain using every example (answers up to 2024), so the model learns from the most
recent years too. Then we describe each country in **2024** and predict 1 to 6 years ahead.
""")
code(r"""
final_model = build_models()[BEST_MODEL]
final_model.fit(panel[FEATURE_NAMES], panel['y'])
final_low = HistGradientBoostingRegressor(loss='quantile', quantile=0.1, max_depth=best_depth, learning_rate=best_rate, max_iter=400, min_samples_leaf=20, random_state=SEED)
final_high = HistGradientBoostingRegressor(loss='quantile', quantile=0.9, max_depth=best_depth, learning_rate=best_rate, max_iter=400, min_samples_leaf=20, random_state=SEED)
final_low.fit(panel[FEATURE_NAMES], panel['y'])
final_high.fit(panel[FEATURE_NAMES], panel['y'])

forecast_rows = []
for country_name in all_countries:
    features_2024 = describe_country(country_name, 2024)
    if np.isnan(features_2024['ci']):
        continue
    for horizon in range(1, 7):
        features_2024['h'] = horizon
        X = pd.DataFrame([features_2024])[FEATURE_NAMES]
        forecast = max(0, features_2024['ci'] + final_model.predict(X)[0])
        low_value = max(0, features_2024['ci'] + final_low.predict(X)[0])
        high_value = max(0, features_2024['ci'] + final_high.predict(X)[0])
        forecast_rows.append({'country': country_name, 'year': 2024 + horizon, 'ci_2024': features_2024['ci'],
                              'forecast': forecast, 'p10': min(low_value, forecast), 'p90': max(high_value, forecast)})
forecasts = pd.DataFrame(forecast_rows)
forecasts.to_csv(OUTPUT_FOLDER / 'carbon_intensity_forecasts_2025_2030.csv', index=False)
forecasts[forecasts['country'] == 'Ireland'].round(1)
""")

md(r"""
### 5.12 The surprise test: compare our 2025 forecast with REAL 2025 data
""")
code(r"""
forecast_2025 = forecasts[forecasts['year'] == 2025].set_index('country')
compare = forecast_2025.join(actual_2025.rename('actual_2025'), how='inner')
model_error = mean_absolute_error(compare['actual_2025'], compare['forecast'])
no_change_error = mean_absolute_error(compare['actual_2025'], compare['ci_2024'])
inside_2025 = ((compare['actual_2025'] >= compare['p10']) & (compare['actual_2025'] <= compare['p90'])).mean()
print('Countries with real 2025 data:', len(compare))
print(f'Model error: {model_error:.1f}   No-change error: {no_change_error:.1f}   Inside interval: {inside_2025:.0%}')
print('One year ahead, grids barely change, so both are similar. The model gains more on longer horizons (see 5.8).')

forecast_2030 = forecasts[forecasts['year'] == 2030].set_index('country')
print('\nCleanest grids forecast for 2030:')
forecast_2030.sort_values('forecast')[['ci_2024', 'forecast', 'p10', 'p90']].round(0).head(10)
""")

# =====================================================================================================================
md(r"""
## Part 6: Group similar countries (clustering, unsupervised learning)
**What we are doing:** there is no "right answer" here; we let **K-means** find groups of countries that look alike.

Only countries with **at least 20 TWh** of demand are candidates (a grid big enough for a large AI campus). We describe
each one with 5 numbers:
1. forecast carbon intensity in 2030
2. % low-carbon electricity in 2024
3. change in carbon intensity over the last 5 years
4. yearly demand growth (grid pressure)
5. grid size (log of demand)

These are on very different scales (grams vs % vs TWh), so we **standardise** them (mean 0, standard deviation 1) first;
otherwise the biggest numbers would dominate.
""")
code(r"""
rows_2024 = history[history['year'] == 2024].set_index('country')
candidates = rows_2024[rows_2024['electricity_demand'] >= 20]

cluster_data = pd.DataFrame(index=candidates.index)
cluster_data['ci_2030'] = forecast_2030['forecast']
cluster_data['lowc_2024'] = candidates['low_carbon_share_elec']
ci_change_5y, demand_growth_5y = {}, {}
for country_name in candidates.index:
    description = describe_country(country_name, 2024)
    ci_change_5y[country_name] = description['ci_d5']
    demand_growth_5y[country_name] = description['dem_g5']
cluster_data['ci_change_5y'] = pd.Series(ci_change_5y)
cluster_data['demand_growth_5y'] = pd.Series(demand_growth_5y)
cluster_data['log_demand'] = np.log(candidates['electricity_demand'])
cluster_data = cluster_data.dropna()
print('Candidate countries:', len(cluster_data))

scaled = StandardScaler().fit_transform(cluster_data)
print('Before scaling, first row:', cluster_data.iloc[0].round(2).tolist())
print('After scaling,  first row:', scaled[0].round(2).tolist())
""")

md(r"""
**How many groups?** The **silhouette score** (−1 to 1) measures how well separated the groups are; higher is better.
Two groups would only split "clean vs dirty", which is too simple to guide a decision, so we choose the best *k* from 3 to 6.
""")
code(r"""
silhouette = {}
for k in range(2, 8):
    labels = KMeans(k, n_init=20, random_state=SEED).fit_predict(scaled)
    silhouette[k] = silhouette_score(scaled, labels)
    print(f'k = {k}: silhouette = {silhouette[k]:.3f}')

best_k = 3
for k in range(3, 7):
    if silhouette[k] > silhouette[best_k]:
        best_k = k
print('Chosen number of groups:', best_k)

kmeans = KMeans(best_k, n_init=20, random_state=SEED).fit(scaled)
cluster_data['cluster'] = kmeans.labels_
""")

md(r"""
**Naming the groups:** we look at each group's typical (median) values and give it a name from simple rules. The rules
are applied to the numbers, not chosen by looking at the countries.
""")
code(r"""
profile = cluster_data.groupby('cluster').median()
profile['countries'] = cluster_data.groupby('cluster').size()

def name_group(row):
    if row['ci_2030'] < 200 and row['demand_growth_5y'] <= 0.03:
        return 'Clean & stable grids'
    if row['ci_2030'] < 350 and row['demand_growth_5y'] > 0.05:
        return 'Clean but fast-growing grids'
    if row['ci_change_5y'] < -100:
        return 'Fast decarbonisers'
    if row['log_demand'] > 5:
        return 'Large fossil-heavy grids'
    return 'Small fossil-dependent grids'

group_names = {}
for cluster_number, row in profile.sort_values('ci_2030').iterrows():
    group_names[cluster_number] = name_group(row)
cluster_data['group'] = cluster_data['cluster'].map(group_names)
profile.index = profile.index.map(group_names)
print(profile[['countries', 'ci_2030', 'lowc_2024', 'ci_change_5y', 'demand_growth_5y']].sort_values('ci_2030').round(2))
print()
for group in profile.sort_values('ci_2030').index:
    members = cluster_data[cluster_data['group'] == group].sort_values('ci_2030').index[:10]
    print(group + ':', ', '.join(members))
""")

md(r"""
**Picture of the groups:** 5 dimensions can't be drawn, so **PCA** squeezes them into the 2 directions that keep the most information.
""")
code(r"""
points = PCA(2, random_state=SEED).fit_transform(scaled)
group_order = list(profile.sort_values('ci_2030').index)
group_colours = dict(zip(group_order, [GREEN, '#8BC34A', BLUE, ORANGE, RED, GREY]))

plt.figure(figsize=(8, 5.5))
for group in group_order:
    in_group = (cluster_data['group'] == group).values
    plt.scatter(points[in_group, 0], points[in_group, 1], label=group, color=group_colours[group], s=40)
for name in ['Ireland', 'United States', 'China', 'Norway', 'India', 'France', 'Germany', 'Poland']:
    if name in cluster_data.index:
        position = cluster_data.index.get_loc(name)
        plt.annotate(name, points[position], fontsize=8)
plt.title(f'Siting groups (K-means, k = {best_k})'); plt.xlabel('PC1'); plt.ylabel('PC2'); plt.legend(fontsize=8)
save_chart('fig07_clusters')
""")

# =====================================================================================================================
md(r"""
## Part 7: The business answer: where to build?
### 7.1 How much electricity does the data centre use?
* **IT load:** 100 MW (the servers)
* **PUE** (power usage effectiveness) 1.2: cooling and other overheads add 20%
* **Utilisation:** 80% (it is not at full power all the time)
* Hours in a year: 8,760

Electricity per year = 100 MW × 8,760 h × 0.8 × 1.2 = **840,960 MWh ≈ 841 GWh**.

### 7.2 CO₂ per country
CO₂ = electricity × carbon intensity, added up over **2026–2030** using our forecasts.
Units: GWh × gCO₂/kWh ÷ 1,000 = tonnes of CO₂ in thousands (**kt**).
""")
code(r"""
IT_MW, PUE, UTILISATION = 100, 1.2, 0.8
campus_gwh = IT_MW * 8760 * UTILISATION * PUE / 1000
print('Campus electricity per year:', round(campus_gwh), 'GWh')

# Worked example: France
france_total = 0
for year in range(2026, 2031):
    ci = forecasts[(forecasts['country'] == 'France') & (forecasts['year'] == year)]['forecast'].iloc[0]
    tonnes = campus_gwh * ci / 1000
    france_total = france_total + tonnes
    print(f'France {year}: {ci:.1f} gCO2/kWh -> {tonnes:.1f} kt CO2')
print(f'France total 2026–2030: {france_total:.0f} kt CO2')
""")

md(r"""
### 7.3 Score every candidate country
For each country we calculate three things. Lower is better for each:
* **Emissions** over 2026–2030 (weight **70%**)
* **Grid pressure:** the campus's share of national electricity (weight **20%**). A 100 MW campus is a big deal for a small grid.
* **Uncertainty:** width of the forecast interval (weight **10%**)

Each one becomes a **percentile rank** (0 = best, 1 = worst). Then score = 100 × (1 − weighted average), so **higher is better**.
""")
code(r"""
siting = cluster_data[['group', 'ci_2030']].copy()
emissions, grid_share, uncertainty = {}, {}, {}
for country_name in siting.index:
    total = 0
    for year in range(2026, 2031):
        ci = forecasts[(forecasts['country'] == country_name) & (forecasts['year'] == year)]['forecast'].iloc[0]
        total = total + campus_gwh * ci / 1000
    emissions[country_name] = total
    grid_share[country_name] = campus_gwh / 1000 / candidates.loc[country_name, 'electricity_demand'] * 100
    uncertainty[country_name] = forecast_2030.loc[country_name, 'p90'] - forecast_2030.loc[country_name, 'p10']
siting['emissions_kt_2026_30'] = pd.Series(emissions)
siting['grid_share_pct'] = pd.Series(grid_share)
siting['uncertainty'] = pd.Series(uncertainty)

rank_emissions = siting['emissions_kt_2026_30'].rank(pct=True)
rank_grid = siting['grid_share_pct'].rank(pct=True)
rank_uncertainty = siting['uncertainty'].rank(pct=True)
siting['score'] = (100 * (1 - (0.7 * rank_emissions + 0.2 * rank_grid + 0.1 * rank_uncertainty))).round(1)
siting = siting.sort_values('score', ascending=False)
siting.to_csv(OUTPUT_FOLDER / 'siting_ranking.csv')
siting[['group', 'ci_2030', 'emissions_kt_2026_30', 'grid_share_pct', 'score']].round(1).head(15)
""")

code(r"""
median_emissions = siting['emissions_kt_2026_30'].median()
best_country = siting.index[0]
best_emissions = siting['emissions_kt_2026_30'].iloc[0]
saved_per_year = (median_emissions - best_emissions) / 5
print(f'Best country: {best_country} with {best_emissions:.0f} kt CO2 over 2026–2030')
print(f'Median candidate: {median_emissions:.0f} kt CO2')
print(f'CO2 avoided by choosing {best_country}: about {saved_per_year:.0f} kt per year (KPI 3)')
for name in ['Ireland', 'United States', 'United Kingdom', 'Germany']:
    position = list(siting.index).index(name) + 1
    print(f'  {name}: rank {position} of {len(siting)}, {siting.loc[name, "emissions_kt_2026_30"]:.0f} kt, grid share {siting.loc[name, "grid_share_pct"]:.1f}%')

chart_rows = pd.concat([siting.head(12), siting.loc[['Ireland', 'United States', 'China', 'India']]])
plt.figure(figsize=(10, 6))
plt.barh(chart_rows.index[::-1], chart_rows['emissions_kt_2026_30'][::-1] / 5, color=[group_colours[g] for g in chart_rows['group'][::-1]])
plt.axvline(median_emissions / 5, color='black', linestyle=':', label='median candidate')
plt.title('CO₂ per year of a 100 MW AI campus (2026–2030 average)'); plt.xlabel('kt CO₂ per year'); plt.legend()
save_chart('fig08_siting_ranking')
""")

md(r"""
### 7.4 The big picture: AI growth scenarios × where data centres are built
* **Today's location mix** (IEA, 2024): 45% United States, 25% China, 15% Europe, 15% rest of the world.
* **Clean siting:** new demand built on the *Clean & stable* group's grids.

New demand in 2030 = scenario value − 415 TWh (2024). CO₂ in Mt = TWh × gCO₂/kWh ÷ 1,000.
""")
code(r"""
def weighted_average_ci(country_list):
    total_weighted, total_weight = 0, 0
    for name in country_list:
        weight = demand_2024[name]
        total_weighted = total_weighted + forecast_2030.loc[name, 'forecast'] * weight
        total_weight = total_weight + weight
    return total_weighted / total_weight

europe = ['Germany', 'France', 'United Kingdom', 'Ireland', 'Netherlands', 'Sweden', 'Spain', 'Italy', 'Poland', 'Denmark', 'Norway', 'Finland', 'Belgium']
rest_of_world = []
for name in forecast_2030.index:
    if name not in europe and name not in ['United States', 'China']:
        rest_of_world.append(name)

ci_today_mix = (0.45 * forecast_2030.loc['United States', 'forecast'] + 0.25 * forecast_2030.loc['China', 'forecast']
                + 0.15 * weighted_average_ci(europe) + 0.15 * weighted_average_ci(rest_of_world))
ci_clean = siting[siting['group'] == 'Clean & stable grids']['ci_2030'].median()
print(f'2030 carbon intensity: today\'s location mix = {ci_today_mix:.0f}, clean grids = {ci_clean:.0f} gCO2/kWh')

scenario_rows = []
for name in scenarios.columns:
    new_twh = scenarios.loc[2030, name] - 415
    scenario_rows.append({'scenario': name, 'DC demand 2030 (TWh)': scenarios.loc[2030, name], 'new demand vs 2024 (TWh)': new_twh,
                          'Mt CO2, new demand at current location mix': new_twh * ci_today_mix / 1000,
                          'Mt CO2, new demand on clean grids': new_twh * ci_clean / 1000})
scenario_results = pd.DataFrame(scenario_rows).set_index('scenario')
scenario_results['Mt CO2 avoided by clean siting'] = (scenario_results['Mt CO2, new demand at current location mix']
                                                      - scenario_results['Mt CO2, new demand on clean grids'])
scenario_results.to_csv(OUTPUT_FOLDER / 'scenario_emissions_2030.csv')
print(scenario_results.round(0))

scenario_results[['Mt CO2, new demand at current location mix', 'Mt CO2, new demand on clean grids']].plot.bar(figsize=(8, 4.5), color=[GREY, GREEN], rot=0)
plt.title('CO₂ from AI-driven data-centre growth in 2030'); plt.ylabel('Mt CO₂ per year'); plt.xlabel('')
save_chart('fig09_scenario_emissions')
""")

# =====================================================================================================================
md(r"""
## Part 8: Case study: Ireland
Ireland is what happens when one grid attracts many data centres. Ireland's statistics office (CSO) publishes how much
electricity data centres use every quarter.

### 8.1 Look at the data and the growth rate
""")
code(r"""
quarterly = pd.read_csv(RAW_FOLDER / 'cso_ireland_datacentres_quarterly.csv')
annual = pd.read_csv(RAW_FOLDER / 'cso_ireland_annual.csv')
quarterly['t'] = quarterly['year'] + (quarterly['quarter'] - 1) / 4     # 2015.0, 2015.25, 2015.5 ...
print(annual[['year', 'datacentre_gwh', 'total_gwh', 'datacentre_share_pct']])

print('\nGrowth per year:')
for i in range(1, len(annual)):
    growth = (annual['datacentre_gwh'][i] / annual['datacentre_gwh'][i - 1] - 1) * 100
    print(f"  {annual['year'][i]}: {growth:.1f}%")

trend = stats.linregress(quarterly['t'], np.log(quarterly['datacentre_gwh']))
print(f'\nAverage growth 2015–2024 (log-linear trend): {np.expm1(trend.slope):.1%} per year, R² = {trend.rvalue ** 2:.3f}')
""")

md(r"""
### 8.2 Four growth models, trained on 2015–2022 and tested on 2023–2024
1. **Linear:** grows by the same amount each year.
2. **Exponential:** grows by the same percentage each year.
3. **Damped trend (Holt):** follows the trend but lets it slow down over time.
4. **Logistic:** an S-curve that levels off at a ceiling (the grid can't grow forever).

**MAPE** (mean absolute percentage error) is the average mistake in %.
""")
code(r"""
train_ie = quarterly[quarterly['year'] <= 2022]
test_ie = quarterly[quarterly['year'] >= 2023]

def logistic_curve(t, ceiling, rate, midpoint):
    return ceiling / (1 + np.exp(-rate * (t - midpoint)))

def fit_growth_models(data):
    t, gwh = data['t'].values, data['datacentre_gwh'].values
    fitted = {}
    linear = np.polyfit(t, gwh, 1)
    fitted['Linear trend'] = ('linear', linear)
    exponential = np.polyfit(t, np.log(gwh), 1)
    fitted['Exponential'] = ('exponential', exponential)
    holt = ExponentialSmoothing(gwh, trend='add', damped_trend=True).fit()
    fitted['Damped trend (Holt)'] = ('holt', (holt, t.max()))
    params, _ = curve_fit(logistic_curve, t, gwh, p0=[3000, 0.5, 2024], bounds=([500, 0.01, 2015], [20000, 3, 2045]), maxfev=20000)
    fitted['Logistic (saturating)'] = ('logistic', params)
    return fitted

def predict_growth(model, future_t):
    kind, params = model
    future_t = np.atleast_1d(future_t)
    if kind == 'linear':
        return np.polyval(params, future_t)
    if kind == 'exponential':
        return np.exp(np.polyval(params, future_t))
    if kind == 'holt':
        holt, last_t = params
        steps = int(round((future_t.max() - last_t) * 4))
        return holt.forecast(steps)[-len(future_t):]
    return logistic_curve(future_t, *params)

ireland_models = fit_growth_models(train_ie)
ireland_errors = {}
for name, model in ireland_models.items():
    predicted = predict_growth(model, test_ie['t'].values)
    actual = test_ie['datacentre_gwh'].values
    ireland_errors[name] = np.mean(np.abs(predicted - actual) / actual) * 100
ireland_errors = pd.Series(ireland_errors).sort_values()
print('Test error 2023–2024 (MAPE %):')
print(ireland_errors.round(1))
""")

md(r"""
### 8.3 The surprise test: 2025 (published after our training data)
We refit on 2015–2024 and predict 2025. **The real 2025 figure is 7,663 GWh.**
""")
code(r"""
ireland_models_all = fit_growth_models(quarterly)
quarters_2025 = 2025 + np.arange(4) / 4
check_2025 = []
for name, model in ireland_models_all.items():
    forecast_2025_ie = float(np.sum(predict_growth(model, quarters_2025)))
    check_2025.append({'model': name, '2025 forecast (GWh)': forecast_2025_ie, 'error vs 7,663 (%)': (forecast_2025_ie / 7663 - 1) * 100})
pd.DataFrame(check_2025).set_index('model').round(1)
""")

md(r"""
**Interpretation:** the exponential model looked best on 2023–24 but **over-predicts 2025 by about 17%**, because growth
slowed to about 10% a year. The damped-trend model is closest. The slowdown is consistent with Ireland's grid limits on new
data-centre connections, which is a real-world lesson about over-concentration.

### 8.4 Ireland in 2030: how much of the country's electricity?
Other electricity users have grown about 0.7% a year (2015–2024). We combine that with each data-centre forecast.
""")
code(r"""
other_growth = (annual['other_gwh'][9] / annual['other_gwh'][0]) ** (1 / 9) - 1
print(f'Other users grow {other_growth:.2%} per year')

future_years = list(range(2025, 2031))
ireland_paths = {}
for name in ['Exponential', 'Damped trend (Holt)', 'Logistic (saturating)']:
    yearly = []
    for year in future_years:
        yearly.append(float(np.sum(predict_growth(ireland_models_all[name], year + np.arange(4) / 4))))
    ireland_paths[name] = yearly
for name in ['Base', 'Lift-Off', 'Headwinds']:
    yearly = []
    for year in future_years:
        yearly.append(7663 * scenarios.loc[year, name] / scenarios.loc[2025, name])
    ireland_paths['IEA ' + name + ' growth'] = yearly
ireland_forecast = pd.DataFrame(ireland_paths, index=future_years)

other_users = []
for year in future_years:
    other_users.append(annual['other_gwh'][9] * (1 + other_growth) ** (year - 2024))
other_users = pd.Series(other_users, index=future_years)
ireland_share = ireland_forecast.div(ireland_forecast.add(other_users, axis=0)) * 100

summary = pd.DataFrame({'GWh 2030': ireland_forecast.loc[2030], 'share of electricity 2030 (%)': ireland_share.loc[2030]})
print(summary.round(0))

ireland_ci_2024 = get_value('Ireland', 2024, 'carbon_intensity_elec')
print(f'\nIrish data centres in 2024: 6.97 TWh x {ireland_ci_2024:.0f} g/kWh = {6.969 * ireland_ci_2024 / 1000:.2f} Mt CO2')

fig, axes = plt.subplots(1, 2, figsize=(15, 4.8))
axes[0].plot(quarterly['t'], quarterly['datacentre_gwh'] * 4, 'o-', color=NAVY, markersize=3, label='Actual (quarter x 4)')
axes[0].scatter([2025.5], [7663], color=RED, s=60, zorder=5, label='2025 actual (hidden from model)')
for name in ireland_forecast.columns:
    axes[0].plot(ireland_forecast.index + 0.5, ireland_forecast[name], '--', label=name)
axes[0].set_title('Ireland: data-centre electricity'); axes[0].set_ylabel('GWh per year'); axes[0].legend(fontsize=7)
history_share = annual.dropna(subset=['total_gwh']).set_index('year')['datacentre_share_pct']
axes[1].plot(history_share.index, history_share, 'o-', color=NAVY, label='Actual (CSO)')
for name in ireland_share.columns:
    axes[1].plot(ireland_share.index, ireland_share[name], '--', label=name)
axes[1].set_title('Share of Ireland’s electricity used by data centres'); axes[1].set_ylabel('%'); axes[1].legend(fontsize=7)
save_chart('fig10_ireland')
""")

# =====================================================================================================================
md(r"""
## Part 9: Save the results for the website
The website (`site/`) cannot run Python, so we save the results as a JSON file. Afterwards run
`python src/export_site.py` in the terminal to copy them into the website.
""")
code(r"""
def clean_number(value):
    # JSON cannot store NaN, so we store None (null) instead
    if value is None:
        return None
    value = float(value)
    if np.isnan(value):
        return None
    return round(value, 1)

country_data = {}
for country_name in forecasts['country'].unique():
    history_points = []
    rows = history[(history['country'] == country_name)].dropna(subset=['carbon_intensity_elec'])
    for _, row in rows.iterrows():
        history_points.append([int(row['year']), clean_number(row['carbon_intensity_elec'])])
    forecast_points = []
    for _, row in forecasts[forecasts['country'] == country_name].iterrows():
        forecast_points.append([int(row['year']), clean_number(row['forecast']), clean_number(row['p10']), clean_number(row['p90'])])
    group = cluster_data.loc[country_name, 'group'] if country_name in cluster_data.index else None
    country_data[country_name] = {'cluster': group, 'demand_2024': clean_number(demand_2024.get(country_name)),
                                  'hist': history_points, 'fc': forecast_points}

web = {
    'meta': {'best_model': BEST_MODEL, 'test_mae': clean_number(our_error), 'naive_mae': clean_number(baseline_error),
             'test_spearman': round(float(test_scores.loc[BEST_MODEL, 'Spearman rank (final year)']), 3),
             'live_mae': clean_number(model_error), 'live_naive_mae': clean_number(no_change_error), 'live_n': int(len(compare)),
             'coverage': round(float(coverage), 2), 'k': int(best_k), 'campus_default': {'it_mw': IT_MW, 'pue': PUE, 'util': UTILISATION}},
    'countries': country_data,
    'scenarios': {name: {str(year): float(value) for year, value in scenarios[name].items()} for name in scenarios.columns},
    'scenario_emissions': json.loads(scenario_results.round(1).reset_index().to_json(orient='records')),
    'ireland': {'quarterly': quarterly[['year', 'quarter', 'datacentre_gwh']].values.tolist(),
                'annual': annual[['year', 'datacentre_gwh', 'total_gwh', 'datacentre_share_pct']].fillna(0).values.tolist(),
                'forecast_gwh': {name: {str(y): round(float(v)) for y, v in ireland_forecast[name].items()} for name in ireland_forecast.columns},
                'forecast_share': {name: {str(y): round(float(v), 1) for y, v in ireland_share[name].items()} for name in ireland_share.columns},
                'test_mape': {name: round(float(v), 1) for name, v in ireland_errors.items()}},
    'ci_bau_2030': clean_number(ci_today_mix), 'ci_clean_2030': clean_number(ci_clean),
}
(OUTPUT_FOLDER / 'web_data.json').write_text(json.dumps(web))
print('Saved:', sorted(f.name for f in OUTPUT_FOLDER.iterdir()))
print('Next step in the terminal: python src/export_site.py')
""")

md(r"""
## Part 10: What we found (check the numbers against your own run)
1. **Location matters most.** Grids range from under 30 to over 700 gCO₂/kWh, so the same AI campus can emit 20+ times
   more CO₂ in one country than another.
2. **The model works on years it never saw.** It makes smaller errors than "no change" on 2019–2024 and ranks countries
   correctly (rank correlation about 0.95), which is what a siting decision needs. One year ahead (2025) it is only as good
   as "no change", because grids barely move in a single year.
3. **Five siting groups.** The *Clean & stable* group (France, Norway, Sweden and others) offers the lowest emissions.
4. **Business value.** Building a 100 MW campus in the best country instead of the median candidate avoids roughly
   350 kt of CO₂ a year. Steering global AI growth to clean grids could avoid about 120 Mt a year by 2030 (Base scenario).
5. **Ireland is the warning.** Data centres went from 5% to 23% of Irish electricity in ten years, growth is now slowing,
   and they could still reach about a third by 2030.

**Limits:** national averages hide regional grids; contracts for green power (PPAs) are ignored; water use, land, latency,
grid queues and political risk are not modelled; IEA scenarios are uncertain.
""")

nb = nbf.v4.new_notebook()
nb['cells'] = cells
nb['metadata']['kernelspec'] = {'name': 'python3', 'display_name': 'Python 3', 'language': 'python'}
out = Path(__file__).resolve().parents[1] / 'notebooks' / 'ai_datacentre_step_by_step.ipynb'
nbf.write(nb, out)
print('wrote', out)
