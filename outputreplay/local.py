"""One fixed local API; no redirects, providers, credentials, or tools."""

from __future__ import annotations

import json
from contextlib import closing
from dataclasses import dataclass
from http.client import HTTPConnection, HTTPException
from typing import Any

from .cases import MAX_BYTES, Case, InputError, decode_json


@dataclass(frozen=True)
class Completion:
    status: str
    content: str | None = None
    http_status: int | None = None


def read_completion(document: Any) -> Completion:
    if not isinstance(document, dict):
        return Completion("protocol_error")
    choices = document.get("choices")
    if not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict):
        return Completion("protocol_error")
    choice = choices[0]
    reason = choice.get("finish_reason")
    if reason == "length":
        return Completion("truncated")
    message = choice.get("message")
    if not isinstance(message, dict):
        return Completion("protocol_error")
    if reason == "content_filter" or (isinstance(message.get("refusal"), str) and message["refusal"].strip()):
        return Completion("refused")
    if reason != "stop" or not isinstance(message.get("content"), str):
        return Completion("protocol_error")
    return Completion("completed", content=message["content"])


def request_completion(port: int, model: str, case: Case, *, max_tokens: int, timeout: int) -> Completion:
    body = {
        "model": model,
        "messages": [{"role": "user", "content": case.prompt}],
        "stream": False,
        "temperature": 0,
        "max_tokens": max_tokens,
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": case.case_id, "strict": True, "schema": case.schema},
        },
    }
    headers = {"Content-Type": "application/json", "Accept": "application/json", "Connection": "close"}
    try:
        with closing(HTTPConnection("127.0.0.1", port, timeout=timeout)) as local:
            local.request("POST", "/v1/chat/completions", body=json.dumps(body).encode("utf-8"), headers=headers)
            with local.getresponse() as response:
                if response.status != 200:
                    return Completion("http_error", http_status=response.status)
                data = response.read(MAX_BYTES + 1)
                if len(data) > MAX_BYTES:
                    return Completion("protocol_error")
    except TimeoutError:
        return Completion("timeout")
    except (OSError, HTTPException):
        return Completion("transport_error")
    try:
        return read_completion(decode_json(data))
    except InputError:
        return Completion("protocol_error")
