#!/usr/bin/env python3
"""PreToolUse: bloqueia escrita de codigo de producao sem teste vermelho.

Opt-in: so atua em projetos com .claude/tdd-guard.json aprovado pelo usuario
(CONS hooks F3; sem aprovacao fica inerte e avisa uma vez). Sinal de red = exit
code do comando de teste, gravado por tdd_runner.py em last-run.json.
"""
import json
import os
import sys
from pathlib import Path

# Plugin-safe import: o hook e invocado via
# `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/tdd_guard.py"`, com cwd no projeto do
# usuario (nao em hooks/). Garante que `import tdd_common` resolva o modulo
# irmao, sem depender do cwd nem de qualquer path absoluto local.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import tdd_common as c

MSG_NO_STATE = (
    "TDD guard: nenhuma execucao de teste registrada para este projeto.\n"
    "Voce esta tentando escrever codigo de producao ({rel}) sem um teste "
    "vermelho.\nEscreva primeiro um teste que falhe (red). Para refatorar ou "
    "desligar o guard, peça ao usuário."
)
MSG_ALL_GREEN = (
    "TDD guard: a suite esta toda verde.\n"
    "Nao ha teste vermelho que justifique escrever producao ({rel}).\n"
    "Escreva um teste que falhe primeiro (red). Para refatorar ou desligar o "
    "guard, peça ao usuário."
)
WARN_BROKEN = c.Aviso(
    tela=(
        "TDD guard: a ultima execucao de teste nao rodou (motivo: {reason}). "
        "Permitindo a edicao (fail-open). Verifique .claude/tdd-guard.json "
        "(test_command, timeout_sec) ou o ambiente de teste."
    ),
    modelo=(
        "TDD guard: the last test run did not run (reason: {reason}). Allowing "
        "the edit (fail-open). Check .claude/tdd-guard.json (test_command, "
        "timeout_sec) or the test environment."
    ),
)
MSG_CONFIG_INVALIDA = c.Aviso(
    tela=(
        "TDD guard: a config do projeto foi ignorada ({motivo}). O guard nao esta "
        "ativo neste projeto ate a config ser corrigida."
    ),
    modelo=(
        "TDD guard: the project config was ignored ({motivo}). The guard is not "
        "active in this project until the config is fixed."
    ),
)
WARN_STATE_IO = c.Aviso(
    tela=(
        "TDD guard: falha de I/O ao ler o estado de teste ({err}). "
        "Permitindo a edicao (fail-open) para nao bloquear producao legitima por "
        "erro de leitura. Verifique permissoes/espaco em ~/.claude/state."
    ),
    modelo=(
        "TDD guard: I/O error reading the test state ({err}). Allowing the edit "
        "(fail-open) so legitimate production code is not blocked by a read "
        "error. Check permissions and disk space in ~/.claude/state."
    ),
)


def evaluate(data: dict, env: dict):
    """Retorna (exit_code, msg). 2 = bloqueia (msg str, vai ao stderr); 0 = permite
    (msg vazio, ou c.Aviso com tela pt-br e modelo em ingles)."""
    if str(env.get("TDD_GUARD", "")).lower() == "off":
        return 0, ""

    fp = c.extract_file_path(data)
    if not fp:
        return 0, ""

    start = os.path.dirname(os.path.realpath(fp)) or os.getcwd()
    root, cfg, motivo = c.load_config(start)
    if cfg is None:
        if isinstance(motivo, c.Pendente):
            # Config nao aprovada: inerte (sem estado, bloquearia todo o repo) e
            # avisa uma vez por sessao, com o runner (CONS hooks F3).
            return 0, c.aviso_nao_aprovada(motivo, data) or ""
        if motivo:
            # Config existe e esta invalida: o guard NAO esta ativo. Avisa (JSON,
            # exit 0) em vez de desligar em silencio.
            return 0, MSG_CONFIG_INVALIDA.formata(motivo=motivo)
        return 0, ""          # projeto sem opt-in: inerte

    try:
        rel = os.path.relpath(os.path.realpath(fp), root)
    except ValueError:
        # Drives distintos no Windows (C:\ vs D:\) fazem relpath lancar
        # ValueError. FAIL-OPEN, simetrico ao tdd_runner._under(): permitir e
        # melhor que bloquear producao legitima por um caso de path do SO.
        return 0, ""
    if c.fora_do_projeto(rel):
        return 0, ""
    kind = c.classify(rel, cfg)
    if kind != "production":
        return 0, ""          # teste / excluido / ignorado: permite

    if str(env.get("TDD_PHASE", "")).lower() == "refactor":
        return 0, ""

    try:
        state = c.read_state(root)
    except OSError as e:
        # Erro de I/O ao ler o estado (HOME read-only, sem permissao, disco
        # cheio): FAIL-OPEN. Tratar como "sem teste" e bloquear seria punir
        # producao legitima por um problema de leitura. Distinto de None
        # (estado ausente), que continua bloqueando como antes.
        return 0, WARN_STATE_IO.formata(err=e)
    if state is None:
        return 2, MSG_NO_STATE.format(rel=rel)
    if not state.get("ran", False):
        return 0, WARN_BROKEN.formata(reason=state.get("reason", "unknown"))
    if state.get("has_red"):
        return 0, ""
    return 2, MSG_ALL_GREEN.format(rel=rel)


def emite_aviso(tela: str, modelo: str) -> None:
    """Aviso com exit 0: JSON no stdout. A doc de hooks diz: "Claude never sees
    stderr from a hook that exits 0". `systemMessage` vai a tela do usuario, em
    pt-br; `hookSpecificOutput.additionalContext` vai ao Claude, em ingles, com o
    mesmo sentido (PreToolUse aceita o campo)."""
    print(json.dumps({
        "systemMessage": tela,
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "additionalContext": modelo,
        },
    }))


def main() -> int:
    try:
        data = json.load(sys.stdin)
    except Exception:
        return 0   # stdin invalido: fail-open
    try:
        code, msg = evaluate(data, os.environ)
    except Exception as e:
        emite_aviso(f"TDD guard: erro interno, permitindo ({e}).",
                    f"TDD guard: internal error, allowing ({e}).")
        return 0   # qualquer erro: fail-open
    if msg and code != 0:
        # Bloqueio (exit 2): o Claude le o stderr.
        print(msg, file=sys.stderr)
    elif msg:
        emite_aviso(msg.tela, msg.modelo)
    return code


if __name__ == "__main__":
    sys.exit(main())
