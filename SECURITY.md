# Security — OWASP checklist

Scope: 7 local simulation cores + Streamlit dashboards over **synthetic demo
data only** (no real users, PII, or production data anywhere in this repo).
Checklist basis: OWASP Top 10 (2021). Each row: status, evidence, residual risk.
Security regression tests live in `tests/test_integration_security.py` and
`tests/features/security.feature` (BDD).

| # | OWASP risk | Status | Evidence / notes |
|---|---|---|---|
| A01 | Broken Access Control | ⚠️ Accepted (documented) | Dashboards are unauthenticated Streamlit apps with access to *local demo data only*. There is no per-user data to protect. **Do not deploy publicly against real data without adding authentication/authorization in front†.** MLflow UI likewise local-only. |
| A02 | Cryptographic Failures | ✅ n/a + platform TLS | No secrets, passwords, or crypto implemented; nothing stored. TLS is terminated by the hosting platform (Render/Streamlit Cloud). Never add credentials to code — use env vars. |
| A03 | Injection | ✅ Fixed + tested | Lakehouse `query()` now enforces **single SELECT-only statements** (DDL/DML/multi-statement rejected pre-execution); `read_parquet` path is a bound parameter, not string-built SQL. Feature-store/lakehouse table & layer names validated by regex/allow-list. Residual: a SELECT can still read any local Parquet path in this *local demo* — acceptable for-trusted-local use; restrict network exposure. |
| A04 | Insecure Design | ✅ Bounded inputs | Dashboard sliders bound dataset sizes (≤5M rows distributed, ≤8000 events recommender); recommender rejects out-of-range user/item ids; distributed pipeline ignores non-Parquet files and always closes its Dask cluster. No quotas/rate-limiting because there is no multi-user service. |
| A05 | Security Misconfiguration | ✅ Hardened defaults | `.streamlit/config.toml` headless, usage-stats off; apps bind localhost by default locally; Docker binds 0.0.0.0 only inside the container (see HOSTING.md warning). No debug modes. |
| A06 | Vulnerable & Outdated Components | ✅ Process in place | All deps range-pinned in per-project + root `requirements.txt`; Dependabot (pip + actions, weekly); **advisory pip-audit CI job** on every push (continue-on-error: surfaces CVEs without blocking on transitive deps). |
| A07 | Identification & Authentication Failures | ✅ n/a | No login surface exists to fail. If auth is ever added, use the platform's OIDC (Streamlit Cloud/Render access control), never hand-rolled passwords. |
| A08 | Software & Data Integrity Failures | ✅ No unsafe deserialization | No `pickle`/`eval`/`exec`/`shell=True` anywhere (grep-verified). Parquet/SQLite/MLflow stores are created locally from generated data; lakehouse has schema registry + versioned commits. Do not point MLflow/file stores at untrusted artifacts. |
| A09 | Security Logging & Monitoring Failures | ✅ Domain-native | Drift monitoring (PSI/KS alerts) is a core feature; pipeline decisions are logged to MLflow; hosting platforms provide access logs. No sensitive data in logs. |
| A10 | SSRF | ✅ n/a | No outbound requests, URL fetching, or user-supplied URLs anywhere in the codebase (grep-verified). |

† Deployment guidance: this portfolio is designed for local/trusted use. If
hosted publicly, keep the data synthetic (as shipped) or put the service
behind your platform's access controls first.

## Reporting
Open a private GitHub security advisory on the repository. Do not file public
issues for vulnerabilities.
