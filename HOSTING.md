# Hosting — one link for all 7 dashboards (free tiers)

The repo contains a **unified multipage Streamlit app** (`streamlit_app.py` +
`pages/` wrappers executing each project's dashboard unchanged). One
deployment = one URL with sidebar navigation across all 7 dashboards.

| Platform | Works? | Shape |
|---|---|---|
| **Render (free)** | ✅ | `render.yaml` = one free Docker web service (`rtcs-bigdata-dashboards`), `$PORT`-aware, `/healthz` check. Works with this **private** repo via the Render GitHub App grant. |
| **Streamlit Community Cloud (free)** | ⚠️ Public repo only | Free apps deploy from public repos; this repo is private, so either make it public (as was done for the sibling Real-Time_Control_System repo) or use Render. If public: New app → repo/branch `main` → main file `streamlit_app.py`. |
| Hugging Face Spaces (free) | ✅ | Push to a Space (Streamlit SDK); sleeps after inactivity. |
| **Vercel** | ❌ No | Serverless/frontend only — cannot run long-running Streamlit WebSocket servers. |

## Render free deploy (~3 minutes, your login)
1. Render → **New → Blueprint** → connect `ARtoRiAs10/Big_Data_MLOps`
   (grant the GitHub App access to this private repo when prompted).
2. **Apply** — one service `rtcs-bigdata-dashboards` (plan: free, Docker).
3. Open `https://rtcs-bigdata-dashboards.onrender.com`.

Free-tier realities: spin-down after ~15 min idle (cold start ~30–60 s),
monthly instance-hour allowance (one service = one share — friendly),
512 MB RAM shared CPU (MPC-equivalent heavy pages here are the 1M-row
distributed demo and the 15-day MLflow loop; both boot-verified within
this class). Stateless — no disk/secrets to configure. TLS automatic.

## Local / Docker
```bash
docker compose up --build   # unified :8508 + standalone dashboards :8501-8507
streamlit run streamlit_app.py   # or any big_data_mlops/*/streamlit_app.py
```
Keep public exposure in mind: dashboards are unauthenticated demo tools over
synthetic data — see SECURITY.md (OWASP A01) before exposing beyond localhost.
