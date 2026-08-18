import json
import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types
from composio import Composio
from composio_gemini import GeminiProvider

from schemas import ResearchRecord


PROMPT_PATH = Path("prompts/researcher.txt")


def load_research_prompt() -> str:
    return PROMPT_PATH.read_text(
        encoding="utf-8"
    )


def create_composio():
    load_dotenv()

    composio_api_key = os.getenv("COMPOSIO_API_KEY")

    if not composio_api_key:
        raise RuntimeError(
            "COMPOSIO_API_KEY was not found in .env"
        )

    return Composio(
        api_key=composio_api_key,
        provider=GeminiProvider(),
    )


def create_gemini_client():
    load_dotenv()

    google_api_key = os.getenv("GOOGLE_API_KEY")

    if not google_api_key:
        raise RuntimeError(
            "GOOGLE_API_KEY was not found in .env"
        )

    return genai.Client(
        api_key=google_api_key
    )


def create_research_chat(client, tools):
    config = types.GenerateContentConfig(
        tools=tools
    )

    return client.chats.create(
        model="gemini-3.5-flash-lite",
        config=config,
    )

def normalize_research_data(data: dict) -> dict:
    """
    Normalize harmless model vocabulary variations into
    our canonical research taxonomy.
    """

    # -----------------------------
    # Authentication normalization
    # -----------------------------
    auth_aliases = {
        "bearer": "token",
        "bearer_token": "token",
        "access_token": "token",
        "static_token": "token",
        "oauth": "oauth2",
        "oauth_2": "oauth2",
        "oauth_2.0": "oauth2",
        "api-key": "api_key",
        "apikey": "api_key",
    }

    auth_methods = data.get("auth_methods", [])

    normalized_auth = []

    for method in auth_methods:
        normalized = auth_aliases.get(
            method,
            method,
        )

        if normalized not in normalized_auth:
            normalized_auth.append(normalized)

    data["auth_methods"] = normalized_auth

    # -----------------------------
    # API type normalization
    # -----------------------------
    api = data.get("api", {})

    api_aliases = {
        "Rest": "REST",
        "rest": "REST",
        "Graphql": "GraphQL",
        "graphql": "GraphQL",
        "rest_api": "REST",
        "graphql_api": "GraphQL",
    }

    api_types = api.get("types", [])

    normalized_api_types = []

    for api_type in api_types:
        # Handle composite labels such as REST+GraphQL.
        if api_type == "REST+GraphQL":
            parts = ["REST", "GraphQL"]
        else:
            parts = [
                api_aliases.get(
                    api_type,
                    api_type,
                )
            ]

        for part in parts:
            if part not in normalized_api_types:
                normalized_api_types.append(part)

    api["types"] = normalized_api_types

    data["api"] = api

    return data

def research_app(
    chat,
    app_name: str,
    category: str,
    website: str,
) -> tuple[ResearchRecord, int]:

    schema = ResearchRecord.model_json_schema()

    prompt = f"""
{load_research_prompt()}

==================================================
APPLICATION TO RESEARCH
==================================================

Name:
{app_name}

Category:
{category}

Website:
{website}

==================================================
OUTPUT SCHEMA
==================================================

Return ONLY valid JSON matching this schema:

{json.dumps(schema, indent=2)}
"""

    response = chat.send_message(prompt)

    usage = getattr(response, "usage_metadata", None)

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
        f"Gemini input tokens for {app_name}: "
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
        print("\n========== INVALID JSON ==========")
        print(raw)

        raise ValueError(
            f"Gemini returned invalid JSON for {app_name}"
        ) from exc

    raw_data = data.copy()
    
    try:
        data = normalize_research_data(data)

        record = ResearchRecord.model_validate(data)
    except Exception as exc:
        print(
            "\n========== INVALID RESEARCH RECORD =========="
        )
        print(
            json.dumps(
                data,
                indent=2,
            )
        )

        raise ValueError(
            f"Research record validation failed for {app_name}"
        ) from exc

    return record, input_tokens

def build_research_agent():
    composio = create_composio()

    session = composio.sessions.create(
        user_id="appscout_researcher",
        preload={
            "tools": [
                "COMPOSIO_SEARCH_WEB",
            ],
        },
    )

    tools = session.tools()

    print(
        f"Composio session created: "
        f"{session.session_id}"
    )

    print(
        f"Loaded {len(tools)} Composio meta-tools."
    )

    client = create_gemini_client()

    chat = create_research_chat(
        client,
        tools,
    )

    return client, chat