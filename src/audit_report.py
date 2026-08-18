"""
audit_report.py

Aggregates the three independent QA layers for AppScout production data.
Reads frozen artifacts; does NOT modify any source files.

QA LAYERS (reported separately — never mixed into a single "accuracy" number):
  1. Semantic verification   — LLM-based per-field claim verification
  2. Deterministic QA        — rule-based checks + URL liveness
  3. Human audit             — 21-app targeted risk-weighted review

Terminology used throughout:
  - "human-audited accuracy"
  - "semantic verification coverage"
  - "deterministic pass rate"
  - "deterministic error-detection rate"
"""

import json
from pathlib import Path


# ---------------------------------------------------------------------------
# Paths  (all read-only inputs)
# ---------------------------------------------------------------------------

HUMAN_AUDIT_FILE  = Path("data/human_audit.json")
DETERMINISTIC_FILE = Path("data/production_results/deterministic_production.json")
VERIFICATION_DIR   = Path("data/production_results")
VERIFICATION_CKPT  = Path("data/production_results/verification_checkpoint.json")

ANALYSIS_DIR = Path("data/analysis")
OUTPUT_FILE = ANALYSIS_DIR / "final_audit_report.json"

FIELDS = ["authentication", "credential_access", "api", "mcp", "buildability"]

# Semantic-verification check statuses
SEMANTIC_STATUSES = [
    "supported", "corrected", "contradicted",
    "insufficient", "missing", "failed", "rate_limited",
]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def load_json(path: Path) -> dict | list:
    return json.loads(path.read_text(encoding="utf-8"))


def pct(count: int, total: int) -> float:
    return round(count / total * 100, 2) if total else 0.0


# ---------------------------------------------------------------------------
# Layer 1: Semantic verification
# ---------------------------------------------------------------------------

def collect_semantic_verification() -> dict:
    """
    Read all *_verification.json files.
    Report: apps verified, coverage %, and per-status field-check counts.

    IMPORTANT: This is "semantic verification coverage", NOT accuracy.
    The verifier checked claims against live web sources.
    A 'supported' status means the claim was corroborated, not that the
    first-pass value is production-correct.
    """
    ckpt = load_json(VERIFICATION_CKPT) if VERIFICATION_CKPT.exists() else {}
    total_expected = len(ckpt) if ckpt else 100

    ver_files = sorted(VERIFICATION_DIR.glob("*_verification.json"))

    apps_verified = 0
    overall_statuses: dict[str, int] = {s: 0 for s in ["verified", "needs_review", "failed", "unknown"]}
    field_status_counts: dict[str, int] = {s: 0 for s in SEMANTIC_STATUSES}
    total_checks = 0

    app_results = []

    for vf in ver_files:
        try:
            data = load_json(vf)
        except Exception:
            continue

        if not isinstance(data, dict):
            continue

        app = data.get("app", vf.stem)
        overall = data.get("overall_status", "unknown").lower()
        checks = data.get("checks", [])

        apps_verified += 1
        overall_statuses[overall] = overall_statuses.get(overall, 0) + 1

        app_check_counts: dict[str, int] = {s: 0 for s in SEMANTIC_STATUSES}
        for check in checks:
            if not isinstance(check, dict):
                continue
            status = check.get("status", "unknown").lower()
            # Normalise slight variants
            if status in ("insufficient_evidence", "missing_evidence"):
                status = "insufficient"
            if status not in SEMANTIC_STATUSES:
                status = "failed"
            field_status_counts[status] += 1
            app_check_counts[status] += 1
            total_checks += 1

        app_results.append({
            "app": app,
            "overall_status": overall,
            "check_counts": app_check_counts,
            "issues": data.get("issues", []),
        })

    coverage_pct = pct(apps_verified, total_expected)

    return {
        "_layer": "semantic_verification",
        "_note": (
            "Semantic verification coverage is NOT accuracy. "
            "'supported' means the verifier found corroborating evidence. "
            "Corrections and contradictions are expected and valuable signal."
        ),
        "apps_verified": apps_verified,
        "total_expected": total_expected,
        "semantic_verification_coverage_pct": coverage_pct,
        "overall_app_statuses": overall_statuses,
        "field_check_totals": total_checks,
        "field_status_counts": field_status_counts,
        "field_status_percentages": {
            s: pct(field_status_counts[s], total_checks)
            for s in SEMANTIC_STATUSES
        },
        "app_level_results": app_results,
    }


