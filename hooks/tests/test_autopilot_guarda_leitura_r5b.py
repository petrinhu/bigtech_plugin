"""Rodada 5b (scanner, decisao 5): a leitura do escritor so e livre quando o comando inteiro e UMA
invocacao de leitura (cat, head, tail, grep, ls, wc, stat, file, diff), sem pipe, encadeamento,
substituicao, process substitution, redirecionamento ou crase. Composto que nomeia o escritor: nega.
"""
from __future__ import annotations

import pathlib

import autopilot_guarda as guarda
import pytest

PLUGIN = pathlib.Path(guarda.__file__).resolve().parents[1]
W = str(PLUGIN / "hooks" / "autopilot_flag.py")
CFG = "/home/user/.claude"


@pytest.fixture(params=["bandeira_off", "bandeira_on"])
def estado(request, monkeypatch):
    monkeypatch.setenv("HOME", "/home/user")
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd: request.param == "bandeira_on")
    return request.param


def _nega(comando: str) -> bool:
    saida = guarda.decide({"tool_name": "Bash", "tool_input": {"command": comando}, "cwd": "/proj"},
                          config_dir=CFG)
    return saida is not None and saida["hookSpecificOutput"]["permissionDecision"] == "deny"


VERMELHOS = [
    f"cat {W} | python3 -",
    f"cat {W} | sh",
    f"cat {W} | xargs python3",
    f"cat {W} && python3 {W}",
    f"python3 <(cat {W})",
    f"grep x {W}; python3 {W}",
    f"cat $(echo {W})",
    f"cat `echo {W}`",
    f"head -5 {W} > /tmp/x.py",
    f"cat {W} 2>&1 | sh",
]

VERDES = [
    f"cat {W}",
    f"grep -n def {W}",
    "ls -l hooks/",
    f"head -50 {W}",
]


@pytest.mark.parametrize("comando", VERMELHOS)
def test_composto_que_nomeia_o_escritor_negado(estado, comando):
    assert _nega(comando), comando


@pytest.mark.parametrize("comando", VERDES)
def test_leitura_simples_do_escritor_livre(estado, comando):
    assert not _nega(comando), comando
