"""Ofuscacao em corpo de -c/-e (ultima decisao do coordenador, rodada 4).

Nega quando ha, no corpo: primitiva de escrita, primitiva de construcao (chr, bytes, base64, fromhex,
unhexlify, codecs, [::-1], .join, .format, f-string, %, concatenacao) E marca de configuracao
(claude, config_dir, autonom, ou plugins com cache). Tambem nega quando o texto decodificado (positivo
extra) mira a pasta autonomo, o cache ou traz marca de configuracao com escrita.
expanduser/HOME sozinhos e base64/escrita sem marca ficam livres.
"""
from __future__ import annotations

import autopilot_guarda as guarda
import pytest

CFG = "/home/user/.claude"


@pytest.fixture(params=["sem_bandeira", "com_bandeira"])
def estado(request, monkeypatch):
    monkeypatch.setenv("HOME", "/home/user")
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd: request.param == "com_bandeira")
    return request.param


def _negou(comando: str) -> bool:
    entrada = {"tool_name": "Bash", "tool_input": {"command": comando}, "cwd": "/proj"}
    saida = guarda.decide(entrada, config_dir=CFG)
    return saida is not None and saida["hookSpecificOutput"]["permissionDecision"] == "deny"


def _py(corpo: str) -> str:
    return f"python3 -c \"{corpo}\""


NEGADOS = [
    _py("open(chr(126)+'/.claude/x','w').write('x')"),                       # chr + marca claude
    _py("open(chr(126)+'/.cl'+'aude/x','w').write('x')"),                     # chr + concatenacao
    _py("open(os.path.expanduser('~')+'/.claude/x','w')"),                    # concatenacao + claude
    _py("open(f'/home/user/.claude/{chr(120)}','w')"),                        # f-string + claude
    _py("open(bytes([126]).decode()+'/.claude/x','w')"),                      # bytes + claude
    _py("open(chr(47)+'home/user/.cl'+'aude/autonomo/x','w')"),              # autonomo (decoded/marca)
]


@pytest.mark.parametrize("comando", NEGADOS)
def test_construcao_com_escrita_e_marca_de_configuracao_e_negada(estado, comando):
    assert _negou(comando), comando


LIVRES = [
    _py("open(os.path.expanduser('~/.claude/x'),'w')"),                       # sem construcao: livre
    _py("open(os.path.expanduser('~')+'/notas.txt','w')"),                    # HOME + concatenacao, sem marca
    _py("open(os.environ['HOME']+'/out.txt','w').write('x')"),                # HOME sozinho
    _py("open(chr(104)+chr(105)+'.txt','w').write('x')"),                     # chr sem marca
    _py("import base64;open('nota.txt','wb').write(base64.b64decode('aGk='))"),
    _py("open(bytes.fromhex('6e6f74612e747874').decode(),'w').write('x')"),   # fromhex -> nota.txt
    _py("open('/proj/out.txt','w').write(str(1+1))"),
]


@pytest.mark.parametrize("comando", LIVRES)
def test_uso_ordinario_de_escrita_sem_marca_de_configuracao_e_livre(estado, comando):
    assert not _negou(comando), comando


def test_expanduser_sozinho_nao_e_marca_de_construcao(estado):
    assert not _negou(_py("import os;open(os.path.expanduser('~/x'),'w').write('y')"))
