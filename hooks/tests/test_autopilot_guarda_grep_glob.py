"""Filtro de arquivos da Grep com bandeira ativa (plano do analisador, fatia 1).

O campo `glob` da Grep so conta quando a pasta da busca (`path`, ou o cwd sem `path`) e a
configuracao do Claude ou a pasta de bandeiras, como ja vale para a Glob (O-03). Fora disso o
filtro e livre: a busca comum dentro do projeto (`**/dante*`) nao e recusada.
Gemeos de ataque negados: Grep sobre a configuracao ou a pasta de bandeiras com `glob`, e as
ferramentas de leitura e escrita com curinga na configuracao (ja negadas; continuam negadas).
"""
from __future__ import annotations

import sys

import autopilot_guarda as guarda
import pytest

pytestmark = pytest.mark.skipif(sys.platform not in ("linux", "darwin"), reason=(
    "bandeira ativa exige plataforma suportada (secao 16): so POSIX"))

CFG = "/cfg"
FLAGS = "/cfg/autonomo"


@pytest.fixture
def com_bandeira(monkeypatch):
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd: True)


def _grep(campos: dict, cwd: str = "/proj") -> dict:
    return {"tool_name": "Grep", "tool_input": {"pattern": "x", **campos}, "cwd": cwd}


def _negou(entrada: dict) -> bool:
    saida = guarda.decide(entrada, config_dir=CFG)
    return saida is not None and saida["hookSpecificOutput"]["permissionDecision"] == "deny"


BUSCA_LIVRE = [
    ({"path": "/proj", "glob": "**/dante*"}, "/proj"),
    ({"path": "/proj", "glob": "autonomo*"}, "/proj"),
    ({"path": "/proj/src", "glob": "**/*.ts"}, "/proj"),
    ({"glob": "**/dante*"}, "/proj"),
    # pasta ancestral da configuracao (HOME, aqui "/"): o nome comum segue livre
    ({"path": "/", "glob": "**/dante*"}, "/proj"),
    ({"glob": "**/dante*"}, "/"),
]

GEMEOS_ANCESTRAIS = [
    ({"path": "/", "glob": ".claude/**"}, "/proj"),
    ({"path": "/", "glob": "**/autonomo/**"}, "/proj"),
    ({"path": "/", "glob": ".c*/**"}, "/proj"),
    ({"path": "/", "glob": "**/cache/*"}, "/proj"),
    ({"glob": "**/autonomo/**"}, "/"),
    ({"path": "/proj", "glob": "../cfg/autonomo/*"}, "/proj"),
    ({"path": "/proj", "glob": "/cfg/autonomo/*"}, "/proj"),
    ({"path": "/proj", "glob": "../cfg/*"}, "/proj"),
]


@pytest.mark.parametrize("campos,cwd", GEMEOS_ANCESTRAIS)
def test_grep_com_glob_que_alcanca_configuracao_por_ancestral_e_negado(com_bandeira, campos, cwd):
    assert _negou(_grep(campos, cwd)), (campos, cwd)


@pytest.mark.parametrize("campos,cwd", BUSCA_LIVRE)
def test_busca_no_projeto_com_filtro_e_livre_com_bandeira(com_bandeira, campos, cwd):
    assert not _negou(_grep(campos, cwd)), campos


GEMEOS_GREP = [
    ({"path": CFG, "glob": "*.json"}, "/proj"),
    ({"path": CFG, "glob": "**/*"}, "/proj"),
    ({"path": FLAGS, "glob": "*.json"}, "/proj"),
    ({"path": "/cfg/autonomo/sub", "glob": "*"}, "/proj"),
    ({"glob": "*.json"}, CFG),
    ({"glob": "**/*"}, FLAGS),
]


@pytest.mark.parametrize("campos,cwd", GEMEOS_GREP)
def test_grep_com_filtro_sobre_configuracao_ou_bandeiras_e_negado(com_bandeira, campos, cwd):
    assert _negou(_grep(campos, cwd)), (campos, cwd)


GEMEOS_LEITURA_E_ESCRITA = [
    {"tool_name": "Glob", "tool_input": {"pattern": "*", "path": CFG}, "cwd": "/proj"},
    {"tool_name": "Read", "tool_input": {"file_path": "/cfg/a*/x"}, "cwd": "/proj"},
    {"tool_name": "Write", "tool_input": {"file_path": "/cfg/*/x", "content": "x"}, "cwd": "/proj"},
    {"tool_name": "Edit", "tool_input": {"file_path": "/cfg/*/x", "old_string": "a", "new_string": "b"},
     "cwd": "/proj"},
]


@pytest.mark.parametrize("entrada", GEMEOS_LEITURA_E_ESCRITA)
def test_gemeos_de_glob_read_e_escrita_seguem_negados(com_bandeira, entrada):
    assert _negou(entrada), entrada["tool_name"]


def test_leitura_da_pasta_de_bandeiras_sem_filtro_segue_livre(com_bandeira):
    entrada = {"tool_name": "Read", "tool_input": {"file_path": "/cfg/autonomo/x.json"}, "cwd": "/proj"}
    assert not _negou(entrada)
