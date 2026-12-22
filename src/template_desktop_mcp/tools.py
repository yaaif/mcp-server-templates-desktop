"""This server's MCP tools. Replace the samples with your own."""

from __future__ import annotations

import platform
from typing import Annotated

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field

from . import __version__
from .automation import AutomationThread
from .config import Settings
from .documents import MAX_CHARACTERS, Document, DocumentList, Documents, DocumentText

INSTRUCTIONS = (
    "Works with text documents in one folder on the user's computer. "
    "Call template_describe_environment first to see what is allowed."
)

READ_ONLY = ToolAnnotations(read_only_hint=True, open_world_hint=False)
WRITES = ToolAnnotations(
    read_only_hint=False, destructive_hint=True, idempotent_hint=True, open_world_hint=False
)

DocumentPath = Annotated[
    str, Field(description="path relative to the allowed folder, for example reports/june.txt", min_length=1)
]


class Environment(BaseModel):
    version: str
    operating_system: str
    allowed_folder: str | None = Field(description="null until an administrator configures one")
    read_only: bool


def register_tools(
    server: MCPServer, settings: Settings, automation: AutomationThread, documents: Documents
) -> None:
    """Add every tool. Anything that touches the desktop goes through ``automation.run``."""

    @server.tool(title="Describe environment", annotations=READ_ONLY)
    async def template_describe_environment() -> Environment:
        """Show the operating system, the folder this server may use and whether it may write."""
        return Environment(
            version=__version__,
            operating_system=platform.system(),
            allowed_folder=str(settings.allowed_root) if settings.allowed_root else None,
            read_only=settings.read_only,
        )

    @server.tool(title="List documents", annotations=READ_ONLY)
    async def template_list_documents(
        folder: Annotated[str, Field(description="folder relative to the allowed folder")] = ".",
        limit: Annotated[int, Field(description="most documents to return", ge=1, le=500)] = 100,
    ) -> DocumentList:
        """List the documents in a folder, sorted by name. Does not look into subfolders."""
        return await automation.run(documents.list, folder, limit)

    @server.tool(title="Read document", annotations=READ_ONLY)
    async def template_read_document(
        path: DocumentPath,
        offset: Annotated[int, Field(description="next_offset from the previous part", ge=0)] = 0,
        limit: Annotated[
            int, Field(description="most characters to return", ge=1, le=MAX_CHARACTERS)
        ] = 20_000,
    ) -> DocumentText:
        """Read a text document. For a long one, pass next_offset back as offset to continue."""
        return await automation.run(documents.read, path, offset, limit)

    @server.tool(title="Write document", annotations=WRITES)
    async def template_write_document(
        path: DocumentPath,
        text: Annotated[str, Field(description="the complete new text", max_length=1_000_000)],
        overwrite: Annotated[bool, Field(description="replace the document if it exists")] = False,
    ) -> Document:
        """Create a text document, or replace one when overwrite is true. The folder must exist."""
        return await automation.run(documents.write, path, text, overwrite)
