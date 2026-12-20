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

pytestmark = pytest.mark.skipif(sys.platform not in ("linux", "darwin"), reason=(
    "/proc falso, ps e pseudo-terminal: so POSIX (contrato da secao 16)"))


def _exe_de(argv: list[str]) -> str:
    """Executavel REAL escolhido pelo teste (caminho fictizio: realpath nao pode seguir um link do host)."""
    nome = argv[0].rsplit("/", 1)[-1] if argv else ""
    if nome in ("claude", "claude-code", "node", "bash", "x"):
        return "/nao-existe/bin/" + nome
    return "/nao-existe/bin/python3"


def _proc(raiz: Path, pid: int, ppid: int, argv: list[str]) -> None:
    pasta = raiz / str(pid)
    pasta.mkdir(parents=True)
    (pasta / "status").write_text(f"Name:\tx\nPPid:\t{ppid}\n", encoding="utf-8")
    (pasta / "cmdline").write_bytes("\0".join(argv).encode("utf-8") + b"\0")
    (pasta / "exe").symlink_to(_exe_de(argv))


@pytest.fixture
def proc(tmp_path):
    return tmp_path / "proc"


def test_ancestral_claude_com_print_e_nao_humano(proc):
    proc.mkdir()
    _proc(proc, 100, 1, ["claude", "-p", "faca algo"])
    _proc(proc, 200, 100, ["node", "hook.js"])
    assert cmd.claude_nao_interativo(200, proc_root=str(proc)) is True


@pytest.mark.parametrize("argv", [["claude"], ["claude", "--resume"]])
def test_ancestral_claude_interativo_nao_bloqueia(proc, argv):
    proc.mkdir()
    _proc(proc, 100, 1, argv)
    _proc(proc, 200, 100, ["hook"])
    assert cmd.claude_nao_interativo(200, proc_root=str(proc)) is False


def test_sem_claude_no_ancestral_e_fechado(proc):
    # R-03 (contrato 11.2 passo 4): sem ancestral claude provado, a sessao nao e humana.
    proc.mkdir()
    _proc(proc, 100, 1, ["bash", "-p"])
    _proc(proc, 200, 100, ["hook"])
    assert cmd.claude_nao_interativo(200, proc_root=str(proc)) is True


@pytest.mark.parametrize("argv", [
    ["node", "/x/claude/versions/2.1.0/cli.js", "-p", "x"],
    ["/usr/local/bin/claude-code", "--print", "x"],
])
def test_claude_versionado_ou_via_node_com_print_e_nao_humano(proc, argv):
    # R-03: `node .../cli.js -p` e binario versionado sob claude tambem contam.
    proc.mkdir()
    _proc(proc, 100, 1, argv)
    _proc(proc, 200, 100, ["hook"])
    assert cmd.claude_nao_interativo(200, proc_root=str(proc)) is True


def test_node_cli_js_interativo_nao_bloqueia(proc):
    proc.mkdir()
    _proc(proc, 100, 1, ["node", "/x/claude/versions/2.1.0/cli.js"])
    _proc(proc, 200, 100, ["hook"])
    assert cmd.claude_nao_interativo(200, proc_root=str(proc)) is False


def test_darwin_sem_proc_consulta_ps(monkeypatch, tmp_path):
    # R-03: sem /proc (darwin), o ps informa pai e executavel (comm=), e os argumentos (args=)
    # so do processo ja identificado. O argv nao identifica o processo.
    comm = {"200": "100 hook", "100": "1 /usr/local/bin/claude"}
    args = {"100": "/usr/local/bin/claude -p x"}

    def ps_falso(argv, **kwargs):
        pid = argv[argv.index("-p") + 1]
        mapa = comm if argv[2] == "ppid=,comm=" else args
        return SimpleNamespace(returncode=0, stdout=f"{mapa[pid]}\n")

    monkeypatch.setattr(cmd.subprocess, "run", ps_falso)
    assert cmd.claude_nao_interativo(200, proc_root=str(tmp_path / "sem-proc")) is True


def test_darwin_claude_interativo_nao_bloqueia(monkeypatch, tmp_path):
    comm = {"200": "100 hook", "100": "1 /usr/local/bin/claude"}
    args = {"100": "/usr/local/bin/claude"}

    def ps_falso(argv, **kwargs):
        pid = argv[argv.index("-p") + 1]
        mapa = comm if argv[2] == "ppid=,comm=" else args
        return SimpleNamespace(returncode=0, stdout=f"{mapa[pid]}\n")

    monkeypatch.setattr(cmd.subprocess, "run", ps_falso)
    assert cmd.claude_nao_interativo(200, proc_root=str(tmp_path / "sem-proc")) is False


def test_darwin_args_indisponivel_e_fechado(monkeypatch, tmp_path):
    comm = {"200": "100 hook", "100": "1 /usr/local/bin/claude"}

    def ps_falso(argv, **kwargs):
        if argv[2] == "args=":
            raise OSError("ps args indisponivel")
        pid = argv[argv.index("-p") + 1]
        return SimpleNamespace(returncode=0, stdout=f"{comm[pid]}\n")

    monkeypatch.setattr(cmd.subprocess, "run", ps_falso)
    assert cmd.claude_nao_interativo(200, proc_root=str(tmp_path / "sem-proc")) is True


