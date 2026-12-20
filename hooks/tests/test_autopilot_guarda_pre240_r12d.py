"""AP-6 r12, addendum: executores por nome-base e versao. Com a bandeira desligada, comando acima do
teto cujo verbo executa o texto (python3.12, /usr/bin/python3, perl5.38, busybox sh, env python3...)
nega; consumidores simples de texto (sort, head, tail, cat...) seguem livres."""
from __future__ import annotations

import autopilot_guarda as guarda
import pytest

CFG = "/home/user/.claude"
PROJ = "/home/user/proj"
JUNK = "a" * 105000  # acima de 2 * JANELA_FOLHA


@pytest.fixture
def bandeira_desligada(monkeypatch):
    monkeypatch.setenv("HOME", "/home/user")
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd, *a, **k: False)


def _bash(comando: str) -> str | None:
    saida = guarda.decide({"tool_name": "Bash", "tool_input": {"command": comando}, "cwd": PROJ},
                          config_dir=CFG)
    return None if saida is None else saida["hookSpecificOutput"]["permissionDecisionReason"]


@pytest.mark.parametrize("verbo", [
    pytest.param("python3.12 <<'EOF'\n" + "x = 1\n" * 15000 + "EOF", id="heredoc_15k_linhas"),  # heredoc citado para interprete versionado
    "/usr/bin/python3",
    "perl5.38",
    "ruby3.2",
    "node22",
    "php8.3",
    "awk",
    "gawk",
    "mawk",
    "nawk",
    "lua5.4",
    "busybox sh",
    "env python3",
    "command bash",
    "exec bash",
    "setsid sh",
    "nohup sh",
    "/bin/sh",
    "\\bash",
    "tclsh8.6",
    "deno",
    "Rscript",
])
def test_comando_longo_com_executor_por_nome_base_ou_versao_nega_sem_bandeira(verbo, bandeira_desligada):
    comando = verbo if "<<" in verbo else verbo + " -e " + JUNK
    assert _bash(comando) is not None, verbo


@pytest.mark.parametrize("verbo", ["sort", "head", "tail", "cat", "tee", "grep", "wc", "git", "mail", "gh"])
def test_comando_longo_com_consumidor_simples_segue_livre_sem_bandeira(verbo, bandeira_desligada):
    assert _bash(verbo + " " + JUNK) is None, verbo


def test_executor_versionado_sem_apenas_digitos_nao_casa(bandeira_desligada):
    """Nome que so comeca como executor (python-config, nodemon) nao e executor: falso positivo evitado."""
    assert _bash("nodemon " + JUNK) is None
