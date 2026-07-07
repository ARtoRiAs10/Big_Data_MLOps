# Data Drift & Model Monitoring Dashboard

Monitors feature and prediction distributions in production against a reference baseline
using PSI and Kolmogorov-Smirnov tests, with automated alerting.

## Setup
```bash
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
```

## Run core pipeline (CLI)
```bash
python3 drift_monitor.py
```

## Run dashboard
```bash
streamlit run streamlit_app.py
```
Set "Drift severity" to 0 to see a clean, no-drift baseline; increase it to watch PSI/KS
alerts fire on the drifted features (age, income, credit_score) while the control feature
(debt_ratio, deliberately not drifted) stays green.

## Scope note
Implements PSI and KS-test drift detection from scratch (numpy/scipy) instead of using the
`evidently` library, to keep the dependency footprint small while using the exact same
underlying statistics evidently/Arize/Fiddler report.
