"""The sample application: text documents in one folder. Replace it with yours.

This is plain blocking code. The tools run it on the automation thread, so it may use COM,
UI automation or any other library that is tied to one thread.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

from pydantic import BaseModel, Field

from .errors import CodedToolError, ErrorCode
from .policy import Policy

MAX_CHARACTERS = 100_000
MAX_BYTES = 10_000_000


class Document(BaseModel):
    path: str = Field(description="path relative to the allowed folder")
    size_bytes: int


class DocumentList(BaseModel):
    documents: list[Document]
    truncated: bool = Field(description="true when the folder holds more documents than were returned")


class DocumentText(BaseModel):
    path: str
    text: str
    next_offset: int | None = Field(default=None, description="set when the document has more text")


class Documents:
    def __init__(self, policy: Policy) -> None:
        self._policy = policy

    def list(self, folder: str, limit: int) -> DocumentList:
        directory = self._policy.path(folder)
        if not directory.is_dir():
            raise CodedToolError(ErrorCode.NOT_FOUND, f"folder {folder!r} does not exist")
        files = sorted(path for path in directory.iterdir() if path.is_file() and self._is_inside(path))
        return DocumentList(
            documents=[self._describe(path) for path in files[:limit]], truncated=len(files) > limit
        )

    def read(self, path: str, offset: int, limit: int) -> DocumentText:
        file = self._policy.path(path)
        if not file.is_file():
            raise CodedToolError(ErrorCode.NOT_FOUND, f"document {path!r} does not exist")
        if file.stat().st_size > MAX_BYTES:
            raise CodedToolError(ErrorCode.INVALID_INPUT, f"document {path!r} is too large to read")
        try:
            text = file.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            raise CodedToolError(ErrorCode.INVALID_INPUT, f"document {path!r} is not a text file") from None
        end = offset + limit
        return DocumentText(path=path, text=text[offset:end], next_offset=end if end < len(text) else None)

    def write(self, path: str, text: str, overwrite: bool) -> Document:
        self._policy.require_write()
        file = self._policy.path(path)
        if file.is_dir() or not file.parent.is_dir():
            raise CodedToolError(ErrorCode.INVALID_INPUT, f"{path!r} is not a file in an existing folder")
        if file.exists() and not overwrite:
            raise CodedToolError(ErrorCode.CONFLICT, f"document {path!r} exists; set overwrite to replace it")
        # Write next to the target and swap, so a crash never leaves half a document.
        handle, temporary = tempfile.mkstemp(dir=file.parent, prefix=".", suffix=".tmp")
        try:
            with os.fdopen(handle, "w", encoding="utf-8", newline="") as stream:
                stream.write(text)
            os.replace(temporary, file)
        except BaseException:
            Path(temporary).unlink(missing_ok=True)
            raise
        return self._describe(file)

    def _is_inside(self, path: Path) -> bool:
        return path.resolve().is_relative_to(self._policy.root)

    def _describe(self, path: Path) -> Document:
        return Document(path=path.relative_to(self._policy.root).as_posix(), size_bytes=path.stat().st_size)
