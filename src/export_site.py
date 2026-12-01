"""Copies the notebook's results into the website: outputs/web_data.json -> site/data/data.json (strict JSON).

    python src/export_site.py      # run after the notebook
"""
import json, math
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

def clean(o):
    if isinstance(o, float): return None if math.isnan(o) or math.isinf(o) else o
    if isinstance(o, dict): return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, list): return [clean(v) for v in o]
    return o

data = clean(json.loads((ROOT / 'outputs' / 'web_data.json').read_text()))
for c in data['countries'].values():           # numbers that were stringified by the notebook
    if c['cluster'] in ('nan', 'None'): c['cluster'] = None
out = ROOT / 'site' / 'data' / 'data.json'
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(data, separators=(',', ':'), allow_nan=False))
print(f'wrote {out.relative_to(ROOT)} ({out.stat().st_size // 1024} KB, {len(data["countries"])} countries)')
