"""
analyze_production.py

Reads all 100 *_first_pass.json files from data/production_results/
and produces data/production_results/pattern_analysis.json.

This is a read-only analysis script.
It does NOT modify any first-pass, verification, or audit files.
"""

import json
import sys
from pathlib import Path
from collections import defaultdict

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

FIRST_PASS_DIR = Path("data/production_results")
APPS_FILE = Path("data/apps.json")
ANALYSIS_DIR = Path("data/analysis")
OUTPUT_FILE = ANALYSIS_DIR / "pattern_analysis.json"

# ---------------------------------------------------------------------------
# Scoring rules (documented, used for easy_wins ranking)
# ---------------------------------------------------------------------------

SCORING_RULES = {
    "broad_api": +3,
    "self_serve_free": +2,
    "self_serve_trial": +1,
    "ready": +2,
    "ready_with_friction": +1,
    "official_mcp": +2,
    "community_mcp": +1,
    "paid_required": -2,
    "admin_approval": -2,
    "partner_gated": -2,
    "contact_sales": -2,
    "blocked": -3,
}

# Friction credential-access classifications (outreach candidates)
HIGH_FRICTION_CREDS = {
    "paid_required",
    "admin_approval",
    "partner_gated",
    "contact_sales",
}

# ---------------------------------------------------------------------------
# Decision-framework bucket rules (documented)
# ---------------------------------------------------------------------------
# Buckets (rule-based, checked in order — first match wins):
#
# 1. easy_wins:
#    breadth=broad AND creds in {self_serve_free,self_serve_trial}
#    AND buildability in {ready,ready_with_friction}
#
# 2. quick_wins:
#    breadth in {medium,broad} AND creds in {self_serve_free,self_serve_trial}
#    AND buildability != blocked
#    (didn't qualify for easy_wins — narrower API or slight friction)
#
# 3. strategic:
#    breadth=broad AND creds in HIGH_FRICTION_CREDS
#    OR buildability=ready AND creds not in {self_serve_free,self_serve_trial}
#    These have strong API surfaces but require partnership/outreach.
#
# 4. outreach_or_deprioritize:
#    buildability=blocked  OR  breadth=narrow  OR  creds=unknown
#    (anything that didn't fit above categories)

