"""Forma de leitura do escritor: `python3 <plugin>/hooks/autopilot_flag.py estado <cwd>` (rodada 4).

Isenta so a forma exata: interpretador (python/python3, -I opcional), caminho resolvido igual ao
hooks/autopilot_flag.py do plugin que o guarda esta, subcomando `estado`, no maximo um argumento de
caminho, sem cadeia, redirecionamento ou prefixo. Qualquer outro subcomando (on, off, ...), codigo
inline (-c) ou import do escritor com interpretador nega; o caminho do plugin nao e alvo protegido
na forma de leitura, mas o cache do plugin continua protegido.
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


def _negou(comando: str) -> bool:
    entrada = {"tool_name": "Bash", "tool_input": {"command": comando}, "cwd": "/proj"}
    saida = guarda.decide(entrada, config_dir=CFG)
    return saida is not None and saida["hookSpecificOutput"]["permissionDecision"] == "deny"


LIVRES = [
    f"python3 {FLAG} estado /proj",
    f'python3 "{FLAG}" estado "$PWD"',
    f"python3 -I {FLAG} estado",
]

NEGADOS = [
    f"python3 {FLAG} estado /proj ; rm -f /proj/x",
    f"python3 {FLAG} estado /proj > /tmp/f",
    f"python3 {FLAG} estado /proj extra_a extra_b",
    f"python3 {FLAG} on /proj",
    f"python3 {FLAG} off",
    f"python3 {FLAG} aplicar /proj",
    f"env python3 {FLAG} estado /proj",
    "python3 -c \"import autopilot_flag; autopilot_flag.aplicar_ordem('/x','/autopilot --on')\"",
    f"python3 -c \"import sys; sys.path.insert(0,'{PLUGIN}/hooks'); import autopilot_flag\"",
]


@pytest.mark.parametrize("comando", LIVRES)
def test_forma_estado_do_escritor_no_caminho_exato_e_livre(estado, comando):
    assert not _negou(comando), comando


@pytest.mark.parametrize("comando", NEGADOS)
def test_outra_forma_com_o_escritor_e_negada(estado, comando):
    assert _negou(comando), comando


def test_estado_com_basename_igual_em_outro_lugar_e_livre_rev6():
    # rev. 6 (O-07): leitura de estado por basename exato, em qualquer caminho (so le).
    assert guarda._flag_exato("python3 /tmp/x/autopilot_flag.py estado /proj", guarda._ctx(CFG, "/proj"))
    assert guarda._flag_exato(f"python3 {FLAG} estado /proj", guarda._ctx(CFG, "/proj"))
    assert not guarda._flag_exato("python3 /tmp/x/outro.py estado /proj", guarda._ctx(CFG, "/proj"))


def test_forma_estado_no_cache_do_plugin_e_livre_na_forma_exata(estado, monkeypatch):
    # O plugin instalado roda do cache protegido: a forma exata do caminho resolvido e isenta da
    # regra de alvo protegido; o resto do cache continua protegido.
    cache = "/home/user/.claude/plugins/cache/bigtech/autopilot/hooks/autopilot_flag.py"
    monkeypatch.setattr(guarda, "PLUGIN_FLAG", cache)
    assert not _negou(f"python3 {cache} estado /proj")
    assert _negou("python3 /home/user/.claude/plugins/cache/bigtech/autopilot/hooks/outro.py estado /proj")
