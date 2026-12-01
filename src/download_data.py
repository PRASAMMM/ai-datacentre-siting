"""Re-downloads the open datasets into data/raw/ (the repo already includes a copy).

    python src/download_data.py
"""
from pathlib import Path
from urllib.request import urlretrieve
RAW = Path(__file__).resolve().parents[1] / 'data' / 'raw'
FILES = {
    'owid-energy-data.csv': 'https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-data.csv',
    'owid-energy-codebook.csv': 'https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-codebook.csv',
    'owid-co2-data.csv': 'https://raw.githubusercontent.com/owid/co2-data/master/owid-co2-data.csv',
}
RAW.mkdir(parents=True, exist_ok=True)
for name, url in FILES.items():
    print('downloading', name); urlretrieve(url, RAW / name)
print('CSO Ireland and IEA scenario files are small hand-entered tables already in data/raw/ (sources in each file).')
