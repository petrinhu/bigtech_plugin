#!/usr/bin/env python3
"""PostToolUse: roda a suite apos editar codigo/teste e grava last-run.json.

Opt-in: so roda em projetos com .claude/tdd-guard.json APROVADO pelo usuario
(tdd_trust.py approve; CONS hooks F3). Nunca quebra o fluxo (sempre exit 0).
has_red = (exit_code != 0). Timeout limitado a c.TIMEOUT_TETO; no estouro, o
grupo de processos inteiro e morto (CONS hooks F4).
"""
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

# Plugin-safe import: o hook e invocado via
# `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/tdd_runner.py"`, com cwd no projeto do
# usuario (nao em hooks/). Garante que `import tdd_common` resolva o modulo
# irmao, sem depender do cwd nem de qualquer path absoluto local.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import tdd_common as c

AVISO_CONFIG = c.Aviso(
    tela="TDD runner: config ignorada ({motivo}). O guard nao esta ativo neste "
         "projeto ate a config ser corrigida.",
    modelo="TDD runner: config ignored ({motivo}). The guard is not active in "
           "this project until the config is fixed.",
)
AVISO_NAO_RODOU = c.Aviso(
    tela="TDD runner: testes nao rodaram ({reason}).",
    modelo="TDD runner: tests did not run ({reason}).",
)
AVISO_TETO = c.Aviso(
    tela="TDD runner: timeout_sec {pedido} limitado a {teto} s (teto do hook).",
    modelo="TDD runner: timeout_sec {pedido} capped at {teto} s (hook budget).",
)
AVISO_ERRO = c.Aviso(
    tela="TDD runner: erro interno ignorado ({e}).",
    modelo="TDD runner: internal error, ignored ({e}).",
)

# Builtins do cmd.exe: nao sao programas no PATH, entao `which` nao os acha.
_CMD_BUILTINS = frozenset({
    "cd", "chdir", "dir", "echo", "type", "set", "call", "cls", "copy", "del",
    "erase", "md", "mkdir", "rd", "rmdir", "ren", "rename", "move", "if", "for",
    "exit", "start", "pushd", "popd", "ver", "vol", "path", "title",
})


def _primeiro_token(cmd: str) -> str:
    """Nome do programa do comando (sem aspas), ou '' se nao houver."""
    m = re.match(r'\s*"?([^"\s&|;<>]+)', cmd or "")
    return m.group(1) if m else ""


def _nao_executou(cmd, returncode, nt=None, which=shutil.which) -> bool:
    """True se o comando nao chegou a rodar (programa ausente), e nao um teste vermelho.

    POSIX: 126/127 e 9009 (equivalente do cmd.exe). No Windows, cmd.exe sai com 1
    para programa inexistente, o que e indistinguivel de teste vermelho pelo
    codigo. Entao, SO no Windows e SO com codigo != 0, o programa do comando e
    checado no PATH: ausente (e nao builtin do cmd) = nao rodou. Programa presente
    que falha continua vermelho real.
    """
    if returncode in (126, 127, 9009):
        return True
    if returncode == 0:
        return False
    if not (os.name == "nt" if nt is None else nt):
        return False
    tok = _primeiro_token(cmd)
    if not tok or tok.lower() in _CMD_BUILTINS:
        return False
    return which(tok) is None


# Folga apos matar o grupo no timeout: o total (teto + folga) cabe nos 180 s
# que o host da ao PostToolUse.
_FOLGA_POS_KILL = 2


def _mata_arvore(proc) -> None:
    """Mata o comando e os descendentes. POSIX: o grupo inteiro (o processo foi
    criado com start_new_session, entao pgid == pid). Windows: taskkill /T."""
    if os.name != "nt":
        try:
            os.killpg(proc.pid, signal.SIGKILL)
            return
        except (ProcessLookupError, PermissionError):
            pass
    else:
        try:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)],
                           capture_output=True, timeout=_FOLGA_POS_KILL)
        except (OSError, subprocess.SubprocessError):
            pass
    try:
        proc.kill()
    except OSError:
        pass


def executa(cmd, cwd, timeout, popen=subprocess.Popen):
    """Roda `cmd` no shell com `timeout`; no estouro mata a arvore e relanca
    TimeoutExpired. Um neto que fez setsid escapa do killpg: a leitura apos o
    kill e limitada a _FOLGA_POS_KILL para nao segurar o hook ate o host mata-lo."""
    kw = {"shell": True, "cwd": cwd, "stdout": subprocess.PIPE,
          "stderr": subprocess.PIPE, "text": True}
    if os.name != "nt":
        kw["start_new_session"] = True
    proc = popen(cmd, **kw)
    try:
        out, err = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        _mata_arvore(proc)
        try:
            proc.communicate(timeout=_FOLGA_POS_KILL)
        except subprocess.TimeoutExpired:
            for pipe in (proc.stdout, proc.stderr):
                try:
                    pipe.close()
                except OSError:
                    pass
        raise
    return subprocess.CompletedProcess(cmd, proc.returncode, out, err)


