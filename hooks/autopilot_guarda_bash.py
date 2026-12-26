"""Analise do Bash e dos caminhos para a guarda do autopilot (ver autopilot_guarda.py).

Sem veredito proprio: devolve a mensagem de negacao ou None. Negacoes: escrita na pasta de bandeiras
(ou rm/mv de um pai dela), ordem /autopilot levada a agenda, `claude -p` ou terminal, escritor rodado.
"""
from __future__ import annotations

import os
import re
import shlex
import sys
from collections.abc import Iterator

PASTA = "autonomo"
ORDEM = re.compile(r"(?<![\w/.:-])/(?:bigtech:)?autopilot(?![\w-])")
# caminho da pasta de bandeiras no texto bruto (`/autonomo` como componente), nao a palavra solta
# linear: sem prefixo com classe repetida (backtracking quadratico em entrada grande)
MENCAO = re.compile(r"/autonomo(?=$|[/\s'\"),;])", re.MULTILINE)
TERMINAL_TEXTO = re.compile(r"\b(?:tmux|screen|xdotool|ydotool|wtype)\b")
CLAUDE_TEXTO = re.compile(r"\bclaude\b")
OPCAO_PRINT = re.compile(r"\s-[a-zA-Z]*p|--print")
_LINGUAGENS = r"python\d*(?:\.\d+)?|perl|ruby|node|php\d*|sh|bash|zsh|dash|ksh|deno|lua"
INTERPRETADOR = re.compile(rf"^(?:{_LINGUAGENS})$")
INTERPRETADOR_TEXTO = re.compile(rf"(?<![\w.-])(?:{_LINGUAGENS})(?![\w.-])")
ESCRITA_CODIGO = re.compile(r"open\((?:[^\n]{0,200}?),\s*['\"][wax+]|\.write\(|write_text|write_bytes|unlink|"
                            r"remove\(|rmtree|rename|replace\(|copy|move\(|makedirs|mkdir|chmod|"
                            r"touch|symlink|truncate|os\.system|subprocess")
ESCRITOR_CODIGO = re.compile(r"aplicar_ordem|(?:import|from)\s+autopilot_cmd")
ESCRITA_BRUTA = re.compile(r">|\b(?:tee|cp|mv|rm|ln|install|touch|mkdir|chmod|dd)\b|sed -i|"
                           r"\"(?:Write|Edit|MultiEdit|NotebookEdit)\"|open\(|write|unlink|remove|"
                           r"rmtree|rename|copy|move")
TERMINAL = frozenset({"tmux", "screen", "xdotool", "ydotool", "wtype"})
TODOS_ALVOS = frozenset({"rm", "touch", "mkdir", "rmdir", "chmod", "chown", "truncate", "shred",
                         "unlink", "tee", "mv"})
DESTRUTIVOS = frozenset({"rm", "rmdir", "unlink", "shred", "mv"})
ULTIMO_ALVO = frozenset({"cp", "install", "ln"})
SHELLS = frozenset({"sh", "bash", "zsh", "dash", "ksh"})
# embrulhos de comando e palavras de gramatica do shell (`{ }`, `!`, if/then/else...): pulados
EMBRULHOS = frozenset({"sudo", "env", "nohup", "nice", "time", "command", "exec", "xargs", "timeout",
                       "stdbuf", "setsid", "builtin", "{", "}", "!", "if", "then", "else", "elif",
                       "do", "while", "until"})
ATRIBUICAO = re.compile(r"[A-Za-z_]\w*=")
DURACAO = re.compile(r"[\d.]+[smhd]?")
CODIGO_SHELL = re.compile(r"-[a-zA-Z]*c[a-zA-Z]*")
ESCRITOR_NOMES = ("autopilot_cmd.py", "autopilot_cmd")
LEITOR_NOMES = ("autopilot_flag.py", "autopilot_flag")

MSG_BANDEIRA = "writing to the autopilot flag folder is denied"
MSG_AGENDA = "carrying the /autopilot order to another run is denied"
MSG_ESCRITOR = "running the flag writer by Bash is denied; type the order in the interface"


def expande(texto: str) -> str:
    texto = re.sub(r"\$\{CLAUDE_CONFIG_DIR:-([^}]*)\}",
                   lambda m: os.environ.get("CLAUDE_CONFIG_DIR") or m.group(1), texto)
    return os.path.expanduser(os.path.expandvars(texto))


def pasta_de_bandeiras(config_dir: str | None) -> str:
    cfg = config_dir or os.environ.get("CLAUDE_CONFIG_DIR") or "~/.claude"
    return os.path.realpath(os.path.join(expande(cfg), PASTA))


def abs_de(caminho: str, base: str) -> str:
    return os.path.realpath(os.path.join(base, expande(caminho)))


def _caixa(caminho: str) -> str:  # macOS: sistema de arquivos sem diferenciar maiusculas
    return caminho.lower() if sys.platform == "darwin" else caminho


def dentro(caminho: str, pasta: str) -> bool:
    c, p = _caixa(caminho), _caixa(pasta)
    return c == p or c.startswith(p + os.sep)


def _ancestral(caminho: str, pasta: str) -> bool:
    return _caixa(pasta).startswith(_caixa(caminho).rstrip(os.sep) + os.sep)


