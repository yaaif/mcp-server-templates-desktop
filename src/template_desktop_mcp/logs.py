"""Logs on stderr. The desktop worker forwards them; stdout belongs to the MCP protocol."""

from __future__ import annotations

import logging
import sys


def configure_logging(level: str) -> None:
    handler = logging.StreamHandler(sys.stderr)
    # The worker reads the level from "level=" near the start of each line.
    handler.setFormatter(logging.Formatter("level=%(levelname)s logger=%(name)s %(message)s"))
    logging.basicConfig(level=level, handlers=[handler], force=True)
    # The worker forwards a limited number of lines per run. Do not spend them on the SDK.
    logging.getLogger("mcp").setLevel(max(logging.getLevelNamesMapping()[level], logging.WARNING))