# ---------------------------------------------------------------------------
# Layer 2: Deterministic QA
# ---------------------------------------------------------------------------

def collect_deterministic_qa() -> dict:
    """
    Read deterministic_production.json.
    Report: passes, hard failures, warnings.

    IMPORTANT: This is "deterministic pass rate", NOT accuracy.
    Failures indicate rule violations (e.g. dead URLs, schema violations,
    inconsistent field combinations). They do not directly measure whether
    first-pass values are correct.
    """
    det = load_json(DETERMINISTIC_FILE)
    summary = det.get("summary", {})
    results = det.get("results", [])

    total = summary.get("total", len(results))
    passes = summary.get("passes", 0)
    hard_failures = summary.get("hard_failures", 0)
    warnings_only = summary.get("warnings_only", 0)

    pass_rate_pct = pct(passes, total)

    # Collect hard-failure details
    failure_details = []
    warning_details = []
    for r in results:
        errors = r.get("errors", [])
        warnings = r.get("warnings", [])
        if errors:
            failure_details.append({"app": r["app"], "errors": errors})
        if warnings:
            warning_details.append({"app": r["app"], "warnings": warnings})

    # URL liveness stats
    total_urls = 0
    dead_urls = 0
    access_denied_urls = 0
    for r in results:
        for uc in r.get("url_checks", []):
            total_urls += 1
            if uc.get("status") == "dead":
                dead_urls += 1
            elif uc.get("status") == "access_denied":
                access_denied_urls += 1

    return {
        "_layer": "deterministic_qa",
        "_note": (
            "Deterministic pass rate is NOT accuracy. "
            "It measures rule-based integrity: schema validity, URL liveness, "
            "and logical consistency of field combinations."
        ),
        "total_apps": total,
        "deterministic_passes": passes,
        "hard_failures": hard_failures,
        "warnings_only_apps": warnings_only,
        "deterministic_pass_rate_pct": pass_rate_pct,
        "url_liveness": {
            "total_urls_checked": total_urls,
            "dead_urls": dead_urls,
            "access_denied_urls": access_denied_urls,
            "live_urls": total_urls - dead_urls - access_denied_urls,
        },
        "hard_failure_details": failure_details,
        "warning_details": warning_details,
    }


# ---------------------------------------------------------------------------
# Layer 3: Human audit
# ---------------------------------------------------------------------------

