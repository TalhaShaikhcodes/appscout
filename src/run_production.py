import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

from researcher import (
    build_research_agent,
    research_app,
)

from quality import check_evidence_coverage
from rate_limiter import RateLimiter


APPS_FILE = Path("data/apps.json")

RESULTS_DIR = Path(
    "data/production_results"
)

CHECKPOINT_FILE = (
    RESULTS_DIR / "checkpoint.json"
)

# ------------------------------------------------------------
# Production pacing
# ------------------------------------------------------------
# Hard cap: 3 app starts per rolling minute.
MAX_APPS_PER_MINUTE = 3

# Minimum spacing between app starts.
MIN_SECONDS_BETWEEN_APPS = 20


def extract_retry_delay(
    error_text: str,
) -> int:
    """
    Extract Google's retry delay if available.
    Falls back to 60 seconds.
    """

    patterns = [
        r"retry in ([0-9]+(?:\.[0-9]+)?)s",
        r"retryDelay.*?([0-9]+)s",
    ]

    for pattern in patterns:
        match = re.search(
            pattern,
            error_text,
            re.IGNORECASE,
        )

        if match:
            try:
                return max(
                    10,
                    int(
                        float(
                            match.group(1)
                        )
                    ) + 5,
                )
            except ValueError:
                pass

    return 60


def is_rate_limit_error(
    error_text: str,
) -> bool:
    text = error_text.lower()

    return (
        "429" in text
        or "resource_exhausted" in text
        or "quota exceeded" in text
    )


def load_checkpoint() -> dict:
    if not CHECKPOINT_FILE.exists():
        return {
            "completed": [],
            "failed": [],
            "rate_limited": [],
            "needs_review": [],
            "last_updated": None,
        }

    return json.loads(
        CHECKPOINT_FILE.read_text(
            encoding="utf-8"
        )
    )


def save_checkpoint(
    checkpoint: dict,
):
    checkpoint["last_updated"] = (
        datetime.now(
            timezone.utc
        ).isoformat()
    )

    CHECKPOINT_FILE.write_text(
        json.dumps(
            checkpoint,
            indent=2,
        ),
        encoding="utf-8",
    )


def safe_filename(
    app_name: str,
) -> str:
    return (
        app_name
        .lower()
        .replace(" ", "_")
        .replace("/", "_")
        .replace(".", "_")
    )


class AppPacer:
    """
    Enforces:
    - max 3 app starts in any rolling 60-second window
    - at least 20 seconds between app starts
    """

    def __init__(
        self,
        max_apps_per_minute: int = 3,
        min_spacing_seconds: int = 20,
    ):
        self.max_apps_per_minute = (
            max_apps_per_minute
        )

        self.min_spacing_seconds = (
            min_spacing_seconds
        )

        self.start_times = []

    def wait_before_start(self):
        while True:
            now = time.time()

            # Remove starts older than 60 seconds.
            self.start_times = [
                timestamp
                for timestamp in self.start_times
                if now - timestamp < 60
            ]

            # Enforce minimum spacing.
            if self.start_times:
                elapsed = (
                    now
                    - self.start_times[-1]
                )

                if (
                    elapsed
                    < self.min_spacing_seconds
                ):
                    wait_seconds = (
                        self.min_spacing_seconds
                        - elapsed
                    )

                    print(
                        f"\nApp pacing: waiting "
                        f"{wait_seconds:.1f}s "
                        f"before next app..."
                    )

                    time.sleep(
                        wait_seconds
                    )

                    continue

            # Enforce rolling 60s app limit.
            if (
                len(self.start_times)
                >= self.max_apps_per_minute
            ):
                oldest = self.start_times[0]

                wait_seconds = max(
                    1,
                    60
                    - (
                        time.time()
                        - oldest
                    )
                    + 1,
                )

                print(
                    f"\nApp pacing: "
                    f"{self.max_apps_per_minute} "
                    f"apps/minute reached. "
                    f"Waiting {wait_seconds:.1f}s..."
                )

                time.sleep(
                    wait_seconds
                )

                continue

            break

        self.start_times.append(
            time.time()
        )

    def status(self) -> dict:
        now = time.time()

        self.start_times = [
            timestamp
            for timestamp in self.start_times
            if now - timestamp < 60
        ]

        return {
            "starts_last_60_seconds": len(
                self.start_times
            ),
            "max_starts_per_minute":
                self.max_apps_per_minute,
            "minimum_spacing_seconds":
                self.min_spacing_seconds,
        }


