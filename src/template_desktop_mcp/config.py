"""Settings, read once from the environment at startup.

The desktop worker passes only the variables of the tool package, a short allow list and
its own run context. It drops names it reserves, such as DESKTOP_WORKER_*, COMMAND_*,
MCP_* policies and anything containing ALLOWLIST. Names starting with TOOL_ are safe.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from pathlib import Path


class ConfigError(ValueError):
    """A setting that cannot work."""


@dataclass(frozen=True)
class RunContext:
    """What the desktop worker says about the run that started this process.

    Use it for logs. It is not proof of identity.
    """

    run_id: str = ""
    session_id: str = ""
    session_channel: str = ""
    user_id: str = ""
    agent_id: str = ""


@dataclass(frozen=True)
class Settings:
    allowed_root: Path | None = None
    read_only: bool = True
    timeout_seconds: float = 45.0
    log_level: str = "INFO"
    log_dir: Path | None = None
    run: RunContext = field(default_factory=RunContext)


def load_settings() -> Settings:
    root = _text("TOOL_ALLOWED_ROOT")
    log_dir = _text("DESKTOP_WORKER_LOG_DIR")
    allowed_root = Path(root).expanduser() if root else None
    if allowed_root and not (allowed_root.is_absolute() and allowed_root.is_dir()):
        raise ConfigError(f"TOOL_ALLOWED_ROOT must be the full path of an existing folder, got {root}")
    log_level = (_text("TOOL_LOG_LEVEL") or "INFO").upper()
    if log_level not in logging.getLevelNamesMapping():
        raise ConfigError(f"TOOL_LOG_LEVEL is not a log level: {log_level}")
    return Settings(
        allowed_root=allowed_root,
        read_only=_flag("TOOL_READ_ONLY", True),
        timeout_seconds=_seconds("TOOL_TIMEOUT_SECONDS", 45.0),
        log_level=log_level,
        log_dir=Path(log_dir) if log_dir else None,
        run=RunContext(
            run_id=_text("LEASE_RUN_ID"),
            session_id=_text("YAAIF_SESSION_ID"),
            session_channel=_text("YAAIF_SESSION_CHANNEL"),
            user_id=_text("YAAIF_USER_ID"),
            agent_id=_text("YAAIF_AGENT_ID"),
        ),
    )


def _text(key: str) -> str:
    return os.getenv(key, "").strip()


def _flag(key: str, default: bool) -> bool:
    raw = _text(key).lower()
    if not raw:
        return default
    if raw in {"1", "true", "yes", "on"}:
        return True
    if raw in {"0", "false", "no", "off"}:
        return False
    raise ConfigError(f"{key} must be true or false, got {raw!r}")


def _seconds(key: str, default: float) -> float:
    raw = _text(key)
    try:
        value = float(raw) if raw else default
    except ValueError:
        value = 0
    if value <= 0:
        raise ConfigError(f"{key} must be a positive number, got {raw!r}")
    return value
