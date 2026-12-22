# Publish to YAA\F

Desktop tools are published to the **Package Registry** and installed on desktop workers.
They are not deployed to the cluster.

1. Raise the version in `src/template_desktop_mcp/__init__.py` and in
   `yaaif-tool-package.json`. The build stops when they differ.
2. Run `uv run scripts/build.py` on each operating system you support.
3. Test the built program, not only the source:

   ```bash
   TOOL_COMMAND=dist/template-desktop-mcp-stdio uv run pytest tests/test_stdio.py
   ```

   In PowerShell, set `$env:TOOL_COMMAND = "dist\template-desktop-mcp-stdio.exe"` first.
4. Publish. With the YAA\F IDE plugin, call `yaaif_desktop_tool_package_inspect` with this
   folder, check the result, then call `yaaif_desktop_tool_package_publish`. For a second
   operating system, pass `platform` and the archive from `dist/packages` as
   `artifact_path`, with the program's name as `entrypoint`. You can also upload the archive
   in the Admin UI.
5. Install it on a test worker with `yaaif_desktop_tool_package_install`, then map the skill
   to the worker.

## Settings

`.env.example` becomes the package's settings. An administrator must set
`TOOL_ALLOWED_ROOT`, and `TOOL_READ_ONLY=false` to allow changes.

The worker controls the environment of the program:

- It passes the package's settings, a few basics such as `PATH` and `HOME`, and the run
  context (`LEASE_RUN_ID`, `YAAIF_SESSION_ID`, `YAAIF_USER_ID`, `YAAIF_AGENT_ID`).
- It drops settings whose names it reserves, for example those that start with
  `DESKTOP_WORKER_`, `COMMAND_`, `WORKER_` or `MCP_COMMAND_`, or contain `ALLOWLIST`. Keep
  the `TOOL_` prefix for new settings.
- It drops settings with an empty value.

Do not put passwords in package settings. Use the sign-in the application already has.

## Logs and audit

Lines on stderr appear in the run's log, up to a limit per run. With
`DESKTOP_WORKER_LOG_DIR` set, which the worker does, each call is also recorded in
`template-desktop-mcp-audit.jsonl` in that folder. Only the arguments named in
`RECORDED_ARGUMENTS` (`audit.py`) are written down; the rest appear as `[hidden]`.

## Signing

Unsigned programs can be blocked or flagged by Windows SmartScreen, antivirus software and
macOS Gatekeeper. Sign the program in `dist/` with your organization's certificate before
you publish it. If you sign after building, make the archive again so that it holds the
signed program.