LIMITE_LINHA = 65536  # shlex e quadratico em linha longa; acima disso so a contingencia olha


def _lexa(linha: str) -> list[str]:
    if len(linha) > LIMITE_LINHA:
        raise ValueError("linha grande demais para analisar")
    lex = shlex.shlex(linha, posix=True, punctuation_chars=True)
    lex.whitespace_split = True
    lex.commenters = ""
    return list(lex)


def _eh_separador(tok: str) -> bool:  # `;`, `&&`, `||`, `|`, `&`, `(`, `)` e combinacoes deles
    return bool(tok) and set(tok) <= set("();|&")


def _segmentos(toks: list[str]) -> Iterator[list[str]]:
    seg: list[str] = []
    for tok in toks + [";"]:
        if not _eh_separador(tok):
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


def _codigo_shell(nome: str, args: list[str]) -> str | None:
    """Codigo que um shell ou `eval` executa: o argumento depois de -c (-lc, -xc...), ou tudo."""
    if nome == "eval":
        return " ".join(args)
    if nome in SHELLS:
        idx = next((i for i, a in enumerate(args) if CODIGO_SHELL.fullmatch(a)), None)
        if idx is not None and idx + 1 < len(args):
            return args[idx + 1]
    return None


def _alvos(nome: str, args: list[str]) -> list[str]:
    opcoes = [a for a in args if not a.startswith("-")]
    if nome in TODOS_ALVOS:
        return opcoes
    if nome in ULTIMO_ALVO:
        if any(a == "-t" or a.startswith("--target-directory") or re.match(r"-[a-zA-Z]*t", a) for a in args):
            return opcoes + [a.split("=", 1)[1] for a in args if a.startswith("--target-directory=")]
        return opcoes[-1:]
    if nome == "dd":
        return [a[3:] for a in args if a.startswith("of=")]
    if nome == "sed" and any(a.startswith("--in-place") or re.match(r"-[a-zA-Z]*i", a) for a in args):
        return opcoes
    return []


def _executa_escritor(nome: str, args: list[str]) -> bool:
    if INTERPRETADOR.match(nome):  # o script pode estar depois de opcoes com valor (-X utf8)
        for i, arg in enumerate(args):
            base = os.path.basename(arg)
            if base in ESCRITOR_NOMES:
                return True
            if base in LEITOR_NOMES:
                return not (i + 1 < len(args) and args[i + 1] == "estado")
        return False
    if nome in ESCRITOR_NOMES:
        return True
    return nome in LEITOR_NOMES and (not args or args[0] != "estado")


def _agenda_textual(cmd: str) -> bool:
    """Terminal ou `claude` com -p/--print em algum ponto do texto (uma passada, sem retrocesso)."""
    if TERMINAL_TEXTO.search(cmd):
        return True
    primeiro = CLAUDE_TEXTO.search(cmd)
    return primeiro is not None and OPCAO_PRINT.search(cmd, primeiro.end()) is not None


def motivo_bash(cmd: str, cwd: str, pasta: str, nivel: int = 0) -> str | None:
    if nivel > 3:
        return None
    cmd = cmd.replace("\\\n", "")  # continuacao de linha, como o bash: junta sem espaco
    cur = cwd
    falhou = False
    for linha in cmd.split("\n"):
        try:
            toks = _lexa(linha)
        except ValueError:  # aspas desbalanceadas: esta linha so a contingencia olha
            falhou = True
            continue
        for seg in _segmentos(toks):
            palavras, destinos = _palavras_e_destinos(seg)
            nome, args = _nome_e_args(palavras)
            if nome == "cd":
                cur = abs_de(args[0], cur) if args else os.path.expanduser("~")
                continue
            ligado = any(a == "--print" or a.startswith("--print=") or re.fullmatch(r"-[a-zA-Z]*p[a-zA-Z]*", a)
                         for a in args)  # -p, -cp, -pc: opcoes curtas combinadas
            if (nome in TERMINAL or (nome == "claude" and ligado)) and ORDEM.search(cmd):
                return MSG_AGENDA
            cod = _codigo_shell(nome, args)
            if cod is not None:
                motivo = motivo_bash(cod, cur, pasta, nivel + 1)
                if motivo:
                    return motivo
            if _executa_escritor(nome, args):
                return MSG_ESCRITOR
            for alvo in destinos + _alvos(nome, args):
                absoluto = abs_de(alvo, cur) if alvo else ""
                if absoluto and (dentro(absoluto, pasta)
                                 or (nome in DESTRUTIVOS and _ancestral(absoluto, pasta))):
                    return MSG_BANDEIRA
    if INTERPRETADOR_TEXTO.search(cmd):
        if MENCAO.search(cmd) and ESCRITA_CODIGO.search(cmd):
            return MSG_BANDEIRA
        if ESCRITOR_CODIGO.search(cmd):
            return MSG_ESCRITOR
    if falhou:  # sem analise: so os sinais brutos decidem
        if ORDEM.search(cmd) and _agenda_textual(cmd):
            return MSG_AGENDA
        if INTERPRETADOR_TEXTO.search(cmd) and "autopilot_cmd" in cmd:
            return MSG_ESCRITOR
        if MENCAO.search(cmd) and ESCRITA_BRUTA.search(cmd):
            return MSG_BANDEIRA
    return None
