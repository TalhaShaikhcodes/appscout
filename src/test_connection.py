import os
import json

from dotenv import load_dotenv
from composio import Composio
from composio_gemini import GeminiProvider
from google import genai
from google.genai import types

from schemas import ResearchRecord


load_dotenv()

composio = Composio(
    api_key=os.getenv("COMPOSIO_API_KEY"),
    provider=GeminiProvider(),
)

client = genai.Client(
    api_key=os.getenv("GOOGLE_API_KEY")
)

session = composio.sessions.create(
    user_id="appscout_test_user"
)

tools = session.tools()

config = types.GenerateContentConfig(
    tools=tools
)

chat = client.chats.create(
    model="gemini-3.5-flash-lite",
    config=config,
)

schema = ResearchRecord.model_json_schema()

prompt = f"""
You are AppScout, an evidence-first integration research agent.

Research HubSpot for potential integration into an AI-agent
toolkit.

You MUST use Composio web research tools.
Do not answer from memory.

Prioritize official HubSpot developer documentation.

Research:

1. Category
2. One-line description
3. Authentication methods
4. Credential access model
5. API type
6. API breadth
7. MCP availability
8. Buildability
9. Main blocker
10. Evidence for every important claim

IMPORTANT:

- Do not invent facts.
- Do not invent URLs.
- If evidence is insufficient, use "unknown".
- Distinguish official MCP from community MCP.
- A public API does NOT automatically mean credentials are self-serve.
- Every major claim should have an evidence object with a URL.
- Prefer first-party sources.

Use ONLY these classifications.

Authentication:
oauth2
api_key
bearer_token
basic
jwt
other
none
unknown

Credential access:
self_serve_free
self_serve_trial
paid_required
admin_approval
partner_gated
contact_sales
unknown

API breadth:
narrow
medium
broad
unknown

MCP:
official
community
none_found
unknown

Buildability:
ready
ready_with_friction
blocked
unknown

Return ONLY valid JSON matching this schema:

{json.dumps(schema, indent=2)}
"""

print("\n========== RUNNING STRUCTURED HUBSPOT RESEARCH ==========\n")

response = chat.send_message(prompt)

raw = response.text

print("\n========== RAW MODEL OUTPUT ==========\n")
print(raw)

# Remove accidental markdown fences if the model adds them.
if raw.startswith("```"):
    raw = raw.strip()
    raw = raw.replace("```json", "", 1)
    raw = raw.replace("```", "", 1)
    raw = raw.strip()

try:
    data = json.loads(raw)
except json.JSONDecodeError as exc:
    print("\nModel did not return valid JSON.")
    raise exc

record = ResearchRecord.model_validate(data)

print("\n========== VALIDATED RESEARCH RECORD ==========\n")
print(record.model_dump_json(indent=2))

from pathlib import Path

output_dir = Path("data/results")
output_dir.mkdir(parents=True, exist_ok=True)

output_file = output_dir / "hubspot_first_pass.json"

output_file.write_text(
    record.model_dump_json(indent=2),
    encoding="utf-8",
)

print(f"\nSaved first-pass record to: {output_file}")