# SPDX-License-Identifier: Apache-2.0
"""Regressao: --drain com judgment `integrate` que cai em NEEDS_TRIAGE.

Bug: run_intake grava o residual [triage] com o MESMO id da linha de origem
da INBOX. A linha de origem ainda esta no TODO (so e removida apos o intake
OK). O pos-check do residual procurava a PRIMEIRA entrada com aquele id, que
era a linha antiga sem metadado valido, e levantava "residual INBOX gravado
sem metadado [triage] valido" depois de a linha parcial ja ter sido escrita.

Contrato testado: o drain termina sem IntakeError e a INBOX fica com um
residual de triagem valido para o id; a linha antiga nao sobrevive.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "skills" / "tab_pendencias" / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import todo_intake as TI
import todo_lib as L

_TODO_INICIAL = (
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
    "- X-1: descoberta original\n"
)


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
        cwd=cwd, check=True, capture_output=True, text=True,
    )


def _repo_com_todo(base: Path) -> Path:
    repo = base / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    todo = repo / "TODO.md"
    todo.write_text(_TODO_INICIAL, encoding="utf-8")
    _git(repo, "add", "TODO.md")
    _git(repo, "commit", "-q", "-m", "init")
    return todo


def _judgment_integrate_sem_fonte_valida() -> dict:
    # source "inbox" nao esta em VALID_SOURCES -> rota NEEDS_TRIAGE
    return {
        "action": "integrate",
        "items": [{
            "item_id": "X-1",
            "candidate_id": "X-1",
            "description": "descoberta original",
            "source": "inbox",
            "fields_complete": False,
        }],
    }


def test_drain_integrate_em_needs_triage_nao_falha_no_postcheck(tmp_path):
    todo = _repo_com_todo(tmp_path)

    result = TI.run_drain(
        todo_path=str(todo), apply=True,
        judgments={"X-1": _judgment_integrate_sem_fonte_valida()},
    )

    assert result.error is None, result.error
    assert result.rc == 0, result.report_text

    escrito = todo.read_text(encoding="utf-8")
    entries = L.inbox_entries(escrito)
    residuais = [e for e in entries if e.get("id") == "X-1"]
    assert len(residuais) == 1, "a linha de origem deve ser substituida pelo residual"
    assert residuais[0]["triage"]["valid"] is True
    linhas_x1 = [ln for ln in escrito.split("\n") if ln.startswith("- X-1:")]
    assert len(linhas_x1) == 1
    assert linhas_x1[0].startswith("- X-1: [triage "), "a linha antiga sem triagem nao pode sobreviver"


def test_postcheck_nao_aceita_residual_antigo_com_mesmo_id(tmp_path, monkeypatch):
    """Regressao: existe residual VALIDO antigo com o mesmo id e o residual
    recem-gravado sai sem [triage]. O pos-check antigo usava validas[-1], que
    pegava o residual antigo, passava, e o strip pos-intake apagava o residual
    novo (classificavel) sem erro. O pos-check deve verificar a linha que o
    proprio drain gravou: se ela nao tem [triage] valido, falha com rc != 0 e
    a TODO fica como estava.

    Forca o residual sem triage substituindo o builder da linha (simula o
    defeito de _build_inbox_line); o restante do fluxo e o real.
    """
    _TODO_COM_RESIDUAL_ANTIGO = (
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
        "- X-1: [triage since=2026-11-01 reason=missing-info cycles=0] residual antigo valido\n"
        "- X-1: descoberta original\n"
    )
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    todo = repo / "TODO.md"
    todo.write_text(_TODO_COM_RESIDUAL_ANTIGO, encoding="utf-8")
    _git(repo, "add", "TODO.md")
    _git(repo, "commit", "-q", "-m", "init")

    def _linha_sem_triage(candidate, route):
        return f"- {candidate.item_id}: {candidate.description}"

    monkeypatch.setattr(TI, "_build_inbox_line", _linha_sem_triage)

    result = TI.run_drain(
        todo_path=str(todo), apply=True,
        judgments={"X-1": _judgment_integrate_sem_fonte_valida()},
    )

    assert result.rc != 0, result.report_text
    assert todo.read_text(encoding="utf-8") == _TODO_COM_RESIDUAL_ANTIGO
