"""Defesa em profundidade: sessao nao humana recusa a escrita com ORIGEM_NAO_HUMANA.

NAO E PROVA. Detecta claude -p/--print/--output-format no ancestral e ausencia de terminal
de controle. Testado com um /proc falso (tmp) e, no processo real, com um pseudo-terminal.
Em outros cenarios (cron, CI sem tty) o bloqueio pode nao disparar: a barreira real e a
prova textual do prompt (11.2) e a guarda P12c.
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import autopilot_cmd as cmd
import pytest
from autopilot_cmd_helpers import payload_prompt


def _proc(raiz: Path, pid: int, ppid: int, argv: list[str]) -> None:
    pasta = raiz / str(pid)
    pasta.mkdir(parents=True)
    (pasta / "status").write_text(f"Name:\tx\nPPid:\t{ppid}\n", encoding="utf-8")
    (pasta / "cmdline").write_bytes("\0".join(argv).encode("utf-8") + b"\0")


@pytest.fixture
def proc(tmp_path):
    return tmp_path / "proc"


def test_ancestral_claude_com_print_e_nao_humano(proc):
    proc.mkdir()
    _proc(proc, 100, 1, ["claude", "-p", "faca algo"])
    _proc(proc, 200, 100, ["node", "hook.js"])
    assert cmd.claude_nao_interativo(200, proc_root=str(proc)) is True


@pytest.mark.parametrize("argv", [["claude"], ["claude", "--resume"], ["bash", "-p"]])
def test_ancestral_claude_interativo_ou_outro_programa_nao_bloqueia(proc, argv):
    proc.mkdir()
    _proc(proc, 100, 1, argv)
    _proc(proc, 200, 100, ["hook"])
    assert cmd.claude_nao_interativo(200, proc_root=str(proc)) is False


def test_output_format_conta_como_nao_humano(proc):
    proc.mkdir()
    _proc(proc, 100, 1, ["claude", "--output-format=json", "x"])
    _proc(proc, 200, 100, ["hook"])
    assert cmd.claude_nao_interativo(200, proc_root=str(proc)) is True


def test_sem_proc_disponivel_nao_bloqueia_pela_arvore(tmp_path):
    assert cmd.claude_nao_interativo(1, proc_root=str(tmp_path / "nao-existe")) is False


def test_ciclo_na_arvore_de_processos_termina(proc):
    proc.mkdir()
    _proc(proc, 300, 300, ["x"])
    assert cmd.claude_nao_interativo(300, proc_root=str(proc)) is False


def test_sessao_sem_terminal_e_nao_humana(monkeypatch):
    monkeypatch.setattr(cmd, "_terminal_disponivel", lambda: False)
    monkeypatch.setattr(cmd, "claude_nao_interativo", lambda pid, proc_root="/proc": False)
    assert cmd.sessao_nao_humana() is True


def test_escrita_com_origem_nao_humana_entrega_sessao_nao_interativa(monkeypatch, tmp_path):
    monkeypatch.setattr(cmd, "sessao_nao_humana", lambda: True)
    chamadas = []
    cfgd = tmp_path / "cfg"
    cfgd.mkdir()
    (cfgd / "settings.json").write_text('{"enabledPlugins": {"bigtech@petrinhu": true}}', encoding="utf-8")

    def escritor(cwd, prompt, **kwargs):
        chamadas.append(kwargs)
        return SimpleNamespace(acao="RECUSADO", motivo="ORIGEM_NAO_HUMANA", arquivo=None,
                               registro=None, pendencias=())

    repo = tmp_path / "r"
    repo.mkdir()
    nota = cmd.processa(payload_prompt("/autopilot --on", repo), escritor=escritor,
                        plataforma="linux", config_dir=str(cfgd))
    assert chamadas and chamadas[0]["sessao_interativa"] is False
    assert "ORIGEM_NAO_HUMANA" in nota and "Nada foi gravado" in nota


def test_status_nao_e_bloqueado_pela_origem_nao_humana(monkeypatch, tmp_path):
    monkeypatch.setattr(cmd, "sessao_nao_humana", lambda: True)
    repo = tmp_path / "r"
    repo.mkdir()
    cfgd = tmp_path / "cfg"
    cfgd.mkdir()
    (cfgd / "settings.json").write_text('{"enabledPlugins": {"bigtech@petrinhu": true}}', encoding="utf-8")
    nota = cmd.processa(payload_prompt("/autopilot --status", repo), escritor=None,
                        plataforma="linux", config_dir=str(cfgd))
    assert nota is not None and "ORIGEM_NAO_HUMANA" not in nota


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="pseudo-terminal Linux")
def test_com_terminal_de_controle_a_escrita_real_nao_e_recusada_pela_origem(tmp_path):
    import json

    from autopilot_cmd_helpers import (
        CMD_HOOK,
        ambiente_limpo,
        cria_configuracao,
        cria_repositorio,
        roda_com_terminal,
    )

    repo = cria_repositorio(tmp_path)
    config_dir, home, state_home = cria_configuracao(tmp_path)
    env = ambiente_limpo(config_dir, home, state_home)
    proc = roda_com_terminal([sys.executable, "-I", str(CMD_HOOK)], env, repo,
                             json.dumps(payload_prompt("/autopilot --on", repo)))
    assert proc.returncode == 0
    assert b"Traceback" not in proc.stderr
    contexto = json.loads(proc.stdout.decode("utf-8"))["hookSpecificOutput"]["additionalContext"]
    assert "ORIGEM_NAO_HUMANA" not in contexto
    assert "aplicada" in contexto
