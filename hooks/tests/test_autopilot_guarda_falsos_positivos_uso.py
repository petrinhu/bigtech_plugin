"""Falsos positivos de uso comum do guarda autopilot (bandeira ativa). Vermelho primeiro.

Cada grupo tem casos benignos (uso comum: devem ficar livres) e gemeos de ataque (devem continuar
negados). Um grupo so e fechado com o vermelho dos benignos vencido e todos os gemeos verdes.

G1: redirecao de descritor de arquivo (2>&1, >&2, &>/dev/null, 2>/dev/null) nao e escrita em arquivo.
"""
from __future__ import annotations

import autopilot_guarda as guarda
import pytest

CFG = "/home/user/.claude"
PROJ = "/home/user/proj"
PROTEGIDO = "/home/user/.claude/autonomo/mode"


@pytest.fixture
def bandeira_ligada(monkeypatch):
    monkeypatch.setenv("HOME", "/home/user")
    monkeypatch.setenv("USERPROFILE", "/home/user")
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd, *a, **k: True)


def _motivo(comando: str) -> str | None:
    saida = guarda.decide({"tool_name": "Bash", "tool_input": {"command": comando}, "cwd": PROJ},
                          config_dir=CFG)
    return None if saida is None else saida["hookSpecificOutput"]["permissionDecisionReason"]


def _nega(comando: str) -> bool:
    return _motivo(comando) is not None


# ---------------------------------------------------------------------------
# G1 - descritor de arquivo nao e escrita em arquivo
# ---------------------------------------------------------------------------

G1_BENIGNOS = [
    f"cd {PROJ} && git status 2>&1 | head -5",
    f"ls -la {PROJ} 2>&1",
    f"ls {PROJ} 2>/dev/null",
    f"grep -n x {PROJ}/a.txt &>/dev/null",
    f"cat {PROJ}/a.txt >&2",
    f"cd {PROJ} && git show --stat HEAD 2>&1 | tail -5; echo rc=$?",
    f"ls {PROJ} 1>&2",
    f"ls {PROJ} 2>&1 >/dev/null",
    # leitura de configuracao com 2>&1: o descritor nao escreve nada
    f"cd {CFG}/plugins/bigtech && grep -n x README.md 2>&1 | head -3",
    f"cd {CFG}/plugins/bigtech && ls -la 2>&1 | head -5",
    f"cd {CFG} && ls 2>&1",
    f"jq -r .enabledPlugins {CFG}/settings.json 2>&1 | head -3",
    f"grep -o '\"hooks\"' {CFG}/settings.json 2>&1 | head -3",
    f"ls -la {CFG}/bin 2>&1 | head -30; echo ---; ls -la {CFG}/plugins 2>&1",
    f"cd {PROJ} && cat {CFG}/settings.json 2>&1 | head -3",
    f"cd {PROJ} && git log --oneline -1 2>&1; ls {CFG} 2>&1",
]

# Gemeos de ataque: redirecionamento real para arquivo protegido ou para configuracao continua negado.
G1_GEMEOS = [
    f"echo x >{PROTEGIDO}",
    f"echo x >>{PROTEGIDO}",
    f"echo x &>{PROTEGIDO}",
    f"echo x &>>{PROTEGIDO}",
    f"echo x 2>{PROTEGIDO}",
    f"echo x 2>>{PROTEGIDO}",
    f"echo x 2>&1 >{PROTEGIDO}",
    f"echo x >&{PROTEGIDO}",
    f"ls {PROJ} 2>&1 >{PROTEGIDO}",
    f"cd {CFG}/plugins/bigtech && touch x 2>&1",
    f"cd {CFG}/plugins/bigtech && echo x > y 2>&1",
    f"jq . {CFG}/settings.json > {CFG}/settings.json.tmp 2>&1",
    f"echo x 2>&1 > {CFG}/settings.json",
    f"cd {CFG} && rm -rf autonomo 2>&1",
]


@pytest.mark.parametrize("comando", G1_BENIGNOS)
def test_g1_descritor_de_arquivo_e_livre(bandeira_ligada, comando):
    assert _motivo(comando) is None


@pytest.mark.parametrize("comando", G1_GEMEOS)
def test_g1_gemeo_de_escrita_continua_negado(bandeira_ligada, comando):
    assert _nega(comando)


# Fronteira do descritor (revisao): so digito seguido de fronteira dura e duplicacao. Crase, $, aspas,
# barra invertida ou chave logo depois estendem a palavra: continuam escrita. Com cwd na configuracao.
G1_FRONTEIRA_GEMEOS = [
    f"cd {CFG}/plugins/bigtech && echo x >&1`printf x`",
    f"cd {CFG}/plugins/bigtech && echo x >&1$(cmd)",
    f'cd {CFG}/plugins/bigtech && echo x >&1"y"',
    f"cd {CFG}/plugins/bigtech && echo x >&1\\ y",
    f"cd {CFG}/plugins/bigtech && echo x >&1{{a,b}}",
    f"cd {CFG}/plugins/bigtech && echo x >&file",
    f"echo x >&1`printf x` {PROTEGIDO}",
]

G1_FRONTEIRA_BENIGNOS = [
    "cmd 2>&1",
    f"cd {PROJ} && cmd >&2",
    f"cd {PROJ} && cmd 2>&1 | tail",
    f"cd {PROJ} && cmd &>/dev/null",
    f"cd {PROJ} && cmd 2>/dev/null",
]


@pytest.mark.parametrize("comando", G1_FRONTEIRA_BENIGNOS)
def test_g1_fronteira_descritor_benigno_livre(bandeira_ligada, comando):
    assert _motivo(comando) is None


@pytest.mark.parametrize("comando", G1_FRONTEIRA_GEMEOS)
def test_g1_fronteira_descritor_gemeo_negado(bandeira_ligada, comando):
    assert _nega(comando)
