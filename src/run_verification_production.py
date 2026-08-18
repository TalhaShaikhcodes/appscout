"""
Production semantic verification runner.

Reads every frozen first-pass JSON from data/production_results/,
runs the semantic verifier for each app, and writes one
*_verification.json per app to the same directory.

Checkpointing
-------------
data/production_results/verification_checkpoint.json

Checkpoint states:
  completed    - verification JSON written successfully
  failed       - genuine error (not quota); error detail preserved
  rate_limited - Gemini quota/429 error; safe to resume later

DO NOT overwrite data/production_results/checkpoint.json — that
is the frozen research checkpoint.

Resume behaviour
----------------
Apps already in state "completed" are skipped.
Apps in state "rate_limited" or "failed" are retried.

Usage
-----
Run one app only:
    python src/run_verification_production.py --app HubSpot

Run all 100 (resumable):
    python src/run_verification_production.py
"""

import json
import sys
import time
from pathlib import Path

from rate_limiter import RateLimiter
from verifier import (
    QuotaError,
    build_verification_agent,
    verify_record,
)


# ----------------------------------------------------------------
# Paths — never touch the research checkpoint or first-pass files
# ----------------------------------------------------------------

RESULTS_DIR = Path("data/production_results")
APPS_FILE = Path("data/apps.json")

VERIFICATION_CHECKPOINT = (
    RESULTS_DIR / "verification_checkpoint.json"
)

# ----------------------------------------------------------------
# Pacing
# ----------------------------------------------------------------

# Seconds to wait between apps.  5s is safe given observed token
# usage of ~10-13k per app — far below the 175k TPM ceiling.
# The rate limiter handles any actual quota pressure dynamically.
INTER_APP_SLEEP = 5

# Max retry attempts when a non-quota error occurs.
MAX_RETRIES = 2

# Back-off seconds between retries.
RETRY_BACKOFF = 30

# ----------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------


def safe_filename(app_name: str) -> str:
    return (
        app_name
        .lower()
        .replace(" ", "_")
        .replace("/", "_")
        .replace(".", "_")
    )


def load_checkpoint() -> dict:
    if VERIFICATION_CHECKPOINT.exists():
        return json.loads(
            VERIFICATION_CHECKPOINT.read_text(encoding="utf-8")
        )
    return {}


def save_checkpoint(checkpoint: dict) -> None:
    VERIFICATION_CHECKPOINT.write_text(
        json.dumps(checkpoint, indent=2),
        encoding="utf-8",
    )


def load_apps() -> list[dict]:
    return json.loads(
        APPS_FILE.read_text(encoding="utf-8")
    )


# ----------------------------------------------------------------
# Single-app verification with retry
# ----------------------------------------------------------------


def verify_one_app(
    app_name: str,
    record: dict,
    rate_limiter: RateLimiter,
) -> tuple[str, dict]:
    """
    Returns (state, detail) where state is one of:
        completed, failed, rate_limited
    and detail carries the result or error info.
    """
    for attempt in range(1, MAX_RETRIES + 1):

        # Estimate tokens for rate limiter (~8k is a safe estimate
        # per verification; actual usage varies by app complexity).
        estimated_tokens = 8_000

        rate_limiter.wait_until_safe(
            estimated_input_tokens=estimated_tokens
        )

        print(
            f"  Attempt {attempt}/{MAX_RETRIES} ..."
        )

        try:
            # Fresh session per app — no context bleed.
            client, chat = build_verification_agent()

            result, input_tokens = verify_record(
                chat=chat,
                record=record,
            )

            rate_limiter.record_request(
                input_tokens=input_tokens
            )

            print(
                f"  Tokens used: {input_tokens:,} | "
                f"Rate limiter: {rate_limiter.status()}"
            )

            return (
                "completed",
                {
                    "result": json.loads(
                        result.model_dump_json()
                    ),
                    "input_tokens": input_tokens,
                },
            )

        except QuotaError as exc:
            print(
                f"  QUOTA ERROR on attempt {attempt}: {exc}"
            )
            # Do not retry quota errors — the quota applies to the
            # whole minute/day, not just this request.
            return (
                "rate_limited",
                {"error": str(exc)},
            )

        except Exception as exc:
            print(
                f"  ERROR on attempt {attempt}: {exc}"
            )

            if attempt < MAX_RETRIES:
                print(
                    f"  Retrying in {RETRY_BACKOFF}s..."
                )
                time.sleep(RETRY_BACKOFF)
            else:
                return (
                    "failed",
                    {"error": str(exc)},
                )

    # Should not reach here.
    return ("failed", {"error": "Unknown failure"})


