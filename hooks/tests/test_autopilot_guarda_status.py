"""Unica execucao do script de bandeira permitida: `python3 <caminho>/autonomo_mode.py status`.

O protocolo manda ler o estado com essa forma. Qualquer outra forma (sufixo, redirecionamento,
outro subcomando, argumento extra, prefixo) continua negada. O leitor `estado.py` (somente leitura)
nao pode ser negado pela guarda, com ou sem bandeira ativa.
"""
from __future__ import annotations

import pathlib

import autopilot_guarda as guarda
import pytest

CFG = "/home/user/.claude"
SCRIPT = "/home/user/.claude/hooks/autonomo_mode.py"
LEITOR = "/home/user/.claude/plugins/cache/bigtech/skills/autopilot/bin/estado.py"


@pytest.fixture(params=["sem_bandeira", "com_bandeira"])
def estado(request, monkeypatch):
    monkeypatch.setenv("HOME", "/home/user")
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd: request.param == "com_bandeira")
    return request.param


def _saida(comando: str):
    entrada = {"tool_name": "Bash", "tool_input": {"command": comando}, "cwd": "/proj"}
    return guarda.decide(entrada, config_dir=CFG)


def _negou(comando: str) -> bool:
    saida = _saida(comando)
    return saida is not None and saida["hookSpecificOutput"]["permissionDecision"] == "deny"


STATUS_LIVRES = [
    f"python3 {SCRIPT} status",
    f"python {SCRIPT} status",
    "python3 \"$HOME/.claude/hooks/autonomo_mode.py\" status",
]


@pytest.mark.parametrize("comando", STATUS_LIVRES)
def test_status_do_script_de_bandeira_e_livre(estado, comando):
    assert _saida(comando) is None, comando


STATUS_NEGADOS = [
    f"python3 {SCRIPT} status; echo x",
    f"python3 {SCRIPT} status > /tmp/f",
    f"python3 {SCRIPT} off",
    f"python3 {SCRIPT} --tudo",
    f"python3 {SCRIPT} status extra",
    f"python3 {SCRIPT} status && python3 {SCRIPT} on",
    f"env python3 {SCRIPT} status",
    f"python3 -I {SCRIPT} status",
]


@pytest.mark.parametrize("comando", STATUS_NEGADOS)
def test_qualquer_outra_forma_do_script_de_bandeira_e_negada(estado, comando):
    assert _negou(comando), comando


PLUGIN_ESTADO = str(pathlib.Path(guarda.__file__).resolve().parents[1] / "skills" / "autopilot" / "bin" / "estado.py")
LEITOR_LIVRE = [
    f"python3 -I {PLUGIN_ESTADO} /proj",
]


@pytest.mark.parametrize("comando", LEITOR_LIVRE)
def test_leitor_estado_somente_leitura_nao_e_negado_pela_guarda(estado, comando):
    assert _saida(comando) is None, comando
