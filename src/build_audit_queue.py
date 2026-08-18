import json
import random
from pathlib import Path


RESULTS_DIR = Path("data/production_results")
APPS_FILE = Path("data/apps.json")
DETERMINISTIC_FILE = (
    RESULTS_DIR / "deterministic_production.json"
)
OUTPUT_FILE = Path(
    "data/human_audit_queue.json"
)


HARD_FAILURE_COUNT = 6
REPRESENTATIVE_COUNT = 15

RANDOM_SEED = 42


def safe_filename(app_name: str) -> str:
    return (
        app_name.lower()
        .replace(" ", "_")
        .replace("/", "_")
        .replace(".", "_")
    )


def load_json(path: Path):
    return json.loads(
        path.read_text(
            encoding="utf-8"
        )
    )


def main():
    apps = load_json(APPS_FILE)
    deterministic = load_json(
        DETERMINISTIC_FILE
    )

    app_meta = {
        app["app"]: app
        for app in apps
    }

    results = deterministic["results"]

    hard_failures = [
        result
        for result in results
        if not result["passes"]
    ]

    warnings_only = [
        result
        for result in results
        if result["passes"]
        and (
            result.get("warnings")
            or result.get("missing_evidence_topics")
        )
    ]

    clean = [
        result
        for result in results
        if result["passes"]
        and not result.get("warnings")
        and not result.get(
            "missing_evidence_topics"
        )
    ]

    # --------------------------------------------
    # Stratified representative sample
    # --------------------------------------------

    random.seed(RANDOM_SEED)

    selected = []
    selected_names = set()

    # Prefer roughly balanced representation:
    # some warning-heavy records and some clean records.
    candidate_pool = (
        warnings_only
        + clean
    )

    # Group candidates by category.
    by_category = {}

    for result in candidate_pool:
        app_name = result["app"]

        category = app_meta.get(
            app_name,
            {},
        ).get(
            "category",
            "Unknown",
        )

        by_category.setdefault(
            category,
            [],
        ).append(
            result
        )

    categories = list(
        by_category.keys()
    )

    # First pass: one from each category.
    random.shuffle(
        categories
    )

    for category in categories:
        if len(selected) >= REPRESENTATIVE_COUNT:
            break

        candidates = by_category[
            category
        ]

        random.shuffle(
            candidates
        )

        for candidate in candidates:
            name = candidate["app"]

            if name not in selected_names:
                selected.append(
                    candidate
                )
                selected_names.add(
                    name
                )
                break

    # Fill remaining slots randomly but deterministically.
    remaining = [
        result
        for result in candidate_pool
        if result["app"]
        not in selected_names
    ]

    random.shuffle(
        remaining
    )

    for candidate in remaining:
        if len(selected) >= REPRESENTATIVE_COUNT:
            break

        selected.append(
            candidate
        )
        selected_names.add(
            candidate["app"]
        )

    # --------------------------------------------
    # Final queue
    # --------------------------------------------

    hard_failure_queue = []

    for result in hard_failures:
        hard_failure_queue.append(
            {
                "priority": "HIGH",
                "reason": "deterministic_hard_failure",
                "app": result["app"],
                "category": app_meta.get(
                    result["app"],
                    {},
                ).get(
                    "category"
                ),
                "errors": result.get(
                    "errors",
                    [],
                ),
                "warnings": result.get(
                    "warnings",
                    [],
                ),
                "missing_evidence_topics": result.get(
                    "missing_evidence_topics",
                    [],
                ),
            }
        )

    representative_queue = []

    for result in selected:
        representative_queue.append(
            {
                "priority": "NORMAL",
                "reason": (
                    "representative_production_sample"
                ),
                "app": result["app"],
                "category": app_meta.get(
                    result["app"],
                    {},
                ).get(
                    "category"
                ),
                "errors": result.get(
                    "errors",
                    [],
                ),
                "warnings": result.get(
                    "warnings",
                    [],
                ),
                "missing_evidence_topics": result.get(
                    "missing_evidence_topics",
                    [],
                ),
            }
        )

    queue = (
        hard_failure_queue
        + representative_queue
    )

    output = {
        "method": {
            "hard_failures_included": True,
            "representative_sample_size": REPRESENTATIVE_COUNT,
            "random_seed": RANDOM_SEED,
            "stratified_by_category": True,
        },
        "summary": {
            "total_apps": len(apps),
            "hard_failures": len(
                hard_failures
            ),
            "warning_only": len(
                warnings_only
            ),
            "clean": len(
                clean
            ),
            "audit_queue_size": len(
                queue
            ),
        },
        "queue": queue,
    }

    OUTPUT_FILE.write_text(
        json.dumps(
            output,
            indent=2,
        ),
        encoding="utf-8",
    )

    print(
        json.dumps(
            output,
            indent=2,
        )
    )

    print(
        f"\nSaved: {OUTPUT_FILE}"
    )


if __name__ == "__main__":
    main()