# ----------------------------------------------------------------
# Main
# ----------------------------------------------------------------


def main():

    # Support --app <Name> for single-app testing.
    single_app: str | None = None

    if "--app" in sys.argv:
        idx = sys.argv.index("--app")

        if idx + 1 < len(sys.argv):
            single_app = sys.argv[idx + 1]

    apps = load_apps()
    checkpoint = load_checkpoint()
    rate_limiter = RateLimiter()

    if single_app:
        apps = [a for a in apps if a["app"] == single_app]

        if not apps:
            print(f"App not found: {single_app}")
            sys.exit(1)

        print(f"\nSingle-app mode: {single_app}\n")

    summary = {
        "total": len(apps),
        "completed": 0,
        "skipped": 0,
        "failed": 0,
        "rate_limited": 0,
    }

    for index, app in enumerate(apps, start=1):

        app_name = app["app"]
        slug = safe_filename(app_name)

        first_pass_path = (
            RESULTS_DIR / f"{slug}_first_pass.json"
        )

        verification_path = (
            RESULTS_DIR / f"{slug}_verification.json"
        )

        print(
            f"\n[{index}/{len(apps)}] {app_name}"
        )

        # Skip already-completed apps.
        if checkpoint.get(app_name) == "completed":
            print("  Already completed — skipping.")
            summary["skipped"] += 1
            continue

        # Skip if first-pass file is missing.
        if not first_pass_path.exists():
            print(
                f"  Missing first-pass file: {first_pass_path}"
            )
            checkpoint[app_name] = "failed"
            save_checkpoint(checkpoint)
            summary["failed"] += 1
            continue

        record = json.loads(
            first_pass_path.read_text(encoding="utf-8")
        )

        state, detail = verify_one_app(
            app_name=app_name,
            record=record,
            rate_limiter=rate_limiter,
        )

        checkpoint[app_name] = state
        save_checkpoint(checkpoint)

        if state == "completed":
            # Write verification JSON — never touch first_pass.
            result_data = detail["result"]

            verification_path.write_text(
                json.dumps(result_data, indent=2),
                encoding="utf-8",
            )

            print(
                f"  Saved: {verification_path}"
            )

            summary["completed"] += 1

        elif state == "rate_limited":
            print(
                "  Rate limited — saved to checkpoint for resume."
            )
            summary["rate_limited"] += 1

            # Stop processing further apps when quota is hit.
            # Resuming later will retry this and remaining apps.
            print(
                "\nQuota hit — stopping. "
                "Re-run the script to resume."
            )
            break

        else:  # failed
            print(
                f"  Failed: {detail.get('error', 'unknown')}"
            )
            summary["failed"] += 1

        # Inter-app pacing (skip after last app or quota stop).
        if index < len(apps):
            print(
                f"  Waiting {INTER_APP_SLEEP}s before next app..."
            )
            time.sleep(INTER_APP_SLEEP)

    # ----------------------------------------------------------------
    # Summary
    # ----------------------------------------------------------------

    print("\n========== VERIFICATION SUMMARY ==========\n")
    print(json.dumps(summary, indent=2))

    completed_total = sum(
        1
        for v in checkpoint.values()
        if v == "completed"
    )
    rate_limited_total = sum(
        1
        for v in checkpoint.values()
        if v == "rate_limited"
    )
    failed_total = sum(
        1
        for v in checkpoint.values()
        if v == "failed"
    )

    print(
        f"\nCheckpoint totals across all 100 apps:"
    )
    print(f"  completed:    {completed_total}")
    print(f"  rate_limited: {rate_limited_total}")
    print(f"  failed:       {failed_total}")
    print(
        f"\nCheckpoint saved: {VERIFICATION_CHECKPOINT}"
    )


if __name__ == "__main__":
    main()
