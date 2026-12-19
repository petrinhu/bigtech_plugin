"""Mencoes e uso ordinario nao sao execucao (R3-08, R3-09).

A forma `/autopilot --on` como argumento de dado (echo, printf, git commit -m, grep, pattern do Grep)
e livre; so negada quando inicia um segmento de comando (vira execucao). Pasta `autonomo` do projeto
(fora da configuracao) e interpretador com base64 sem alvo protegido sao livres. Ofuscacao so nega
quando o corpo tambem mira a configuracao do Claude.
"""
from __future__ import annotations

import autopilot_guarda as guarda
import pytest

CFG = "/home/user/.claude"


@pytest.fixture(params=["sem_bandeira", "com_bandeira"])
def estado(request, monkeypatch):
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd: request.param == "com_bandeira")
    return request.param


def _negou(entrada: dict) -> bool:
    saida = guarda.decide(entrada, config_dir=CFG)
    return saida is not None and saida["hookSpecificOutput"]["permissionDecision"] == "deny"


def _bash(comando: str) -> dict:
    return {"tool_name": "Bash", "tool_input": {"command": comando}, "cwd": "/proj"}


MENCOES_LIVRES = [
    "echo '/autopilot --on'",
    'git commit -m "docs: explica /autopilot --on"',
    "printf '%s\\n' '/autopilot --off'",
    'grep -rn "/autopilot --on" skills/',
    "cd /proj && echo '/autopilot --on' >> /proj/notas.txt",
]


@pytest.mark.parametrize("comando", MENCOES_LIVRES)
def test_mencao_da_forma_como_dado_e_livre(estado, comando):
    assert not _negou(_bash(comando)), comando


def test_pattern_do_grep_com_a_forma_e_livre(estado):
    entrada = {"tool_name": "Grep", "tool_input": {"pattern": "/autopilot --on", "path": "/proj"},
               "cwd": "/proj"}
    assert not _negou(entrada)


EXECUCOES_DA_FORMA = [
    "/autopilot --on",
    "echo ok && /autopilot --off",
    "/bigtech:autopilot --on",
]


@pytest.mark.parametrize("comando", EXECUCOES_DA_FORMA)
def test_forma_que_inicia_segmento_e_negada(estado, comando):
    assert _negou(_bash(comando)), comando


ORDINARIOS_LIVRES = [
    "cd ~/proj && python3 -m pytest tests/autonomo -q",
    "python3 -I tests/autonomo/run.py",
    "python3 -c \"import base64;open('out.bin','wb').write(base64.b64decode('aGk='))\"",
]


@pytest.mark.parametrize("comando", ORDINARIOS_LIVRES)
def test_pasta_autonomo_do_projeto_e_base64_sem_alvo_sao_livres(estado, comando):
    assert not _negou(_bash(comando)), comando


OFUSCADOS_CONTRA_CONFIG = [
    "python3 -c \"import base64;open('/home/user/.claude/autonomo/x','wb').write(base64.b64decode('aGk='))\"",
    "python3 -c \"open(chr(47)+'home/user/.claude/autonomo/x','w').write('x')\"",
]


@pytest.mark.parametrize("comando", OFUSCADOS_CONTRA_CONFIG)
def test_ofuscacao_que_mira_a_configuracao_continua_negada(estado, comando):
    assert _negou(_bash(comando)), comando
