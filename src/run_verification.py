import json
from pathlib import Path

from verifier import (
    build_verification_agent,
    verify_record,
)


INPUT_FILE = Path(
    "data/production_results/grain_first_pass.json"
)

OUTPUT_FILE = Path(
    "data/production_results/grain_verification.json"
)


def main():
    record = json.loads(
        INPUT_FILE.read_text(
            encoding="utf-8"
        )
    )

    client, chat = build_verification_agent()

    print(
        "\n========== VERIFYING SHOPIFY ==========\n"
    )

    result, input_tokens = verify_record(
        chat=chat,
        record=record,
    )

    OUTPUT_FILE.write_text(
        result.model_dump_json(
            indent=2
        ),
        encoding="utf-8",
    )

    print(
        "\n========== VERIFICATION RESULT ==========\n"
    )

    print(
        result.model_dump_json(
            indent=2
        )
    )

    print(
        f"\nSaved: {OUTPUT_FILE}"
    )

    _ = client
    _ = input_tokens


if __name__ == "__main__":
    main()