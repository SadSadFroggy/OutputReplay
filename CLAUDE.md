# OutputReplay: project context for coding sessions

## Goal and scope

Help developers catch changes in their own structured-output workflows before switching a local model or inference server. The first interaction is: keep one application case fixed, observe it before and after one change, and report how it differed. The target user already has a trusted local server and a JSON shape their code consumes. The repository is a validation prototype, not proof of demand or compatibility.

## Keep these boundaries

- Use Python 3.10+ and `jsonschema` rather than implementing a schema validator. Keep case loading, the local HTTP transport, comparisons and CLI separate.
- Send only the prompt and schema from reviewed cases to the explicitly selected loopback port using the fixed Chat Completions route. Do not send expected answers. No hosted endpoints, secrets, redirects, model downloads, background jobs, telemetry, commands from model output or tools.
- Treat every response as data. Store only status, necessary diagnostics, and run metadata. Never echo response bodies, prompts, arbitrary schema labels or exceptions from the server. Review any data-handling change before sharing.
- Keep parse validity, schema compliance and known-answer correctness separate. Measure observations, not causal claims or intelligence. Incomplete runs are not equivalent to failed content. Never report simulated outputs as provider results.
- Compare only the same suite fingerprint and sampling settings. Keep the example offline and small. Test new behavior without access to a model or network by default.
- No UI, leaderboard, broad compatibility matrix or general-purpose eval suite. Add features only when pilot users show an unmet need and the existing alternatives are insufficient.

## Session checklist

1. Read the README and the relevant code and tests. State the single intended change and what stays out.
2. Make the smallest reviewable change. Add or adjust one test that demonstrates the behavior.
3. Run `python -m unittest discover -s tests -v` and `python -m outputreplay demo` in the project environment. If an actual model was not contacted, say so.
4. Log material product or scope decisions in `docs/validation.md`. No publishing, pings or upstream submissions as part of routine coding. Submit personally reviewed work only and follow the receiving project's contributor and AI-disclosure policies.