def test_darwin_ps_indisponivel_e_fechado(monkeypatch, tmp_path):
    def sem_ps(args, **kwargs):
        raise OSError("ps ausente")

    monkeypatch.setattr(cmd.subprocess, "run", sem_ps)
    assert cmd.claude_nao_interativo(200, proc_root=str(tmp_path / "sem-proc")) is True


def test_output_format_conta_como_nao_humano(proc):
    proc.mkdir()
    _proc(proc, 100, 1, ["claude", "--output-format=json", "x"])
    _proc(proc, 200, 100, ["hook"])
    assert cmd.claude_nao_interativo(200, proc_root=str(proc)) is True


def test_sem_proc_disponivel_e_fechado(tmp_path):
    # R-03: /proc ilegivel nao prova sessao humana; fica nao humana (fail-closed).
    assert cmd.claude_nao_interativo(1, proc_root=str(tmp_path / "nao-existe")) is True


def test_ciclo_na_arvore_de_processos_termina(proc):
    proc.mkdir()
    _proc(proc, 300, 300, ["x"])
    # Sem claude provado no ancestral: fail-closed (R-03), e o ciclo termina sem travar.
    assert cmd.claude_nao_interativo(300, proc_root=str(proc)) is True


def test_sessao_sem_terminal_no_claude_ancestral_e_nao_humana(proc):
    """R11: a prova de terminal e do claude ancestral (fd em pts/tty ou tty_nr), nao do hook. Ancestral
    interativo com fds em pipe nao tem terminal: nao humano. Antes, este teste mockava
    _terminal_disponivel (o /dev/tty do hook) e escondia o defeito de b975686."""
    _proc_r11(proc, 100, 1, ["claude"], {"0": "pipe:[9]", "1": "pipe:[9]", "2": "pipe:[9]"})
    _proc_r11(proc, 200, 100, ["hook"])
    assert cmd.sessao_nao_humana(200, proc_root=str(proc)) is True


def _proc_r11(raiz, pid, ppid, argv, fds=None):
    pasta = raiz / str(pid)
    pasta.mkdir(parents=True)
    (pasta / "status").write_text(f"Name:\tx\nPPid:\t{ppid}\n", encoding="utf-8")
    (pasta / "cmdline").write_bytes("\0".join(argv).encode("utf-8") + b"\0")
    (pasta / "exe").symlink_to(_exe_de(argv))
    (pasta / "fd").mkdir()
    for descritor, destino in (fds or {}).items():
        (pasta / "fd" / descritor).symlink_to(destino)
    (pasta / "stat").write_text(f"{pid} (x) S {ppid} {pid} {pid} 0 -1\n", encoding="utf-8")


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
        copia_claude,
        cria_configuracao,
        cria_repositorio,
        roda_com_terminal,
    )

    repo = cria_repositorio(tmp_path)
    config_dir, home, state_home = cria_configuracao(tmp_path)
    env = ambiente_limpo(config_dir, home, state_home)
    # R-03: sessao humana exige um ancestral claude interativo. Uma COPIA do shell chamada `claude`
    # (que roda o hook e espera) faz esse papel; sem ele a sessao e nao humana.
    pasta = tmp_path / "bin"
    pasta.mkdir()
    wrapper = copia_claude(pasta)
    proc = roda_com_terminal([str(wrapper), "-c", '"$@"; exit $?', "sh", sys.executable, "-I",
                              str(CMD_HOOK)], env,
                             repo, json.dumps(payload_prompt("/autopilot --on", repo)))
    assert proc.returncode == 0
    assert b"Traceback" not in proc.stderr
    contexto = json.loads(proc.stdout.decode("utf-8"))["hookSpecificOutput"]["additionalContext"]
    assert "ORIGEM_NAO_HUMANA" not in contexto
    assert "aplicada" in contexto


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="/proc real: Linux")
def test_wrapper_claude_e_reconhecido_como_ancestral_pelo_executavel(tmp_path):
    # Trava do falso verde: o wrapper so vale se o finder do hook o reconhece pelo executavel
    # real. Se alguem voltar a um symlink ou a um script, este teste fica vermelho sem claude real.
    import os

    from autopilot_cmd_helpers import (
        copia_claude,
        encerra_grupo,
        inicia_sob_claude,
        le_linha_com_limite,
    )

    prova = tmp_path / "prova"
    prova.mkdir()
    assert os.path.realpath(copia_claude(prova)).endswith("/claude")
    proc = inicia_sob_claude([sys.executable, "-c",
                              "import os,sys; print(os.getpid(), flush=True); sys.stdin.read()"])
    try:
        # Prazo de 10 s: sem ele, um filho que nao escreve o pid trava o job de CI inteiro.
        filho = int(le_linha_com_limite(proc.stdout, 10))
        achado = cmd._ancestral_claude(filho, "/proc", 8)
        assert achado is not None and achado[0] == proc.pid
    finally:
        # Fecha o stdin (o filho sai do sys.stdin.read) e mata o grupo se nao sair em 10 s.
        encerra_grupo(proc, espera=10)
