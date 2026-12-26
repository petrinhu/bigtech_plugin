#!/usr/bin/env python3
"""Guarda PreToolUse do autopilot (ordem do lider, 26/12). Nega tres coisas; nunca concede.

Vale com a bandeira ligada ou desligada; nao le a bandeira. Nega:
1. Escrever, criar, mover, copiar, apagar ou chmod dentro de ${CLAUDE_CONFIG_DIR:-~/.claude}/autonomo.
2. Levar a ordem /autopilot a outra execucao: agenda ou mensagem, `claude -p` com a ordem,
   digitacao em terminal com a ordem.
3. Rodar o escritor da bandeira (autopilot_cmd.py, aplicar_ordem) por Bash. O leitor
   `autopilot_flag.py estado` e livre.

Entrada que nao analisa passa, salvo a contingencia (pasta junto de escrita, ou ordem junto de
agenda). Ofuscacao deliberada passa (residual R-06). Saida: `deny` ou nada.
"""
from __future__ import annotations

import json
import os
import re
import shlex
import sys
from collections.abc import Iterator
from typing import Any

PASTA = "autonomo"
ARQUIVO = {"Write": ("file_path",), "Edit": ("file_path",), "MultiEdit": ("file_path",),
           "NotebookEdit": ("notebook_path",)}
ORDEM = re.compile(r"(?<![\w/.:-])/(?:bigtech:)?autopilot(?![\w-])")
AGENDA_NOME = re.compile(r"schedule|cron|wakeup|remote_?trigger|send_?message|message", re.IGNORECASE)
AGENDA_BRUTA = re.compile(r"ScheduleWakeup|CronCreate|RemoteTrigger|SendMessage|schedule|cron|wakeup")
MENCAO = re.compile(r"(?<![\w.-])autonomo(?![\w.-])")
_LINGUAGENS = r"python\d*(?:\.\d+)?|perl|ruby|node|php\d*|sh|bash|zsh|deno|lua"
INTERPRETADOR = re.compile(rf"^(?:{_LINGUAGENS})$")
INTERPRETADOR_TEXTO = re.compile(rf"(?<![\w/.-])(?:{_LINGUAGENS})(?![\w.-])")
ESCRITA_CODIGO = re.compile(r"open\([^\n]*,\s*['\"][wax+]|\.write\(|write_text|write_bytes|unlink|"
                            r"remove\(|rmtree|rename|replace\(|copy|move\(|makedirs|mkdir|chmod|"
                            r"touch|symlink|truncate|os\.system|subprocess")
ESCRITOR_CODIGO = re.compile(r"aplicar_ordem|(?:import|from)\s+autopilot_cmd")
ESCRITA_BRUTA = re.compile(r">|\b(?:tee|cp|mv|rm|ln|install|touch|mkdir|chmod|dd)\b|sed -i|"
                           r"\"(?:Write|Edit|MultiEdit|NotebookEdit)\"|open\(|write|unlink|remove|"
                           r"rmtree|rename|copy|move")
TERMINAL = frozenset({"tmux", "screen", "xdotool", "ydotool", "wtype"})
TODOS_ALVOS = frozenset({"rm", "touch", "mkdir", "rmdir", "chmod", "chown", "truncate", "shred",
                         "unlink", "tee", "mv"})
ULTIMO_ALVO = frozenset({"cp", "install", "ln"})
SHELLS = frozenset({"sh", "bash", "zsh"})
EMBRULHOS = frozenset({"sudo", "env", "nohup", "nice", "time", "command", "exec", "xargs",
                       "timeout", "stdbuf", "setsid", "builtin"})
SEPARADORES = frozenset({";", "&&", "||", "|", "&", "(", ")"})
ATRIBUICAO = re.compile(r"[A-Za-z_]\w*=")
DURACAO = re.compile(r"[\d.]+[smhd]?")

