import json
import sys
from pathlib import Path

from deterministic_verifier import (
    run_deterministic_checks,
)


RESULTS_DIR = Path("data/results")


APPS = [
    "HubSpot",
    "Twenty",
    "Slack",
    "Shopify",
    "Stripe",
]


def main():

    check_urls = "--no-url-checks" not in sys.argv

    if not check_urls:
        print(
            "URL checks disabled — structural checks only."
        )

    results = []

    for app in APPS:
        filename = (
            app.lower().replace(" ", "_")
            + "_first_pass.json"
        )

        path = RESULTS_DIR / filename

        print(
            f"\n{'=' * 60}\n"
            f"Checking {app}\n"
            f"{'=' * 60}"
        )

        if not path.exists():
            print(
                f"Missing file: {path}"
            )
            continue

        record = json.loads(
            path.read_text(
                encoding="utf-8"
            )
        )

        result = run_deterministic_checks(
            record,
            check_urls=check_urls,
        )

        results.append(result)

        print(
            json.dumps(
                result,
                indent=2,
            )
        )

    output = (
        RESULTS_DIR
        / "deterministic_calibration.json"
    )

    output.write_text(
        json.dumps(
            results,
            indent=2,
        ),
        encoding="utf-8",
    )

    print(
        f"\nSaved: {output}"
    )


if __name__ == "__main__":
    main()