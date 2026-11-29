# OutputReplay

**Check whether a local AI model or server upgrade breaks the JSON your application relies on.**

Your app expects an order quantity of `2`. After an upgrade, the model returns `3`. The new answer is valid JSON and satisfies the schema, but your app still gets the wrong data. OutputReplay tells those failures apart.

OutputReplay is an early, MIT-licensed prototype for developers who already use AI to extract fields or classify text. It replays your small set of examples against a local Chat Completions server. It is not a general benchmark, a production gate by default, or a way to train a model.

## Try it without an AI model

Install Python 3.10 or later. Open a terminal in the folder containing this README. Create a virtual environment and use its Python directly; you do not need to activate it.

**macOS or Linux**

```bash
python3 -m venv .venv
.venv/bin/python -m pip --require-virtualenv install .
.venv/bin/python -m outputreplay demo
```

**Windows (PowerShell)**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip --require-virtualenv install .
.\.venv\Scripts\python.exe -m outputreplay demo
```

The install step fetches Python dependencies. The demo itself needs no network, API key, GPU, or model. It compares two **simulated** runs. You'll see an incorrect quantity, a leading character that breaks JSON parsing, an out-of-range label, and one unchanged result.

```text
order_quantity: REGRESSION | passed -> valid shape, wrong value
ticket_priority: REGRESSION | passed -> not valid JSON
ticket_label: REGRESSION | passed -> schema mismatch (enum)
item_list: PASSED BOTH | passed -> passed
```

## Try the same cases before and after a local change

1. Start a **trusted local** server that provides OpenAI-compatible `POST /v1/chat/completions` with `response_format: json_schema`. Have an instruct/chat model loaded. For Ollama, follow its [quickstart](https://docs.ollama.com/quickstart) and use `ollama list` for the exact local model name. The default port here is `11434`; choose another with `--port`.
2. Record a baseline. Replace `YOUR_LOCAL_MODEL` with the exact name. Use non-sensitive labels; label text and model ID are stored in the report. The default cases are synthetic.
3. Change **one** thing: server version, model, or one server setting. Repeat with the same cases and sampling options. There are no automatic retries.

For macOS/Linux, run the following from the project folder. On Windows, replace `.venv/bin/python` with `.\\.venv\\Scripts\\python.exe` and create `runs` before running the commands.

```bash
mkdir -p runs
.venv/bin/python -m outputreplay run --model YOUR_LOCAL_MODEL --label before-update --trials 3 --out runs/before.json
# Change one thing, e.g. upgrade the server and keep the model the same.
.venv/bin/python -m outputreplay run --model YOUR_LOCAL_MODEL --label after-update --trials 3 --out runs/after.json
.venv/bin/python -m outputreplay diff runs/before.json runs/after.json
```

A run saves its report even if checks fail. Use a new filename if one already exists. `diff` flags a lower pass count on a case as an **observed** regression. Connection errors, non-200 responses, and malformed API envelopes make that case **inconclusive**; the report still shows the error. A refusal or token-limit stop counts as a failed completion but is shown separately. A failure present on both runs isn't a new regression. Keep the same cases, trials, token limit, and timeout on both sides. A lower pass count in a small run isn't proof of what caused it: rerun it before drawing a conclusion.

### Add one case from your application

Copy [the bundled cases](outputreplay/demo_cases.json) to a local file, reduce it to one case, and edit its `id`, `prompt`, `schema`, and `expected`. Pass `--cases path/to/cases.json` on both runs. Replace private inputs with synthetic values. Prefer cases with known answers: order quantities, classification labels, or lists whose order matters. `expected` is checked locally and is **never** sent to the server.

- Cases require a top-level object schema and use a documented subset of JSON Schema Draft 2020-12: types, properties, required fields, additional properties, arrays, enums, numeric/string/array/object bounds, and simple schema composition. No schema references, regular expressions, or format assertions in this prototype.
- The comparison is exact on content (object order ignored; list order matters). It does not accept Markdown code fences, duplicate keys, trailing text, or non-finite numbers. Use integer minor units for money. It does not decide which of several semantically equivalent phrasings is better.
- The CLI only connects to `127.0.0.1` at the port you choose; it has no API keys, telemetry, redirects, or tools. A proxy or model server may make its own external calls, so use a trusted backend and synthetic examples. Reports omit prompts, expected answers, model outputs, and HTTP bodies; review labels, case IDs and model names before sharing.
- The included tests are offline. Real inference varies with the model, server, and settings; this prototype does not certify any engine or promise reproducibility across hardware.

**Exit codes:** `demo` returns `0` on a successful simulation. `run` returns `1` when any attempt did not pass. `diff` returns `1` for an observed regression (even if other cases were inconclusive), `2` when nothing regressed but at least one case was inconclusive, and `0` when no new declines were observed. Setup or file errors return `2`. A `0` from `diff` does not mean every attempt passed.

## Help test the idea

If you've debugged a broken JSON extraction or classifier after an upgrade, try one **synthetic** case with a known answer. Tell us which failure was hard to diagnose and what you used instead. See [the validation plan](docs/validation.md), [contribution guide](CONTRIBUTING.md), and [how to publish your starter](docs/publishing.md).
