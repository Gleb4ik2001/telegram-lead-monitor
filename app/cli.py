from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

import httpx

from app.config import load_settings, load_sources_config, load_yaml_dict
from app.redaction import redact_text


def _copy_if_missing(src: Path, dst: Path, created: list[str], skipped: list[str]) -> None:
    if dst.exists():
        skipped.append(str(dst))
        return
    if src.exists():
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
        created.append(str(dst))


def cmd_init(project_root: Path) -> int:
    """Create local config files and runtime directories without overwriting existing files."""
    created: list[str] = []
    skipped: list[str] = []

    for rel_dir in ("app", "config", "shared", "migrations", "systemd", "scripts", "tests", "data", "logs"):
        target_dir = project_root / rel_dir
        if not target_dir.exists():
            target_dir.mkdir(parents=True, exist_ok=True)
            created.append(str(target_dir))

    _copy_if_missing(project_root / "config" / "sources.example.yml", project_root / "config" / "sources.yml", created, skipped)

    rules_path = project_root / "config" / "rules.yml"
    if not rules_path.exists():
        rules_path.write_text(
            "lead_criteria:\n  min_confidence: 0.7\ndelivery:\n  dry_run_default: true\n",
            encoding="utf-8",
        )
        created.append(str(rules_path))
    else:
        skipped.append(str(rules_path))

    print(json.dumps({"command": "init", "status": "ok", "created": created, "skipped": skipped}, ensure_ascii=False))
    return 0


def _check_bot_get_me(token: str) -> dict[str, Any]:
    if not token:
        return {"token_present": False, "get_me_ok": False, "bot_username": None, "status": "missing_token"}
    url = f"https://api.telegram.org/bot{token}/getMe"
    try:
        resp = httpx.get(url, timeout=5.0)
        payload = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
        if resp.status_code == 200 and payload.get("ok") is True:
            result = payload.get("result") or {}
            return {
                "token_present": True,
                "get_me_ok": True,
                "bot_username": result.get("username"),
                "status": "ok",
            }
        return {
            "token_present": True,
            "get_me_ok": False,
            "bot_username": None,
            "status": f"http_{resp.status_code}",
        }
    except Exception as exc:
        return {
            "token_present": True,
            "get_me_ok": False,
            "bot_username": None,
            "status": redact_text(type(exc).__name__),
        }


def cmd_doctor(project_root: Path) -> int:
    """Safe diagnostic check that never prints secret values or PII."""
    settings = load_settings(project_root)

    api_id_raw = settings.telegram_api_id.strip()
    api_id_valid = api_id_raw.isdigit() and int(api_id_raw) > 0
    api_hash_present = bool(settings.telegram_api_hash.strip())

    missing_fields: list[str] = []
    if not settings.telegram_bot_token.strip():
        missing_fields.append("TELEGRAM_BOT_TOKEN")
    if not api_id_valid:
        missing_fields.append("TELEGRAM_API_ID")
    if not api_hash_present:
        missing_fields.append("TELEGRAM_API_HASH")

    env_exists = settings.env_file.exists()
    env_mode_octal: str | None = None
    if env_exists and hasattr(os, "stat"):
        try:
            env_mode_octal = oct(settings.env_file.stat().st_mode & 0o777)
        except OSError:
            env_mode_octal = None

    session_path = project_root / settings.telegram_session_path
    session_exists = session_path.exists()

    sources_path = project_root / settings.sources_config_path
    rules_path = project_root / settings.rules_config_path
    sources_cfg = load_sources_config(sources_path if sources_path.exists() else project_root / "config" / "sources.example.yml")
    rules_raw = load_yaml_dict(rules_path)

    bot_check = _check_bot_get_me(settings.telegram_bot_token.strip())

    report = {
        "command": "doctor",
        "python_version": sys.version.split()[0],
        "platform": sys.platform,
        "env_file_present": env_exists,
        "env_permissions": env_mode_octal,
        "telegram_bot_token_present": bool(settings.telegram_bot_token.strip()),
        "telegram_api_id_valid": api_id_valid,
        "telegram_api_hash_present": api_hash_present,
        "missing_or_invalid_fields": missing_fields,
        "session_file_present": session_exists,
        "account_authorized": False,
        "sources_include_count": len(sources_cfg.capture.include_dialogs),
        "include_private_dialogs": sources_cfg.capture.include_private_dialogs,
        "rules_loaded": bool(rules_raw),
        "llm_backend": settings.llm_backend,
        "bot_check": bot_check,
    }
    print(redact_text(json.dumps(report, ensure_ascii=False, indent=2)))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="app.cli", description="Telegram Lead Monitor CLI")
    sub = parser.add_subparsers(dest="subcommand", required=True)

    sub.add_parser("init", help="Initialize local directories and non-secret configs")
    sub.add_parser("doctor", help="Run safe environment and configuration checks")
    return parser


def main(argv: list[str] | None = None) -> int:
    project_root = Path.cwd()
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.subcommand == "init":
        return cmd_init(project_root)
    if args.subcommand == "doctor":
        return cmd_doctor(project_root)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())