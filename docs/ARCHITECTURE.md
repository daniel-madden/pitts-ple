# Architecture
The evaluator starts serve.py in its own container. Google taskbridge handles the websocket session, cancellation and authorized task tools. A single OpenAI-compatible loop uses injected credentials. No Lab imports. Lab is a separate local FastAPI process with SQLite and static browser assets.
