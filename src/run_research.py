import json
from pathlib import Path

from researcher import (
    build_research_agent,
    research_app,
)

from quality import check_evidence_coverage
from rate_limiter import RateLimiter


APPS_FILE = Path("data/apps.json")
RESULTS_DIR = Path("data/results")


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

    rate_limiter = RateLimiter(
        max_rpm=8,
        max_tpm=175_000,
        max_rpd=450,
    )

    client, chat = build_research_agent()

    print(
        f"\nLoaded {len(apps)} apps for calibration.\n"
    )

    for index, app in enumerate(apps[3:4], start=1):
        print(
            f"\n{'=' * 60}\n"
            f"[{index}/{len(apps)}] RESEARCHING {app['app']}\n"
            f"{'=' * 60}\n"
        )

        print(
            "\nRate limiter status:"
        )

        print(
            json.dumps(
                rate_limiter.status(),
                indent=2,
            )
        )

        rate_limiter.wait_until_safe(
            estimated_input_tokens=15_000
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

            print(
                "\nUpdated rate limiter:"
            )

            print(
                json.dumps(
                    rate_limiter.status(),
                    indent=2,
                )
            )

            quality = check_evidence_coverage(record)

            print("\nQUALITY:")
            print(
                json.dumps(
                    quality,
                    indent=2,
                )
            )

            output_file = (
                RESULTS_DIR
                / (
                    app["app"]
                    .lower()
                    .replace(" ", "_")
                    + "_first_pass.json"
                )
            )

            output_file.write_text(
                record.model_dump_json(
                    indent=2
                ),
                encoding="utf-8",
            )

            print(
                f"\nSaved: {output_file}"
            )

        except Exception as exc:
            error_text = str(exc)

            if "429" in error_text or "RESOURCE_EXHAUSTED" in error_text:
                print(
                    f"\nRate limit hit while researching "
                    f"{app['app']}."
                )

                print(
                    "Waiting 60 seconds before retrying..."
                )

                import time
                time.sleep(60)

                # Retry this same app once.
                try:
                    print(
                        f"\nRetrying {app['app']}..."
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

                    quality = check_evidence_coverage(
                        record
                    )

                    output_file = (
                        RESULTS_DIR
                        / (
                            app["app"]
                            .lower()
                            .replace(" ", "_")
                            + "_first_pass.json"
                        )
                    )

                    output_file.write_text(
                        record.model_dump_json(
                            indent=2
                        ),
                        encoding="utf-8",
                    )

                    print(
                        f"\nRetry succeeded: {app['app']}"
                    )

                except Exception as retry_exc:
                    print(
                        f"\nRetry failed for "
                        f"{app['app']}: {retry_exc}"
                    )

                    error_file = (
                        RESULTS_DIR
                        / (
                            app["app"]
                            .lower()
                            .replace(" ", "_")
                            + "_error.json"
                        )
                    )

                    error_file.write_text(
                        json.dumps(
                            {
                                "app": app["app"],
                                "error": str(
                                    retry_exc
                                ),
                            },
                            indent=2,
                        ),
                        encoding="utf-8",
                    )

            else:
                print(
                    f"\nERROR researching "
                    f"{app['app']}: {exc}"
                )

                error_file = (
                    RESULTS_DIR
                    / (
                        app["app"]
                        .lower()
                        .replace(" ", "_")
                        + "_error.json"
                    )
                )

                error_file.write_text(
                    json.dumps(
                        {
                            "app": app["app"],
                            "error": str(exc),
                            "stage": "research_or_validation"
                        },
                        indent=2,
                    ),
                    encoding="utf-8",
                )

    _ = client


if __name__ == "__main__":
    main()