# ORCHESTRA AI (demo)
Operating room and anesthesia workflow platform with a clinical AI safety auditor.

**Operational and educational support only. Not a medical device. Synthetic data only. Do not enter or upload anything real.** Data resets whenever the server restarts.

Source is in `project.b64` (base64 of a tar.gz of the FastAPI + SQLite + vanilla JS app: `base64 -d project.b64 | tar xz`, then see `app/`). Dependencies are pinned in its `requirements.txt`. The `Dockerfile` unpacks and runs it. The hosted demo runs from a zip of the same source.

Demo logins (public, synthetic instance only), password `Demo-Pass-2026!`:
`admin`, `dr.demo`, `tech.demo`, `nurse.demo`, `qa.demo`, `viewer.demo`

Limits: rule-based AI (no LLM), one synthetic demo knowledge passage, demo-grade auth, not clinically validated, not for real patient data.
