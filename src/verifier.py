import json
import os
import time
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types

from composio import Composio, SESSION_PRESET_DIRECT_TOOLS
from composio_gemini import GeminiProvider

from verification_schema import VerificationResult


PROMPT_PATH = Path("prompts/verifier.txt")

# Gemini HTTP status codes that signal quota exhaustion.
QUOTA_STATUS_CODES = {429}

# Exception message substrings that indicate quota/rate-limit.
QUOTA_PHRASES = (
    "429",
    "quota",
    "rate limit",
    "resource exhausted",
    "rateLimitExceeded",
    "RESOURCE_EXHAUSTED",
)


class QuotaError(Exception):
    """Raised when Gemini returns a quota / rate-limit error."""
    pass


def load_verifier_prompt() -> str:
    return PROMPT_PATH.read_text(
        encoding="utf-8"
    )


def create_composio():
    load_dotenv()

    api_key = os.getenv("COMPOSIO_API_KEY")

    if not api_key:
        raise RuntimeError(
            "COMPOSIO_API_KEY was not found in .env"
        )

    return Composio(
        api_key=api_key,
        provider=GeminiProvider(),
    )


def create_gemini_client():
    load_dotenv()

    api_key = os.getenv("GOOGLE_API_KEY")

    if not api_key:
        raise RuntimeError(
            "GOOGLE_API_KEY was not found in .env"
        )

    return genai.Client(
        api_key=api_key
    )


def build_verification_agent():
    """
    Build a fresh Composio session and Gemini chat for ONE app.
    Call this once per app — do not reuse across apps.
    """
    composio = create_composio()

    session = composio.sessions.create(
        user_id="appscout_verifier",
        preload={
            "tools": [
                "COMPOSIO_SEARCH_WEB",
                "COMPOSIO_SEARCH_FETCH_URL_CONTENT",
            ],
        },
        session_preset=SESSION_PRESET_DIRECT_TOOLS,
    )

    tools = session.tools()

    print(
        f"Verification session created: "
        f"{session.session_id}"
    )

    print(
        f"Loaded {len(tools)} Composio tools "
        f"(direct-tools preset)."
    )

    client = create_gemini_client()

    config = types.GenerateContentConfig(
        tools=tools
    )

    chat = client.chats.create(
        model="gemini-3.5-flash-lite",
        config=config,
    )

    return client, chat


def _is_quota_error(exc: Exception) -> bool:
    """Return True if the exception looks like a Gemini quota/rate error."""
    msg = str(exc)
    return any(phrase in msg for phrase in QUOTA_PHRASES)


def verify_record(
    chat,
    record: dict,
) -> tuple[VerificationResult, int]:
    """
    Run semantic verification for one app record.

    Raises:
        QuotaError: when Gemini signals quota/rate exhaustion.
        ValueError: when the model returns unparseable JSON.
        Exception:  for any other unexpected error.
    """
    schema = VerificationResult.model_json_schema()

    prompt = f"""
{load_verifier_prompt()}

==================================================
RESEARCH RECORD TO VERIFY
==================================================

{json.dumps(record, indent=2)}

==================================================
OUTPUT SCHEMA
==================================================

Return ONLY valid JSON matching this schema:

{json.dumps(schema, indent=2)}
"""

    try:
        response = chat.send_message(prompt)
    except Exception as exc:
        if _is_quota_error(exc):
            raise QuotaError(str(exc)) from exc
        raise

    usage = getattr(
        response,
        "usage_metadata",
        None,
    )

    input_tokens = 0

    if usage is not None:
        input_tokens = (
            getattr(
                usage,
                "prompt_token_count",
                0,
            )
            or 0
        )

    print(
        f"Verifier input tokens: "
        f"{input_tokens:,}"
    )

    raw = response.text.strip()

    if raw.startswith("```"):
        lines = raw.splitlines()

        if lines and lines[0].startswith("```"):
            lines = lines[1:]

        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]

        raw = "\n".join(lines).strip()

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        print("\n========== INVALID VERIFICATION JSON ==========")
        print(raw)

        raise ValueError(
            "Verifier returned invalid JSON."
        ) from exc

    result = VerificationResult.model_validate(
        data
    )

    required_fields = {
        "authentication",
        "credential_access",
        "api",
        "mcp",
        "buildability",
    }

    checked_fields = [
        check.field
        for check in result.checks
    ]

    checked_field_set = set(
        checked_fields
    )

    missing_fields = (
        required_fields
        - checked_field_set
    )

    duplicate_fields = {
        field
        for field in checked_fields
        if checked_fields.count(field) > 1
    }

    invalid_fields = (
        checked_field_set
        - required_fields
    )

    if missing_fields:
        result.issues.extend(
            [
                f"Verifier did not check required field: {field}"
                for field in sorted(missing_fields)
            ]
        )

    if duplicate_fields:
        result.issues.extend(
            [
                f"Verifier returned duplicate field: {field}"
                for field in sorted(duplicate_fields)
            ]
        )

    if invalid_fields:
        result.issues.extend(
            [
                f"Verifier returned invalid field: {field}"
                for field in sorted(invalid_fields)
            ]
        )

    if (
        missing_fields
        or duplicate_fields
        or invalid_fields
    ):
        result.overall_status = "needs_review"

    return result, input_tokens