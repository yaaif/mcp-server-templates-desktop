from __future__ import annotations

import os
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import anyio
import pytest
from mcp import Client

from template_desktop_mcp.config import Settings
from template_desktop_mcp.documents import DocumentList, Documents
from template_desktop_mcp.policy import Policy
from template_desktop_mcp.server import create_server

pytestmark = pytest.mark.anyio
Call = Callable[..., Any]


@pytest.fixture
def root(tmp_path: Path) -> Path:
    root = tmp_path / "root"
    (root / "reports").mkdir(parents=True)
    (root / "a.txt").write_text("hello world", encoding="utf-8")
    (root / "b.bin").write_bytes(b"\xff\xfe\x00")
    (tmp_path / "secret.txt").write_text("secret", encoding="utf-8")
    return root


def error_text(result: Any) -> str:
    """The error without the SDK's "Error executing tool <name>: " prefix."""
    return result.content[0].text.split(": ", 1)[-1]


async def call(settings: Settings, tool: str, **arguments: object) -> tuple[bool, Any]:
    """Call one tool; return whether it failed, and its text or structured result."""
    async with Client(create_server(settings)) as client:
        result = await client.call_tool(tool, arguments)
    return result.is_error, error_text(result) if result.is_error else result.structured_content


async def test_lists_and_reads_in_parts(root: Path) -> None:
    settings = Settings(allowed_root=root)
    failed, listing = await call(settings, "template_list_documents", limit=1)
    assert not failed
    assert listing == {"documents": [{"path": "a.txt", "size_bytes": 11}], "truncated": True}
    _, first = await call(settings, "template_read_document", path="a.txt", limit=6)
    assert (first["text"], first["next_offset"]) == ("hello ", 6)
    _, rest = await call(settings, "template_read_document", path="a.txt", offset=6, limit=6)
    assert (rest["text"], rest["next_offset"]) == ("world", None)


@pytest.mark.parametrize(
    ("path", "code"),
    [
        ("../secret.txt", "DENIED"),
        ("reports/../../secret.txt", "DENIED"),
        (os.path.abspath(os.sep), "DENIED"),
        ("missing.txt", "NOT_FOUND"),
        ("b.bin", "INVALID_INPUT"),
        ("bad\0name", "INVALID_INPUT"),
    ],
)
async def test_refuses_paths(root: Path, path: str, code: str) -> None:
    failed, text = await call(Settings(allowed_root=root), "template_read_document", path=path)
    assert failed and text.startswith(code), text


async def test_links_do_not_lead_outside(root: Path) -> None:
    try:
        (root / "link.txt").symlink_to(root.parent / "secret.txt")
    except OSError:
        pytest.skip("symbolic links need extra rights on this system")
    failed, text = await call(Settings(allowed_root=root), "template_read_document", path="link.txt")
    assert failed and text.startswith("DENIED")
    _, listing = await call(Settings(allowed_root=root), "template_list_documents")
    assert "link.txt" not in str(listing)


async def test_does_nothing_until_configured() -> None:
    failed, text = await call(Settings(), "template_list_documents")
    assert failed and text.startswith("NOT_CONFIGURED")
    failed, environment = await call(Settings(), "template_describe_environment")
    assert not failed and environment["read_only"] is True


async def test_writes_only_when_allowed(root: Path) -> None:
    new = {"path": "reports/new.txt", "text": "one\r\ntwo"}
    failed, text = await call(Settings(allowed_root=root), "template_write_document", **new)
    assert failed and text.startswith("DENIED") and not (root / "reports/new.txt").exists()

    writable = Settings(allowed_root=root, read_only=False)
    failed, _ = await call(writable, "template_write_document", **new)
    assert not failed and (root / "reports/new.txt").read_bytes() == b"one\r\ntwo"
    failed, text = await call(writable, "template_write_document", **new)
    assert failed and text.startswith("CONFLICT")
    failed, _ = await call(
        writable, "template_write_document", path="reports/new.txt", text="3", overwrite=True
    )
    assert not failed and (root / "reports/new.txt").read_text() == "3"
    assert [path.name for path in (root / "reports").iterdir()] == ["new.txt"]


class SlowDocuments(Documents):
    def __init__(self) -> None:
        super().__init__(Policy(Settings()))
        self.calls: list[str] = []

    def list(self, folder: str, limit: int) -> DocumentList:
        self.calls.append(folder)
        if folder == "slow":
            time.sleep(0.8)
        if folder == "own timeout":
            raise TimeoutError("raised by the application")
        if folder == "crash":
            raise RuntimeError("password=hunter2")
        return DocumentList(documents=[], truncated=False)


async def test_a_hung_application_does_not_block_the_server() -> None:
    documents = SlowDocuments()
    results: dict[str, str] = {}
    async with Client(create_server(Settings(timeout_seconds=0.3), documents)) as client:

        async def list_documents(folder: str) -> None:
            result = await client.call_tool("template_list_documents", {"folder": folder})
            results[folder] = error_text(result) if result.is_error else "ok"

        async with anyio.create_task_group() as group:
            group.start_soon(list_documents, "slow")
            await anyio.sleep(0.05)
            group.start_soon(list_documents, "queued")
        await list_documents("while busy")
        environment = await client.call_tool("template_describe_environment", {})
        await anyio.sleep(0.8)
        await list_documents("after")
        await list_documents("own timeout")
        await list_documents("crash")

    assert results["slow"].startswith("TIMEOUT") and "may still complete" in results["slow"]
    assert results["queued"].startswith("TIMEOUT") and "not started" in results["queued"]
    assert results["while busy"].startswith("BUSY")
    assert not environment.is_error
    assert results["after"] == "ok"
    assert "TIMEOUT" not in results["own timeout"]
    assert "hunter2" not in results["crash"]
    assert documents.calls == ["slow", "after", "own timeout", "crash"]
