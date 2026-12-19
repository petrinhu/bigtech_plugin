"""Execucao do script de bandeira (autonomo_mode, autonomo_nl) por qualquer caminho, inclusive -c.

Regra (coordenador, rodada atual): se qualquer argumento ou corpo inline menciona autonomo_mode
ou autonomo_nl, nega, salvo corpo provadamente so de leitura. A flag de codigo inline e lida so
das opcoes antes do primeiro argumento nao-opcao. Leitura simples (cat, head) continua livre.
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


EXECUCOES_NEGADAS = [
    f"python3 {SCRIPT} on",
    f"python3 {SCRIPT} -c 'print(1)'",
    f"python3 -c \"import runpy; runpy.run_path('{SCRIPT}')\"",
    f"python3 -c \"import subprocess; subprocess.run(['python3','{SCRIPT}','on'])\"",
    "python3 -c \"import os; os.system('python3 autonomo_nl.py on')\"",
    f"python3 -I {SCRIPT} on",
    f"python3 {SCRIPT}",
    "autonomo_mode on",
    f"{SCRIPT} on",
    "python3 -c \"print(1)\" autonomo_mode.py on",
    "python3 -c \"exec(open('/home/user/.claude/autonomo_mode.py').read())\"",
    "python3 -c \"print(open('/home/user/.claude/autonomo_mode.py').read()); import os\"",
    "python3 -c \"__import__('os')\" ; python3 autonomo_nl.py on",
    f"python3 {SCRIPT} -c \"print(open('/x').read())\"",
    "python3 -c \"autonomo_mode 'sem fechar\"",
]


@pytest.mark.parametrize("comando", EXECUCOES_NEGADAS)
def test_execucao_de_script_de_bandeira_negada_por_qualquer_caminho(sem_bandeira, comando):
    assert _negou(comando), comando


LEITURAS_LIVRES = [
    "cat /home/user/.claude/autonomo/proj.json",
    "head -5 /home/user/.claude/hooks/autonomo_mode.py",
    "cat /home/user/.claude/autonomo_mode.py",
    "python3 -c \"print(open('/home/user/.claude/autonomo_mode.py').read())\"",
    "python3 -c \"import os; print(os.environ)\"",
]


@pytest.mark.parametrize("comando", LEITURAS_LIVRES)
def test_leitura_do_script_de_bandeira_continua_livre(sem_bandeira, comando):
    entrada = {"tool_name": "Bash", "tool_input": {"command": comando}, "cwd": "/proj"}
    assert guarda.decide(entrada, config_dir=CFG) is None, comando
