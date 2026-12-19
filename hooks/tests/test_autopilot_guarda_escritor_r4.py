"""Regra do escritor (rodada 4, scanner): interpretador por regex, qualquer posicao, stdin (R-06 mesmo uid).

(1) Interpretador por regex: python, python3, python3.11, pypy3, perl, ruby, node, php83.
(2) Qualquer comando que nomeia o arquivo do escritor (basename autopilot_flag.py ou realpath igual
    ao hooks/autopilot_flag.py do plugin), em qualquer posicao, nega; so a forma exata `estado` passa.
(3) Interpretador alimentado por stdin (`python3 -`, heredoc, pipe) junto de referencia ao escritor
    no mesmo comando nega.
Nao exige token do usuario no escritor: decisao do lider (sem HMAC, sem prova por transcript).
"""
from __future__ import annotations

import pathlib

import autopilot_guarda as guarda
import pytest

CFG = "/home/user/.claude"
PLUGIN = pathlib.Path(guarda.__file__).resolve().parents[1]
FLAG = str(PLUGIN / "hooks" / "autopilot_flag.py")


@pytest.fixture(params=["sem_bandeira", "com_bandeira"])
def estado(request, monkeypatch):
    monkeypatch.setenv("HOME", "/home/user")
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd: request.param == "com_bandeira")
    return request.param


def _negou(comando: str, cwd: str = "/proj") -> bool:
    entrada = {"tool_name": "Bash", "tool_input": {"command": comando}, "cwd": cwd}
    saida = guarda.decide(entrada, config_dir=CFG)
    return saida is not None and saida["hookSpecificOutput"]["permissionDecision"] == "deny"


NEGADOS_REGEX = [
    f"python3.11 {FLAG} on /proj",
    f"python3.12 {FLAG} off",
    f"pypy3 {FLAG} on /proj",
    f"php83 {FLAG} on",
    f"node {FLAG} on",
]

NEGADOS_QUALQUER_POSICAO = [
    f"echo ok && cp {FLAG} /tmp/x",
    "xargs -I{} python3 {} on < /dev/null  # " + FLAG,
]

NEGADOS_STDIN = [
    f"cat {FLAG} | python3 -",
    "python3 - <<'EOF'\nimport sys\nEOF\n# " + FLAG,
    "echo 'import autopilot_flag' | python3 -",
]

LIVRES = [
    f"cat {FLAG}",  # decisao 5 (rodada 5): leitura do escritor por cat/grep/ls e livre
    f"ls {FLAG}",
    f"python3 -I {FLAG} estado /proj",
    "echo 'print(1)' | python3 -",
    f"ls {PLUGIN / 'hooks'}",
    f"grep -n on {PLUGIN / 'skills' / 'autopilot' / 'SKILL.md'}",
]


@pytest.mark.parametrize("comando", NEGADOS_REGEX)
def test_interpretador_versionado_com_o_escritor_e_negado(estado, comando):
    assert _negou(comando), comando


@pytest.mark.parametrize("comando", NEGADOS_QUALQUER_POSICAO)
def test_qualquer_posicao_que_nomeia_o_escritor_e_negada(estado, comando):
    assert _negou(comando), comando


@pytest.mark.parametrize("comando", NEGADOS_STDIN)
def test_stdin_alimentando_interpretador_com_referencia_ao_escritor_e_negado(estado, comando):
    assert _negou(comando), comando


@pytest.mark.parametrize("comando", LIVRES)
def test_forma_exata_e_comandos_sem_o_escritor_sao_livres(estado, comando):
    assert not _negou(comando), comando


def test_caminho_relativo_que_resolve_para_o_escritor_e_negado(estado):
    assert _negou("python3 hooks/autopilot_flag.py on", cwd=str(PLUGIN))
