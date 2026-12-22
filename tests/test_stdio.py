"""Starts the program the way the desktop worker does and talks to it over stdio.

Set TOOL_COMMAND to test a built program instead of the source.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest
from mcp import Client, StdioServerParameters

from template_desktop_mcp import __version__

pytestmark = pytest.mark.anyio
COMMAND = (
    [os.environ["TOOL_COMMAND"]]
    if "TOOL_COMMAND" in os.environ
    else [sys.executable, "-m", "template_desktop_mcp"]
)
INITIALIZE = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "test", "version": "1"},
    },
}


def test_version() -> None:
    output = subprocess.run([*COMMAND, "--version"], capture_output=True, text=True, check=True)
    assert output.stdout.strip() == __version__


def test_bad_settings_stop_the_start() -> None:
    env = {**os.environ, "TOOL_ALLOWED_ROOT": "not/absolute"}
    output = subprocess.run(COMMAND, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    assert output.returncode != 0
    assert "TOOL_ALLOWED_ROOT" in output.stderr and output.stdout == ""


async def test_round_trip(tmp_path: Path) -> None:
    logs = tmp_path / "logs"
    root = tmp_path / "root"
    root.mkdir()
    env = {
        **os.environ,
        "TOOL_ALLOWED_ROOT": str(root),
        "TOOL_READ_ONLY": "false",
        "DESKTOP_WORKER_LOG_DIR": str(logs),
        "LEASE_RUN_ID": "run-1",
    }
    async with Client(StdioServerParameters(command=COMMAND[0], args=COMMAND[1:], env=env)) as client:
        tools = {tool.name for tool in (await client.list_tools()).tools}
        arguments = {"path": "a.txt", "text": "private words"}
        written = await client.call_tool("template_write_document", arguments)
        read = await client.call_tool("template_read_document", {"path": "a.txt"})
    assert "template_describe_environment" in tools
    assert not written.is_error, written.content
    assert read.structured_content["text"] == "private words"

    audit = (logs / "template-desktop-mcp-audit.jsonl").read_text(encoding="utf-8")
    entries = [json.loads(line) for line in audit.splitlines()]
    assert [entry["event"] for entry in entries] == ["started", "finished"] * 2
    assert entries[0]["arguments"] == {"path": "a.txt", "text": "[hidden]"}
    assert entries[0]["run_id"] == "run-1" and entries[1]["ok"] is True


def test_exits_soon_after_stdin_closes() -> None:
    process = subprocess.Popen(
        COMMAND, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL
    )
    assert process.stdin and process.stdout
    process.stdin.write(json.dumps(INITIALIZE).encode() + b"\n")
    process.stdin.flush()
    assert b'"serverInfo"' in process.stdout.readline()
    started = time.perf_counter()
    process.stdin.close()
    process.wait(10)
    # The worker kills the process after 0.5 s; CI machines get more room.
    assert time.perf_counter() - started < (2 if "CI" in os.environ else 0.5)
