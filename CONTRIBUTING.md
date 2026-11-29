# Contributing to OutputReplay

Read [the scope and validation plan](docs/validation.md) before proposing a new feature. The most useful first contribution is a small, synthetic fixture with one correct answer and a failure you actually encountered in a local AI workflow. Tell us which existing test would miss it.

1. Set up Python using the [README](README.md).
2. Reproduce the problem with synthetic data or a fake response. Write a failing test that explains what should happen.
3. Make one focused change. Run `python -m unittest discover -s tests -v` and `python -m outputreplay demo` using the project environment.
4. In your pull request, say what broke, describe how you verified the fix, and disclose any substantial AI assistance. Own and understand every line you submit.

Please do not commit personal data, production prompts or outputs, credentials, private paths, or real endpoint details. Use `runs/` for private summary copies and inspect any report before sharing. Do not submit a placeholder, duplicate, or bulk-generated pull request.
