"""Tool failures that the model may see."""

from __future__ import annotations

from enum import StrEnum

from mcp.server.mcpserver.exceptions import ToolError


class ErrorCode(StrEnum):
    """Keep these stable: skills may refer to them."""

    INVALID_INPUT = "INVALID_INPUT"
    NOT_FOUND = "NOT_FOUND"
    CONFLICT = "CONFLICT"
    DENIED = "DENIED"
    NOT_CONFIGURED = "NOT_CONFIGURED"
    BUSY = "BUSY"
    TIMEOUT = "TIMEOUT"


class CodedToolError(ToolError):
    """An expected failure. The model reads ``message``, so write it for the model.

    Any other exception is logged with its traceback, and the model only learns that
    the tool failed.
    """

    def __init__(self, code: ErrorCode, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