def collect_human_audit() -> dict:
    """
    Read human_audit.json (frozen).
    Report: field-level accuracy, evidence quality, targeted human-audit results.

    IMPORTANT: This is "human-audited accuracy" on a TARGETED sample.
    21 apps were selected for risk-weighted review, not random sampling.
    The 78.1% result MUST NOT be extrapolated to the full 100-app production set.
    """
    audit_data = load_json(HUMAN_AUDIT_FILE)
    records = audit_data.get("records", [])

    total_fields = 0
    correct_fields = 0
    incorrect_fields = 0

    field_stats: dict[str, dict] = {
        f: {"correct": 0, "incorrect": 0, "total": 0, "accuracy_pct": 0.0}
        for f in FIELDS
    }

    original_evidence_good = 0
    corrected_evidence_good = 0
    evidence_corrected = 0

    first_pass_value_errors = 0   # apps where overall_correct=False
    verified_apps = 0

    final_status_counts: dict[str, int] = {}

    app_reports = []

    for audit in records:
        app = audit.get("app", "Unknown")
        field_checks = audit.get("field_checks", {})
        overall_correct = bool(audit.get("overall_correct", True))

        if overall_correct:
            verified_apps += 1
        else:
            first_pass_value_errors += 1

        app_correct = 0
        app_total = 0

        for field in FIELDS:
            check = field_checks.get(field)
            if not isinstance(check, dict) or "correct" not in check:
                continue
            is_correct = bool(check["correct"])
            field_stats[field]["total"] += 1
            total_fields += 1
            app_total += 1
            if is_correct:
                field_stats[field]["correct"] += 1
                correct_fields += 1
                app_correct += 1
            else:
                field_stats[field]["incorrect"] += 1
                incorrect_fields += 1

        # Evidence quality
        evidence = audit.get("evidence_quality", {})
        original_good = bool(evidence.get("good", False))
        if original_good:
            original_evidence_good += 1

        final_status = audit.get("final_status", "")
        final_status_counts[final_status] = final_status_counts.get(final_status, 0) + 1

        was_corrected = final_status in {"corrected", "corrected_evidence"}
        if was_corrected:
            evidence_corrected += 1

        replacement_evidence = audit.get("replacement_evidence", [])
        final_good = original_good or (
            was_corrected
            and isinstance(replacement_evidence, list)
            and len(replacement_evidence) > 0
        )
        if final_good:
            corrected_evidence_good += 1

        app_reports.append({
            "app": app,
            "overall_correct": overall_correct,
            "field_correct": app_correct,
            "field_total": app_total,
            "evidence_original_good": original_good,
            "evidence_after_correction_good": final_good,
            "final_status": final_status,
        })

    # Field-level accuracy
    for f in FIELDS:
        t = field_stats[f]["total"]
        if t:
            field_stats[f]["accuracy_pct"] = pct(field_stats[f]["correct"], t)

    audited_apps = len(records)
    human_accuracy_pct = pct(correct_fields, total_fields)
    original_evidence_pct = pct(original_evidence_good, audited_apps)
    corrected_evidence_pct = pct(corrected_evidence_good, audited_apps)

    return {
        "_layer": "human_audit",
        "_note": (
            "78.1% is the human-audited accuracy on a TARGETED, risk-weighted 21-app sample. "
            "It MUST NOT be extrapolated as unbiased overall production accuracy."
        ),
        "audited_apps": audited_apps,
        "total_field_checks": total_fields,
        "correct_fields": correct_fields,
        "incorrect_fields": incorrect_fields,
        "human_audited_accuracy_pct": human_accuracy_pct,
        "verified_apps": verified_apps,
        "apps_with_value_errors": first_pass_value_errors,
        "field_level_accuracy": {
            f: {
                "correct": field_stats[f]["correct"],
                "incorrect": field_stats[f]["incorrect"],
                "total": field_stats[f]["total"],
                "accuracy_pct": field_stats[f]["accuracy_pct"],
            }
            for f in FIELDS
        },
        "evidence_quality": {
            "original": {
                "good": original_evidence_good,
                "total": audited_apps,
                "quality_pct": original_evidence_pct,
            },
            "after_correction": {
                "good": corrected_evidence_good,
                "total": audited_apps,
                "quality_pct": corrected_evidence_pct,
            },
            "records_corrected": evidence_corrected,
        },
        "final_status_distribution": final_status_counts,
        "app_reports": app_reports,
    }


# ---------------------------------------------------------------------------
# Deterministic error-detection rate on the human-audit sample
# ---------------------------------------------------------------------------

