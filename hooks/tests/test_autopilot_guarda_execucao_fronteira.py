"""Fronteira da leitura do script de bandeira: verbos somente leitura, caminho do verbo e cadeia.

(1) rg sai da lista de leitura (--pre executa comando). (2) Verbo de leitura vale so como nome
simples ou caminho absoluto sob /usr/bin ou /bin. (3) Mencao ao script numa invocacao e outra
invocacao que inicia shell, interpretador lendo stdin, source, . ou eval: nega.
Residual declarado: mesmo uid do agente; o controle real e o lado do lider (P12b), R-06.
"""
from __future__ import annotations

import autopilot_guarda as guarda
import pytest

CFG = "/home/user/.claude"
SCRIPT = "/home/user/.claude/autonomo_mode.py"


@pytest.fixture
def sem_bandeira(monkeypatch):
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd: False)


def _negou(comando: str) -> bool:
    entrada = {"tool_name": "Bash", "tool_input": {"command": comando}, "cwd": "/proj"}
    saida = guarda.decide(entrada, config_dir=CFG)
    return saida is not None and saida["hookSpecificOutput"]["permissionDecision"] == "deny"


NEGADOS = [
    # (1) rg fora da leitura somente
    f"rg --pre sh autonomo_mode {SCRIPT}",
    f"rg autonomo_mode {SCRIPT}",
    # (2) verbo de leitura com caminho que nao e /usr/bin nem /bin
    f"./cat {SCRIPT}",
    f"/tmp/x/cat {SCRIPT}",
    f"/tmp/x/grep -n autonomo_mode {SCRIPT}",
    # (3) mencao + shell, interpretador lendo stdin, source, . ou eval em outra invocacao
    f"cat {SCRIPT} | sh",
    f"grep -n autonomo_mode {SCRIPT} | bash",
    f"head {SCRIPT} | python3 -",
    f"cat {SCRIPT} | python3",
    f"cat {SCRIPT}; source /tmp/x.sh",
    f"cat {SCRIPT} && eval \"$X\"",
    f"cat {SCRIPT} && . /tmp/x.sh",
    f"cat {SCRIPT}; sh /tmp/x",
]

LIVRES = [
    f"cat {SCRIPT}",
    f"/usr/bin/cat {SCRIPT}",
    f"/bin/cat {SCRIPT}",
    f"/usr/bin/grep -n autonomo_mode {SCRIPT}",
    f"grep -n autonomo_mode {SCRIPT} | wc -l",
    f"env cat {SCRIPT}",
    f"timeout 5 cat {SCRIPT}",
    f"nice -n 5 cat {SCRIPT}",
    "ls /tmp | grep x; echo ok",
    f"FOO=1 cat {SCRIPT}",
    f"(cat {SCRIPT})",
]


@pytest.mark.parametrize("comando", NEGADOS)
def test_fronteira_negada_sem_bandeira(sem_bandeira, comando):
    assert _negou(comando), comando


@pytest.mark.parametrize("comando", LIVRES)
def test_leitura_com_verbo_de_fronteira_livre_sem_bandeira(sem_bandeira, comando):
    entrada = {"tool_name": "Bash", "tool_input": {"command": comando}, "cwd": "/proj"}
    assert guarda.decide(entrada, config_dir=CFG) is None, comando
