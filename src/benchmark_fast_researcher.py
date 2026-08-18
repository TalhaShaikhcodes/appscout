import json
import time

from quality import check_evidence_coverage
from researcher import (
    build_research_agent,
    research_app,
)
from fast_researcher import (
    build_fast_research_agent,
    research_app_fast,
)


APPS = [
    {
        "app": "HubSpot",
        "category": "CRM and Sales",
        "website": "https://www.hubspot.com/",
    },
    {
        "app": "Twenty",
        "category": "CRM and Sales",
        "website": "https://twenty.com/",
    },
    {
        "app": "Shopify",
        "category": "Ecommerce",
        "website": "https://shopify.dev/",
    },
]


def main():

    print(
        "\n========== STANDARD RESEARCHER ==========\n"
    )

    standard_client, standard_chat = (
        build_research_agent()
    )

    standard_results = []

    for app in APPS:
        time.sleep(30)

        started = time.perf_counter()

        record, tokens = research_app(
            chat=standard_chat,
            app_name=app["app"],
            category=app["category"],
            website=app["website"],
        )

        elapsed = (
            time.perf_counter()
            - started
        )

        quality = check_evidence_coverage(
            record
        )

        standard_results.append(
            {
                "app": app["app"],
                "tokens": tokens,
                "seconds": round(
                    elapsed,
                    2,
                ),
                "quality_pass": quality.get(
                    "passes"
                ),
                "record": record.model_dump(),
            }
        )

    print(
        "\n========== FAST RESEARCHER ==========\n"
    )

    fast_client, fast_chat = (
        build_fast_research_agent()
    )

    fast_results = []

    for app in APPS:
        time.sleep(30)

        started = time.perf_counter()

        record, tokens = research_app_fast(
            chat=fast_chat,
            app_name=app["app"],
            category=app["category"],
            website=app["website"],
        )

        elapsed = (
            time.perf_counter()
            - started
        )

        quality = check_evidence_coverage(
            record
        )

        fast_results.append(
            {
                "app": app["app"],
                "tokens": tokens,
                "seconds": round(
                    elapsed,
                    2,
                ),
                "quality_pass": quality.get(
                    "passes"
                ),
                "record": record.model_dump(),
            }
        )

    output = {
        "standard": standard_results,
        "fast": fast_results,
    }

    with open(
        "data/fast_research_benchmark.json",
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            output,
            file,
            indent=2,
        )

    print(
        "\nSaved benchmark to "
        "data/fast_research_benchmark.json"
    )

    _ = standard_client
    _ = fast_client


if __name__ == "__main__":
    main()