"""Contrato do watchcode registrado (onda 2, fatia F): o caminho inteiro, a partir de hooks.json.

Cada evento roda todos os hooks que hooks.json declara para ele, como o Claude Code faz: comando e args
literais, ${CLAUDE_PLUGIN_ROOT} trocado e o JSON do evento no stdin. A lib.sh real abre a janela e grava os
achados. Home e estado temporarios, sem o barramento do usuario e com um `systemctl` falso no PATH: nenhum
teste alcanca o daemon de verdade.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

PLUGIN = Path(__file__).resolve().parents[2]
SID = "sid-contrato"
ENTREGA = "${CLAUDE_PLUGIN_ROOT}/hooks/watchcode_entrega.py"
FIM_SESSAO = "${CLAUDE_PLUGIN_ROOT}/skills/watchcode/bin/hook_fim_sessao.sh"
FIM_TURNO = "${CLAUDE_PLUGIN_ROOT}/skills/eficacia/bin/hook_fim_turno.sh"

so_linux = pytest.mark.skipif(sys.platform != "linux", reason="o watchcode so roda em Linux")


def _registro(plugin: Path = PLUGIN) -> dict[str, list[dict]]:
    """Evento -> hooks declarados, na ordem."""
    dados = json.loads((plugin / "hooks" / "hooks.json").read_text(encoding="utf-8"))
    return {evento: [h for grupo in grupos for h in grupo["hooks"]]
            for evento, grupos in dados["hooks"].items()}


def _que_citam(script: str) -> list[tuple[str, dict]]:
    return [(evento, h) for evento, hooks in _registro().items() for h in hooks
            if any(script in a for a in h["args"])]


# --- o que esta registrado --------------------------------------------------------------------------

def test_entrega_registrada_so_no_pedido():
    assert _que_citam("watchcode_entrega.py") == [("UserPromptSubmit", {
        "type": "command", "command": "python3", "args": ["-I", ENTREGA], "timeout": 5})]


def test_fim_de_sessao_registrado_com_um_segundo():
    assert _registro().get("SessionEnd") == [
        {"type": "command", "command": "bash", "args": [FIM_SESSAO], "timeout": 1}]


def test_fim_de_turno_segue_com_uma_so_entrada():
    assert [h["args"] for h in _registro()["Stop"]] == [[FIM_TURNO]]


# --- o caminho inteiro ------------------------------------------------------------------------------

class Sessao:
    """Uma sessao do Claude Code, com home e estado proprios, que dispara os eventos registrados."""

    def __init__(self, base: Path, plugin: Path = PLUGIN):
        self.plugin = plugin
        self.cwd = base / "proj"
        self.raiz = base / "run" / "watchcode"
        self.achados = self.raiz / "entrega" / f"{SID}.achados"
        self.recibo = self.raiz / "gancho" / f"{SID}.emitido"
        self.systemctl = base / "systemctl.log"
        falsos = base / "bin"
        for pasta in (self.cwd, falsos, base / "home", base / "run", base / "tmp"):
            pasta.mkdir(mode=0o700)
        falso = falsos / "systemctl"
        falso.write_text(f"#!/bin/sh\nprintf '%s\\n' \"$*\" >> '{self.systemctl}'\n", encoding="utf-8")
        falso.chmod(0o755)
        self.env = {
            "PATH": f"{falsos}{os.pathsep}{os.environ['PATH']}", "HOME": str(base / "home"),
            "TMPDIR": str(base / "tmp"), "XDG_RUNTIME_DIR": str(base / "run"),
            "XDG_CONFIG_HOME": str(base / "home" / "config"),
            "XDG_STATE_HOME": str(base / "home" / "state"),
            "CLAUDE_CONFIG_DIR": str(base / "home" / "claude"),
            "CLAUDE_PLUGIN_ROOT": str(plugin), "CLAUDE_CODE_SESSION_ID": SID,
            "CLAUDE_PID": str(os.getpid()),
        }

    def dispara(self, evento: str, rc: int = 0, **campos) -> list[subprocess.CompletedProcess]:
        """Roda todos os hooks do evento; devolve os que disseram algo. `rc` vale para estes."""
        entrada = json.dumps({"hook_event_name": evento, "session_id": SID, "cwd": str(self.cwd),
                              **campos}).encode()
        falaram = []
        for hook in _registro(self.plugin)[evento]:
            comando = [a.replace("${CLAUDE_PLUGIN_ROOT}", str(self.plugin))
                       for a in (hook["command"], *hook["args"])]
            res = subprocess.run(comando, input=entrada, capture_output=True, env=self.env,
                                 cwd=self.cwd, timeout=60)
            # {"continue": true} e o "nada a dizer" do lembrete da tabela.
            falou = bool(res.stderr) or res.stdout.strip() not in (b"", b'{"continue": true}')
            assert res.returncode == (rc if falou else 0), (comando, res)
            if falou:
                falaram.append(res)
        return falaram

    def pedido(self, prompt_id: str) -> list[subprocess.CompletedProcess]:
        return self.dispara("UserPromptSubmit", prompt="oi", prompt_id=prompt_id)

    def stop(self, prompt_id: str, *, ativo: bool = False) -> list[subprocess.CompletedProcess]:
        return self.dispara("Stop", prompt_id=prompt_id, stop_hook_active=ativo)

    def lib(self, comandos: str, *args: str) -> None:
        """Roda funcoes da lib.sh real: o lado do controlador e do daemon."""
        res = subprocess.run(
            ["bash", "-c", f'. "$1" || exit 1; shift; {comandos}', "lib",
             str(self.plugin / "skills" / "watchcode" / "bin" / "lib.sh"), *args],
            capture_output=True, env=self.env, timeout=60)
        assert res.returncode == 0, res

    def arma(self) -> None:
        self.lib('wc_janela_abre "$@"', SID, "/proj/app", "/proj", str(os.getpid()))
        self._como_daemon("true")

    def crash(self, exe: str) -> None:
        self._como_daemon('wc_append_coredump "$EPOCHSECONDS" 11 "$1"', exe)

    def _como_daemon(self, comandos: str, *args: str) -> None:
        self.lib(f"wc_entrega_init && {comandos}", *args)
        # A identidade passa a ser a deste processo, vivo o teste inteiro: o bash acima ja saiu.
        inicio = Path("/proc/self/stat").read_bytes().rsplit(b")", 1)[1].split()[19].decode()
        (self.raiz / "entrega" / "daemon").write_text(f"2 {os.getpid()} {inicio} 120\n")

    def confirmado(self) -> bool:
        """Todo achado gravado ja conta como entregue?"""
        cursor = json.loads((self.raiz / "entrega" / f"{SID}.entregue").read_text())
        return cursor["entregue"] == self.achados.stat().st_size > 0


@pytest.fixture
def sessao(tmp_path: Path) -> Sessao:
    return Sessao(tmp_path)


def _confere_entrega_no_pedido(sessao: Sessao) -> None:
    sessao.arma()
    sessao.crash("/proj/app/bin/demo")
    falaram = sessao.pedido("p1")
    assert falaram, "nenhum hook entregou o achado"
    assert len(falaram) == 1
    saida = json.loads(falaram[0].stdout)["hookSpecificOutput"]
    assert saida["hookEventName"] == "UserPromptSubmit"
    assert "1x coredump this VERMELHO SIGSEGV" in saida["additionalContext"]


@so_linux
def test_nada_armado_todos_calados(sessao):
    assert sessao.pedido("p1") == []
    assert (sessao.raiz / "gancho" / SID).read_text() == f"{os.getpid()}\n"
    assert sessao.stop("p1") == []
    assert sessao.dispara("SessionEnd", reason="clear") == []
    assert not sessao.systemctl.exists()


@so_linux
def test_achado_sai_no_pedido_e_o_stop_do_mesmo_pedido_confirma(sessao):
    _confere_entrega_no_pedido(sessao)
    assert not sessao.confirmado()
    assert sessao.stop("p1") == []
    assert sessao.confirmado()
    assert sessao.pedido("p2") == []


@so_linux
def test_achado_sai_no_stop_pela_cadeia_unica_e_o_evento_seguinte_confirma(sessao):
    sessao.arma()
    assert sessao.pedido("p1") == []
    sessao.crash("/proj/vizinho/bin/demo")
    falaram = sessao.stop("p1")
    assert len(falaram) == 1
    saida = json.loads(falaram[0].stdout)
    assert saida["decision"] == "block"
    assert "1x coredump other AMARELO SIGSEGV" in saida["reason"]
    assert sessao.recibo.is_file()
    assert not sessao.confirmado()
    assert sessao.stop("p1", ativo=True) == []
    assert sessao.confirmado()
    assert sessao.pedido("p2") == []


@so_linux
@pytest.mark.parametrize(("motivo", "rc", "aviso"), [
    ("logout", 0, b""), ("clear", 2, b"watchcode: vigia encerrada; rearme com --on\n")])
def test_fim_de_sessao_tira_a_janela_e_para_o_daemon(sessao, motivo, rc, aviso):
    _confere_entrega_no_pedido(sessao)
    falaram = sessao.dispara("SessionEnd", rc, reason=motivo)
    assert [(r.stdout, r.stderr) for r in falaram] == ([(b"", aviso)] if aviso else [])
    assert list((sessao.raiz / "sessions").iterdir()) == []
    assert list((sessao.raiz / "entrega").glob(f"{SID}.*")) == []
    assert sessao.systemctl.read_text() == "--user --no-block stop watchcode-daemon.service\n"
    assert sessao.pedido("p2") == []


@so_linux
def test_hook_de_entrega_que_so_sai_com_zero_quebra_o_contrato(tmp_path):
    plugin = tmp_path / "plugin"
    for pasta in ("hooks", "skills"):
        shutil.copytree(PLUGIN / pasta, plugin / pasta,
                        ignore=shutil.ignore_patterns("__pycache__", "tests"))
    (plugin / "hooks" / "watchcode_entrega.py").write_text("raise SystemExit(0)\n", encoding="utf-8")
    with pytest.raises(AssertionError, match="nenhum hook entregou o achado"):
        _confere_entrega_no_pedido(Sessao(tmp_path, plugin))
