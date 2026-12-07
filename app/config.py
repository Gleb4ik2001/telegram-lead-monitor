from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field


class CaptureConfig(BaseModel):
    include_dialogs: list[str | int] = Field(default_factory=list)
    exclude_dialogs: list[str | int] = Field(default_factory=list)
    include_private_dialogs: bool = False
    include_edits: bool = True
    include_replies: bool = True


class LimitsConfig(BaseModel):
    backfill_per_dialog: int = Field(default=50, ge=1, le=1000)
    batch_size: int = Field(default=20, ge=1, le=200)


class SourcesConfig(BaseModel):
    capture: CaptureConfig = Field(default_factory=CaptureConfig)
    limits: LimitsConfig = Field(default_factory=LimitsConfig)


class AppSettings(BaseModel):
    project_root: Path
    env_file: Path
    telegram_bot_token: str = ""
    telegram_api_id: str = ""
    telegram_api_hash: str = ""
    telegram_session_path: str = "data/user_session.sqlite"
    telegram_dest_chat_id: str = ""
    telegram_dest_topic_id: str = ""
    telegram_allowed_user_ids: str = ""
    llm_backend: str = "fake"
    codex_command: str = "codex exec"
    claude_command: str = "claude -p"
    sqlite_path: str = "data/lead_monitor.sqlite3"
    sources_config_path: str = "config/sources.yml"
    rules_config_path: str = "config/rules.yml"


def parse_dotenv_file(path: Path) -> dict[str, str]:
    """Read KEY=VALUE pairs from a dotenv file without executing shell code."""
    values: dict[str, str] = {}
    if not path.exists() or not path.is_file():
        return values

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, raw_val = line.split("=", 1)
        key = key.strip()
        val = raw_val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
            val = val[1:-1]
        values[key] = val
    return values


def load_settings(project_root: Path) -> AppSettings:
    env_path = project_root / ".env"
    file_vars = parse_dotenv_file(env_path)

    def get_val(name: str, default: str = "") -> str:
        if name in file_vars and file_vars[name] != "":
            return file_vars[name]
        env_val = os.environ.get(name, "")
        if env_val != "":
            return env_val
        return default

    return AppSettings(
        project_root=project_root,
        env_file=env_path,
        telegram_bot_token=get_val("TELEGRAM_BOT_TOKEN", ""),
        telegram_api_id=get_val("TELEGRAM_API_ID", ""),
        telegram_api_hash=get_val("TELEGRAM_API_HASH", ""),
        telegram_session_path=get_val("TELEGRAM_SESSION_PATH", "data/user_session.sqlite"),
        telegram_dest_chat_id=get_val("TELEGRAM_DEST_CHAT_ID", ""),
        telegram_dest_topic_id=get_val("TELEGRAM_DEST_TOPIC_ID", ""),
        telegram_allowed_user_ids=get_val("TELEGRAM_ALLOWED_USER_IDS", ""),
        llm_backend=get_val("LLM_BACKEND", "fake"),
        codex_command=get_val("CODEX_COMMAND", "codex exec"),
        claude_command=get_val("CLAUDE_COMMAND", "claude -p"),
        sqlite_path=get_val("SQLITE_PATH", "data/lead_monitor.sqlite3"),
        sources_config_path=get_val("SOURCES_CONFIG_PATH", "config/sources.yml"),
        rules_config_path=get_val("RULES_CONFIG_PATH", "config/rules.yml"),
    )


def load_yaml_dict(path: Path) -> dict[str, Any]:
    if not path.exists() or not path.is_file():
        return {}
    content = yaml.safe_load(path.read_text(encoding="utf-8"))
    return content if isinstance(content, dict) else {}


def load_sources_config(path: Path) -> SourcesConfig:
    raw = load_yaml_dict(path)
    return SourcesConfig.model_validate(raw)