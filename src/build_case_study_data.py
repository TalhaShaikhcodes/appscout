"""
build_case_study_data.py

Combines pattern_analysis.json + final_audit_report.json + human_audit.json
into a single data/production_results/case_study_data.json for use by the
final HTML case study.

Read-only: does NOT modify any source files.
"""

import json
from pathlib import Path

ANALYSIS_DIR  = Path("data/analysis")
PATTERN_FILE  = ANALYSIS_DIR / "pattern_analysis.json"
AUDIT_FILE    = ANALYSIS_DIR / "final_audit_report.json"
HUMAN_FILE    = Path("data/human_audit.json")
OUTPUT_FILE   = ANALYSIS_DIR / "case_study_data.json"


def load(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def build_100_app_table(pa: dict) -> list[dict]:
    """
    Build a flat list of all 100 apps with key fields for HTML table rendering.
    Loads the complete scored easy_wins list (covers all 70 scored apps) and
    supplements with first-pass JSON data for the remainder.
    """
    FIRST_PASS_DIR = Path("data/production_results")
    APPS_FILE = Path("data/apps.json")

    # Load apps.json for category lookup
    app_to_cat = {}
    if APPS_FILE.exists():
        apps_data = json.loads(APPS_FILE.read_text(encoding="utf-8"))
        app_to_cat = {e["app"]: e["category"] for e in apps_data}

    # Load all first-pass files for full field data
    fp_index = {}
    for fp_file in FIRST_PASS_DIR.glob("*_first_pass.json"):
        try:
            rec = json.loads(fp_file.read_text(encoding="utf-8"))
            fp_index[rec.get("app", "")] = rec
        except Exception:
            pass

    # Index easy_wins (has score + factors for all 70 scored apps)
    ew_index = {e["app"]: e for e in pa.get("easy_wins", [])}
    oc_index = {e["app"]: e for e in pa.get("outreach_candidates", [])}

    # Build bucket lookup
    bucket_lookup = {}
    for bucket, apps in pa["opportunity_buckets"].items():
        for app in apps:
            bucket_lookup[app] = bucket

    # Collect all 100 apps from bucket lists
    all_apps = []
    for apps in pa["opportunity_buckets"].values():
        all_apps.extend(apps)

    rows = []
    for app in all_apps:
        ew = ew_index.get(app) or oc_index.get(app) or {}
        fp = fp_index.get(app, {})

        # Prefer easy_wins/outreach data; fall back to first-pass
        category = ew.get("category") or app_to_cat.get(app, "")
        cred = ew.get("credential_access") or (fp.get("credential_access") or {}).get("classification", "")
        breadth = ew.get("api_breadth") or (fp.get("api") or {}).get("breadth", "")
        build = ew.get("buildability") or (fp.get("buildability") or {}).get("verdict", "")
        mcp = ew.get("mcp_status") or (fp.get("mcp") or {}).get("status", "")
        score = ew.get("score")
        auth = [m for m in (fp.get("auth_methods") or []) if m]
        desc = fp.get("description", "")
        confidence = fp.get("confidence", "")

        rows.append({
            "app": app,
            "category": category,
            "credential_access": cred,
            "api_breadth": breadth,
            "buildability": build,
            "mcp_status": mcp,
            "score": score,
            "bucket": bucket_lookup.get(app, ""),
            "auth_methods": auth,
            "description": desc,
            "confidence": confidence,
        })

    rows.sort(key=lambda r: (r["category"], r["app"]))
    return rows


def build_verification_examples(human_data: dict) -> list[dict]:
    """
    Extract strong human-audit correction examples.
    Uses only information present in human_audit.json.
    """
    priority_apps = {
        "Coda", "Aircall", "Close", "Copper", "NotebookLM",
        "fanbasis", "Twilio", "Podio", "Meta Ads",
    }

    examples = []
    for record in human_data.get("records", []):
        app = record.get("app", "")
        if app not in priority_apps:
            continue

        field_checks = record.get("field_checks", {})
        final_status = record.get("final_status", "")
        replacement_evidence = record.get("replacement_evidence", [])
        overall_correct = record.get("overall_correct", True)

        # Collect fields that were wrong
        wrong_fields = []
        for field, check in field_checks.items():
            if isinstance(check, dict) and not check.get("correct", True):
                wrong_fields.append({
                    "field": field,
                    "notes": check.get("notes", ""),
                })

        # Find primary correction
        primary_replacement = replacement_evidence[0] if replacement_evidence else None

        examples.append({
            "app": app,
            "overall_correct": overall_correct,
            "final_status": final_status,
            "wrong_fields": wrong_fields,
            "correction_summary": (
                wrong_fields[0]["notes"] if wrong_fields else "Evidence quality corrected."
            ),
            "primary_replacement_evidence": primary_replacement,
            "why_it_matters": _why_it_matters(app, wrong_fields, final_status),
        })

    # Sort by priority list order
    priority_order = list(priority_apps)
    examples.sort(key=lambda x: (
        priority_order.index(x["app"]) if x["app"] in priority_order else 999
    ))
    return examples


def _why_it_matters(app: str, wrong_fields: list, final_status: str) -> str:
    field_names = [f["field"] for f in wrong_fields]
    if not field_names:
        return "Evidence URLs corrected; core values validated."
    return (
        f"Fields corrected: {', '.join(field_names)}. "
        f"Status: {final_status}. "
        "Demonstrates first-pass research gaps caught by human audit."
    )


def build_apps_list(human_data: dict, fa: dict) -> list[dict]:
    """
    Build a rich 100-app list from all *_first_pass.json files, enriched with
    verification status from *_verification.json and deterministic_production.json.
    Does NOT modify any source files.
    """
    FIRST_PASS_DIR = Path("data/production_results")

    # Build human-audited app set
    human_audited = {r["app"] for r in human_data.get("records", [])}

    # Build semantic verification index from final_audit_report app_level_results
    sem_index = {}
    for r in fa.get("semantic_verification", {}).get("app_level_results", []):
        sem_index[r["app"]] = r.get("overall_status", "unknown")

    # Build deterministic pass/fail index
    det_index = {}
    for r in fa.get("deterministic_qa", {}).get("hard_failure_details", []):
        det_index[r["app"]] = "hard_failure"

    apps = []
    for fp_file in sorted(FIRST_PASS_DIR.glob("*_first_pass.json")):
        try:
            rec = json.loads(fp_file.read_text(encoding="utf-8"))
        except Exception:
            continue

        app_name = rec.get("app", "")
        if not app_name:
            continue

        # Verification status — combine sources
        sem_status = sem_index.get(app_name, "not_verified")
        det_status = det_index.get(app_name, "pass")
        human_status = "audited" if app_name in human_audited else "not_audited"

        # Composite verification label for the table
        if det_status == "hard_failure":
            verification_status = "det_failure"
        elif sem_status == "needs_review":
            verification_status = "needs_review"
        elif sem_status == "verified":
            verification_status = "verified"
        else:
            verification_status = "not_verified"

        # Keep evidence compact (url + claim only, no long excerpts)
        evidence_compact = [
            {"claim": e.get("claim", ""), "url": e.get("url", ""), "source_type": e.get("source_type", "")}
            for e in (rec.get("evidence") or [])
        ]

        apps.append({
            "app": app_name,
            "category": rec.get("category", ""),
            "description": rec.get("description", ""),
            "auth_methods": rec.get("auth_methods") or [],
            "credential_access": rec.get("credential_access") or {},
            "api": rec.get("api") or {},
            "mcp": rec.get("mcp") or {},
            "buildability": rec.get("buildability") or {},
            "confidence": rec.get("confidence", ""),
            "evidence": evidence_compact,
            "verification_status": verification_status,
            "semantic_status": sem_status,
            "deterministic_status": det_status,
            "human_audit_status": human_status,
        })

    # Validate
    names = [a["app"] for a in apps]
    assert len(apps) == 100, f"Expected 100 apps, got {len(apps)}"
    assert len(set(names)) == 100, f"Duplicates found: {[n for n in names if names.count(n)>1]}"
    apps.sort(key=lambda a: (a["category"], a["app"]))
    return apps


def main():
    pa = load(PATTERN_FILE)
    fa = load(AUDIT_FILE)
    human = load(HUMAN_FILE)

    sv = fa["semantic_verification"]
    dq = fa["deterministic_qa"]
    ha = fa["human_audit"]
    det = fa["cross_layer"]["deterministic_error_detection"]

    # 1. Headline metrics
    headline_metrics = {
        "total_apps": pa["total_apps"],
        "buildability": {
            "ready": pa["buildability"]["ready"],
            "ready_with_friction": pa["buildability"]["ready_with_friction"],
            "blocked": pa["buildability"]["blocked"],
            "actionable_pct": round(
                (pa["buildability"]["ready"]["count"] + pa["buildability"]["ready_with_friction"]["count"])
                / pa["total_apps"] * 100, 1
            ),
        },
        "mcp": {
            "official": pa["mcp"]["official"],
            "community": pa["mcp"]["community"],
            "none_found": pa["mcp"]["none_found"],
            "any_mcp_pct": round(
                (pa["mcp"]["official"]["count"] + pa["mcp"]["community"]["count"])
                / pa["total_apps"] * 100, 1
            ),
        },
        "credential_access": {
            "self_serve_free": pa["credential_access"]["self_serve_free"],
            "self_serve_trial": pa["credential_access"]["self_serve_trial"],
        },
        "api_breadth_broad_pct": pa["api"]["breadth"]["broad"]["percentage"],
        "dominant_auth": "oauth2",
        "dominant_auth_count": pa["authentication"]["oauth2"]["count"],
    }

    # 2. Top insights (first 6 are most headline-worthy)
    top_insights = pa["derived_insights"][:6]

    # 3. Opportunity buckets
    opportunity_buckets = {
        "easy_wins": {
            "count": len(pa["opportunity_buckets"]["easy_wins"]),
            "apps": pa["opportunity_buckets"]["easy_wins"],
            "rule": pa["bucket_rules"]["easy_wins"],
        },
        "quick_wins": {
            "count": len(pa["opportunity_buckets"]["quick_wins"]),
            "apps": pa["opportunity_buckets"]["quick_wins"],
            "rule": pa["bucket_rules"]["quick_wins"],
        },
        "strategic": {
            "count": len(pa["opportunity_buckets"]["strategic"]),
            "apps": pa["opportunity_buckets"]["strategic"],
            "rule": pa["bucket_rules"]["strategic"],
        },
        "outreach_or_deprioritize": {
            "count": len(pa["opportunity_buckets"]["outreach_or_deprioritize"]),
            "apps": pa["opportunity_buckets"]["outreach_or_deprioritize"],
            "rule": pa["bucket_rules"]["outreach_or_deprioritize"],
        },
    }

    # 4-9. Dimension patterns
    auth_patterns = pa["authentication"]
    credential_patterns = pa["credential_access"]
    api_patterns = pa["api"]
    mcp_patterns = pa["mcp"]
    buildability_patterns = pa["buildability"]
    category_patterns = pa["categories"]

    # 10. 100-app table data (legacy flat rows for compatibility)
    app_table = build_100_app_table(pa)

    # 10b. Full 100-app list with all fields for the explorer
    apps_list = build_apps_list(human, fa)

    # 11. Verification metrics
    verification_metrics = {
        "semantic_verification": {
            "apps_verified": sv["apps_verified"],
            "coverage_pct": sv["semantic_verification_coverage_pct"],
            "field_status_counts": sv["field_status_counts"],
            "field_status_percentages": sv["field_status_percentages"],
            "overall_app_statuses": sv["overall_app_statuses"],
            "_terminology": "semantic verification coverage (NOT accuracy)",
        },
        "deterministic_qa": {
            "total_apps": dq["total_apps"],
            "passes": dq["deterministic_passes"],
            "hard_failures": dq["hard_failures"],
            "warnings_only": dq["warnings_only_apps"],
            "pass_rate_pct": dq["deterministic_pass_rate_pct"],
            "url_liveness": dq["url_liveness"],
            "hard_failure_details": dq["hard_failure_details"],
            "_terminology": "deterministic pass rate (NOT accuracy)",
        },
        "human_audit": {
            "audited_apps": ha["audited_apps"],
            "total_field_checks": ha["total_field_checks"],
            "correct_fields": ha["correct_fields"],
            "incorrect_fields": ha["incorrect_fields"],
            "human_audited_accuracy_pct": ha["human_audited_accuracy_pct"],
            "field_level_accuracy": ha["field_level_accuracy"],
            "evidence_quality": ha["evidence_quality"],
            "_terminology": "human-audited accuracy — targeted 21-app sample, NOT unbiased overall accuracy",
        },
        "cross_layer": {
            "deterministic_error_detection_rate_pct": det["deterministic_error_detection_rate_pct"],
            "human_value_error_apps": det["human_value_error_apps"],
            "detected": det["detected_by_deterministic_verifier"],
            "missed": det["missed_by_deterministic_verifier"],
            "_terminology": "deterministic error-detection rate (NOT accuracy)",
        },
    }

    # 12. Human-audit findings summary
    human_audit_findings = {
        "sample_size": ha["audited_apps"],
        "targeted_accuracy_pct": ha["human_audited_accuracy_pct"],
        "caveat": "Targeted risk-weighted sample. Not extrapolatable to 100-app population.",
        "field_accuracy": {
            f: d["accuracy_pct"]
            for f, d in ha["field_level_accuracy"].items()
        },
        "original_evidence_quality_pct": ha["evidence_quality"]["original"]["quality_pct"],
        "corrected_evidence_quality_pct": ha["evidence_quality"]["after_correction"]["quality_pct"],
        "final_status_distribution": ha["final_status_distribution"],
        "apps_with_errors": ha["apps_with_value_errors"],
    }

    # 13. Representative correction examples
    verification_examples = build_verification_examples(human)

    output = {
        "_description": (
            "AppScout case-study data. Combines pattern_analysis.json + "
            "final_audit_report.json + human_audit.json for HTML rendering. "
            "All source data is frozen."
        ),
        "headline_metrics": headline_metrics,
        "top_insights": top_insights,
        "opportunity_buckets": opportunity_buckets,
        "category_patterns": category_patterns,
        "auth_patterns": auth_patterns,
        "credential_patterns": credential_patterns,
        "api_patterns": api_patterns,
        "mcp_patterns": mcp_patterns,
        "buildability_patterns": buildability_patterns,
        "app_table": app_table,
        "apps": apps_list,
        "verification_metrics": verification_metrics,
        "human_audit_findings": human_audit_findings,
        "verification_examples": verification_examples,
        "easy_wins_ranked": pa["easy_wins"][:20],       # top 20 for HTML highlights
        "outreach_candidates": pa["outreach_candidates"],
        "scoring_rules": pa["scoring_rules"],
        "bucket_rules": pa["bucket_rules"],
        "data_quality": pa["data_quality"],
    }

    ANALYSIS_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_FILE.write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(f"Saved: {OUTPUT_FILE}")
    print(f"  Sections: {list(output.keys())}")
    print(f"  App table rows: {len(app_table)}")
    print(f"  Full apps list: {len(apps_list)}")
    print(f"  Verification examples: {len(verification_examples)}")
    print(f"  Top easy wins (scored): {len(pa['easy_wins'])}")
    print(f"  Outreach candidates: {len(pa['outreach_candidates'])}")


if __name__ == "__main__":
    main()
