# AGENTS.md

Instructions for coding agents. This repository is a template for MCP servers that run on a
user's computer, started by the YAA\F desktop worker over stdio. [README.md](README.md)
explains the design; [docs/publish.md](docs/publish.md) explains packaging.

## Where to change what

All under `src/template_desktop_mcp`:

- `documents.py` is the sample application: replace it. It is plain blocking code.
- `tools.py` holds the tools, `policy.py` the limits, `config.py` the settings. Change
  `.env.example` together with `config.py`.
- Change `automation.py`, `audit.py` and `logs.py` only to fix something every tool needs.

For a new tool, run `uv run --no-project scripts/rename_service.py <kebab-name>` first.

## Rules

- Never write to stdout. Use `logging`.
- Touch the desktop only inside `automation.run`. Create COM objects there too.
- Tools are named `<domain>_<verb>_<noun>` in snake_case. Skills refer to them by name, so
  renaming a published tool breaks them.
- Every tool needs a docstring that says when to use it, a `Field(description=...)` on each
  argument, and annotations that match what it does. Return a Pydantic model.
- Raise `CodedToolError` for failures the model can act on. Never put stack traces or
  credentials in the message.
- Enforce limits in code. A tool description is not a limit.
- Do not offer a tool that runs arbitrary commands or scripts.
- Do not log arguments. Add a name to `RECORDED_ARGUMENTS` only if its values are harmless.
- Name new settings `TOOL_*`; the worker drops many other names.
- Do not load `.env` automatically.
- Keep imports light: the worker waits for the program to start.
- Change dependencies with `uv add`, and commit `uv.lock`. Do not commit `.env` or secrets.

## Before you finish

```bash
uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest
```

If you changed startup, settings or dependencies, also run `uv run scripts/build.py` and
test the built program as `docs/publish.md` describes.
