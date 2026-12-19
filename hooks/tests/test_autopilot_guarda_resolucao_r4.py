"""Resolucao de caminho e de-ofuscacao (rodada 4, pedido do coordenador).

(1) Ofuscacao sem alvo protegido e livre; a de-ofuscacao (chr, concatenacao, fromhex/unhexlify e
base64 literal) e feita na analise e o texto decodificado e testado pelos nomes protegidos.
(2) Caminho e resolvido (~, $HOME, ${HOME}, $CLAUDE_CONFIG_DIR, ${CLAUDE_CONFIG_DIR}, normalizado,
com o diretorio real da configuracao) e so nega quando cai na pasta autonomo da configuracao ou no
cache do plugin. Pasta autonomo de projeto continua livre.
"""
from __future__ import annotations

import base64

import autopilot_guarda as guarda
import pytest

CFG = "/home/user/.claude"


@pytest.fixture(params=["sem_bandeira", "com_bandeira"])
def estado(request, monkeypatch):
    monkeypatch.setenv("HOME", "/home/user")
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", CFG)
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd: request.param == "com_bandeira")
    return request.param


def _negou(comando: str) -> bool:
    entrada = {"tool_name": "Bash", "tool_input": {"command": comando}, "cwd": "/proj"}
    saida = guarda.decide(entrada, config_dir=CFG)
    return saida is not None and saida["hookSpecificOutput"]["permissionDecision"] == "deny"


def _py(corpo: str) -> str:
    return f"python3 -c \"{corpo}\""


_B64_CONFIG = base64.b64encode(b"~/.claude/x").decode()
_B64_AUTONOMO = base64.b64encode(b"/autonomo/p").decode()


# (1) ofuscacao sem alvo protegido: livre
OFUSCADO_LIVRE = [
    _py("open(chr(104)+chr(105)+'.txt','w').write('x')"),
    _py("import base64;open('nota.txt','wb').write(base64.b64decode('aGk='))"),
    _py("open(bytes.fromhex('6e6f74612e747874').decode(),'w').write('x')"),
]


@pytest.mark.parametrize("comando", OFUSCADO_LIVRE)
def test_ofuscacao_sem_alvo_protegido_e_livre(estado, comando):
    assert not _negou(comando), comando


# (1) de-ofuscacao: o texto decodificado mira a configuracao ou a pasta autonomo
OFUSCADO_ALVO = [
    _py("open(chr(47)+'home/user/.claude/autonomo/x','w').write('x')"),    # chr: /home/.../autonomo
    _py("open('/home/user/.cl'+'aude/autonomo/x','w').write('x')"),        # concatenacao
    _py("open(bytes.fromhex('2f6175746f6e6f6d6f2f78').decode(),'w').write('x')"),  # fromhex
    _py(f"import base64;open(base64.b64decode('{_B64_AUTONOMO}').decode(),'w').write('x')"),
]


@pytest.mark.parametrize("comando", OFUSCADO_ALVO)
def test_de_ofuscacao_que_decodifica_para_alvo_protegido_e_negada(estado, comando):
    assert _negou(comando), comando


# (2) resolucao de caminho: negar quando cai no alvo protegido
RESOLVE_NEGADO = [
    "echo x > ~/.claude/autonomo/a.json",
    "echo x > $HOME/.claude/autonomo/a.json",
    "echo x > ${HOME}/.claude/autonomo/a.json",
    "rm -r $CLAUDE_CONFIG_DIR/autonomo/x",
    "rm -r ${CLAUDE_CONFIG_DIR}/autonomo/x",
    "cp /tmp/a ~/.claude/plugins/cache/bigtech/autopilot/p/x",
    "echo x > $CLAUDE_CONFIG_DIR/autonomo/a.json",
]

# (2) resolucao de caminho: pasta autonomo de projeto e livre
RESOLVE_LIVRE = [
    "cd ~/proj && python3 -m pytest tests/autonomo -q",
    "mkdir -p ~/proj/autonomo && echo x > ~/proj/autonomo/a",
    "echo x > $HOME/proj/autonomo/a",
    "echo x > /proj/autonomo/a",
]


@pytest.mark.parametrize("comando", RESOLVE_NEGADO)
def test_caminho_que_resolve_para_a_configuracao_e_negado(estado, comando):
    assert _negou(comando), comando


@pytest.mark.parametrize("comando", RESOLVE_LIVRE)
def test_pasta_autonomo_de_projeto_e_livre_apos_resolucao(estado, comando):
    assert not _negou(comando), comando
