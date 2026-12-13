# Operations — deployment, rollback

## Deploy locally / Docker
```bash
docker compose up --build    # unified :8508 + standalone dashboards :8501-8507
streamlit run streamlit_app.py
```
## Deploy on Render (free, single service)
See HOSTING.md — `render.yaml` Blueprint, one free Docker service, `$PORT`-aware.
## Rollback
Code is the state (git is the backup; MLflow/SQLite/lakehouse stores are regenerated demos in /tmp).
```bash
git revert <bad-sha> && git push origin main
docker compose up -d --build
curl -sf http://localhost:8508/healthz
```
## Branch protection
Not yet enabled (repo is private on the free plan — the API returns 403 "Upgrade to
GitHub Pro"). When available, apply required checks `test (3.11)` + `test (3.12)`, strict:
```bash
curl -X PUT https://api.github.com/repos/ARtoRiAs10/Big_Data_MLOps/branches/main/protection \
  -H "Authorization: token $TOKEN" -d '{"required_status_checks":{"strict":true,
  "contexts":["test (3.11)","test (3.12)"]},"enforce_admins":false,
  "required_pull_request_reviews":null,"restrictions":null}'
```
Until then CI is advisory: merge only on green.
