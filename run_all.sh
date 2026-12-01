#!/usr/bin/env bash
# Runs the whole pipeline without opening the notebook: analysis -> outputs -> website data.
set -euo pipefail
cd "$(dirname "$0")"
python src/build_notebook.py
python -m jupyter nbconvert --to notebook --execute --inplace notebooks/ai_datacentre_siting.ipynb --ExecutePreprocessor.timeout=1800
python src/export_site.py
echo "Done. Figures: reports/figures/  Results: outputs/  Website data: site/data/data.json"
