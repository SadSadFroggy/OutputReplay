"""Read small, trusted, self-contained JSON Schema fixtures."""

from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError

MAX_BYTES = 192 * 1024
MAX_CASES = 20
CASE_ID = re.compile(r"[A-Za-z0-9_-]{1,48}")
DIALECT = "https://json-schema.org/draft/2020-12/schema"
# This starter deliberately omits references, regular expressions, and format validation.
KEYWORDS = frozenset({
    "$schema", "type", "title", "description", "default", "examples", "properties",
    "required", "additionalProperties", "minProperties", "maxProperties", "items",
    "minItems", "maxItems", "uniqueItems", "minLength", "maxLength", "minimum",
    "maximum", "exclusiveMinimum", "exclusiveMaximum", "enum", "const", "allOf",
    "anyOf", "oneOf", "not",
})


class InputError(ValueError):
    """The selected input cannot be used."""


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def _reject_constant(_: str) -> None:
    raise ValueError("not a JSON number")


def _finite_float(literal: str) -> float:
    value = float(literal)
    if not math.isfinite(value):
        raise ValueError("number outside the supported range")
    return value


def decode_json(text: str | bytes) -> Any:
    """Parse one JSON value, without extracting fences or accepting duplicate keys."""
    try:
        if isinstance(text, bytes):
            text = text.decode("utf-8")
        if len(text) > MAX_BYTES:
            raise ValueError("text too large")
        return json.loads(text, object_pairs_hook=_unique_object,
                          parse_constant=_reject_constant, parse_float=_finite_float)
    except (ValueError, RecursionError):
        raise InputError("expected one UTF-8 JSON value with unique keys and finite numbers") from None


def read_json(path: Path) -> Any:
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise InputError(f"input file exceeds {MAX_BYTES // 1024} KiB")
    return decode_json(raw.removeprefix(b"\xef\xbb\xbf"))


@dataclass(frozen=True)
class Case:
    case_id: str
    prompt: str
    schema: dict[str, Any]
    expected: Any


@dataclass(frozen=True)
class Suite:
    cases: tuple[Case, ...]
    digest: str


def _check_keywords(schema: dict[str, Any] | bool, level: int = 0) -> None:
    if level > 12:
        raise InputError("schema nesting exceeds 12 levels")
    if isinstance(schema, bool):
        return
    if schema.keys() - KEYWORDS:
        raise InputError("schema uses a keyword outside this prototype's supported subset")
    if "$schema" in schema and (level or schema["$schema"] != DIALECT):
        raise InputError("only the root may declare the Draft 2020-12 dialect")
    children = list(schema.get("properties", {}).values())
    children += [schema[key] for key in ("items", "additionalProperties", "not") if key in schema]
    for key in ("allOf", "anyOf", "oneOf"):
        children.extend(schema.get(key, ()))
    for child in children:
        _check_keywords(child, level + 1)


def load_suite(document: Any) -> Suite:
    if not isinstance(document, dict) or set(document) != {"cases"}:
        raise InputError('suite must be an object with a single "cases" array')
    rows = document["cases"]
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_CASES:
        raise InputError(f"a suite needs 1 to {MAX_CASES} cases")
    cases, used = [], set()
    for n, row in enumerate(rows, start=1):
        try:
            if not isinstance(row, dict) or set(row) != {"id", "prompt", "schema", "expected"}:
                raise InputError("provide exactly id, prompt, schema and expected")
            case_id, prompt, schema, expected = (row[k] for k in ("id", "prompt", "schema", "expected"))
            if not isinstance(case_id, str) or not CASE_ID.fullmatch(case_id) or case_id in used:
                raise InputError("id must be unique: 1 to 48 letters, digits, underscores or hyphens")
            if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 8000:
                raise InputError("prompt must be nonempty and at most 8,000 characters")
            if not isinstance(schema, dict) or schema.get("type") != "object":
                raise InputError('schema must describe an object with "type": "object"')
            Draft202012Validator.check_schema(schema)
            _check_keywords(schema)
            if not Draft202012Validator(schema).is_valid(expected):
                raise InputError("expected answer does not satisfy the schema")
        except SchemaError:
            raise InputError(f"case {n}: invalid Draft 2020-12 schema") from None
        except RecursionError:
            raise InputError(f"case {n}: schema or answer is nested too deeply") from None
        except InputError as exc:
            raise InputError(f"case {n}: {exc}") from None
        cases.append(Case(case_id, prompt, schema, expected))
        used.add(case_id)
    # Ignore file whitespace, but retain property order; some decoders use it.
    encoded = json.dumps(document, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")
    return Suite(tuple(cases), hashlib.sha256(encoded).hexdigest())


def equal_json(actual: Any, expected: Any) -> bool:
    """Object keys may reorder; arrays are ordered, and booleans are not numbers."""
    if isinstance(actual, bool) or isinstance(expected, bool):
        return type(actual) is type(expected) and actual == expected
    if isinstance(actual, dict) and isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(equal_json(actual[key], expected[key]) for key in actual)
    if isinstance(actual, list) and isinstance(expected, list):
        return len(actual) == len(expected) and all(equal_json(a, b) for a, b in zip(actual, expected))
    return actual == expected
