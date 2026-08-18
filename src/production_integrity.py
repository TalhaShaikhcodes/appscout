import json
from pathlib import Path


RESULTS_DIR = Path("data/production_results")
APPS_FILE = Path("data/apps.json")
CHECKPOINT_FILE = RESULTS_DIR / "checkpoint.json"


def load_json(path: Path):
    return json.loads(
        path.read_text(
            encoding="utf-8"
        )
    )


def safe_filename(app_name: str) -> str:
    return (
        app_name
        .lower()
        .replace(" ", "_")
        .replace("/", "_")
        .replace(".", "_")
    )


def app_to_filename(app_name: str) -> str:
    return (
        safe_filename(app_name)
        + "_first_pass.json"
    )


def main():
    apps = load_json(APPS_FILE)
    checkpoint = load_json(
        CHECKPOINT_FILE
    )

    expected_apps = {
        app["app"]
        for app in apps
    }

    # Map normalized production filenames back to
    # the canonical display names from apps.json.
    filename_to_app = {
        app_to_filename(app["app"]): app["app"]
        for app in apps
    }

    production_files = list(
        RESULTS_DIR.glob(
            "*_first_pass.json"
        )
    )

    production_apps = set()

    for path in production_files:
        app_name = filename_to_app.get(
            path.name
        )

        if app_name:
            production_apps.add(
                app_name
            )

    completed = set(
        checkpoint.get(
            "completed",
            []
        )
    )

    failed = set(
        checkpoint.get(
            "failed",
            []
        )
    )

    rate_limited = set(
        checkpoint.get(
            "rate_limited",
            []
        )
    )

    needs_review = set(
        checkpoint.get(
            "needs_review",
            []
        )
    )

    missing_records = (
        expected_apps
        - production_apps
    )

    completed_without_record = (
        completed
        - production_apps
    )

    record_without_completed = (
        production_apps
        - completed
    )

    # Files that don't correspond to an app in apps.json.
    unexpected_files = [
        path.name
        for path in production_files
        if path.name
        not in filename_to_app
    ]

    report = {
        "expected_apps": len(
            expected_apps
        ),
        "first_pass_records": len(
            production_apps
        ),
        "checkpoint_completed": len(
            completed
        ),
        "failed": len(
            failed
        ),
        "rate_limited": len(
            rate_limited
        ),
        "needs_review": len(
            needs_review
        ),
        "missing_first_pass_records": sorted(
            missing_records
        ),
        "unexpected_first_pass_files": sorted(
            unexpected_files
        ),
        "completed_without_record": sorted(
            completed_without_record
        ),
        "record_without_completed_status": sorted(
            record_without_completed
        ),
        "historical_error_files": len(
            list(
                RESULTS_DIR.glob(
                    "*_error.json"
                )
            )
        ),
    }

    output = (
        RESULTS_DIR
        / "production_integrity.json"
    )

    output.write_text(
        json.dumps(
            report,
            indent=2,
        ),
        encoding="utf-8",
    )

    print(
        json.dumps(
            report,
            indent=2,
        )
    )

    print(
        f"\nSaved: {output}"
    )


if __name__ == "__main__":
    main()