# SPDX-License-Identifier: Apache-2.0
"""Regressao (I18N-O6): as rotas de intake L0, SCOPED e FULL limpavam a INBOX
com _strip_inbox_id, que apaga TODA linha de mesmo id, inclusive um residual
com [triage] valido ja existente (perda silenciosa, rc 0). Contrato: nada e
apagado em silencio; a invariante de item simultaneo recusa o intake.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[2] / "skills" / "tab_pendencias" / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import todo_intake as TI

_TODO = (
    "# TODO\n"
    "\n"
    "## Pendências\n"
    "\n"
    "| ID | Status | Descrição |\n"
    "|---|---|---|\n"
    "| A-1 | ⏳ Pendente | item existente |\n"
    "\n"
    "## INBOX (descobertas não priorizadas)\n"
    "\n"
    "- X-1: [triage since=2026-11-01 reason=missing-info cycles=0] residual valido antigo\n"
    "- X-1: descoberta original\n"
)

_FLAGS = {
    "L0": {"is_local": True},
    "SCOPED": {"is_scoped": True},
    "FULL": {"is_foundation": True},
}


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
        cwd=cwd, check=True, capture_output=True, text=True,
    )


@pytest.mark.parametrize("rota", sorted(_FLAGS))
def test_intake_preserva_residual_valido_de_mesmo_id(tmp_path, rota):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    todo = repo / "TODO.md"
    todo.write_text(_TODO, encoding="utf-8")
    _git(repo, "add", "TODO.md")
    _git(repo, "commit", "-q", "-m", "init")

    candidato = TI.WorkCandidate(
        candidate_id="X-1", description="novo item integrado",
        item_id="X-1", source="user", fields_complete=True,
        authority_ok=True, **_FLAGS[rota],
    )
    result = TI.run_intake(
        todo_path=str(todo), candidate=candidato, apply=True,
        enforce_clean_tree=False,
        skip_classifiable_ids=frozenset({"X-1"}),
    )

    # Integrar X-1 na tabela com residual valido X-1 na INBOX viola a
    # invariante "item simultaneo na tabela e na INBOX". O intake recusa antes
    # da escrita: sem perda silenciosa, TODO intacta.
    assert result.rc != 0, result.report_text
    assert "item simultaneo" in (result.error or ""), result.error
    assert todo.read_text(encoding="utf-8") == _TODO
