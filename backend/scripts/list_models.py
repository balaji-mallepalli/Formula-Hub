"""List the Gemini models your API key can use (to pick CHAT_MODEL / EMBED_MODEL).

    .venv\\Scripts\\python.exe -m scripts.list_models
"""

import truststore

truststore.inject_into_ssl()

from app import llm  # noqa: E402

for m in llm.client().models.list():
    actions = ",".join(m.supported_actions or [])
    if "generateContent" in actions or "embedContent" in actions:
        print(f"{m.name:45} {actions}")
