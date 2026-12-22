"""What this server may do on the user's computer. Checked in code, not left to the model."""

from __future__ import annotations

from pathlib import Path

from .config import Settings
from .errors import CodedToolError, ErrorCode


class Policy:
    def __init__(self, settings: Settings) -> None:
        self._read_only = settings.read_only
        self._root = settings.allowed_root.resolve() if settings.allowed_root else None

    @property
    def root(self) -> Path:
        if self._root is None:
            raise CodedToolError(
                ErrorCode.NOT_CONFIGURED,
                "no folder is open to this tool; an administrator must set TOOL_ALLOWED_ROOT",
            )
        return self._root

    def path(self, relative: str) -> Path:
        """Return the full path inside the allowed folder, following symbolic links first."""
        if "\0" in relative:  # Windows accepts it here and fails later
            raise CodedToolError(ErrorCode.INVALID_INPUT, "the path is not valid")
        try:
            path = (self.root / relative).resolve()
        except (OSError, ValueError):
            raise CodedToolError(ErrorCode.INVALID_INPUT, "the path is not valid") from None
        if not path.is_relative_to(self.root):
            raise CodedToolError(ErrorCode.DENIED, "the path is outside the folder this tool may use")
        return path

    def require_write(self) -> None:
        if self._read_only:
            raise CodedToolError(
                ErrorCode.DENIED, "this tool is read-only; an administrator can change TOOL_READ_ONLY"
            )