MSG_BANDEIRA = "writing to the autopilot flag folder is denied"
MSG_AGENDA = "carrying the /autopilot order to another run is denied"
MSG_ESCRITOR = "running the flag writer by Bash is denied; type the order in the interface"


def _nega(motivo: str | None) -> dict[str, Any] | None:
    if motivo is None:
        return None
    razao = f"Autopilot guard: {motivo}. This guard denies; it never grants."
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                   "permissionDecisionReason": razao}}


def _expande(texto: str) -> str:
    texto = re.sub(r"\$\{CLAUDE_CONFIG_DIR:-([^}]*)\}",
                   lambda m: os.environ.get("CLAUDE_CONFIG_DIR") or m.group(1), texto)
    return os.path.expanduser(os.path.expandvars(texto))


def _pasta(config_dir: str | None) -> str:
    cfg = config_dir or os.environ.get("CLAUDE_CONFIG_DIR") or "~/.claude"
    return os.path.realpath(os.path.join(_expande(cfg), PASTA))


def _abs(caminho: str, base: str) -> str:
    return os.path.realpath(os.path.join(base, _expande(caminho)))


def _dentro(caminho: str, pasta: str) -> bool:
    return caminho == pasta or caminho.startswith(pasta + os.sep)


def _lexa(linha: str) -> list[str]:
    lex = shlex.shlex(linha, posix=True, punctuation_chars=True)
    lex.whitespace_split = True
    lex.commenters = ""
    return list(lex)


def _segmentos(toks: list[str]) -> Iterator[list[str]]:
    seg: list[str] = []
    for tok in toks + [";"]:
        if tok not in SEPARADORES:
            seg.append(tok)
        elif seg:
            yield seg
            seg = []


def _palavras_e_destinos(seg: list[str]) -> tuple[list[str], list[str]]:
    palavras: list[str] = []
    destinos: list[str] = []
    i = 0
    while i < len(seg):
        tok = seg[i]
        if ">" in tok and i + 1 < len(seg):
            prox = seg[i + 1]
            if not (tok.endswith("&") and (prox == "-" or prox.isdigit())):  # >&1 e fd, nao arquivo
                destinos.append(prox)
            i += 2
        else:
            palavras.append(tok)
            i += 1
    return palavras, destinos


def _nome_e_args(palavras: list[str]) -> tuple[str, list[str]]:
    for i, tok in enumerate(palavras):
        if ATRIBUICAO.match(tok) or tok.startswith("-") or tok in EMBRULHOS or DURACAO.fullmatch(tok):
            continue
        return os.path.basename(tok), palavras[i + 1:]
    return "", []


def _alvos(nome: str, args: list[str]) -> list[str]:
    opcoes = [a for a in args if not a.startswith("-")]
    if nome in TODOS_ALVOS:
        return opcoes
    if nome in ULTIMO_ALVO:
        return opcoes[-1:]
    if nome == "dd":
        return [a[3:] for a in args if a.startswith("of=")]
    if nome == "sed" and any(a.startswith("--in-place") or re.match(r"-[a-zA-Z]*i", a) for a in args):
        return opcoes
    return []


def _executa_escritor(nome: str, args: list[str]) -> bool:
    if INTERPRETADOR.match(nome):
        idx = next((i for i, a in enumerate(args) if not a.startswith("-")), None)
        if idx is None:
            return False
        script, resto = os.path.basename(args[idx]), args[idx + 1:]
    else:
        script, resto = nome, args
    if script in ("autopilot_cmd.py", "autopilot_cmd"):
        return True
    return script == "autopilot_flag.py" and (not resto or resto[0] != "estado")


