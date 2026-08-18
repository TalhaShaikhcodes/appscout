import json
import sys
from pathlib import Path

from deterministic_verifier import (
    run_deterministic_checks,
)


RESULTS_DIR = Path(
    "data/production_results"
)

APPS_FILE = Path(
    "data/apps.json"
)


def safe_filename(app_name: str) -> str:
    return (
        app_name
        .lower()
        .replace(" ", "_")
        .replace("/", "_")
        .replace(".", "_")
    )


def main():

    check_urls = "--no-url-checks" not in sys.argv

    if not check_urls:
        print(
            "URL checks disabled — structural checks only."
        )

    apps = json.loads(
        APPS_FILE.read_text(
            encoding="utf-8"
        )
    )

    results = []

    summary = {
        "total": len(apps),
        "passes": 0,
        "hard_failures": 0,
        "warnings_only": 0,
    }

    for index, app in enumerate(
        apps,
        start=1,
    ):

        app_name = app["app"]

        path = (
            RESULTS_DIR
            / (
                safe_filename(app_name)
                + "_first_pass.json"
            )
        )

        print(
            f"\n[{index}/{len(apps)}] "
            f"Checking {app_name}"
        )

        if not path.exists():
            print(
                "Missing first-pass file."
            )
            continue

        try:

            record = json.loads(
                path.read_text(
                    encoding="utf-8"
                )
            )

            result = run_deterministic_checks(
                record,
                check_urls=check_urls,
            )

            results.append(
                result
            )

            if result["passes"]:
                summary["passes"] += 1

                if result["warnings"]:
                    summary["warnings_only"] += 1

            else:
                summary["hard_failures"] += 1

            print(
                f"  PASS: {result['passes']}"
            )

            print(
                f"  Errors: "
                f"{len(result['errors'])}"
            )

            print(
                f"  Warnings: "
                f"{len(result['warnings'])}"
            )

        except Exception as exc:

            print(
                f"  ERROR checking "
                f"{app_name}: {exc}"
            )

            results.append(
                {
                    "app": app_name,
                    "passes": False,
                    "errors": [
                        str(exc)
                    ],
                    "warnings": [],
                    "missing_evidence_topics": [],
                    "url_checks": [],
                }
            )

            summary["hard_failures"] += 1

    output = {
        "summary": summary,
        "results": results,
    }

    output_file = (
        RESULTS_DIR
        / "deterministic_production.json"
    )

    output_file.write_text(
        json.dumps(
            output,
            indent=2,
        ),
        encoding="utf-8",
    )

    print(
        "\n========== SUMMARY ==========\n"
    )

    print(
        json.dumps(
            summary,
            indent=2,
        )
    )

    print(
        f"\nSaved: {output_file}"
    )


if __name__ == "__main__":
    main()