"""AP-6 rodada 11: a sessao humana tem de ser provada pelo terminal do ANCESTRAL claude, nao pelo
/dev/tty do proprio hook.

Defeito em b975686: o hook roda em sessao nova, sem terminal de controle. `_terminal_disponivel()`
abria /dev/tty do proprio hook, falhava e marcava toda sessao como nao humana, mesmo com um claude
interativo no ancestral. O contrato 11.2 passo 4 pede o terminal do processo claude ancestral.

Regras testadas (/proc falso, em tmp):
- claude interativo com pts no fd 0/1/2 => humano, mesmo sem terminal no hook.
- claude com fds em pipe e sem -p => nao humano (pipe nao e terminal).
- claude -p com pts => nao humano (a flag nao-interativa continua valendo).
- fds ilegiveis => nao humano (fail-closed).
- tty_nr != 0 em /proc/<pid>/stat conta como alternativa a fd em pts.
- darwin: `ps -o tty=` nao vazio e diferente de `??` => humano.
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import autopilot_cmd as cmd
import pytest

pytestmark = pytest.mark.skipif(sys.platform not in ("linux", "darwin"), reason=(
    "/proc falso e ps (darwin): so POSIX (contrato da secao 16)"))


def _proc(raiz: Path, pid: int, ppid: int, argv: list[str], fds: dict[str, str] | None = None,
          tty_nr: int = 0, sem_fds: bool = False, sem_stat: bool = False) -> None:
    pasta = raiz / str(pid)
    pasta.mkdir(parents=True)
    (pasta / "status").write_text(f"Name:\tx\nPPid:\t{ppid}\n", encoding="utf-8")
    (pasta / "cmdline").write_bytes("\0".join(argv).encode("utf-8") + b"\0")
    nome = argv[0].rsplit("/", 1)[-1]
    alvo_exe = "/nao-existe/bin/claude" if nome in ("claude", "claude-code") else "/nao-existe/bin/hook"
    (pasta / "exe").symlink_to(alvo_exe)
    if not sem_fds:
        (pasta / "fd").mkdir()
        for descritor, destino in (fds or {}).items():
            (pasta / "fd" / descritor).symlink_to(destino)
    if not sem_stat:
        # campos do stat depois do ')' do nome: state ppid pgrp session tty_nr ...
        (pasta / "stat").write_text(f"{pid} (x) S {ppid} {pid} {pid} {tty_nr} -1\n", encoding="utf-8")


PTS = {"0": "/dev/pts/3", "1": "/dev/pts/3", "2": "/dev/pts/3"}
PIPE = {"0": "pipe:[99]", "1": "pipe:[99]", "2": "pipe:[99]"}


@pytest.fixture
def proc(tmp_path):
    raiz = tmp_path / "proc"
    raiz.mkdir()
    return raiz


def test_ancestral_interativo_com_pts_e_humano_mesmo_sem_terminal_no_hook(proc, monkeypatch):
    """Caso do defeito: o hook nao tem /dev/tty (simulado), o claude ancestral tem pts => humano."""
    _proc(proc, 100, 1, ["claude"], fds=PTS)
    _proc(proc, 200, 100, ["hook"])
    monkeypatch.setattr(cmd, "_terminal_disponivel", lambda: False, raising=False)
    assert cmd.sessao_nao_humana(200, proc_root=str(proc)) is False


def test_ancestral_com_fds_em_pipe_e_sem_print_e_nao_humano(proc):
    _proc(proc, 100, 1, ["claude"], fds=PIPE)
    _proc(proc, 200, 100, ["hook"])
    assert cmd.sessao_nao_humana(200, proc_root=str(proc)) is True


def test_claude_com_print_e_pts_e_nao_humano(proc):
    _proc(proc, 100, 1, ["claude", "-p", "faca algo"], fds=PTS)
    _proc(proc, 200, 100, ["hook"])
    assert cmd.sessao_nao_humana(200, proc_root=str(proc)) is True


def test_fds_ilegiveis_e_fechado(proc):
    _proc(proc, 100, 1, ["claude"], sem_fds=True, sem_stat=True)
    _proc(proc, 200, 100, ["hook"])
    assert cmd.sessao_nao_humana(200, proc_root=str(proc)) is True


def test_tty_nr_do_stat_conta_como_terminal_do_ancestral(proc):
    """Alternativa pedida: tty_nr != 0 em /proc/<pid>/stat prova terminal mesmo sem fd em pts."""
    _proc(proc, 100, 1, ["claude"], fds=PIPE, tty_nr=34816)
    _proc(proc, 200, 100, ["hook"])
    assert cmd.sessao_nao_humana(200, proc_root=str(proc)) is False


def test_tty_nr_zero_com_fds_em_pipe_e_nao_humano(proc):
    _proc(proc, 100, 1, ["claude"], fds=PIPE, tty_nr=0)
    _proc(proc, 200, 100, ["hook"])
    assert cmd.sessao_nao_humana(200, proc_root=str(proc)) is True


def test_sem_claude_no_ancestral_e_nao_humano_mesmo_com_pts_no_hook(proc):
    """O terminal provado tem de ser o do claude; um pts do hook ou de um shell nao basta."""
    _proc(proc, 100, 1, ["bash"], fds=PTS)
    _proc(proc, 200, 100, ["hook"], fds=PTS)
    assert cmd.sessao_nao_humana(200, proc_root=str(proc)) is True


def test_darwin_tty_do_ancestral_claude_e_humano(monkeypatch, tmp_path):
    comm = {"200": "100 hook", "100": "1 /usr/local/bin/claude"}
    args = {"100": "/usr/local/bin/claude"}
    tty = {"100": "ttys001"}

    def ps_falso(argv, **kwargs):
        pid = argv[argv.index("-p") + 1]
        if argv[2] == "ppid=,comm=":
            mapa = comm
        elif argv[2] == "tty=":
            mapa = tty
        else:
            mapa = args
        return SimpleNamespace(returncode=0, stdout=f"{mapa[pid]}\n")

    monkeypatch.setattr(cmd.subprocess, "run", ps_falso)
    assert cmd.sessao_nao_humana(200, proc_root=str(tmp_path / "sem-proc")) is False


@pytest.mark.parametrize("saida_tty", ["??", ""])
def test_darwin_sem_tty_do_ancestral_e_nao_humano(monkeypatch, tmp_path, saida_tty):
    comm = {"200": "100 hook", "100": "1 /usr/local/bin/claude"}
    args = {"100": "/usr/local/bin/claude"}

    def ps_falso(argv, **kwargs):
        pid = argv[argv.index("-p") + 1]
        if argv[2] == "ppid=,comm=":
            return SimpleNamespace(returncode=0, stdout=f"{comm[pid]}\n")
        if argv[2] == "tty=":
            return SimpleNamespace(returncode=0, stdout=f"{saida_tty}\n")
        return SimpleNamespace(returncode=0, stdout=f"{args[pid]}\n")

    monkeypatch.setattr(cmd.subprocess, "run", ps_falso)
    assert cmd.sessao_nao_humana(200, proc_root=str(tmp_path / "sem-proc")) is True


def test_so_stdout_em_pts_no_claude_ancestral_e_humano(proc):
    """Qualquer fd 0, 1 ou 2 em pts prova o terminal: stdin em pipe nao derruba a prova."""
    _proc(proc, 100, 1, ["claude"], fds={"0": "pipe:[9]", "1": "/dev/pts/5", "2": "pipe:[9]"})
    _proc(proc, 200, 100, ["hook"])
    assert cmd.sessao_nao_humana(200, proc_root=str(proc)) is False