BUCKET_RULES_DOC = {
    "easy_wins": (
        "breadth=broad AND credential_access in {self_serve_free, self_serve_trial} "
        "AND buildability in {ready, ready_with_friction}"
    ),
    "quick_wins": (
        "breadth in {medium, broad} AND credential_access in {self_serve_free, self_serve_trial} "
        "AND buildability != blocked  (did not qualify for easy_wins)"
    ),
    "strategic": (
        "breadth=broad AND credential_access in {paid_required, admin_approval, partner_gated, contact_sales} "
        "OR (buildability=ready AND credential_access not in {self_serve_free, self_serve_trial})"
    ),
    "outreach_or_deprioritize": (
        "buildability=blocked OR breadth=narrow OR credential_access=unknown "
        "OR does not fit any other bucket"
    ),
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def pct(count: int, total: int) -> float:
    """Return percentage rounded to 2 dp, or 0 if total is 0."""
    if total == 0:
        return 0.0
    return round(count / total * 100, 2)


def load_first_pass_files() -> list[dict]:
    """Load all *_first_pass.json files. Return list of parsed records."""
    files = sorted(FIRST_PASS_DIR.glob("*_first_pass.json"))
    records = []
    for f in files:
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            records.append(data)
        except Exception as e:
            print(f"ERROR loading {f}: {e}", file=sys.stderr)
    return records


def load_apps() -> dict[str, str]:
    """Return {app_name: category} mapping from apps.json."""
    apps_data = json.loads(APPS_FILE.read_text(encoding="utf-8"))
    return {entry["app"]: entry["category"] for entry in apps_data}


# ---------------------------------------------------------------------------
# Data quality validation
# ---------------------------------------------------------------------------

def validate(records: list[dict], expected_apps: set[str]) -> dict:
    loaded_names = [r.get("app", "") for r in records]
    loaded_set = set(loaded_names)
    duplicates = [n for n in loaded_names if loaded_names.count(n) > 1]
    duplicates = sorted(set(duplicates))
    missing = sorted(expected_apps - loaded_set)
    extra = sorted(loaded_set - expected_apps)

    valid = (
        len(records) == 100
        and len(duplicates) == 0
        and len(missing) == 0
    )

    return {
        "expected_apps": 100,
        "loaded_apps": len(records),
        "duplicates": duplicates,
        "missing_apps": missing,
        "extra_apps": extra,
        "valid": valid,
    }


# ---------------------------------------------------------------------------
# Authentication analysis (multi-valued — percentages DO NOT need to sum to 100)
# ---------------------------------------------------------------------------

AUTH_METHODS = ["oauth2", "api_key", "basic", "token", "jwt", "other", "none", "unknown"]

def analyze_auth(records: list[dict]) -> dict:
    counts = defaultdict(int)

    for r in records:
        methods = r.get("auth_methods", [])
        if not methods:
            counts["unknown"] += 1
            continue
        seen = set()
        for m in methods:
            m = m.lower().strip()
            if m not in AUTH_METHODS:
                m = "other"
            if m not in seen:
                counts[m] += 1
                seen.add(m)

    total = len(records)
    result = {}
    for method in AUTH_METHODS:
        c = counts.get(method, 0)
        result[method] = {"count": c, "percentage_of_apps": pct(c, total)}

    # also capture any unlisted values as "other"
    result["_note"] = (
        "Percentages are per-method shares of all 100 apps. "
        "An app can have multiple auth methods, so percentages do NOT sum to 100."
    )
    return result


# ---------------------------------------------------------------------------
# Credential access
# ---------------------------------------------------------------------------

CRED_CLASSES = [
    "self_serve_free", "self_serve_trial", "paid_required",
    "admin_approval", "partner_gated", "contact_sales", "unknown",
]

def analyze_credential_access(records: list[dict]) -> dict:
    counts = defaultdict(int)

    for r in records:
        cred = r.get("credential_access", {})
        cls = cred.get("classification", "unknown") if isinstance(cred, dict) else "unknown"
        if cls not in CRED_CLASSES:
            cls = "unknown"
        counts[cls] += 1

    total = len(records)
    result = {}
    for cls in CRED_CLASSES:
        c = counts.get(cls, 0)
        result[cls] = {"count": c, "percentage": pct(c, total)}

    # any unlisted
    other_keys = set(counts.keys()) - set(CRED_CLASSES)
    for k in sorted(other_keys):
        c = counts[k]
        result[k] = {"count": c, "percentage": pct(c, total)}

    return result


# ---------------------------------------------------------------------------
# API surface
# ---------------------------------------------------------------------------

API_TYPES = ["REST", "GraphQL", "REST+GraphQL", "SDK", "Other", "None", "Unknown"]
API_BREADTHS = ["narrow", "medium", "broad", "unknown"]

def normalize_api_types(types: list) -> list[str]:
    """Normalize a list of api types into canonical values."""
    if not types:
        return ["Unknown"]
    normalized = []
    for t in types:
        t = t.strip()
        if t in API_TYPES:
            normalized.append(t)
        elif t.lower() in ["rest", "restful"]:
            normalized.append("REST")
        elif t.lower() == "graphql":
            normalized.append("GraphQL")
        elif t.lower() in ["sdk", "library"]:
            normalized.append("SDK")
        elif t.lower() in ["none"]:
            normalized.append("None")
        else:
            normalized.append("Other")
    return normalized


def classify_api_combo(types: list[str]) -> str:
    """Return the combo classification for an app's API types."""
    has_rest = "REST" in types
    has_graphql = "GraphQL" in types
    if has_rest and has_graphql:
        return "REST+GraphQL"
    if has_rest:
        return "REST"
    if has_graphql:
        return "GraphQL"
    if "SDK" in types:
        return "SDK"
    if "None" in types:
        return "None"
    if "Unknown" in types or not types:
        return "Unknown"
    return "Other"


def analyze_api(records: list[dict]) -> dict:
    type_counts = defaultdict(int)
    breadth_counts = defaultdict(int)
    combo_counts = defaultdict(int)
    total = len(records)

    for r in records:
        api = r.get("api", {})
        if not isinstance(api, dict):
            api = {}

        raw_types = api.get("types", [])
        types = normalize_api_types(raw_types)

        # Individual type counts (multi-valued, like auth)
        seen = set()
        for t in types:
            if t not in seen:
                type_counts[t] += 1
                seen.add(t)

        # Combo classification (one per app)
        combo = classify_api_combo(types)
        combo_counts[combo] += 1

        breadth = (api.get("breadth") or "unknown").lower()
        if breadth not in API_BREADTHS:
            breadth = "unknown"
        breadth_counts[breadth] += 1

    types_result = {}
    for t in API_TYPES:
        c = type_counts.get(t, 0)
        types_result[t] = {"count": c, "percentage_of_apps": pct(c, total)}

    combo_result = {}
    for combo in API_TYPES + ["REST+GraphQL"]:
        c = combo_counts.get(combo, 0)
        if c or combo in ["REST", "GraphQL", "REST+GraphQL", "SDK", "Other", "None", "Unknown"]:
            combo_result[combo] = {"count": c, "percentage": pct(c, total)}

    breadth_result = {}
    for b in API_BREADTHS:
        c = breadth_counts.get(b, 0)
        breadth_result[b] = {"count": c, "percentage": pct(c, total)}

    return {
        "individual_type_counts": types_result,
        "combo_classification": combo_result,
        "breadth": breadth_result,
        "_note": (
            "individual_type_counts: multi-valued per app, percentages do not sum to 100. "
            "combo_classification: one classification per app, sums to 100."
        ),
    }


# ---------------------------------------------------------------------------
# MCP
# ---------------------------------------------------------------------------

MCP_STATUSES = ["official", "community", "none_found", "unknown"]

def analyze_mcp(records: list[dict]) -> dict:
    counts = defaultdict(int)
    total = len(records)

    for r in records:
        mcp = r.get("mcp", {})
        if not isinstance(mcp, dict):
            mcp = {}
        status = (mcp.get("status") or "unknown").lower()
        if status not in MCP_STATUSES:
            status = "unknown"
        counts[status] += 1

    result = {}
    for s in MCP_STATUSES:
        c = counts.get(s, 0)
        result[s] = {"count": c, "percentage": pct(c, total)}
    return result


# ---------------------------------------------------------------------------
# Buildability
# ---------------------------------------------------------------------------

BUILD_VERDICTS = ["ready", "ready_with_friction", "blocked", "unknown"]

def analyze_buildability(records: list[dict]) -> dict:
    counts = defaultdict(int)
    total = len(records)

    for r in records:
        b = r.get("buildability", {})
        if not isinstance(b, dict):
            b = {}
        verdict = (b.get("verdict") or "unknown").lower()
        if verdict not in BUILD_VERDICTS:
            verdict = "unknown"
        counts[verdict] += 1

    result = {}
    for v in BUILD_VERDICTS:
        c = counts.get(v, 0)
        result[v] = {"count": c, "percentage": pct(c, total)}
    return result


# ---------------------------------------------------------------------------
# Category analysis
# ---------------------------------------------------------------------------

def analyze_categories(
    records: list[dict],
    app_to_category: dict[str, str],
) -> tuple[dict, dict, dict, dict]:
    """
    Returns:
      categories  — per-category counts + distributions
      cat_build   — category × buildability
      cat_creds   — category × credential_access
      cat_mcp     — category × mcp
    """
    # Build category → list of records mapping
    cat_records: dict[str, list[dict]] = defaultdict(list)
    uncategorized = []
    for r in records:
        app = r.get("app", "")
        cat = app_to_category.get(app)
        if cat:
            cat_records[cat].append(r)
        else:
            uncategorized.append(r)

    if uncategorized:
        print(
            f"WARNING: {len(uncategorized)} apps not in apps.json category map: "
            + str([r.get("app") for r in uncategorized]),
            file=sys.stderr,
        )

    categories = {}
    cat_build: dict[str, dict] = {}
    cat_creds: dict[str, dict] = {}
    cat_mcp_dist: dict[str, dict] = {}

    for cat, recs in sorted(cat_records.items()):
        n = len(recs)

        # Buildability distribution
        b_dist: dict[str, int] = defaultdict(int)
        for r in recs:
            b = r.get("buildability", {})
            verdict = (b.get("verdict") if isinstance(b, dict) else None) or "unknown"
            verdict = verdict.lower()
            if verdict not in BUILD_VERDICTS:
                verdict = "unknown"
            b_dist[verdict] += 1

        # Credential distribution
        c_dist: dict[str, int] = defaultdict(int)
        for r in recs:
            cred = r.get("credential_access", {})
            cls = (cred.get("classification") if isinstance(cred, dict) else None) or "unknown"
            if cls not in CRED_CLASSES:
                cls = "unknown"
            c_dist[cls] += 1

        # MCP distribution
        m_dist: dict[str, int] = defaultdict(int)
        for r in recs:
            mcp = r.get("mcp", {})
            status = (mcp.get("status") if isinstance(mcp, dict) else None) or "unknown"
            status = status.lower()
            if status not in MCP_STATUSES:
                status = "unknown"
            m_dist[status] += 1

        categories[cat] = {
            "count": n,
            "buildability": {v: b_dist.get(v, 0) for v in BUILD_VERDICTS},
            "credential_access": {v: c_dist.get(v, 0) for v in CRED_CLASSES},
            "mcp": {v: m_dist.get(v, 0) for v in MCP_STATUSES},
        }

        cat_build[cat] = {v: b_dist.get(v, 0) for v in BUILD_VERDICTS}
        cat_creds[cat] = {v: c_dist.get(v, 0) for v in CRED_CLASSES}
        cat_mcp_dist[cat] = {v: m_dist.get(v, 0) for v in MCP_STATUSES}

    return categories, cat_build, cat_creds, cat_mcp_dist


# ---------------------------------------------------------------------------
# Easy wins
# ---------------------------------------------------------------------------

def score_app(r: dict) -> tuple[int, list[str]]:
    """Return (score, list_of_contributing_factors) for an app."""
    score = 0
    factors = []

    cred = r.get("credential_access", {})
    cls = (cred.get("classification") if isinstance(cred, dict) else None) or "unknown"

    api = r.get("api", {})
    breadth = (api.get("breadth") if isinstance(api, dict) else None) or "unknown"
    breadth = breadth.lower()

    mcp = r.get("mcp", {})
    mcp_status = (mcp.get("status") if isinstance(mcp, dict) else None) or "unknown"
    mcp_status = mcp_status.lower()

    b = r.get("buildability", {})
    verdict = (b.get("verdict") if isinstance(b, dict) else None) or "unknown"
    verdict = verdict.lower()

    if breadth == "broad":
        score += SCORING_RULES["broad_api"]
        factors.append("broad_api (+3)")
    if cls == "self_serve_free":
        score += SCORING_RULES["self_serve_free"]
        factors.append("self_serve_free (+2)")
    elif cls == "self_serve_trial":
        score += SCORING_RULES["self_serve_trial"]
        factors.append("self_serve_trial (+1)")
    elif cls == "paid_required":
        score += SCORING_RULES["paid_required"]
        factors.append("paid_required (-2)")
    elif cls == "admin_approval":
        score += SCORING_RULES["admin_approval"]
        factors.append("admin_approval (-2)")
    elif cls == "partner_gated":
        score += SCORING_RULES["partner_gated"]
        factors.append("partner_gated (-2)")
    elif cls == "contact_sales":
        score += SCORING_RULES["contact_sales"]
        factors.append("contact_sales (-2)")

    if verdict == "ready":
        score += SCORING_RULES["ready"]
        factors.append("ready (+2)")
    elif verdict == "ready_with_friction":
        score += SCORING_RULES["ready_with_friction"]
        factors.append("ready_with_friction (+1)")
    elif verdict == "blocked":
        score += SCORING_RULES["blocked"]
        factors.append("blocked (-3)")

    if mcp_status == "official":
        score += SCORING_RULES["official_mcp"]
        factors.append("official_mcp (+2)")
    elif mcp_status == "community":
        score += SCORING_RULES["community_mcp"]
        factors.append("community_mcp (+1)")

    return score, factors


def build_easy_wins(records: list[dict]) -> list[dict]:
    """Return all apps scored ≥ 5, sorted descending by score."""
    scored = []
    for r in records:
        score, factors = score_app(r)
        scored.append(
            {
                "app": r.get("app"),
                "category": r.get("category"),
                "score": score,
                "factors": factors,
                "api_breadth": (r.get("api") or {}).get("breadth", "unknown"),
                "credential_access": (r.get("credential_access") or {}).get("classification", "unknown"),
                "buildability": (r.get("buildability") or {}).get("verdict", "unknown"),
                "mcp_status": (r.get("mcp") or {}).get("status", "unknown"),
            }
        )
    # Return apps with score >= 5 (broad+free/trial+ready = min 7), sorted
    easy = [s for s in scored if s["score"] >= 5]
    easy.sort(key=lambda x: x["score"], reverse=True)
    return easy


# ---------------------------------------------------------------------------
# Outreach / high-friction candidates
# ---------------------------------------------------------------------------

def build_outreach_candidates(records: list[dict]) -> list[dict]:
    """
    Apps that have paid_required / admin_approval / partner_gated / contact_sales
    credential access, or are blocked — especially those with broad APIs.
    """
    candidates = []
    for r in records:
        cred = r.get("credential_access", {})
        cls = (cred.get("classification") if isinstance(cred, dict) else None) or "unknown"

        api = r.get("api", {})
        breadth = (api.get("breadth") if isinstance(api, dict) else None) or "unknown"

        b = r.get("buildability", {})
        verdict = (b.get("verdict") if isinstance(b, dict) else None) or "unknown"

        is_high_friction_cred = cls in HIGH_FRICTION_CREDS
        is_blocked = verdict == "blocked"

        if is_high_friction_cred or is_blocked:
            score, factors = score_app(r)
            candidates.append(
                {
                    "app": r.get("app"),
                    "category": r.get("category"),
                    "credential_access": cls,
                    "api_breadth": breadth,
                    "buildability": verdict,
                    "mcp_status": (r.get("mcp") or {}).get("status", "unknown"),
                    "score": score,
                    "factors": factors,
                    "partnership_value": (
                        "high" if breadth == "broad" and is_high_friction_cred
                        else "medium" if breadth == "medium" and is_high_friction_cred
                        else "low"
                    ),
                    "notes": (
                        f"Blocked: {(b.get('blocker') or b.get('reason') or '')[:120]}"
                        if is_blocked
                        else f"Gated access ({cls}); API breadth: {breadth}"
                    ),
                }
            )

    candidates.sort(key=lambda x: (x["partnership_value"] == "high", x["score"]), reverse=True)
    return candidates


# ---------------------------------------------------------------------------
# Opportunity buckets
# ---------------------------------------------------------------------------

def build_opportunity_buckets(records: list[dict]) -> dict:
    buckets: dict[str, list[str]] = {
        "easy_wins": [],
        "quick_wins": [],
        "strategic": [],
        "outreach_or_deprioritize": [],
    }

    for r in records:
        app = r.get("app", "")
        cred = r.get("credential_access", {})
        cls = (cred.get("classification") if isinstance(cred, dict) else None) or "unknown"
        api = r.get("api", {})
        breadth = (api.get("breadth") if isinstance(api, dict) else None) or "unknown"
        breadth = breadth.lower()
        b = r.get("buildability", {})
        verdict = (b.get("verdict") if isinstance(b, dict) else None) or "unknown"
        verdict = verdict.lower()

        low_friction = cls in {"self_serve_free", "self_serve_trial"}
        high_friction = cls in HIGH_FRICTION_CREDS
        is_blocked = verdict == "blocked"

        # easy_wins
        if (
            breadth == "broad"
            and low_friction
            and verdict in {"ready", "ready_with_friction"}
        ):
            buckets["easy_wins"].append(app)

        # quick_wins
        elif (
            breadth in {"medium", "broad"}
            and low_friction
            and not is_blocked
        ):
            buckets["quick_wins"].append(app)

        # strategic
        elif (
            (breadth == "broad" and high_friction)
            or (verdict == "ready" and not low_friction)
        ):
            buckets["strategic"].append(app)

        # outreach_or_deprioritize
        else:
            buckets["outreach_or_deprioritize"].append(app)

    return buckets


# ---------------------------------------------------------------------------
# Derived insights
# ---------------------------------------------------------------------------

def derive_insights(
    auth: dict,
    creds: dict,
    api: dict,
    mcp: dict,
    build: dict,
    categories: dict,
    records: list[dict],
) -> list[dict]:
    insights = []
    total = 100

    # 1. Dominant auth method
    auth_methods_only = {k: v for k, v in auth.items() if k != "_note"}
    top_auth = max(auth_methods_only.items(), key=lambda x: x[1]["count"])
    insights.append(
        {
            "title": "Dominant authentication method",
            "numbers": {
                "method": top_auth[0],
                "count": top_auth[1]["count"],
                "percentage_of_apps": top_auth[1]["percentage_of_apps"],
            },
            "interpretation": (
                f"{top_auth[0]} is present in {top_auth[1]['count']} of {total} apps "
                f"({top_auth[1]['percentage_of_apps']}%), making it the single most common auth method. "
                "This is a multi-valued field; an app can have more than one method."
            ),
        }
    )

    # 2. Dominant credential-access model
    top_cred = max(
        creds.items(),
        key=lambda x: x[1]["count"] if isinstance(x[1], dict) else 0,
    )
    insights.append(
        {
            "title": "Dominant credential-access model",
            "numbers": {
                "classification": top_cred[0],
                "count": top_cred[1]["count"],
                "percentage": top_cred[1]["percentage"],
            },
            "interpretation": (
                f"{top_cred[0]} is the most common credential-access model "
                f"({top_cred[1]['count']} apps, {top_cred[1]['percentage']}%). "
                "This indicates how easy it is for developers to obtain credentials."
            ),
        }
    )

    # 3. Dominant API type (combo)
    combo = api.get("combo_classification", {})
    top_combo = max(combo.items(), key=lambda x: x[1]["count"])
    insights.append(
        {
            "title": "Dominant API surface type",
            "numbers": {
                "type": top_combo[0],
                "count": top_combo[1]["count"],
                "percentage": top_combo[1]["percentage"],
            },
            "interpretation": (
                f"{top_combo[0]} is the most common API surface "
                f"({top_combo[1]['count']} apps, {top_combo[1]['percentage']}%)."
            ),
        }
    )

    # 4. API breadth distribution
    breadth = api.get("breadth", {})
    broad_c = breadth.get("broad", {}).get("count", 0)
    narrow_c = breadth.get("narrow", {}).get("count", 0)
    medium_c = breadth.get("medium", {}).get("count", 0)
    insights.append(
        {
            "title": "API breadth distribution",
            "numbers": {
                "broad": broad_c,
                "medium": medium_c,
                "narrow": narrow_c,
                "unknown": breadth.get("unknown", {}).get("count", 0),
            },
            "interpretation": (
                f"{broad_c} apps have broad APIs, {medium_c} medium, {narrow_c} narrow. "
                f"Broad ({pct(broad_c, total)}%) represents the largest opportunity pool for integration."
            ),
        }
    )

    # 5. Dominant MCP status
    top_mcp = max(mcp.items(), key=lambda x: x[1]["count"])
    insights.append(
        {
            "title": "Dominant MCP status",
            "numbers": {
                "status": top_mcp[0],
                "count": top_mcp[1]["count"],
                "percentage": top_mcp[1]["percentage"],
            },
            "interpretation": (
                f"{top_mcp[0]} is the most common MCP status "
                f"({top_mcp[1]['count']} apps, {top_mcp[1]['percentage']}%)."
            ),
        }
    )

    # 6. MCP: official vs community vs none
    off_c = mcp.get("official", {}).get("count", 0)
    comm_c = mcp.get("community", {}).get("count", 0)
    none_c = mcp.get("none_found", {}).get("count", 0)
    unk_c = mcp.get("unknown", {}).get("count", 0)
    insights.append(
        {
            "title": "MCP ecosystem coverage",
            "numbers": {
                "official": off_c,
                "community": comm_c,
                "none_found": none_c,
                "unknown": unk_c,
                "any_mcp_present": off_c + comm_c,
                "any_mcp_pct": pct(off_c + comm_c, total),
            },
            "interpretation": (
                f"{off_c + comm_c} apps ({pct(off_c+comm_c, total)}%) have some MCP support "
                f"({off_c} official, {comm_c} community). "
                f"{none_c} have no MCP found."
            ),
        }
    )

    # 7. Dominant buildability class
    top_build = max(build.items(), key=lambda x: x[1]["count"])
    ready_c = build.get("ready", {}).get("count", 0)
    rwf_c = build.get("ready_with_friction", {}).get("count", 0)
    blocked_c = build.get("blocked", {}).get("count", 0)
    insights.append(
        {
            "title": "Dominant buildability class",
            "numbers": {
                "ready": ready_c,
                "ready_with_friction": rwf_c,
                "blocked": blocked_c,
                "unknown": build.get("unknown", {}).get("count", 0),
                "actionable": ready_c + rwf_c,
                "actionable_pct": pct(ready_c + rwf_c, total),
            },
            "interpretation": (
                f"{top_build[0]} is the dominant buildability class "
                f"({top_build[1]['count']} apps, {top_build[1]['percentage']}%). "
                f"{ready_c + rwf_c} apps ({pct(ready_c + rwf_c, total)}%) are actionable (ready or ready_with_friction). "
                f"{blocked_c} apps are blocked."
            ),
        }
    )

    # 8. Categories with highest % of ready apps
    cat_ready = []
    for cat, data in categories.items():
        n = data["count"]
        r_count = data["buildability"].get("ready", 0)
        cat_ready.append((cat, r_count, n, pct(r_count, n)))
    cat_ready.sort(key=lambda x: x[3], reverse=True)
    top3_ready = cat_ready[:3]
    insights.append(
        {
            "title": "Categories with highest percentage of ready apps",
            "numbers": {
                cat: {"ready_count": cnt, "total": n, "pct": p}
                for cat, cnt, n, p in top3_ready
            },
            "interpretation": (
                "These categories have the highest proportion of apps already classified as 'ready', "
                "suggesting they are the most immediately buildable."
            ),
        }
    )

    # 9. Categories with highest % of gated apps
    cat_gated = []
    for cat, data in categories.items():
        n = data["count"]
        gated = sum(
            data["credential_access"].get(k, 0)
            for k in ["paid_required", "admin_approval", "partner_gated", "contact_sales"]
        )
        cat_gated.append((cat, gated, n, pct(gated, n)))
    cat_gated.sort(key=lambda x: x[3], reverse=True)
    top3_gated = cat_gated[:3]
    insights.append(
        {
            "title": "Categories with highest percentage of credential-gated apps",
            "numbers": {
                cat: {"gated_count": cnt, "total": n, "pct": p}
                for cat, cnt, n, p in top3_gated
            },
            "interpretation": (
                "These categories have the most access friction. "
                "They may represent outreach/partnership opportunities rather than self-serve integration targets."
            ),
        }
    )

    # 10. Categories with highest official MCP penetration
    cat_mcp_off = []
    for cat, data in categories.items():
        n = data["count"]
        off = data["mcp"].get("official", 0)
        cat_mcp_off.append((cat, off, n, pct(off, n)))
    cat_mcp_off.sort(key=lambda x: x[3], reverse=True)
    top3_mcp = cat_mcp_off[:3]
    insights.append(
        {
            "title": "Categories with highest official MCP penetration",
            "numbers": {
                cat: {"official_mcp_count": cnt, "total": n, "pct": p}
                for cat, cnt, n, p in top3_mcp
            },
            "interpretation": (
                "These categories are furthest ahead in the MCP ecosystem and may be priority targets "
                "for AI-native integrations."
            ),
        }
    )

    # 11. Categories with highest blocked rate
    cat_blocked = []
    for cat, data in categories.items():
        n = data["count"]
        blk = data["buildability"].get("blocked", 0)
        cat_blocked.append((cat, blk, n, pct(blk, n)))
    cat_blocked.sort(key=lambda x: x[3], reverse=True)
    top3_blocked = [x for x in cat_blocked if x[1] > 0][:3]
    insights.append(
        {
            "title": "Categories with highest blocked rate",
            "numbers": {
                cat: {"blocked_count": cnt, "total": n, "pct": p}
                for cat, cnt, n, p in top3_blocked
            },
            "interpretation": (
                "These categories contain the most blocked apps. "
                "Blocking factors include no public API, extreme access gating, or insufficient evidence."
            ),
        }
    )

    # 12. Most common credential friction pattern vs API breadth (missed opportunity)
    broad_gated = sum(
        1 for r in records
        if (r.get("api") or {}).get("breadth", "").lower() == "broad"
        and (r.get("credential_access") or {}).get("classification", "") in HIGH_FRICTION_CREDS
    )
    insights.append(
        {
            "title": "Broad-API apps with high credential friction (strategic targets)",
            "numbers": {
                "broad_api_apps": broad_c,
                "broad_api_with_high_friction_creds": broad_gated,
                "pct_of_broad_apis": pct(broad_gated, broad_c) if broad_c else 0,
            },
            "interpretation": (
                f"{broad_gated} of {broad_c} broad-API apps ({pct(broad_gated, broad_c) if broad_c else 0}%) "
                "have high-friction credential access. "
                "These are the strongest partnership/outreach targets: powerful APIs locked behind a gate."
            ),
        }
    )

    return insights


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    print("Loading apps.json …")
    app_to_category = load_apps()
    expected_apps = set(app_to_category.keys())

    print("Loading first-pass records …")
    records = load_first_pass_files()
    print(f"  Loaded {len(records)} records.")

    # Data quality
    print("Validating data quality …")
    dq = validate(records, expected_apps)

    if not dq["valid"]:
        print("DATA QUALITY CHECK FAILED:", file=sys.stderr)
        print(json.dumps(dq, indent=2), file=sys.stderr)
        sys.exit(1)

    print(f"  ✓ {dq['loaded_apps']} records, no duplicates, no missing apps.")

    # Run analyses
    print("Analyzing authentication …")
    auth = analyze_auth(records)

    print("Analyzing credential access …")
    creds = analyze_credential_access(records)

    print("Analyzing API surface …")
    api = analyze_api(records)

    print("Analyzing MCP …")
    mcp = analyze_mcp(records)

    print("Analyzing buildability …")
    build = analyze_buildability(records)

    print("Analyzing categories …")
    categories, cat_build, cat_creds, cat_mcp = analyze_categories(records, app_to_category)

    print("Building easy wins …")
    easy_wins = build_easy_wins(records)

    print("Building outreach candidates …")
    outreach = build_outreach_candidates(records)

    print("Building opportunity buckets …")
    buckets = build_opportunity_buckets(records)

    print("Deriving insights …")
    insights = derive_insights(auth, creds, api, mcp, build, categories, records)

    # Verify counts reconcile
    # Credential-access total must == 100
    cred_total = sum(v["count"] for v in creds.values() if isinstance(v, dict))
    assert cred_total == 100, f"Credential-access counts sum to {cred_total}, expected 100"

    # MCP total must == 100
    mcp_total = sum(v["count"] for v in mcp.values())
    assert mcp_total == 100, f"MCP counts sum to {mcp_total}, expected 100"

    # Buildability total must == 100
    build_total = sum(v["count"] for v in build.values())
    assert build_total == 100, f"Buildability counts sum to {build_total}, expected 100"

    # Category totals must sum to 100
    cat_total = sum(v["count"] for v in categories.values())
    assert cat_total == 100, f"Category counts sum to {cat_total}, expected 100"

    print("  ✓ All count reconciliations passed.")

    # Assemble output
    output = {
        "total_apps": 100,
        "scoring_rules": SCORING_RULES,
        "bucket_rules": BUCKET_RULES_DOC,
        "authentication": auth,
        "credential_access": creds,
        "api": api,
        "mcp": mcp,
        "buildability": build,
        "categories": categories,
        "category_buildability": cat_build,
        "category_credentials": cat_creds,
        "category_mcp": cat_mcp,
        "easy_wins": easy_wins,
        "outreach_candidates": outreach,
        "opportunity_buckets": buckets,
        "derived_insights": insights,
        "data_quality": dq,
    }

    ANALYSIS_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_FILE.write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(f"\nSaved: {OUTPUT_FILE}")

    # Print a readable summary
    print("\n" + "=" * 60)
    print("PATTERN ANALYSIS SUMMARY")
    print("=" * 60)
    print(f"Total apps analysed: {dq['loaded_apps']}")

    print("\n--- AUTHENTICATION (multi-valued, % = share of all 100 apps) ---")
    for k, v in auth.items():
        if k.startswith("_"):
            continue
        print(f"  {k:20s}: {v['count']:3d}  ({v['percentage_of_apps']}%)")

    print("\n--- CREDENTIAL ACCESS ---")
    for k, v in creds.items():
        if isinstance(v, dict):
            print(f"  {k:22s}: {v['count']:3d}  ({v['percentage']}%)")

    print("\n--- API BREADTH ---")
    for k, v in api["breadth"].items():
        print(f"  {k:10s}: {v['count']:3d}  ({v['percentage']}%)")

    print("\n--- API COMBO TYPE ---")
    for k, v in api["combo_classification"].items():
        if v["count"] > 0:
            print(f"  {k:15s}: {v['count']:3d}  ({v['percentage']}%)")

    print("\n--- MCP ---")
    for k, v in mcp.items():
        print(f"  {k:15s}: {v['count']:3d}  ({v['percentage']}%)")

    print("\n--- BUILDABILITY ---")
    for k, v in build.items():
        print(f"  {k:25s}: {v['count']:3d}  ({v['percentage']}%)")

    print("\n--- CATEGORIES ---")
    for cat, data in sorted(categories.items()):
        b = data["buildability"]
        print(
            f"  {cat:45s}: {data['count']:2d} apps | "
            f"ready={b.get('ready',0)} rwf={b.get('ready_with_friction',0)} "
            f"blocked={b.get('blocked',0)}"
        )

    print(f"\n--- EASY WINS (score ≥ 5): {len(easy_wins)} apps ---")
    for ew in easy_wins[:10]:
        print(f"  [{ew['score']:+d}] {ew['app']} ({ew['category']})")
    if len(easy_wins) > 10:
        print(f"  … and {len(easy_wins)-10} more (see JSON)")

    print(f"\n--- OUTREACH CANDIDATES: {len(outreach)} apps ---")
    for oc in outreach[:8]:
        print(
            f"  [{oc['partnership_value'].upper():6s}] {oc['app']} "
            f"({oc['credential_access']}, {oc['api_breadth']} API)"
        )
    if len(outreach) > 8:
        print(f"  … and {len(outreach)-8} more (see JSON)")

    print("\n--- OPPORTUNITY BUCKETS ---")
    for bucket, apps in buckets.items():
        print(f"  {bucket:30s}: {len(apps)} apps")

    print("\n--- KEY INSIGHTS ---")
    for ins in insights:
        print(f"  • {ins['title']}")
        print(f"    {ins['interpretation']}")


if __name__ == "__main__":
    main()