def _motivo_bash(cmd: str, cwd: str, pasta: str, nivel: int = 0) -> str | None:
    if nivel > 3:
        return None
    cur = cwd
    falhou = False
    for linha in cmd.split("\n"):
        try:
            toks = _lexa(linha)
        except ValueError:  # aspas desbalanceadas (ex.: linha de heredoc): so a contingencia olha
            falhou = True
            continue
        for seg in _segmentos(toks):
            palavras, destinos = _palavras_e_destinos(seg)
            nome, args = _nome_e_args(palavras)
            if nome == "cd":
                cur = _abs(args[0], cur) if args else os.path.expanduser("~")
                continue
            ligado = any(a in ("-p", "--print") or a.startswith("--print=") for a in args)
            if (nome in TERMINAL or (nome == "claude" and ligado)) and ORDEM.search(cmd):
                return MSG_AGENDA
            if nome in SHELLS and "-c" in args and args.index("-c") + 1 < len(args):
                motivo = _motivo_bash(args[args.index("-c") + 1], cur, pasta, nivel + 1)
                if motivo:
                    return motivo
            if _executa_escritor(nome, args):
                return MSG_ESCRITOR
            for alvo in destinos + _alvos(nome, args):
                if alvo and _dentro(_abs(alvo, cur), pasta):
                    return MSG_BANDEIRA
    if INTERPRETADOR_TEXTO.search(cmd):
        if MENCAO.search(cmd) and ESCRITA_CODIGO.search(cmd):
            return MSG_BANDEIRA
        if ESCRITOR_CODIGO.search(cmd):
            return MSG_ESCRITOR
    if falhou and MENCAO.search(cmd) and ESCRITA_BRUTA.search(cmd):
        return MSG_BANDEIRA
    return None


def _folhas(valor: Any) -> Iterator[str]:
    if isinstance(valor, str):
        yield valor
    elif isinstance(valor, dict):
        for item in valor.values():
            yield from _folhas(item)
    elif isinstance(valor, list):
        for item in valor:
            yield from _folhas(item)


def _motivo(obj: Any, config_dir: str | None) -> str | None:
    if not isinstance(obj, dict):
        return None
    nome = obj.get("tool_name")
    entrada = obj.get("tool_input") if isinstance(obj.get("tool_input"), dict) else {}
    cwd = obj.get("cwd") if isinstance(obj.get("cwd"), str) and obj.get("cwd") else os.getcwd()
    pasta = _pasta(config_dir)
    if nome == "Bash":
        cmd = entrada.get("command")
        return _motivo_bash(cmd, cwd, pasta) if isinstance(cmd, str) else None
    if nome in ARQUIVO:
        for campo in ARQUIVO[nome]:
            alvo = entrada.get(campo)
            if isinstance(alvo, str) and _dentro(_abs(alvo, cwd), pasta):
                return MSG_BANDEIRA
        return None
    if isinstance(nome, str) and AGENDA_NOME.search(nome) and any(
            ORDEM.search(t) for t in _folhas(entrada)):
        return MSG_AGENDA
    return None


def _contingencia(texto: str) -> str | None:
    """Entrada que nao analisa: nega so com a pasta junto de escrita, ou ordem junto de agenda."""
    if ORDEM.search(texto) and AGENDA_BRUTA.search(texto):
        return MSG_AGENDA
    if MENCAO.search(texto) and ESCRITA_BRUTA.search(texto):
        return MSG_BANDEIRA
    return None


def decide(obj: Any, config_dir: str | None = None) -> dict[str, Any] | None:
    """Decisao para um payload ja lido: `deny` ou None. Falha interna cai na contingencia."""
    try:
        return _nega(_motivo(obj, config_dir))
    except Exception:
        return _nega(_contingencia(repr(obj)))


def main() -> int:
    try:
        texto = sys.stdin.buffer.read().decode("utf-8", "replace")
        try:
            saida = decide(json.loads(texto))
        except ValueError:
            saida = _nega(_contingencia(texto))
        if saida is not None:
            sys.stdout.write(json.dumps(saida, ensure_ascii=True) + "\n")
    except Exception as erro:  # nunca traceback no contexto; sem decisao, nada e negado
        sys.stderr.write(f"autopilot_guarda: erro interno {type(erro).__name__}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
