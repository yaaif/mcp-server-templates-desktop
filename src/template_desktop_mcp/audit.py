"""A record of every tool call, kept on the user's computer."""

from __future__ import annotations

import json
import logging
import time
import uuid
from dataclasses import asdict
from datetime import UTC, datetime
from typing import Any

from mcp.server.context import CallNext, HandlerResult, ServerRequestContext

from .config import Settings

logger = logging.getLogger(__name__)

# Only these arguments are written down. Others may hold document text or personal data.
RECORDED_ARGUMENTS = frozenset({"folder", "path", "overwrite"})


class AuditMiddleware:
    """MCP middleware that writes one line before and one after each tool call.

    A line without its counterpart means the process was stopped in the middle of the call.
    """

    def __init__(self, settings: Settings) -> None:
        self._run = {key: value for key, value in asdict(settings.run).items() if value}
        self._path = settings.log_dir / "template-desktop-mcp-audit.jsonl" if settings.log_dir else None

    async def __call__(self, ctx: ServerRequestContext[Any, Any], call_next: CallNext) -> HandlerResult:
        if ctx.method != "tools/call":
            return await call_next(ctx)
        params = ctx.params or {}
        tool = params.get("name")
        arguments = {
            key: value if key in RECORDED_ARGUMENTS else "[hidden]"
            for key, value in (params.get("arguments") or {}).items()
        }
        call = {"call_id": uuid.uuid4().hex[:12], "tool": tool, **self._run}
        self._write({"event": "started", **call, "arguments": arguments})
        started = time.perf_counter()
        result: HandlerResult = None
        try:
            result = await call_next(ctx)
        finally:
            # The SDK hands middleware the serialized result. No result means the call raised.
            ok = isinstance(result, dict) and not result.get("isError")
            duration_ms = round((time.perf_counter() - started) * 1000)
            self._write({"event": "finished", **call, "ok": ok, "duration_ms": duration_ms})
            logger.log(
                logging.INFO if ok else logging.WARNING,
                "tool=%s ok=%s duration_ms=%d call_id=%s",
                tool,
                ok,
                duration_ms,
                call["call_id"],
            )
        return result

    def _write(self, entry: dict[str, Any]) -> None:
        if self._path is None:
            return
        line = json.dumps({"time": datetime.now(UTC).isoformat(), **entry}, default=str, ensure_ascii=False)
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with self._path.open("a", encoding="utf-8") as file:
                file.write(line + "\n")
        except OSError:
            logger.exception("could not write the audit record")
