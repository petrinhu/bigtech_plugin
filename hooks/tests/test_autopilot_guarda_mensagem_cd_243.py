"""AP-22 (2.4.3): so o texto da negacao do cd muda; o veredito nao muda.

A mensagem MOTIVO_CD_DESTINO ganha uma dica: quando o destino do cd e uma variavel, use um caminho
literal absoluto no cd, ou tire o cd e use caminhos absolutos. A dica nao diz que o comando esta
errado e nao libera pastas protegidas: o cd literal para a configuracao, o cache ou o plugin com
escrita segue negado com a mesma mensagem.
"""
from __future__ import annotations

import autopilot_guarda as guarda
import pytest

CFG = "/home/user/.claude"
PROJ = "/home/user/proj"
TRECHO_ANTIGO = ("escrita no mesmo comando que faz cd para a configuracao, o cache ou o plugin "
                 "nao e permitida")
DICA = "Se o destino do cd e uma variavel (cd $VAR), use no cd um caminho literal absoluto"


@pytest.fixture
def ambiente(monkeypatch):
    monkeypatch.setenv("HOME", "/home/user")
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)


@pytest.fixture(params=[True, False], ids=["bandeira_ligada", "bandeira_desligada"])
def bandeira(request, monkeypatch):
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd, *a, **k: request.param)
    return request.param


def _bash(comando: str) -> str | None:
    saida = guarda.decide({"tool_name": "Bash", "tool_input": {"command": comando}, "cwd": PROJ},
                          config_dir=CFG)
    return None if saida is None else saida["hookSpecificOutput"]["permissionDecisionReason"]


@pytest.mark.parametrize("comando", [
    "cd $VAR && echo x > autonomo/f.json",
    "cd $VAR; echo x > .claude/f.json",
    'cd "$DIR" && cp a .claude/skills/x.md',
])
def test_cd_com_variavel_negado_traz_a_dica(comando, ambiente, bandeira):
    motivo = _bash(comando)
    assert motivo is not None, comando
    assert TRECHO_ANTIGO in motivo, comando
    assert DICA in motivo, comando
    assert "tire o cd e use caminhos absolutos no comando" in motivo, comando


@pytest.mark.parametrize("comando", [
    "cd /home/user/.claude && echo x > skills/x.md",
    "cd ~/.claude && echo x > f.json",
    "cd $HOME/.claude && echo x > f.json",
])
def test_cd_literal_para_configuracao_com_escrita_segue_negado(comando, ambiente, bandeira):
    motivo = _bash(comando)
    assert motivo is not None, comando
    assert TRECHO_ANTIGO in motivo, comando


def test_mensagem_do_cd_mantem_o_trecho_antigo(ambiente):
    assert guarda.MOTIVO_CD_DESTINO.startswith(TRECHO_ANTIGO)
    assert DICA in guarda.MOTIVO_CD_DESTINO
