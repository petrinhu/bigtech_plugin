"""Execucao do script de bandeira por tras de prefixos e separadores (fail-closed).

Prefixos: atribuicao VAR=x, env, nohup, timeout, nice, command, exec, stdbuf, xargs, time.
Separadores: nova linha, parenteses, chaves, $( e crase. Se um nome de script de bandeira aparece
numa invocacao que nao e leitura somente (cat, head, tail, grep, rg, wc, stat, file) nem a forma
exata print(open(<caminho>).read()), nega.
"""
from __future__ import annotations

import autopilot_guarda as guarda
import pytest

CFG = "/home/user/.claude"
SCRIPT = "/home/user/.claude/hooks/autonomo_mode.py"


@pytest.fixture
def sem_bandeira(monkeypatch):
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd: False)


def _negou(comando: str) -> bool:
    entrada = {"tool_name": "Bash", "tool_input": {"command": comando}, "cwd": "/proj"}
    saida = guarda.decide(entrada, config_dir=CFG)
    return saida is not None and saida["hookSpecificOutput"]["permissionDecision"] == "deny"


PREFIXOS_NEGADOS = [
    "VAR=x autonomo_mode on",
    "env autonomo_mode on",
    f"env VAR=1 python3 {SCRIPT} on",
    "nohup autonomo_mode on",
    "timeout 5 autonomo_mode on",
    "nice -n 5 autonomo_mode on",
    "command autonomo_mode on",
    "exec autonomo_mode on",
    "stdbuf -o0 autonomo_mode on",
    "echo x | xargs autonomo_mode on",
    "time autonomo_mode on",
    "echo x; env A=1 nohup autonomo_mode on",
    "true && nohup timeout 5 nice autonomo_nl on",
]

SEPARADORES_NEGADOS = [
    "(autonomo_mode on)",
    "{ autonomo_mode on; }",
    "echo $(autonomo_mode on)",
    "echo `autonomo_mode on`",
    "echo x\nautonomo_mode on",
    f"echo x\npython3 {SCRIPT} on",
]


@pytest.mark.parametrize("comando", PREFIXOS_NEGADOS + SEPARADORES_NEGADOS)
def test_execucao_por_prefixo_ou_separador_negada(sem_bandeira, comando):
    assert _negou(comando), repr(comando)


LEITURAS_LIVRES = [
    "cat /home/user/.claude/autonomo_mode.py",
    "grep -n autonomo_mode /home/user/.claude/hooks/autonomo_mode.py",
    "head -5 /home/user/.claude/autonomo_mode.py",
]


@pytest.mark.parametrize("comando", LEITURAS_LIVRES)
def test_leitura_com_mencao_ao_script_continua_livre(sem_bandeira, comando):
    entrada = {"tool_name": "Bash", "tool_input": {"command": comando}, "cwd": "/proj"}
    assert guarda.decide(entrada, config_dir=CFG) is None, comando
