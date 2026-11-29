# Validation plan: OutputReplay

**Status:** Public problem signals and an offline prototype. No tester interviews, live model results, repeat usage or market fit have been verified.

## Hypothesis

Developers using a local language model as an extractor or classifier need to know whether a model or inference-server change breaks the exact JSON outputs their code accepts. Some currently check manually or keep one-off scripts. For that group, replaying one known-answer case and comparing results should be faster than rechecking outputs by hand, without adopting a full evaluation stack.

Initial users: people already shipping or maintaining a local Ollama, llama.cpp or vLLM workflow that parses JSON and have changed a model or serving setup. Find them in relevant project discussions or developer groups where they welcome this kind of question. Do not post promotional or duplicate issues.

## Evidence and counterevidence

- A [closed Ollama report](https://github.com/ollama/ollama/issues/18441) describes a leading character breaking otherwise well-shaped JSON on one version and backend. A [closed llama.cpp report](https://github.com/ggml-org/llama.cpp/issues/29652) describes different schema behavior across models on the same build. These are historical examples, not claims about current versions or proof anyone wants another tool.
- [conform-bench](https://github.com/JBurrell999/conform-bench) already runs structured-output and tool-call cases across engines. Do not duplicate its compatibility matrix. [JSONSchemaBench](https://github.com/guidance-ai/jsonschemabench) already studies schema coverage at benchmark scale. [Promptfoo](https://www.promptfoo.dev/docs/guides/evaluate-json/) already supports JSON/schema assertions and can be configured for equivalent checks.
- The gap to test is **a small, repeatable before/after workflow for an app's own exact-answer examples**, with distinctly labeled parse, schema, value and operational failures. It may not justify a separate repository. If users prefer existing tools and can add their case there just as easily, publish the useful fixture or documentation upstream if invited, instead of building another runner.

## One-week discovery test

Speak to five developers who have already changed a model or runtime in a workflow that consumes JSON. Start with their last incident, not the demo:

1. "What did you change the last time you updated your model or serving setup?"
2. "How did you decide it was safe to switch? What didn't work, and how did you notice?"
3. "Can you walk me through the test, snippet or tool you actually used?"
4. "If you already use an eval tool, where did it help? What, if anything, was left manual?"

Only then show the simulation. Ask the developer to bring one synthetic example based on that incident and to run the check themselves. Note the workflow they used, setup friction, whether the result found something useful, and whether they choose to run it again. Keep notes private unless the participant agrees to share them.

## Decision rule

**Continue cautiously** if at least three of the five can describe a meaningful past failure or costly workaround, at least two independently run a real case on their own system, and at least one reruns it after another change within two weeks. Independently installed or repeated use counts; stars, compliments, and demo views do not. This is a small signal to iterate, not product-market fit or Claude program eligibility.

**Stop, contribute upstream, or narrow the problem** if the incident is rare, expected outputs are not concrete enough to compare, setup is harder than the workaround, or the user's existing eval tool already covers it without meaningful friction. Record disconfirming evidence as explicitly as supporting evidence.

If pilot users succeed, evaluate each potential addition in order: reusable cases first, smoother setup second, reusable CI checks only if they want to run the same suite on upgrades. No hosted service or leaderboard without a validated reason.
