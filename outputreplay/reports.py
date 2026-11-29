"""Score model outputs, save summary-only observations, and compare runs."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable
from dataclasses import asdict, dataclass
from typing import Any

from jsonschema import Draft202012Validator

from . import __version__
from .cases import CASE_ID, MAX_CASES, Case, InputError, Suite, decode_json, equal_json
from .local import Completion

REPORT_VERSION = 1
STATUS = {
    "pass": "passed", "invalid_json": "not valid JSON", "schema_mismatch": "schema mismatch",
    "wrong_value": "valid shape, wrong value", "truncated": "token limit reached", "refused": "refused",
    "http_error": "HTTP error", "protocol_error": "invalid API response", "transport_error": "connection failed",
    "timeout": "timed out",
}
UNOBSERVED = frozenset({"http_error", "protocol_error", "transport_error", "timeout"})


@dataclass(frozen=True)
class Settings:
    trials: int = 1
    max_tokens: int = 512
    timeout_seconds: int = 45
    temperature: int = 0

    def __post_init__(self) -> None:
        for name, low, high in (("trials", 1, 5), ("max_tokens", 32, 2048), ("timeout_seconds", 1, 120),
                                ("temperature", 0, 0)):
            value = getattr(self, name)
            if type(value) is not int or not low <= value <= high:
                raise InputError(f"{name} must be an integer from {low} to {high}")


def clean_text(value: Any, *, limit: int, name: str) -> str:
    if not isinstance(value, str) or not 1 <= len(value) <= limit or not value.strip():
        raise InputError(f"{name} must contain 1 to {limit} printable ASCII characters")
    if not all(" " <= char <= "~" for char in value):
        raise InputError(f"{name} must contain only printable ASCII characters")
    return value


def score(case: Case, completion: Completion) -> dict[str, Any]:
    # Never store a prompt, output, HTTP body, or raw exception in a trial.
    if completion.status != "completed":
        result: dict[str, Any] = {"status": completion.status}
        if completion.http_status is not None:
            result["http_status"] = completion.http_status
        return result
    if completion.content is None:
        return {"status": "protocol_error"}
    try:
        value = decode_json(completion.content)
    except InputError:
        return {"status": "invalid_json"}
    try:
        mismatch = next(Draft202012Validator(case.schema).iter_errors(value), None)
        if mismatch is not None:
            return {"status": "schema_mismatch", "keyword": mismatch.validator or "schema"}
        return {"status": "pass" if equal_json(value, case.expected) else "wrong_value"}
    except RecursionError:
        return {"status": "invalid_json"}


def capture(suite: Suite, complete: Callable[[Case], Completion], *, kind: str, label: str,
            model: str, settings: Settings) -> dict[str, Any]:
    return {
        "report_version": REPORT_VERSION,
        "tool_version": __version__,
        "kind": kind,
        "label": label,
        "model": model,
        "suite_sha256": suite.digest,
        "settings": asdict(settings),
        "cases": [{"id": case.case_id,
                   "trials": [score(case, complete(case)) for _ in range(settings.trials)]}
                  for case in suite.cases],
    }


def checked_report(value: Any) -> dict[str, Any]:
    fields = {"report_version", "tool_version", "kind", "label", "model", "suite_sha256", "settings", "cases"}
    if not isinstance(value, dict) or set(value) != fields:
        raise InputError("expected a saved OutputReplay report")
    if (type(value["report_version"]) is not int or value["report_version"] != REPORT_VERSION
            or value["tool_version"] != __version__):
        raise InputError("report version does not match; use the same OutputReplay release for both runs")
    if value["kind"] not in ("demo", "live"):
        raise InputError("invalid report type")
    clean_text(value["label"], name="report label", limit=80)
    clean_text(value["model"], name="report model", limit=160)
    if not isinstance(value["suite_sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", value["suite_sha256"]):
        raise InputError("invalid suite fingerprint")
    if not isinstance(value["settings"], dict) or set(value["settings"]) != set(asdict(Settings())):
        raise InputError("invalid report settings")
    settings = Settings(**value["settings"])
    rows = value["cases"]
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_CASES:
        raise InputError("invalid report case list")
    seen: set[str] = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"id", "trials"}:
            raise InputError("invalid case in report")
        case_id, trials = row["id"], row["trials"]
        if not isinstance(case_id, str) or not CASE_ID.fullmatch(case_id) or case_id in seen:
            raise InputError("invalid or duplicate case ID in report")
        seen.add(case_id)
        if not isinstance(trials, list) or len(trials) != settings.trials:
            raise InputError("the number of saved trials does not match the report settings")
        for trial in trials:
            if not isinstance(trial, dict) or not isinstance(trial.get("status"), str) or trial["status"] not in STATUS:
                raise InputError("invalid trial status in report")
            flags = {"status"}
            if trial["status"] == "schema_mismatch" and "keyword" in trial:
                keyword = trial["keyword"]
                if not isinstance(keyword, str) or not re.fullmatch(r"[A-Za-z]{1,32}", keyword):
                    raise InputError("invalid schema diagnostic in report")
                flags.add("keyword")
            if trial["status"] == "http_error":
                code = trial.get("http_status")
                if type(code) is not int or not 100 <= code <= 999 or code == 200:
                    raise InputError("invalid HTTP status in report")
                flags.add("http_status")
            if set(trial) != flags:
                raise InputError("unexpected trial fields in report")
    return value


def _status_counts(trials: list[dict[str, Any]]) -> Counter[str]:
    return Counter(trial["status"] for trial in trials)


def _description(trial: dict[str, Any]) -> str:
    status = trial["status"]
    suffix = f" ({trial['keyword']})" if "keyword" in trial else ""
    if status == "http_error":
        suffix = f" ({trial['http_status']})"
    return STATUS[status] + suffix


def _describe_trials(trials: list[dict[str, Any]]) -> str:
    labels = Counter(_description(trial) for trial in trials)
    return ", ".join(f"{count}x {label}" if len(trials) > 1 else label for label, count in sorted(labels.items()))


def summary(report: dict[str, Any]) -> tuple[list[str], bool]:
    rows = report["cases"]
    lines = [f"Run: {report['label']} | Model: {report['model']}"]
    passed = 0
    for row in rows:
        trials = row["trials"]
        passed += _status_counts(trials)["pass"]
        lines.append(f"  {row['id']}: {_describe_trials(trials)}")
    total = sum(len(row["trials"]) for row in rows)
    lines.append(f"{passed}/{total} trials passed.")
    return lines, passed == total


def compare(before: dict[str, Any], after: dict[str, Any]) -> tuple[list[str], int]:
    before, after = checked_report(before), checked_report(after)
    if before["kind"] != after["kind"]:
        raise InputError("cannot compare a simulated run with a live run")
    if before["suite_sha256"] != after["suite_sha256"]:
        raise InputError("the case suites changed; rerun both with the same suite")
    if before["settings"] != after["settings"]:
        raise InputError("run settings differ; rerun both with the same trials, token limit and timeout")
    old = {row["id"]: row["trials"] for row in before["cases"]}
    new = {row["id"]: row["trials"] for row in after["cases"]}
    if old.keys() != new.keys():
        raise InputError("the two reports do not contain the same case IDs")

    lines = [f"Before: {before['label']} | Model: {before['model']}",
             f"After:  {after['label']} | Model: {after['model']}"]
    regressions = inconclusive = 0
    for case_id, older in old.items():
        newer = new[case_id]
        a, b = _status_counts(older), _status_counts(newer)
        if UNOBSERVED.intersection(a) or UNOBSERVED.intersection(b):
            outcome = "INCONCLUSIVE"
            inconclusive += 1
        elif b["pass"] < a["pass"]:
            outcome = "REGRESSION"
            regressions += 1
        elif b["pass"] > a["pass"]:
            outcome = "IMPROVED"
        elif b["pass"] == len(newer):
            outcome = "PASSED BOTH"
        else:
            outcome = "FAILURES ON BOTH"
        lines.append(f"  {case_id}: {outcome} | {_describe_trials(older)} -> {_describe_trials(newer)}")
    lines.append(f"Observed regressions: {regressions}. Inconclusive cases: {inconclusive}.")
    lines.append("These are observations on this suite, not a model score or proof of the cause.")
    return lines, (1 if regressions else 2 if inconclusive else 0)
