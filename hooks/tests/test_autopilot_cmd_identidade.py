"""Identidade do ancestral claude (scanner AP-6): so pelo executavel real, nunca pelo argv.

Regra: o processo e claude se os.path.realpath(/proc/<pid>/exe) tiver basename `claude` ou
`claude-code`, ou for versao numerica dentro de um diretorio `claude`, ou for `node` cujo
argv[1] realpath tem basename `cli.js` dentro de um diretorio `claude`/`claude-code`.
argv[0] nunca identifica (exec -a fala o que quiser). Em darwin, sem /proc, a identidade vem de
`ps -o comm=` (caminho do executavel). So depois de identificado, -p/--print/--output-format
desse processo contam como nao interativo.

Isto e defesa em profundidade, NAO prova: um agente pode abrir uma sessao claude (residual
aceito pelo lider em 18/12/2026). Nao ha allowlist de shutil.which nem de arquivo de instalacao.
"""
from __future__ import annotations

import sys
from pathlib import Path

import autopilot_cmd as cmd
import pytest

pytestmark = pytest.mark.skipif(sys.platform not in ("linux", "darwin"), reason=(
    "/proc falso e ps (darwin): so POSIX (contrato da secao 16)"))


def _proc(raiz: Path, pid: int, ppid: int, argv: list[str], exe: str) -> None:
    pasta = raiz / str(pid)
    pasta.mkdir(parents=True)
    (pasta / "status").write_text(f"Name:\tx\nPPid:\t{ppid}\n", encoding="utf-8")
    (pasta / "cmdline").write_bytes("\0".join(argv).encode("utf-8") + b"\0")
    (pasta / "exe").symlink_to(exe)


def _nao_interativo(raiz: Path, argv: list[str], exe: str) -> bool:
    _proc(raiz, 100, 1, argv, exe)
    _proc(raiz, 200, 100, ["hook"], "/nao-existe/bin/python3")
    return cmd.claude_nao_interativo(200, proc_root=str(raiz))


@pytest.fixture
def raiz(tmp_path):
    base = tmp_path / "proc"
    base.mkdir()
    return base


# argv[0] mente: `exec -a claude bash` tem argv[0]=claude, mas o executavel e bash. Nao conta.
def test_argv0_claude_com_executavel_bash_nao_e_claude(raiz):
    assert _nao_interativo(raiz, ["claude"], "/nao-existe/bin/bash") is True


def test_argv0_claude_com_print_e_executavel_bash_nao_e_claude(raiz):
    assert _nao_interativo(raiz, ["claude", "-p", "x"], "/nao-existe/bin/bash") is True


# O executavel real e claude, mesmo com argv[0] enganoso: conta.
def test_executavel_claude_com_argv0_x_conta_e_e_interativo(raiz):
    assert _nao_interativo(raiz, ["x"], "/nao-existe/bin/claude") is False


def test_executavel_claude_com_argv0_x_e_print_nao_interativo(raiz):
    assert _nao_interativo(raiz, ["x", "-p"], "/nao-existe/bin/claude") is True


def test_executavel_claude_code_interativo(raiz):
    assert _nao_interativo(raiz, ["x"], "/nao-existe/bin/claude-code") is False


def test_executavel_claude_com_output_format_nao_interativo(raiz):
    assert _nao_interativo(raiz, ["x", "--output-format=json"], "/nao-existe/bin/claude") is True


# Palavras em argumentos nunca identificam o processo.
@pytest.mark.parametrize("argv, exe", [
    (["bash", "-c", "x claude"], "/nao-existe/bin/bash"),
    (["bash", "-c", "claude -p x"], "/nao-existe/bin/bash"),
    (["echo", "claude"], "/nao-existe/bin/echo"),
    (["python", "/tmp/claude/x.py"], "/nao-existe/bin/python3"),
    (["python", "/home/u/claude/hook.py", "-p"], "/nao-existe/bin/python3"),
])
def test_palavra_em_argumento_nao_identifica_claude(raiz, argv, exe):
    assert _nao_interativo(raiz, argv, exe) is True


# node: o executavel e node, e o script cli.js precisa estar dentro de um diretorio claude.
def test_node_cli_js_sob_claude_interativo(raiz):
    assert _nao_interativo(raiz, ["node", "/x/claude/versions/2.1.0/cli.js"], "/nao-existe/bin/node") is False


def test_node_cli_js_sob_claude_com_print_nao_interativo(raiz):
    assert _nao_interativo(raiz, ["node", "/x/claude/cli.js", "-p", "x"], "/nao-existe/bin/node") is True


def test_node_com_cli_js_solto_nao_e_claude(raiz):
    # Um cli.js qualquer nao basta: sem diretorio claude no caminho, nao e claude.
    assert _nao_interativo(raiz, ["node", "/tmp/cli.js", "-p"], "/nao-existe/bin/node") is True


# Binario versionado: o executavel real tem o diretorio claude e basename numerico.
def test_binario_versionado_sob_diretorio_claude_pelo_executavel(raiz):
    assert _nao_interativo(raiz, ["2.1.0", "--print"],
                           "/home/u/.local/share/claude/versions/2.1.0") is True


def test_binario_versionado_interativo_pelo_executavel(raiz):
    assert _nao_interativo(raiz, ["2.1.0"], "/home/u/.local/share/claude/versions/2.1.0") is False


def test_executavel_em_diretorio_claude_sem_versao_numerica_nao_e_claude(raiz):
    assert _nao_interativo(raiz, ["x", "-p"], "/tmp/claude/x.py") is True


def test_sem_claude_provado_fica_nao_humano_fail_closed(raiz):
    _proc(raiz, 100, 1, ["bash"], "/nao-existe/bin/bash")
    _proc(raiz, 200, 100, ["hook"], "/nao-existe/bin/python3")
    assert cmd.claude_nao_interativo(200, proc_root=str(raiz)) is True


def test_sem_executavel_legivel_argv0_claude_nao_conta(raiz):
    # Sem /proc/<pid>/exe legivel, o argv[0] nao pode identificar o claude (fail-closed).
    pasta = raiz / "100"
    pasta.mkdir()
    (pasta / "status").write_text("Name:\tx\nPPid:\t1\n", encoding="utf-8")
    (pasta / "cmdline").write_bytes(b"claude\0-p\0x\0")
    _proc(raiz, 200, 100, ["hook"], "/nao-existe/bin/python3")
    assert cmd.claude_nao_interativo(200, proc_root=str(raiz)) is True


def test_node_com_script_sob_claude_que_nao_e_cli_js_nao_conta(raiz):
    assert _nao_interativo(raiz, ["node", "/x/claude/index.js"], "/nao-existe/bin/node") is True
