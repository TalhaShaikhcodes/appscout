# AppScout

An evidence-first agentic research pipeline that evaluates 100 apps across
authentication, developer access, API surface, MCP availability, and
buildability — then verifies findings through semantic checks, deterministic
QA, and human review.

Built for the Composio AI Product Ops take-home assignment.

---

## What it does

- **Research agent** — uses Gemini + Composio search/fetch tools to produce
  structured first-pass records for 100 apps
- **Semantic verifier** — cross-checks every claim against current sources
- **Deterministic QA** — validates schema, URL health, provenance, and
  consistency rules
- **Human audit** — targeted 21-app risk-weighted review
- **Case study** — interactive HTML page with pattern analysis, opportunity
  matrix, 100-app explorer, and live agent demo

---

## Local development

### Prerequisites

- Python 3.14
- A `.env` file in the project root with:

```
GOOGLE_API_KEY=your_key_here
COMPOSIO_API_KEY=your_key_here
```

### Run the case study + live agent

```bash
# Activate virtual environment (Windows)
.venv\Scripts\activate

# Start the demo server
.venv\Scripts\python.exe src/demo_server.py
```

Then open:

| URL | Content |
|---|---|
| `http://localhost:8080` | Main case-study page |
| `http://localhost:8080/run-agent.html` | Live agent demo |
| `http://localhost:8080/health` | Health check |

### Run analysis only (no server)

```bash
.venv\Scripts\python.exe src/analyze_production.py
.venv\Scripts\python.exe src/audit_report.py
.venv\Scripts\python.exe src/build_case_study_data.py
```

Output goes to `data/analysis/`.

---

## Project structure

```
appscout/
├── src/
│   ├── demo_server.py          # Web server (static + API)
│   ├── researcher.py           # Research agent
│   ├── verifier.py             # Semantic verifier
│   ├── deterministic_verifier.py # Deterministic QA
│   ├── analyze_production.py   # Pattern analysis
│   ├── audit_report.py         # QA report aggregator
│   └── build_case_study_data.py
├── data/
│   ├── analysis/               # Derived outputs (safe to regenerate)
│   │   ├── pattern_analysis.json
│   │   ├── final_audit_report.json
│   │   └── case_study_data.json
│   ├── production_results/     # FROZEN — do not modify
│   └── demo_runs/              # Live demo outputs (isolated)
├── prompts/
│   ├── researcher.txt
│   └── verifier.txt
├── index.html                  # Case-study page
├── run-agent.html              # Live agent demo page
├── requirements.txt
├── render.yaml
└── .python-version
```

---

## Render deployment

### 1. Push to GitHub

```bash
git add .
git commit -m "Deploy AppScout to Render"
git push
```

### 2. Create a Web Service on Render

- Connect your GitHub repository
- Set **Root Directory**: `.`
- Set **Build Command**: `pip install -r requirements.txt`
- Set **Start Command**: `python src/demo_server.py`
- Set **Health Check Path**: `/health`

### 3. Add environment variables (Render dashboard)

| Variable | Description |
|---|---|
| `GOOGLE_API_KEY` | Google AI (Gemini) API key |
| `COMPOSIO_API_KEY` | Composio API key |

Do **not** put secret values in `render.yaml` or commit `.env`.

Render automatically injects `PORT` — the server reads it with
`os.environ.get("PORT", "8080")`.

### 4. Verify deployment

After deploy, test:

```
GET  https://your-service.onrender.com/
GET  https://your-service.onrender.com/run-agent.html
GET  https://your-service.onrender.com/health
GET  https://your-service.onrender.com/data/analysis/pattern_analysis.json
```

All should return HTTP 200.

---

## Data integrity

The production research dataset is frozen. The live demo writes only to
`data/demo_runs/<run_id>/` and never modifies:

- `data/production_results/*_first_pass.json`
- `data/production_results/*_verification.json`
- `data/human_audit.json`
- `data/production_results/deterministic_production.json`
- `data/analysis/*`

---

## Regenerating analysis

If you need to recompute derived outputs:

```bash
.venv\Scripts\python.exe src/analyze_production.py
.venv\Scripts\python.exe src/audit_report.py
.venv\Scripts\python.exe src/build_case_study_data.py
```

This only writes to `data/analysis/`. Production records are untouched.
