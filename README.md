# YAA\F desktop MCP template

A starting point for MCP tools that run on a user's computer and drive desktop
applications there. The YAA\F desktop worker starts the program and talks MCP to it over
stdin and stdout.

For a server that runs in the cluster, use the
[Go](https://github.com/yaaif/mcp-server-templates-go) or
[Python](https://github.com/yaaif/mcp-server-templates-py) HTTP template.

## Start a new tool

You need [uv](https://docs.astral.sh/uv/). It works the same on Windows, macOS and Linux.

```bash
git clone https://github.com/yaaif/mcp-server-templates-desktop.git invoice-app-mcp-service
cd invoice-app-mcp-service
uv run --no-project scripts/rename_service.py invoice-app
uv sync
uv run pytest
```

Copy `.env.example` to `.env`, set `TOOL_ALLOWED_ROOT` to a test folder, and try it with
the MCP Inspector:

```bash
npx @modelcontextprotocol/inspector uv run invoice-app-mcp-stdio --env-file .env
```

## Write a tool

The sample works with text documents in one folder. Replace `documents.py` with the code
that drives your application, then change `tools.py` to match.

```python
@server.tool(title="Read invoice", annotations=READ_ONLY)
async def invoice_app_read_invoice(
    number: Annotated[str, Field(description="invoice number as shown in the application")],
) -> Invoice:
    """Read the invoice that is open in the application or can be found by number."""
    return await automation.run(app.read_invoice, number)
```

- **One thread:** everything that touches the desktop goes through `automation.run`. It
  runs one action at a time on one thread, which on Windows is ready for COM. Create COM
  objects inside that code, not at import time.
- **Hung applications:** an action that takes longer than `TOOL_TIMEOUT_SECONDS` returns
  `TIMEOUT`. It cannot be interrupted, so later calls return `BUSY` until it ends.
- **Errors:** the model sees the message of a `CodedToolError`. Any other exception is
  logged in full, and the model only learns that the tool failed.
- **Limits belong in code:** `policy.py` keeps the sample inside one folder and read-only
  until an administrator allows more. Give your own tool similar limits, such as a list of
  allowed screens.
- **Output:** log with `logging`, which goes to stderr. stdout belongs to the protocol.

To add a Windows library: `uv add "pywin32; sys_platform == 'win32'"`.

## Build and publish

```bash
uv run scripts/build.py
```

This makes a standalone program in `dist/`, so the user's computer needs no Python, and a
package archive in `dist/packages/`. Build on the system you build for.
[docs/publish.md](docs/publish.md) covers publishing, settings and signing.

## Layout

| Path | Purpose |
|---|---|
| `src/template_desktop_mcp/tools.py` | Your tools |
| `src/template_desktop_mcp/documents.py` | The sample application. Replace it |
| `src/template_desktop_mcp/policy.py` | What the tool may touch |
| `src/template_desktop_mcp/automation.py` | The automation thread |
| `src/template_desktop_mcp/audit.py` | Local record of every call |
| `src/template_desktop_mcp/config.py` | Settings and run context |
| `yaaif-tool-package.json` | How YAA\F lists and starts the tool |

Coding agents read [AGENTS.md](AGENTS.md).
