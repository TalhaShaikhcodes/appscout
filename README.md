# AppScout

**Evidence-first research and verification for deciding which apps Composio should build next.**

AppScout is a solution to the **Composio AI Product Ops Intern take-home assignment**. The objective was to research 100 apps across five dimensions — authentication, credential access, API surface, MCP availability, and buildability — and identify the strongest integration opportunities using an agentic pipeline rather than manual research.

---

## Live links

| | URL |
|---|---|
| **Case study** | https://appscout-6xbl.onrender.com/ |
| **Live agent demo** | https://appscout-6xbl.onrender.com/run-agent.html |
| **GitHub** | https://github.com/TalhaShaikhcodes/appscout |

---

## What it does

The system researches 100 apps using an agentic pipeline, then verifies the results through three independent layers:

```
100 apps (apps.json)
        ↓
  Research Agent
  ├── Gemini (synthesis + structured extraction)
  ├── Composio Search (discover relevant sources)
  └── Composio Fetch (read source content)
        ↓
  Structured First-Pass JSON
  (auth · credentials · API · MCP · buildability · evidence)
        ↓
  Semantic Verifier
  (cross-checks claims against current evidence)
        ↓
  Deterministic QA
  (schema · taxonomy · URL health · provenance · consistency)
        ↓
  Human Audit
  (targeted 21-app risk-weighted review)
        ↓
  Analysis / Decision Dataset
  (data/analysis/)
```

---

## Composio usage

Composio was used in the research agent's web-retrieval loop. The agent used Composio's search and fetch capabilities to discover relevant sources and retrieve source content, while Gemini synthesised those sources into structured research records.

**Standard researcher (production):** 7 Composio meta-tools providing managed search/fetch sessions.

**Experimental fast researcher:** A direct-tool variant using 2 Composio search/fetch tools that reduced input-token usage in calibration. It was kept experimental after exposing MCP-detection and evidence-quality regressions — the standard researcher was used for the final 100-app production run.

---

## Production findings

*Findings from this 100-app sample. Authentication and API type are multi-valued fields — percentages do not sum to 100%.*

### Authentication
| Method | Apps |
|---|---|
| OAuth2 | 62 |
| Token | 51 |
| API key | 32 |
| Basic | 9 |

### Credential access
| Classification | Apps |
|---|---|
| Self-serve free | 62 |
| Self-serve trial | 16 |
| Paid required | 10 |
| Contact sales | 6 |
| Admin approval | 3 |
| Partner gated | 1 |
| Unknown | 2 |

### API surface
| | Apps |
|---|---|
| REST | 93 |
| Broad API | 77 |

### MCP
| Status | Apps |
|---|---|
| Official | 53 |
| Community | 19 |
| None found | 28 |

### Buildability
| Verdict | Apps |
|---|---|
| Ready | 57 |
| Ready with friction | 39 |
| Blocked | 4 |

### Key derived findings
- **78%** offer self-serve free or trial developer access
- **72%** have official or community MCP support
- **96%** are ready or ready-with-friction (actionable today)
- **93%** expose REST as the common denominator

### Standout categories
- **Productivity & Project Management**: 10/10 ready
- **Developer / Infra**: 9/10 ready, 10/10 official MCP
- **Support & Helpdesk**: 2/10 ready, 8/10 ready-with-friction, 5/10 paid-required
- **Ecommerce**: 6/10 ready, 2/10 blocked, 8/10 no MCP found

---

## Opportunity framework

AppScout assigns every app to one of four prioritisation buckets. These are AppScout's scoring heuristics — not Composio's actual roadmap.

| Bucket | Count | Criteria |
|---|---|---|
| **Easy Wins** | 63 | Broad API + self-serve credentials + ready or ready-with-friction |
| **Quick Wins** | 10 | Good API + manageable friction (medium breadth or trial access) |
| **Strategic** | 14 | Broad API but paid / admin / sales / partner gate |
| **Outreach / Deprioritize** | 13 | Blocked, narrow, or unknown access |

---

## Verification

### Human audit
- **21 apps** · 105 field checks
- **82 correct · 23 incorrect**
- **78.1% targeted human-audit accuracy**
- *The 21-app audit was intentionally risk-weighted and is not an unbiased estimate of all 100 apps.*

### Field-level accuracy
| Field | Accuracy |
|---|---|
| Authentication | 90.48% |
| API | 90.48% |
| MCP | 76.19% |
| Credential access | 71.43% |
| Buildability | 61.90% |

### Evidence quality
- Original: **23.81%** → After audited correction: **80.95%**
- This is evidence quality improvement, not accuracy improvement.

### Deterministic QA
- **94/100** deterministic pass rate (not accuracy)
- 6 hard failures · ~22 warnings
- Catches schema violations, dead URLs, taxonomy errors, provenance issues

