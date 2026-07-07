# A/B Testing Platform — Sequential Testing + Multi-Armed Bandit

Two experimentation strategies: an always-valid (mSPRT-style) sequential A/B test for
continuous peeking, and a Thompson Sampling multi-armed bandit for dynamic traffic
allocation that minimizes regret.

## Setup
```bash
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
```

## Run core pipeline (CLI)
```bash
python3 ab_testing.py
```

## Run dashboard
```bash
streamlit run streamlit_app.py
```
Two tabs: the sequential A/B test tab lets you watch significance evolve day by day; the
bandit tab shows traffic dynamically shifting toward the winning variant.

## Scope note
The sequential test uses a normal-mixture always-valid p-value approximation rather than a
full mSPRT implementation with a formally derived likelihood ratio — directionally correct
and safe for continuous monitoring in this demo, but a production platform (e.g. Statsig,
Eppo) would use a rigorously derived sequential boundary.
