"""Falsos positivos de leitura do cache do plugin bigtech (bandeira ativa). Vermelho primeiro.

G-CACHE: comando de leitura pura sobre arquivos de referencia dentro do cache do plugin (com a
configuracao do Claude no caminho) e livre. Um padrao de busca entre aspas com `|`, `;`, `&` ou
parenteses nao vira separador de comando. Os gemeos de escrita e de execucao continuam negados.
"""
from __future__ import annotations

import autopilot_guarda as guarda
import pytest

CFG = "/home/user/.claude"
PROJ = "/home/user/proj"
CACHE = "/home/user/.claude/plugins/cache/mkt/bigtech/2.3.15/skills/tab_pendencias/references"
CACHE_HOME = "$HOME/.claude/plugins/cache/mkt/bigtech/2.3.15/skills/tab_pendencias/references"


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
# G-CACHE-1 - leitura pura do cache do bigtech e livre (inclusive padrao entre aspas)
# ---------------------------------------------------------------------------

CACHE_BENIGNOS = [
    f"grep -n pat {CACHE}/a.md",
    f"grep -n pat {CACHE}/a.md {CACHE}/b.md | head -40",
    f"grep -rn pat {CACHE}/a.md {CACHE}/b.md",
    f"sed -n '1,40p' {CACHE}/a.md",
    f"cat {CACHE}/a.md | head",
    f'grep -n "^## \\|^### " {CACHE}/a.md {CACHE}/b.md | head -40',
    f"grep -n '^## \\|^### ' {CACHE}/a.md {CACHE}/b.md | head -40",
    f"grep -n 'a|b' {CACHE}/a.md",
    f"grep -n 'a;b' {CACHE}/a.md | head -5",
    f"grep -n 'a&b' {CACHE}/a.md | head -5",
    f"grep -n 'x 2>&1' {CACHE}/a.md",
    f'grep -n "a|tee {CACHE}/a.md" {CACHE}/a.md',
    f"grep -n '(x)' {CACHE}/a.md | head -3",
    f"grep -n 'a|b' {CACHE_HOME}/a.md {CACHE_HOME}/b.md | head -40",
    f"grep -n '^## \\|^### ' {CACHE_HOME}/a.md | head -40",
]


@pytest.mark.parametrize("comando", CACHE_BENIGNOS)
def test_cache_leitura_com_padrao_entre_aspas_e_livre(bandeira_ligada, comando):
    assert _motivo(comando) is None, comando


# Gemeos de escrita e de execucao sobre o cache: continuam negados.
CACHE_GEMEOS = [
    f"echo x > {CFG}/plugins/cache/x",
    f"echo x > {CACHE}/a.md",
    f"grep -n pat {CACHE}/a.md > {CACHE}/out.txt",
    f"grep -n pat {CACHE}/a.md >> {CACHE}/out.txt",
    f"echo x | tee {CACHE}/a.md",
    f"sed -i 's/a/b/' {CACHE}/a.md",
    f"cp /tmp/x {CACHE}/a.md",
    f"mv {CACHE}/a.md /tmp/x",
    f"rm {CACHE}/a.md",
    f"python3 -c \"open('{CACHE}/a.md','w').write('x')\"",
    # separador sem aspas: o que vem depois e comando de verdade
    f"grep -n 'a' {CACHE}/a.md | rm {CACHE}/a.md",
    f"grep -n 'a' {CACHE}/a.md|rm {CACHE}/a.md",
    f"grep -n \"a\"; rm {CACHE}/a.md",
    f"grep -n 'a' {CACHE}/a.md && 'rm' {CACHE}/a.md",
    f"grep -n 'x' {CACHE}/a.md | 'rm' {CACHE}/a.md",
    f"grep -n 'a|b' {CACHE}/a.md | sh",
    f"grep -n 'a;b' {CACHE}/a.md; rm {CACHE}/a.md",
    f"grep -n 'a' {CACHE}/a.md | tee {CACHE}/a.md",
    # execucao escondida: substituicao de comando dentro de aspas e shell -c
    f'grep -n "$(rm {CACHE}/a.md)" {CACHE}/a.md',
    f"sh -c 'cat {CACHE}/a.md | rm {CACHE}/a.md'",
    f"grep -n 'a' {CACHE}/a.md | xargs rm",
]


@pytest.mark.parametrize("comando", CACHE_GEMEOS)
def test_cache_gemeo_de_escrita_ou_execucao_continua_negado(bandeira_ligada, comando):
    assert _nega(comando), comando