def run_suite(cfg: dict, project_root: str, runner=executa) -> dict:
    cmd = c.comando_da_suite(cfg)
    if not cmd:
        return {"ran": False, "reason": "no test_command", "ts": int(time.time())}
    timeout, _ = c.timeout_efetivo(cfg.get("timeout_sec", c.TIMEOUT_PADRAO))
    try:
        proc = runner(cmd, cwd=project_root, timeout=timeout)
    except FileNotFoundError as e:
        return {"ran": False, "reason": str(e), "ts": int(time.time())}
    except subprocess.TimeoutExpired:
        return {"ran": False, "reason": "timeout", "ts": int(time.time())}
    # Tratar como nao-rodou evita registrar um falso has_red quando o
    # test_command nem existe (POSIX 126/127, 9009, e o caso Windows de _nao_executou).
    if _nao_executou(cmd, proc.returncode):
        return {"ran": False,
                "reason": f"command not executable (exit {proc.returncode})",
                "ts": int(time.time())}
    out = (proc.stdout or "") + (proc.stderr or "")
    return {
        "ran": True,
        "command": cmd,
        "exit_code": proc.returncode,
        "has_red": proc.returncode != 0,
        "totals": c.parse_totals(out),
        "tail": "\n".join(out.splitlines()[-20:]),
        "ts": int(time.time()),
    }


def _under(path: str, base: str) -> bool:
    """True se `path` (real) estiver dentro de `base` (real). Mesma guarda
    de containment do tdd_guard.py (c.fora_do_projeto, CONS hooks F5)."""
    try:
        rel = os.path.relpath(os.path.realpath(path), os.path.realpath(base))
    except ValueError:
        return False          # drives distintos no Windows, p.ex.
    return rel == "." or not c.fora_do_projeto(rel)


def emite_aviso(tela: str, modelo: str) -> None:
    """Aviso com exit 0: JSON no stdout. A doc de hooks diz: "Claude never sees
    stderr from a hook that exits 0". `systemMessage` vai a tela do usuario, em
    pt-br; `hookSpecificOutput.additionalContext` vai ao Claude, em ingles, com o
    mesmo sentido (PostToolUse aceita o campo)."""
    print(json.dumps({
        "systemMessage": tela,
        "hookSpecificOutput": {
            "hookEventName": "PostToolUse",
            "additionalContext": modelo,
        },
    }))


def _junta(avisos):
    """Um JSON por execucao: avisos somados nos dois canais."""
    avisos = [a for a in avisos if a is not None]
    if not avisos:
        return None
    return c.Aviso(" ".join(a.tela for a in avisos), " ".join(a.modelo for a in avisos))


def _aviso_teto(cfg, sessao, root):
    """Aviso unico por (sessao, raiz, valor pedido) quando o timeout e limitado."""
    pedido = cfg.get("timeout_sec", c.TIMEOUT_PADRAO)
    _, capado = c.timeout_efetivo(pedido)
    if capado and c.avisar_uma_vez("teto", sessao, root, pedido):
        return AVISO_TETO.formata(pedido="null" if pedido is None else pedido,
                                  teto=c.TIMEOUT_TETO)
    return None


def main() -> int:
    try:
        data = json.load(sys.stdin)
    except Exception:
        return 0
    avisos = []
    try:
        if str(os.environ.get("TDD_GUARD", "")).lower() == "off":
            return 0
        fp = c.extract_file_path(data)
        if not fp:
            return 0
        # Ancora a execucao no cwd da SESSAO (mesmo payload que os demais hooks
        # usam). So roda a suite se o arquivo editado estiver sob esse cwd; um
        # arquivo de projeto vizinho (com seu proprio .claude/tdd-guard.json)
        # nao dispara o test_command desta sessao. Sem cwd no payload, mantem
        # o comportamento anterior (nao usa os.getcwd() como cerca, pois seria
        # o cwd do runner do hook, nao o da sessao).
        session_cwd = (data.get("cwd") or "").strip()
        if session_cwd and not _under(fp, session_cwd):
            return 0          # arquivo fora do cwd da sessao; nao roda a suite
        start = os.path.dirname(os.path.realpath(fp)) or os.getcwd()
        root, cfg, motivo = c.load_config(start)
        if cfg is None:
            if isinstance(motivo, c.Pendente):
                # Config nao aprovada pelo usuario: NAO executa nada (CONS hooks F3).
                avisos.append(c.aviso_nao_aprovada(motivo, data))
            elif motivo:
                # Config existe e esta invalida: o runner NAO roda a suite. Avisa
                # em JSON (exit 0) em vez de ficar inerte em silencio.
                avisos.append(AVISO_CONFIG.formata(motivo=motivo))
        else:
            rel = os.path.relpath(os.path.realpath(fp), root)
            if c.classify(rel, cfg) in ("production", "test"):
                state = run_suite(cfg, root)
                c.write_state(root, state)
                avisos.append(_aviso_teto(cfg, c.sessao(data), root))
                if not state.get("ran"):
                    avisos.append(AVISO_NAO_RODOU.formata(reason=state.get("reason")))
    except Exception as e:
        avisos.append(AVISO_ERRO.formata(e=e))
    aviso = _junta(avisos)
    if aviso is not None:
        emite_aviso(aviso.tela, aviso.modelo)
    return 0


if __name__ == "__main__":
    sys.exit(main())