def collect_detection_rate(
    human_layer: dict,
    det_layer: dict,
) -> dict:
    """
    Cross-reference the human-audit value errors with deterministic QA results.
    Reports: how many human-discovered value-error apps were also flagged by
    the deterministic verifier.

    This is the "deterministic error-detection rate" — not an accuracy measure.
    """
    # Build a set of apps the deterministic verifier flagged as failures
    det_failed_apps: set[str] = {
        d["app"] for d in det_layer.get("hard_failure_details", [])
    }

    apps_with_value_errors = 0
    detected = 0
    missed = 0

    for app_report in human_layer.get("app_reports", []):
        if not app_report.get("overall_correct", True):
            apps_with_value_errors += 1
            if app_report["app"] in det_failed_apps:
                detected += 1
            else:
                missed += 1

    detection_rate_pct = pct(detected, apps_with_value_errors)

    return {
        "human_value_error_apps": apps_with_value_errors,
        "detected_by_deterministic_verifier": detected,
        "missed_by_deterministic_verifier": missed,
        "deterministic_error_detection_rate_pct": detection_rate_pct,
        "_note": (
            "Detection rate measures how many human-discovered value errors "
            "were independently flagged by the deterministic verifier. "
            "This is NOT an accuracy metric."
        ),
    }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    print("=" * 60)
    print("APPSCOUT — FINAL AUDIT REPORT")
    print("=" * 60)

    print("\nCollecting semantic verification layer …")
    semantic = collect_semantic_verification()

    print("Collecting deterministic QA layer …")
    deterministic = collect_deterministic_qa()

    print("Collecting human audit layer …")
    human = collect_human_audit()

    print("Computing deterministic error-detection rate …")
    detection = collect_detection_rate(human, deterministic)

    # ------------------------------------------------------------------
    # Assemble final report
    # ------------------------------------------------------------------

    report = {
        "_report_version": "2.0",
        "_important": (
            "Three QA layers are reported SEPARATELY. "
            "They measure different things and must NOT be combined into a single accuracy number."
        ),
        "semantic_verification": semantic,
        "deterministic_qa": deterministic,
        "human_audit": human,
        "cross_layer": {
            "deterministic_error_detection": detection,
        },
    }

    ANALYSIS_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_FILE.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nSaved: {OUTPUT_FILE}")

    # ------------------------------------------------------------------
    # Human-readable summary
    # ------------------------------------------------------------------

    print("\n" + "=" * 60)
    print("SEMANTIC VERIFICATION")
    print("=" * 60)
    sv = semantic
    print(f"  Apps verified              : {sv['apps_verified']} / {sv['total_expected']}")
    print(f"  Semantic verification coverage: {sv['semantic_verification_coverage_pct']}%")
    print(f"  (NOT accuracy — coverage only)")
    print(f"  Field checks total         : {sv['field_check_totals']}")
    for s, c in sv["field_status_counts"].items():
        p = sv["field_status_percentages"][s]
        print(f"    {s:20s}: {c:4d}  ({p}%)")
    print(f"  Overall app statuses:")
    for s, c in sv["overall_app_statuses"].items():
        print(f"    {s:20s}: {c}")

    print("\n" + "=" * 60)
    print("DETERMINISTIC QA")
    print("=" * 60)
    dq = deterministic
    print(f"  Total apps         : {dq['total_apps']}")
    print(f"  Passes             : {dq['deterministic_passes']}")
    print(f"  Hard failures      : {dq['hard_failures']}")
    print(f"  Warnings only      : {dq['warnings_only_apps']}")
    print(f"  Deterministic pass rate: {dq['deterministic_pass_rate_pct']}%  (NOT accuracy)")
    print(f"  URL liveness:")
    ul = dq["url_liveness"]
    print(f"    Total URLs checked: {ul['total_urls_checked']}")
    print(f"    Dead              : {ul['dead_urls']}")
    print(f"    Access denied     : {ul['access_denied_urls']}")
    print(f"    Live              : {ul['live_urls']}")
    print(f"  Hard failures by app:")
    for fd in dq["hard_failure_details"]:
        for err in fd["errors"]:
            print(f"    [{fd['app']}] {err}")

    print("\n" + "=" * 60)
    print("HUMAN AUDIT")
    print("=" * 60)
    ha = human
    print(f"  Audited apps               : {ha['audited_apps']}")
    print(f"  Total field checks         : {ha['total_field_checks']}")
    print(f"  Correct fields             : {ha['correct_fields']}")
    print(f"  Incorrect fields           : {ha['incorrect_fields']}")
    print(
        f"  Human-audited accuracy     : {ha['human_audited_accuracy_pct']}%  "
        f"(targeted, risk-weighted — NOT unbiased overall accuracy)"
    )
    print(f"  Apps verified correct      : {ha['verified_apps']}")
    print(f"  Apps with value errors     : {ha['apps_with_value_errors']}")
    print(f"\n  Field-level accuracy:")
    for f, s in ha["field_level_accuracy"].items():
        print(
            f"    {f:20s}: {s['correct']}/{s['total']}  ({s['accuracy_pct']}%)"
        )
    eq = ha["evidence_quality"]
    print(f"\n  Evidence quality:")
    print(f"    Original good            : {eq['original']['good']}/{eq['original']['total']}  ({eq['original']['quality_pct']}%)")
    print(f"    After correction good    : {eq['after_correction']['good']}/{eq['after_correction']['total']}  ({eq['after_correction']['quality_pct']}%)")
    print(f"    Records with evidence corrections: {eq['records_corrected']}")
    print(f"\n  Final-status distribution:")
    for s, c in ha["final_status_distribution"].items():
        print(f"    {s:30s}: {c}")

    print("\n" + "=" * 60)
    print("CROSS-LAYER: DETERMINISTIC ERROR-DETECTION RATE")
    print("=" * 60)
    det = detection
    print(f"  Human value-error apps     : {det['human_value_error_apps']}")
    print(f"  Detected by deterministic  : {det['detected_by_deterministic_verifier']}")
    print(f"  Missed by deterministic    : {det['missed_by_deterministic_verifier']}")
    print(
        f"  Deterministic error-detection rate: {det['deterministic_error_detection_rate_pct']}%  (NOT accuracy)"
    )


if __name__ == "__main__":
    main()
