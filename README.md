# ORCHESTRA AI (demo)
Operating room and anesthesia workflow platform with a clinical AI safety auditor.

**Operational and educational support only. Not a medical device. Synthetic data only. Do not enter or upload anything real.** Data resets whenever the server restarts.

Source is in `project.tgz` (FastAPI + SQLite + vanilla JS; `tar xzf project.tgz`, then see `app/`, `tests/`, `docs/`). The `Dockerfile` unpacks and runs it.

Demo logins (public, synthetic instance only), password `Demo-Pass-2026!`:
`admin`, `dr.demo`, `tech.demo`, `nurse.demo`, `qa.demo`, `viewer.demo`

Limits: rule-based AI (no LLM), one synthetic demo knowledge passage, demo-grade auth, not clinically validated, not for real patient data.
