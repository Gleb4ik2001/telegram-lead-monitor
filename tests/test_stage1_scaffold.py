from pathlib import Path

from app.cli import cmd_doctor, cmd_init
from app.config import load_settings, load_sources_config, parse_dotenv_file
from app.redaction import redact_text


def test_env_example_has_empty_values(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    env_example = repo_root / ".env.example"
    assert env_example.exists()

    for line in env_example.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        assert "=" in stripped
        _, val = stripped.split("=", 1)
        assert val.strip() == ""


def test_sources_example_has_empty_allowlist() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    cfg = load_sources_config(repo_root / "config" / "sources.example.yml")
    assert cfg.capture.include_dialogs == []
    assert cfg.capture.include_private_dialogs is False


def test_init_and_doctor_do_not_create_env_or_leak_secrets(tmp_path: Path, capsys) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    for folder in ("config", "shared"):
        src = repo_root / folder
        if src.exists():
            for file in src.rglob("*"):
                if file.is_file():
                    rel = file.relative_to(repo_root)
                    target = tmp_path / rel
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_text(file.read_text(encoding="utf-8"), encoding="utf-8")

    rc_init = cmd_init(tmp_path)
    assert rc_init == 0
    _ = capsys.readouterr()
    assert not (tmp_path / ".env").exists()

    (tmp_path / ".env").write_text(
        "TELEGRAM_BOT_TOKEN=123456789:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi\n"
        "TELEGRAM_API_ID=987654\n"
        "TELEGRAM_API_HASH=super_secret_hash_value\n",
        encoding="utf-8",
    )
    parsed = parse_dotenv_file(tmp_path / ".env")
    assert parsed["TELEGRAM_API_ID"] == "987654"

    rc_doc = cmd_doctor(tmp_path)
    assert rc_doc == 0
    out = capsys.readouterr().out
    assert "super_secret_hash_value" not in out
    assert "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi" not in out
    assert '"telegram_api_id_valid": true' in out


def test_redact_text_masks_token_and_kv() -> None:
    sample = "token=123456789:ABCDEFghijklmnopQRSTuvwxyz12345 API_HASH=my_secret_123"
    masked = redact_text(sample)
    assert "my_secret_123" not in masked
    assert "ABCDEFghijklmnopQRSTuvwxyz12345" not in masked