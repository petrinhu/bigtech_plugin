"""Templates that the user copies: no local path, no e-mail, and the fields that the intake reads."""
from __future__ import annotations

from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def test_vault_templates_exist_and_are_path_clean():
    import re
    email_re = re.compile(r"(?i)\b[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}\b")
    paths = [
        REPO / "templates" / "vault" / "CLAUDE.md.fragment.md",
        REPO / "templates" / "vault" / "tabela-pendencias-frescor.overlay.md",
        REPO / "templates" / "vault" / "settings.sanitized.hook-snippet.json",
        REPO / "templates" / "agents" / "implementer-discovery-contract.md",
    ]
    for p in paths:
        assert p.is_file(), f"missing {p}"
        blob = p.read_text(encoding="utf-8")
        assert "/home/" not in blob
        assert not email_re.search(blob), f"email in {p}"


def test_settings_snippet_relative_hook_path():
    text = (
        REPO / "templates" / "vault" / "settings.sanitized.hook-snippet.json"
    ).read_text(encoding="utf-8")
    assert "skills/tab_pendencias/tools/hooks/tab_pendencias_reminder.py" in text
    assert "$HOME" not in text
    assert "/home/" not in text
    # command nao e absoluto
    import json
    data = json.loads(text)
    raw = json.dumps(data.get("hooks", {}))
    assert "python3 skills/tab_pendencias/" in raw


def test_implementer_contract_has_discovered_work_fields():
    text = (
        REPO / "templates" / "agents" / "implementer-discovery-contract.md"
    ).read_text(encoding="utf-8")
    for field in (
        "DISCOVERED_WORK",
        "source_item:",
        "description:",
        "evidence:",
        "known_dependencies:",
        "blast_radius:",
    ):
        assert field in text
    assert "**do not** record in the inbox" in text.casefold()