### Deterministic error-detection rate
- 4 of 9 human-discovered value-error apps were independently flagged by deterministic QA
- **44.44%** detection rate — demonstrates the value of the human audit layer

### Representative corrections from human audit
| App | First pass | Correction |
|---|---|---|
| Coda | MCP: none_found | Official MCP exists at coda.io/apis/mcp |
| Aircall | MCP: community | Official MCP support on developer platform |
| Close | MCP: none_found | Official remote MCP at developer.close.com/mcp |
| Copper | credential: self_serve_free | API access is plan-gated and admin-controlled |
| fanbasis | API: None, buildability: blocked | REST API documented at commasdocs.com |
| NotebookLM | buildability: blocked | "Blocked" was too strong; evidence was third-party |
| Podio | MCP evidence | Cited URL was dead; current URL confirmed |
| Meta Ads | MCP evidence | GitHub URL was dead; official MCP at mcp.facebook.com/ads |
| Twilio | MCP evidence | GitHub URL replaced with official docs.twilio.com/ai/mcp |

---

## Repository structure

```
appscout/
├── index.html                   # Main case-study page
├── run-agent.html               # Live agent demo page
├── src/
│   ├── demo_server.py           # Web server (static files + API)
│   ├── researcher.py            # Research agent
│   ├── verifier.py              # Semantic verifier
│   ├── deterministic_verifier.py
│   ├── schemas.py               # Pydantic schemas
│   ├── verification_schema.py
│   ├── analyze_production.py    # Pattern analysis
│   ├── audit_report.py          # QA report aggregator
│   └── build_case_study_data.py
├── prompts/
│   ├── researcher.txt
│   └── verifier.txt
├── data/
│   ├── apps.json                # 100 app definitions
│   ├── analysis/                # Derived outputs (regeneratable)
│   │   ├── pattern_analysis.json
│   │   ├── final_audit_report.json
│   │   └── case_study_data.json
│   ├── production_results/      # FROZEN — 100-app first-pass + verification
│   ├── human_audit.json         # FROZEN — human audit records
│   └── demo_runs/               # Live demo outputs (isolated per run)
├── requirements.txt
├── render.yaml
└── .python-version
```

---

## Local setup

```bash
git clone https://github.com/TalhaShaikhcodes/appscout.git
cd appscout

# Create virtual environment
python -m venv .venv

# Activate (PowerShell)
.venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt
```

Create a `.env` file in the project root:

```
GOOGLE_API_KEY=your_key_here
COMPOSIO_API_KEY=your_key_here
```

---

## Running locally

```bash
.venv\Scripts\python.exe src/demo_server.py
```

| URL | Content |
|---|---|
| http://localhost:8080 | Case study |
| http://localhost:8080/run-agent.html | Live agent demo |
| http://localhost:8080/health | Health check |

---

## Testing the live agent

1. Open http://localhost:8080/run-agent.html
2. Search for an app (e.g. HubSpot, Shopify, or Stripe)
3. Select it and click **Run full pipeline**
4. Watch four stages execute live:
   - **Research** — Gemini + Composio searches and synthesises structured claims
   - **Semantic verification** — claims checked against current sources
   - **Deterministic QA** — schema, URL health, taxonomy, provenance
   - **Final assessment** — first-pass vs verified comparison table
5. Click completed stages in the left panel to inspect their detail

---

## Regenerating analysis

The production research records are frozen. To recompute derived outputs:

```bash
.venv\Scripts\python.exe src/analyze_production.py
.venv\Scripts\python.exe src/audit_report.py
.venv\Scripts\python.exe src/build_case_study_data.py
```

Output goes to `data/analysis/`. Production records are untouched.

---

## Render deployment

**Platform:** Render Web Service  
**Build:** `pip install -r requirements.txt`  
**Start:** `python src/demo_server.py`  
**Health:** `/health`  
**Live:** https://appscout-6xbl.onrender.com/

### Environment variables (set in Render dashboard — never in Git)

| Variable | Description |
|---|---|
| `GOOGLE_API_KEY` | Google AI (Gemini) API key |
| `COMPOSIO_API_KEY` | Composio API key |

Render injects `PORT` automatically.

---

## Security and data integrity

- Production research records are frozen — the live demo never writes to them
- Live demo runs are isolated to `data/demo_runs/<run_id>/`
- API keys are read from environment variables — never committed or exposed to the frontend
- The `/api/run-agent` endpoint accepts only apps from the approved 100-app set
- No secrets appear in `render.yaml`, HTML, or JSON responses

---

## Limitations

- The 21-app human audit is risk-weighted, not a random sample — its 78.1% accuracy cannot be extrapolated to all 100 apps
- Deterministic QA measures structural consistency, not factual truth
- API access policies, MCP implementations, and pricing change over time
- The dataset is a point-in-time snapshot — evidence may become stale
- The live demo runs one app at a time; production research ran all 100 sequentially
