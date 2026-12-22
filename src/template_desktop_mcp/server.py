"""Assembles the MCP server."""

from __future__ import annotations

from mcp.server.mcpserver import MCPServer

from . import __version__
from .audit import AuditMiddleware
from .automation import AutomationThread
from .config import Settings
from .documents import Documents
from .policy import Policy
from .tools import INSTRUCTIONS, register_tools


def create_server(settings: Settings, documents: Documents | None = None) -> MCPServer:
    """Build the server. Tests pass their own documents."""
    server = MCPServer(
        "template-desktop-mcp",
        version=__version__,
        instructions=INSTRUCTIONS,
        log_level=None,  # logging is configured in main
        middleware=[AuditMiddleware(settings)],
    )
    automation = AutomationThread(settings.timeout_seconds)
    register_tools(server, settings, automation, documents or Documents(Policy(settings)))
    return server
