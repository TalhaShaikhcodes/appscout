import json
import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types

from composio import (
    Composio,
    SESSION_PRESET_DIRECT_TOOLS,
)
from composio_gemini import GeminiProvider

from schemas import ResearchRecord


PROMPT_PATH = Path("prompts/researcher.txt")


def load_research_prompt() -> str:
    return PROMPT_PATH.read_text(
        encoding="utf-8"
    )


def create_composio():
    load_dotenv()

    api_key = os.getenv(
        "COMPOSIO_API_KEY"
    )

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

    api_key = os.getenv(
        "GOOGLE_API_KEY"
    )

    if not api_key:
        raise RuntimeError(
            "GOOGLE_API_KEY was not found in .env"
        )

    return genai.Client(
        api_key=api_key
    )


def build_fast_research_agent():
    composio = create_composio()

    session = composio.sessions.create(
        user_id="appscout_fast_researcher",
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
        f"Fast research session: "
        f"{session.session_id}"
    )

    print(
        f"Fast researcher tools: "
        f"{len(tools)}"
    )

    for tool in tools:
        print(
            "  -",
            getattr(
                tool,
                "__name__",
                "<unknown>",
            ),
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


def research_app_fast(
    chat,
    app_name: str,
    category: str,
    website: str,
) -> tuple[ResearchRecord, int]:

    schema = ResearchRecord.model_json_schema()

    prompt = f"""
{load_research_prompt()}

==================================================
FAST RESEARCH MODE
==================================================

The web-search and URL-fetch tools are already available.

Do NOT search for Composio tools.
Do NOT perform tool discovery.

The goal is to reduce redundant tool/context overhead,
NOT to reduce research quality.

==================================================
MANDATORY RESEARCH CHECKLIST
==================================================

You MUST establish evidence for all five areas:

1. authentication
2. credential_access
3. api
4. mcp
5. buildability

A result is NOT complete until all five have either:

- direct supporting evidence, or
- an explicit "unknown" / "none_found" conclusion
  supported by the search effort.

Never silently omit a field.

==================================================
RESEARCH STRATEGY
==================================================

Search 1:
Find official documentation for:
- authentication
- developer credential acquisition
- developer onboarding

Search 2:
Find official API documentation and determine:
- REST / GraphQL / other
- approximate breadth

Search 3:
Investigate MCP specifically.

For MCP you MUST search explicitly for:

"<APP> official MCP"
"<APP> developer MCP"
"<APP> Model Context Protocol"

Prefer searches restricted to the vendor's official domain.

Examples:

site:shopify.dev MCP
site:slack.com MCP
site:developers.hubspot.com MCP

Do NOT classify MCP as community merely because a
GitHub MCP repository appears in search results.

Only classify MCP as:

official
when first-party vendor evidence establishes it.

Use:

community
when only community-maintained implementations are found.

Use:

none_found
when you searched specifically for MCP and found no
credible implementation.

Use:

unknown
when evidence is genuinely insufficient.

==================================================
SOURCE QUALITY
==================================================

Prefer evidence in this order:

1. official vendor documentation
2. official vendor support/help pages
3. official vendor GitHub organization
4. official vendor package registry
5. reputable third-party documentation
6. community GitHub

Do NOT use a third-party source when first-party evidence
is reasonably available.

Do NOT treat a package registry listing alone as proof of
official MCP status when the vendor documents its own MCP
server elsewhere.

==================================================
AUTHENTICATION TAXONOMY
==================================================

Allowed normalized values:

oauth2
api_key
basic
jwt
token
other
none
unknown

"Bearer" is HTTP transport syntax, NOT a standalone
authentication method.

Examples:

OAuth 2.0 access token sent with Authorization: Bearer
=> oauth2

API key
=> api_key
For API evidence, prefer the vendor's API reference/index
rather than a generic platform overview page.

Static vendor access token
=> token

If both OAuth 2.0 and API keys are documented:
=> ["oauth2", "api_key"]

==================================================
STOP CONDITION
==================================================

You may stop researching only when:

- authentication is evidenced
- credential_access is evidenced
- API type/breadth is evidenced
- MCP status has been explicitly investigated
- buildability follows from the evidence
- every evidence URL is real and directly relevant

If one area is unresolved, perform a targeted follow-up search.

Do not compensate for missing evidence by guessing.

==================================================
OUTPUT QUALITY
==================================================

Evidence must be tied to the specific claim it supports.

For every major conclusion, prefer at least one
first-party source.

If sources conflict:
- investigate the conflict
- prefer current first-party documentation
- mention the conflict in research_notes
- do not silently choose a convenient answer

==================================================
APPLICATION
==================================================

Name:
{app_name}

Category:
{category}

Website:
{website}

==================================================
OUTPUT
==================================================

Return ONLY valid JSON matching this schema:

{json.dumps(schema, indent=2)}
"""

    response = chat.send_message(
        prompt
    )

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
        f"Fast researcher input tokens "
        f"for {app_name}: "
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
        print(
            "\n========== INVALID JSON =========="
        )
        print(raw)

        raise ValueError(
            f"Fast researcher returned invalid JSON "
            f"for {app_name}"
        ) from exc

    # Reuse the exact normalization logic from the
    # existing researcher.
    from researcher import normalize_research_data

    data = normalize_research_data(
        data
    )

    record = ResearchRecord.model_validate(
        data
    )

    quality_errors = []

    if not record.evidence:
        quality_errors.append(
            "No evidence items returned."
        )

    if not record.mcp:
        quality_errors.append(
            "MCP field missing."
        )

    if not record.api:
        quality_errors.append(
            "API field missing."
        )

    if not record.credential_access:
        quality_errors.append(
            "Credential access field missing."
        )

    if quality_errors:
        raise ValueError(
            "Fast researcher quality gate failed: "
            + " | ".join(quality_errors)
        )
    
    return record, input_tokens