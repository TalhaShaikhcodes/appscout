import os

from dotenv import load_dotenv
from composio import Composio
from composio_gemini import GeminiProvider


load_dotenv()

composio = Composio(
    api_key=os.getenv("COMPOSIO_API_KEY"),
    provider=GeminiProvider(),
)

session = composio.sessions.create(
    user_id="appscout_preload_test",
    preload={
        "tools": [
            "COMPOSIO_SEARCH_WEB",
        ],
    },
)

tools = session.tools()

print(f"Total tools returned: {len(tools)}")
print()

for tool in tools:
    print(
        "Tool:",
        getattr(tool, "__name__", "<unknown>")
    )