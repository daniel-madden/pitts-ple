"""Only an operator-attested offline server may receive fixed diagnostic prompts."""

import asyncio
import json
import os
from typing import Literal

import httpx
from fastapi import HTTPException
from pydantic import Field

from pitts.workstation import CreateBox, Record


class Probe(Record):
    protocol: Literal["ollama", "openai"]
    port: int = Field(ge=1024, le=65535)
    model: str = Field(default="", max_length=128, pattern=r"^[\w./:+-]*$")
    mode: Literal["list", "text", "json", "tool", "propose"] = "list"
    objective: str = Field(default="", max_length=512)
    tokens: int = Field(default=64, ge=16, le=256)


async def query(p: Probe):
    native = p.protocol == "ollama"
    # Fixed protocol and port pair, configured outside the browser.
    if os.getenv("PITTS_OFFLINE_SERVER") != f"{p.protocol}:{p.port}":
        raise HTTPException(403, "No matching operator-approved isolated server")
    base = f"http://127.0.0.1:{p.port}"

    async def request(path, body=None):
        async with (
            httpx.AsyncClient(
                trust_env=False, follow_redirects=False, timeout=12
            ) as client,
            client.stream(
                "POST" if body else "GET",
                base + path,
                json=body,
                headers={"Accept-Encoding": "identity"},
            ) as response,
        ):
            response.raise_for_status()
            data = bytearray()
            async for chunk in response.aiter_raw():
                data.extend(chunk)
                if len(data) > 256000:
                    raise ValueError
            return json.loads(data)

    try:
        async with asyncio.timeout(20):
            listing = await request("/api/tags" if native else "/v1/models")
            ids = [
                row["name" if native else "id"]
                for row in listing["models" if native else "data"]
            ]
            allowed = os.getenv("PITTS_OFFLINE_MODEL", "")
            ids = [x for x in ids if x and x == allowed and "cloud" not in x.lower()]
            if p.mode == "list":
                return {"models": ids}
            if p.model not in ids:
                raise HTTPException(403, "Model outside local allowlist")
            prompt = {
                "text": "Reply only with 42",
                "json": 'Return JSON only {"value":42}',
                "propose": "Return only JSON for one box. Required keys operation (create_box), width, height, depth (positive numbers), unit (m, mm, ft or in). If any dimension is missing return {}. Request: "
                + p.objective,
                "tool": "Call record with integer value 42",
            }[p.mode]
            body = {
                "model": p.model,
                "messages": [{"role": "user", "content": prompt}],
                "stream": False,
            }
            if native:
                body["options"] = {"num_predict": p.tokens}
            else:
                body["max_tokens"] = p.tokens
            if p.mode in ("json", "propose"):
                if native:
                    body["format"] = "json"
                else:
                    body["response_format"] = {"type": "json_object"}
            if p.mode == "tool":
                body["tools"] = [
                    {
                        "type": "function",
                        "function": {
                            "name": "record",
                            "description": "Record test integer",
                            "parameters": {
                                "type": "object",
                                "properties": {"value": {"type": "integer"}},
                                "required": ["value"],
                            },
                        },
                    }
                ]
            raw = await request("/api/chat" if native else "/v1/chat/completions", body)
            msg = raw["message"] if native else raw["choices"][0]["message"]
            if p.mode == "propose":
                return {"change": CreateBox.model_validate_json(msg["content"])}
            if p.mode == "tool":
                (call,) = msg["tool_calls"]
                fn = call["function"]
                args = fn["arguments"] if native else json.loads(fn["arguments"])
                ok = (
                    fn["name"] == "record"
                    and args == {"value": 42}
                    and type(args["value"]) is int
                )
            elif p.mode == "json":
                args = json.loads(msg["content"])
                ok = args == {"value": 42} and type(args["value"]) is int
            else:
                ok = msg["content"].strip() == "42"
            return {"matched": ok, "mode": p.mode, "model": p.model}
    except (
        TimeoutError,
        httpx.HTTPError,
        ValueError,
        TypeError,
        KeyError,
        IndexError,
        AttributeError,
        RecursionError,
    ):
        raise HTTPException(502, "Local model unavailable or incompatible") from None
