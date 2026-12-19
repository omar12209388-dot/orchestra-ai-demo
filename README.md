# ORCHESTRA AI (demo)

![ORCHESTRA AI Operating Rooms screen, with the not-a-medical-device / synthetic-data banner across the top](orchestra-operating-rooms.png)

Operating room and anesthesia workflow platform with a rule-based clinical AI safety auditor.

**Operational and educational support only. Not a medical device. Synthetic data only. Do not enter or upload anything real.** Data resets whenever the server restarts.

Live demo: https://orchestra-ai-demo-f1c6b.containers.snapdeploy.app/

It runs on a free-tier host that sleeps when idle, so the first click can take a minute while the container wakes. After that you get a login screen.

Demo logins (public, synthetic instance only), password `Demo-Pass-2026!`:
`dr.demo` (anesthesiologist), `admin`, `tech.demo`, `nurse.demo`, `qa.demo`, `viewer.demo`

## What is in it

Twelve screens, all working on synthetic data: Overview Dashboard, Operating Rooms / Readiness, Equipment & Stock, Anesthesia Workflow, Document Intelligence, Clinical AI Auditor, Handover Center, Incident Management, Knowledge Base, AI Evaluation Lab, Checklists, Alerts.

- **Readiness** turns checklist runs into a room readiness report. A completed checklist is recorded as an inspection, never as verified clinical fitness.
- **Anesthesia Workflow** moves a case through its phases and flags missing administrative documents without filling them in.
- **Document Intelligence** extracts fields from PDF, DOCX, TXT, CSV and image uploads with rules and OCR, and never invents a missing value.
- **Clinical AI Auditor** applies written lexical rules to a document and returns findings with an evidence trail. When it cannot check something it says "Unable to verify - human clinical review required."
- **AI Evaluation Lab** measures how well those rules catch seeded problems in a labelled synthetic set. It does not measure clinical correctness.
- **Handover Center** builds handover sheets with explicit labels (documented / not provided / requires verification) and exports them as PDF.
- **Automation rules** (room not ready, maintenance due, low stock, incident pattern, overdue action) raise in-app alerts and can post to a webhook URL you configure.

Every screen carries the "not a medical device / synthetic data only" banner.

## Run it without Docker

The source is stored base64-encoded in `project.b64`, a tar.gz holding `app/`, `start.py` and `requirements.txt`:

```bash
base64 -d project.b64 > project.tgz
tar xzf project.tgz
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python start.py
```

Open http://localhost:8000 and sign in with one of the demo logins above. `start.py` recreates the SQLite database in `/tmp` and reseeds the synthetic data on every start, so each run begins from the same state. `PORT` overrides the port. OCR of image uploads needs `tesseract-ocr` installed on the machine; the Docker image includes it.

## Run it with Docker

```bash
docker build -t orchestra-ai-demo .
docker run -e PORT=8000 -p 8000:8000 orchestra-ai-demo
```

The Dockerfile decodes `project.b64`, installs the pinned requirements, seeds the database and serves the app on `$PORT`.

## What it is not

- Not clinically validated and not reviewed by any clinical safety body. Not for patient care and not for real patient data.
- The "AI" is rule-based and deterministic: no LLM, no model weights, no training. An LLM provider can be wired into the auditor behind an API key, but none is bundled and none is called by default.
- One synthetic knowledge passage in the Knowledge Base, not a clinical corpus.
- Auth is demo-grade: password logins seeded from the list above, tokens in browser localStorage, no MFA, no password policy, no tenant isolation.
- SQLite in `/tmp`, one process, no backups. A restart loses everything.
- The hosted instance is public: every visitor sees the same synthetic data.

## Repository layout

- `project.b64` - base64 of the tar.gz holding the source (`app/`, `start.py`, `requirements.txt`)
- `requirements.txt` - pinned dependencies
- `Dockerfile` - decodes `project.b64`, installs requirements, seeds and runs the app
- `LICENSE` - MIT

This repository ships the running app only: there is no automated test suite and no design document in it.

## Licence

MIT - see `LICENSE`. Copyright (c) 2026 Omar Saad.
