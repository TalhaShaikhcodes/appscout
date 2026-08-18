import json
from pathlib import Path

QUEUE_FILE = Path("data/human_audit_queue.json")
RESULTS_DIR = Path("data/production_results")
OUTPUT_FILE = Path("data/human_audit_batch.json")


def safe_filename(app_name: str) -> str:
    return (
        app_name.lower()
        .replace(" ", "_")
        .replace("/", "_")
        .replace(".", "_")
    )


def main():
    queue = json.loads(
        QUEUE_FILE.read_text(
            encoding="utf-8"
        )
    )

    normal_apps = [
        item["app"]
        for item in queue["queue"]
        if item["priority"] == "NORMAL"
    ]

    records = []

    for app_name in normal_apps:
        path = (
            RESULTS_DIR
            / (
                safe_filename(app_name)
                + "_first_pass.json"
            )
        )

        if not path.exists():
            print(
                f"Missing: {app_name}"
            )
            continue

        record = json.loads(
            path.read_text(
                encoding="utf-8"
            )
        )

        records.append(
            {
                "app": app_name,
                "production_record": record,
            }
        )

    OUTPUT_FILE.write_text(
        json.dumps(
            records,
            indent=2,
        ),
        encoding="utf-8",
    )

    print(
        f"Prepared {len(records)} audit records."
    )

    print(
        f"Saved: {OUTPUT_FILE}"
    )


if __name__ == "__main__":
    main()