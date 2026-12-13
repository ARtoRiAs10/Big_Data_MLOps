# Hosting — one link for all 7 dashboards (free tiers)

Repo status: **public** (made public 2026-12-13 after a full-history secret scan).
**Live deployment: https://rtcs-bigdata.streamlit.app/** (verified end-to-end in a real browser: landing + MLOps + Lakehouse pages execute and render on Streamlit Cloud).
which unlocks Streamlit Community Cloud's free tier. The unified multipage app
(`streamlit_app.py` + `pages/`) serves all 7 dashboards behind one URL.

| Platform | Works? | Shape |
|---|---|---|
| **Streamlit Community Cloud (free)** | ✅ Recommended | Deploy `streamlit_app.py` from `main`. Root `requirements.txt` + `.streamlit/config.toml` are ready. |
| **Render (free)** | ✅ | `render.yaml` = one free Docker web service (`rtcs-bigdata-dashboards`), `$PORT`-aware, `/healthz` check. |
| Hugging Face Spaces (free) | ✅ | Push to a Space (Streamlit SDK); sleeps after inactivity. |
| **Vercel** | ❌ No | Serverless/frontend only — cannot run long-running Streamlit WebSocket servers. |

## Option A — Streamlit Community Cloud (free, ~3 minutes, needs your login)
1. Go to <https://share.streamlit.io> and **Sign in with GitHub** (`ARtoRiAs10`).
2. **Create app → Deploy a public app from GitHub.**
3. Repository: `ARtoRiAs10/Big_Data_MLOps` · Branch: `main` ·
   Main file path: `streamlit_app.py` · App URL: your choice (e.g. `rtcs-bigdata`).
4. **Deploy** → `https://<your-app>.streamlit.app`, all 7 dashboards in the sidebar.

Caveat — heavy deps: root `requirements.txt` includes mlflow, dask[complete],
duckdb and scikit-learn, so the Cloud build takes several minutes and the
heaviest pages (Distributed/Dask, MLOps/MLflow) are the most resource-hungry.
Pages import their heavy libraries only when opened (root app imports only
streamlit), and the Dask core falls back to threaded workers in sandboxes
where worker processes can't start. If a deploy ever OOMs/times out on the
free Cloud tier, use Option B (same unified app, Docker, 512 MB class —
verified locally) or trim `dask[complete]`→`dask[dataframe]` in a fork.

## Option B — Render free tier (one service)
Render → **New → Blueprint** → select this repo → **Apply**.
One free service `rtcs-bigdata-dashboards` from `render.yaml`:
`streamlit run streamlit_app.py --server.port=$PORT`, health check `/healthz`.
Free realities: spin-down after ~15 min idle (cold start ~30–60 s), monthly
instance-hour allowance, 512 MB RAM shared CPU. Stateless; TLS automatic
on `*.onrender.com`.

## Option C — Docker anywhere / local
```bash
docker compose up --build   # unified :8508 + standalone dashboards :8501-8507
streamlit run streamlit_app.py
```
Verified locally: image builds, `/healthz` 200 on injected `$PORT`; all
dashboard scripts pass the AppTest boot suite (`scripts/boot_test_dashboards.py`, in CI).

Security note: dashboards are unauthenticated demo tools over synthetic data —
see SECURITY.md (OWASP A01) before exposing beyond the platform's own controls.
