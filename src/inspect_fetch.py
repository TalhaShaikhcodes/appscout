import os
import json

from dotenv import load_dotenv
from composio import Composio
from composio_gemini import GeminiProvider


load_dotenv()

composio = Composio(
    api_key=os.getenv("COMPOSIO_API_KEY"),
    provider=GeminiProvider(),
)

tool_schema = composio.tools.get_raw_composio_tool_by_slug(
    "COMPOSIO_SEARCH_FETCH_URL_CONTENT"
)

print(
    json.dumps(
        {
            "name": tool_schema.name,
            "description": tool_schema.description,
            "input_parameters": tool_schema.input_parameters,
            "output_parameters": tool_schema.output_parameters,
        },
        indent=2,
        default=str,
    )
)