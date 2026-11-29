"""Run the deterministic demo, record a local run, or compare saved runs."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from importlib.resources import files
from pathlib import Path

from . import __version__
from .cases import InputError, Suite, decode_json, load_suite, read_json
from .local import Completion, request_completion
from .reports import Settings, capture, clean_text, compare, summary


def bundled_suite() -> Suite:
    return load_suite(decode_json(files("outputreplay").joinpath("demo_cases.json").read_bytes()))


def demo_reports():
    suite = bundled_suite()
    after_content = {
        "order_quantity": '{"sku":"A17","quantity":3}',
        "ticket_priority": '.{"priority":"high"}',
        "ticket_label": '{"label":"refund"}',
    }

    def before(case):
        return Completion("completed", json.dumps(case.expected))

    def after(case):
        return Completion("completed", after_content.get(case.case_id, json.dumps(case.expected)))

    return (capture(suite, before, kind="demo", label="simulated before", model="not a real model", settings=Settings()),
            capture(suite, after, kind="demo", label="simulated after", model="not a real model", settings=Settings()))


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="outputreplay", description="Compare structured AI outputs before and after a change.")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("demo", help="compare simulated runs without a model or network")
    run = commands.add_parser("run", help="send cases to your own local Chat Completions server")
    run.add_argument("--model", required=True, help="exact name of the loaded local model")
    run.add_argument("--label", required=True, help="short non-sensitive label, such as a server version")
    run.add_argument("--out", type=Path, required=True, help="new path for a summary-only JSON report")
    run.add_argument("--cases", type=Path, help="custom suite, defaults to the included synthetic examples")
    run.add_argument("--port", type=int, default=11434, help="port on 127.0.0.1 (default: 11434)")
    run.add_argument("--trials", type=int, default=1, help="attempts per case (1-5, default: 1)")
    run.add_argument("--max-tokens", type=int, default=512, help="token limit per attempt (32-2048, default: 512)")
    run.add_argument("--timeout", type=int, default=45, help="socket timeout in seconds (1-120, default: 45)")
    diff = commands.add_parser("diff", help="compare two saved reports produced with the same suite and settings")
    diff.add_argument("before", type=Path)
    diff.add_argument("after", type=Path)
    args = parser.parse_args(argv)

    try:
        if args.command == "demo":
            print("Simulation only. No model was contacted.")
            lines, _ = compare(*demo_reports())
            print("\n".join(lines))
            return 0
        if args.command == "diff":
            lines, code = compare(read_json(args.before), read_json(args.after))
            print("\n".join(lines))
            return code

        settings = Settings(trials=args.trials, max_tokens=args.max_tokens, timeout_seconds=args.timeout)
        model = clean_text(args.model, name="model", limit=160)
        label = clean_text(args.label, name="label", limit=80)
        if not 1 <= args.port <= 65535:
            raise InputError("port must be between 1 and 65535")
        if args.out.exists() or args.out.is_symlink():
            raise InputError("report already exists; choose a different --out filename")
        if not args.out.parent.is_dir():
            raise InputError("report folder does not exist; create it first")
        suite = load_suite(read_json(args.cases)) if args.cases else bundled_suite()
        print(f"Running {len(suite.cases) * settings.trials} request(s) against your local server on port {args.port}.",
              file=sys.stderr, flush=True)

        def complete(case):
            return request_completion(args.port, model, case, max_tokens=settings.max_tokens,
                                      timeout=settings.timeout_seconds)

        report = capture(suite, complete, kind="live", label=label, model=model, settings=settings)
        with args.out.open("x", encoding="utf-8", newline="\n") as dest:
            json.dump(report, dest, indent=2, ensure_ascii=True, allow_nan=False)
            dest.write("\n")
        lines, passed = summary(report)
        print("\n".join([*lines, "Saved summary report."]))
        return 0 if passed else 1
    except InputError as exc:
        print(f"Could not continue: {exc}.", file=sys.stderr)
        return 2
    except FileExistsError:
        print("Could not save report: the file already exists.", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"Could not read or write a file: {exc.strerror or 'I/O error'}.", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("Stopped by user.", file=sys.stderr)
        return 130