def mark_checkpoint(
    checkpoint: dict,
    completed: set,
    failed: set,
    rate_limited: set,
    needs_review: set,
):
    checkpoint["completed"] = sorted(
        completed
    )

    checkpoint["failed"] = sorted(
        failed
    )

    checkpoint["rate_limited"] = sorted(
        rate_limited
    )

    checkpoint["needs_review"] = sorted(
        needs_review
    )

    save_checkpoint(
        checkpoint
    )


def save_error(
    app_name: str,
    error_text: str,
    error_type: str,
):
    error_file = (
        RESULTS_DIR
        / (
            safe_filename(app_name)
            + "_error.json"
        )
    )

    error_file.write_text(
        json.dumps(
            {
                "app": app_name,
                "error": error_text,
                "error_type": error_type,
                "timestamp": datetime.now(
                    timezone.utc
                ).isoformat(),
            },
            indent=2,
        ),
        encoding="utf-8",
    )


def main():

    RESULTS_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    apps = json.loads(
        APPS_FILE.read_text(
            encoding="utf-8"
        )
    )

    checkpoint = load_checkpoint()

    completed = set(
        checkpoint.get(
            "completed",
            [],
        )
    )

    failed = set(
        checkpoint.get(
            "failed",
            [],
        )
    )

    rate_limited = set(
        checkpoint.get(
            "rate_limited",
            [],
        )
    )

    needs_review = set(
        checkpoint.get(
            "needs_review",
            [],
        )
    )

    # Conservative Gemini limits.
    rate_limiter = RateLimiter(
        max_rpm=6,
        max_tpm=150_000,
        max_rpd=450,
    )

    pacer = AppPacer(
        max_apps_per_minute=MAX_APPS_PER_MINUTE,
        min_spacing_seconds=MIN_SECONDS_BETWEEN_APPS,
    )

    client, chat = build_research_agent()

    print(
        f"\nProduction queue loaded: "
        f"{len(apps)} apps"
    )

    print(
        f"Already completed: "
        f"{len(completed)}"
    )

    print(
        f"Previously failed: "
        f"{len(failed)}"
    )

    print(
        f"Previously rate-limited: "
        f"{len(rate_limited)}"
    )

    print(
        f"Needs review: "
        f"{len(needs_review)}"
    )

    for index, app in enumerate(
        apps,
        start=1,
    ):

        app_name = app["app"]

        # --------------------------------------------
        # Resume behavior
        # --------------------------------------------

        if app_name in completed:
            print(
                f"\n[{index}/{len(apps)}] "
                f"Skipping completed: {app_name}"
            )
            continue

        print(
            f"\n{'=' * 70}\n"
            f"[{index}/{len(apps)}] "
            f"RESEARCHING {app_name}\n"
            f"{'=' * 70}"
        )

        # --------------------------------------------
        # Hard app pacing
        # --------------------------------------------

        pacer.wait_before_start()

        print(
            "\nApp pacing:"
        )

        print(
            json.dumps(
                pacer.status(),
                indent=2,
            )
        )

        # --------------------------------------------
        # Token/RPM safety layer
        # --------------------------------------------

        rate_limiter.wait_until_safe(
            estimated_input_tokens=15_000
        )

        print(
            "\nGemini rate limiter:"
        )

        print(
            json.dumps(
                rate_limiter.status(),
                indent=2,
            )
        )

        try:

            record, input_tokens = research_app(
                chat=chat,
                app_name=app["app"],
                category=app["category"],
                website=app["website"],
            )

            rate_limiter.record_request(
                input_tokens=input_tokens
            )

            # ----------------------------------------
            # Quality gate
            # ----------------------------------------

            quality = (
                check_evidence_coverage(
                    record
                )
            )

            print(
                "\nQUALITY CHECK:"
            )

            print(
                json.dumps(
                    quality,
                    indent=2,
                )
            )

            # ----------------------------------------
            # Save first-pass result
            # ----------------------------------------

            result_file = (
                RESULTS_DIR
                / (
                    safe_filename(app_name)
                    + "_first_pass.json"
                )
            )

            result_file.write_text(
                record.model_dump_json(
                    indent=2
                ),
                encoding="utf-8",
            )

            # ----------------------------------------
            # Completed state
            # ----------------------------------------

            completed.add(
                app_name
            )

            failed.discard(
                app_name
            )

            rate_limited.discard(
                app_name
            )

            if quality.get("passes"):
                needs_review.discard(
                    app_name
                )
            else:
                needs_review.add(
                    app_name
                )

            mark_checkpoint(
                checkpoint,
                completed,
                failed,
                rate_limited,
                needs_review,
            )

            print(
                f"\nSaved: {result_file}"
            )

            print(
                f"Progress: "
                f"{len(completed)}/{len(apps)}"
            )

        except Exception as exc:

            error_text = str(
                exc
            )

            # ----------------------------------------
            # Rate-limit error
            # ----------------------------------------

            if is_rate_limit_error(
                error_text
            ):

                rate_limited.add(
                    app_name
                )

                failed.discard(
                    app_name
                )

                mark_checkpoint(
                    checkpoint,
                    completed,
                    failed,
                    rate_limited,
                    needs_review,
                )

                save_error(
                    app_name,
                    error_text,
                    "rate_limited",
                )

                print(
                    f"\nRATE LIMITED: "
                    f"{app_name}"
                )

                print(
                    "This is NOT being "
                    "classified as needs_review."
                )

                retry_succeeded = False

                for retry_number in range(
                    1,
                    4,
                ):

                    wait_seconds = (
                        extract_retry_delay(
                            error_text
                        )
                    )

                    print(
                        f"\nWaiting "
                        f"{wait_seconds}s "
                        f"before retry "
                        f"{retry_number}/3..."
                    )

                    time.sleep(
                        wait_seconds
                    )

                    try:

                        pacer.wait_before_start()

                        rate_limiter.wait_until_safe(
                            estimated_input_tokens=15_000
                        )

                        record, input_tokens = research_app(
                            chat=chat,
                            app_name=app["app"],
                            category=app["category"],
                            website=app["website"],
                        )

                        rate_limiter.record_request(
                            input_tokens=input_tokens
                        )

                        quality = (
                            check_evidence_coverage(
                                record
                            )
                        )

                        result_file = (
                            RESULTS_DIR
                            / (
                                safe_filename(
                                    app_name
                                )
                                + "_first_pass.json"
                            )
                        )

                        result_file.write_text(
                            record.model_dump_json(
                                indent=2
                            ),
                            encoding="utf-8",
                        )

                        completed.add(
                            app_name
                        )

                        failed.discard(
                            app_name
                        )

                        rate_limited.discard(
                            app_name
                        )

                        if quality.get(
                            "passes"
                        ):
                            needs_review.discard(
                                app_name
                            )
                        else:
                            needs_review.add(
                                app_name
                            )

                        mark_checkpoint(
                            checkpoint,
                            completed,
                            failed,
                            rate_limited,
                            needs_review,
                        )

                        print(
                            f"\nRetry succeeded: "
                            f"{app_name}"
                        )

                        retry_succeeded = True
                        break

                    except Exception as retry_exc:

                        error_text = str(
                            retry_exc
                        )

                        print(
                            f"\nRetry "
                            f"{retry_number} "
                            f"failed: "
                            f"{error_text}"
                        )

                        if not is_rate_limit_error(
                            error_text
                        ):
                            break

                if retry_succeeded:
                    continue

                print(
                    f"\nLeaving {app_name} "
                    f"in rate_limited state."
                )

                continue

            # ----------------------------------------
            # Non-rate-limit failure
            # ----------------------------------------

            failed.add(
                app_name
            )

            rate_limited.discard(
                app_name
            )

            mark_checkpoint(
                checkpoint,
                completed,
                failed,
                rate_limited,
                needs_review,
            )

            save_error(
                app_name,
                error_text,
                "research_error",
            )

            print(
                f"\nFAILED: {app_name}"
            )

    print(
        "\n========== PRODUCTION RUN STATUS =========="
    )

    print(
        f"Completed: {len(completed)}"
    )

    print(
        f"Rate limited: {len(rate_limited)}"
    )

    print(
        f"Failed: {len(failed)}"
    )

    print(
        f"Needs review: {len(needs_review)}"
    )

    _ = client


if __name__ == "__main__":
    main()