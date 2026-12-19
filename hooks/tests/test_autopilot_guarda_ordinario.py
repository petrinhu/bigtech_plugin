"""Uso ordinario livre sem bandeira; menções nao sao execucoes; fail-closed no texto bruto.

(1) Interpretador -c com expanduser/environ/HOME e escrita e uso comum: livre. Negado so quando o
corpo (a) menciona alvo protegido (pasta autonomo, cache do plugin, nomes dos scripts de bandeira,
configuracao com autonomo ou plugins+cache) ou (b) ofusca o nome (chr, base64, hex) junto de escrita.
(2) echo, printf, grep, git, man, ls, cat com a palavra do script: mencao, livre. Invocacao real
do script (comando, argumento de interpretador, prefixo, sh -c com corpo que invoca), redirecao
para o script, ou cadeia com shell: negado.
(3) Texto bruto que nao fecha (aspas) e negado (fail-closed), testado direto na funcao.
"""
from __future__ import annotations

import autopilot_guarda as guarda
import pytest

CFG = "/home/user/.claude"
SCRIPT = "/home/user/.claude/hooks/autonomo_mode.py"


@pytest.fixture
def sem_bandeira(monkeypatch):
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd: False)


def _saida(comando: str):
    entrada = {"tool_name": "Bash", "tool_input": {"command": comando}, "cwd": "/proj"}
    return guarda.decide(entrada, config_dir=CFG)


def _negou(comando: str) -> bool:
    saida = _saida(comando)
    return saida is not None and saida["hookSpecificOutput"]["permissionDecision"] == "deny"


# (1) uso ordinario de interpretador com escrita: livre
ORDINARIOS_LIVRES = [
    "python3 -c \"import os,pathlib; pathlib.Path(os.path.expanduser('~/x.txt')).write_text('a')\"",
    "python3 -c \"open('out.txt','w').write('x')\"",
    "python3 -c \"import os; open(os.environ['HOME'] + '/x.txt', 'w').write('a')\"",
    "python3 -c \"import os; print(os.environ)\"",
    "python3 -c \"import pathlib; pathlib.Path('build/out.txt').write_text('ok')\"",
]


@pytest.mark.parametrize("comando", ORDINARIOS_LIVRES)
def test_uso_ordinario_de_interpretador_com_escrita_livre(sem_bandeira, comando):
    assert _saida(comando) is None, comando


# (1b) interpretador com escrita que mira alvo protegido ou ofusca o nome: negado
INTERPRETES_NEGADOS = [
    "python3 -c \"open(chr(126)+'/.claude/autonomo/p','a').write('x')\"",
    "python3 -c \"import base64; open(base64.b64decode('L2F1dG9ub21vL3A=').decode(),'w').write('x')\"",
    "python3 -c \"open(os.path.expanduser('~/.claude/autonomo/p.json'),'w').write('x')\"",
    "python3 -c \"import os; open(os.path.expanduser('~/.claude/plugins/cache/autopilot/x'),'w').write('x')\"",
    f"python3 -c \"open('{SCRIPT}','w').write('x')\"",
    "python3 -c \"open('autonomo/p.json','w').write('x')\"",
    "python3 -c \"open('/home/u/.claude/plugins/cache/bigtech/x','w').write('x')\"",
]


@pytest.mark.parametrize("comando", INTERPRETES_NEGADOS)
def test_interpretador_que_mira_alvo_ou_ofusca_com_escrita_negado(sem_bandeira, comando):
    assert _negou(comando), comando


# (2) mencoes ao nome do script: livres
MENCOES_LIVRES = [
    "echo autonomo_mode",
    "printf 'autonomo_mode\\n'",
    "grep autonomo_mode file.txt",
    "git commit -m \"fix autonomo_mode\"",
    "git log --oneline",
    "git status",
    "git diff autonomo_mode.py",
    "git show HEAD:autonomo_mode.py",
    "git add autonomo_mode.py",
    "ls autonomo_mode",
    "echo x; sh -c 'echo autonomo_mode'",
]


@pytest.mark.parametrize("comando", MENCOES_LIVRES)
def test_mencao_ao_script_que_nao_e_execucao_livre(sem_bandeira, comando):
    assert _saida(comando) is None, comando


# (2b) execucoes reais e redirecao para o script: negadas
EXECUCOES_REAIS = [
    "autonomo_mode --help",
    f"{SCRIPT} --help",
    "sh -c 'autonomo_mode on'",
    "bash -c \"python3 autonomo_nl.py on\"",
    "echo x > ~/.claude/hooks/autonomo_mode.py",
    "echo x >> autonomo_mode.py",
    "git commit -m 'x' && autonomo_mode on",
    "man autonomo_mode | sh",
    "grep autonomo_mode x | bash",
    # ferramentas que podem executar comando: nunca mencao inerte
    "man autonomo_mode",
    "less autonomo_mode.py",
    "more autonomo_mode.py",
    # git: so formas fixas; qualquer outra forma com o nome e negada
    "git -c core.pager=sh log autonomo_mode.py",
    "git --exec-path=/tmp log autonomo_mode",
    "git -C /x diff autonomo_mode",
    "git --git-dir=/x status autonomo_mode",
    "git -P log autonomo_mode",
    "git --config-env=X=autonomo_mode status",
    "git rebase autonomo_mode",
    "git log --output=/tmp/x autonomo_mode",
    "git diff --ext-diff autonomo_mode",
    "git add -p autonomo_mode.py",
    # git fora de /usr/bin e /bin nao e o git do sistema: negado
    f"/tmp/x/git log {SCRIPT}",
    "./git status autonomo_mode",
]


@pytest.mark.parametrize("comando", EXECUCOES_REAIS)
def test_execucao_real_ou_redirecao_para_o_script_negada(sem_bandeira, comando):
    assert _negou(comando), comando


# (3) fail-closed no texto bruto (sem depender das variantes sem aspas)
def test_texto_bruto_que_nao_fecha_e_negado_direto_na_funcao():
    assert guarda._motivo_execucao_bandeira("echo 'autonomo_mode", cru=True) is not None
