#!/usr/bin/env python3
"""
bigtech_reinforce.py

Hook UserPromptSubmit. Reforco por turno do MODO DE OPERACAO bigtech, escopado
por marcador para nao virar ruido global.

Dois modos, mutuamente exclusivos:

1) REFORCO (projeto ja classificado): se existe `.bigtech-porte` na raiz do
   projeto (cwd), injeta a cada turno um lembrete curto do MODO DE OPERACAO
   bigtech, para manter esse modo quando outros plugins/skills injetam
   instrucoes concorrentes.

2) ROTEAMENTO (projeto ainda nao classificado): se o prompt do usuario pede a
   constelacao C-level ("c-level", "bigtech", "montar o time", ...), injeta um
   ponteiro forte para invocar /bigtech:bigtech (Cosimo). Resolve o caso "peco a
   constelacao e ela nao e usada".

O marcador `.bigtech-porte` e relativo ao PROJETO do usuario (cwd), nao ao
plugin.

Anti-ruido: NUNCA injeta nos dois casos ao mesmo tempo; nao injeta em projeto
sem marcador quando o prompt nao pede a constelacao. Sempre exit 0; silent-fail
em qualquer erro (lembrete nunca bloqueia o turno).
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from bigtech_hook_io import nome_evento

MARKER = ".bigtech-porte"
MAX_MARKER_BYTES = 4096
# Valores canônicos de porte arquitetural. `solo` é alias deprecado → early.
VALID_PORTES = frozenset({"early", "scale", "bigtech"})
DEPRECATED_PORTE_ALIASES = {"solo": "early"}

# Gatilhos de linguagem natural que significam "quero a constelacao C-level".
# Inclui termos de orquestracao e gerencia (Cosimo = Chief of Staff orquestrador;
# C-levels = camada gerencial/lideranca). Aceita pt-br e ingles.
#
# Estrutura em camadas para evitar falsos positivos (ex.: "gestao de memoria",
# "manage the connection pool", "constellation pattern", "orquestrador de
# containers") sem perder verdadeiros positivos:
#   (a) STRONG_RE  — termos inequivocos da org/constelacao; disparam sozinhos.
#   (b) CONTEXT_RE — verbos genericos de gerencia/orquestracao SO quando perto
#       de um substantivo de equipe/projeto (time|equipe|projeto|empresa|
#       agentes|produto|c-level), em qualquer ordem e com pequena janela.
#   (c) ASSEMBLE_RE — verbos de montar/criar/estruturar/organizar (qualquer
#       conjugacao) perto de um alvo (time|equipe|empresa|agentes|produto/
#       c-level), corrigindo o falso-negativo "monte/monta o time".

# (a) Termos fortes: a propria org, papeis nomeados, jargao C-level explicito.
STRONG_RE = re.compile(
    r"\b(?:"
    r"c-?level(?:s|es)?|clevel(?:s)?|c-?suite|"
    r"bigtech|big\s*tech|"
    r"chief\s+of\s+staff|c[óo]simo|cosmo|"
    r"time\s+de\s+agent\w*|agentes?\s+dev|dev\s+agent\w*"
    r")\b",
    re.IGNORECASE,
)

# Substantivos que ancoram o contexto "equipe/projeto/empresa/agentes/produto".
_CTX = r"(?:time|equipe|projeto|empresa|agentes?|produto|c-?levels?|team)"
# Verbos/termos genericos que so contam perto de um contexto de equipe/projeto.
_GENERIC = (
    r"(?:orquestr\w*|orchestrat\w*|gerenc\w*|gerente|gestor|gest[ãa]o|"
    r"manage\w*|management|coorden\w*|coordinat\w*|constela\w*|constellation)"
)
# (b) Generico + contexto, em qualquer ordem, com janela curta (ate ~3 palavras).
CONTEXT_RE = re.compile(
    r"\b" + _GENERIC + r"\b(?:\W+\w+){0,3}?\W+" + _CTX + r"\b"
    r"|\b" + _CTX + r"\b(?:\W+\w+){0,3}?\W+" + _GENERIC + r"\b",
    re.IGNORECASE,
)

# Verbos de montagem/criacao (qualquer conjugacao pt-br + ingles).
_ASSEMBLE = (
    r"(?:mont\w*|estrutur\w*|organiz\w*|criar?|cri[ae]\w*|montar|"
    r"build|assemble|set\s+up|setup|stand\s+up)"
)
# Alvo da montagem (nao inclui 'projeto': "montar o projeto" e ambiguo demais).
_ASSEMBLE_TGT = r"(?:time|equipe|empresa|agentes?|produto|c-?levels?|team)"
# (c) Verbo de montagem perto do alvo, em qualquer ordem, janela curta.
ASSEMBLE_RE = re.compile(
    r"\b" + _ASSEMBLE + r"\b(?:\W+\w+){0,3}?\W+" + _ASSEMBLE_TGT + r"\b"
    r"|\b" + _ASSEMBLE_TGT + r"\b(?:\W+\w+){0,3}?\W+" + _ASSEMBLE + r"\b",
    re.IGNORECASE,
)


class _Trigger:
    """Une as tres camadas num objeto com .search(prompt) (drop-in p/ regex)."""

    @staticmethod
    def search(text: str):
        return (
            STRONG_RE.search(text)
            or CONTEXT_RE.search(text)
            or ASSEMBLE_RE.search(text)
        )


TRIGGER_RE = _Trigger()


def normalize_porte(raw: str) -> str:
    """Normaliza valor de porte. `solo` (deprecado) → early; desconhecido permanece."""
    p = (raw or "").strip().lower()
    if not p:
        return "classificado"
    if p in DEPRECATED_PORTE_ALIASES:
        return DEPRECATED_PORTE_ALIASES[p]
    return p


def read_porte(marker_path: str) -> str:
    """Le a primeira linha do marcador e extrai 'porte=<x>'. Fallback seguro.

    Normaliza alias deprecado `solo` → `early` (piso oficial). Nao reescreve o
    arquivo; so o valor exposto ao contexto da sessao.
    """
    try:
        with open(marker_path, "r", encoding="utf-8", errors="replace") as fh:
            head = fh.read(MAX_MARKER_BYTES)
    except Exception:
        return "classificado"
    m = re.search(r"porte\s*=\s*([A-Za-z]+)", head)
    if not m:
        return "classificado"
    return normalize_porte(m.group(1))


def emit(msg: str, evento: str = "UserPromptSubmit") -> None:
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": evento,
            "additionalContext": msg,
        }
    }))


def _campo_str(data: dict, chave: str) -> str:
    """Valor string do campo, ou "" se ausente ou de outro tipo (tratado como ausente)."""
    valor = data.get(chave)
    return valor if isinstance(valor, str) else ""


def _cwd_do_processo() -> str:
    """os.getcwd() protegido: diretorio corrente apagado levanta OSError."""
    try:
        return os.getcwd()
    except OSError:
        return ""


def _main() -> int:
    try:
        data = json.load(sys.stdin)
    except Exception:
        data = {}
    # JSON valido porem nao-dict (null, [], "texto", 12) tambem cai no
    # fail-open: normaliza para {} antes de qualquer data.get(...).
    if not isinstance(data, dict):
        data = {}

    evento = nome_evento(data, "UserPromptSubmit")
    cwd = (_campo_str(data, "cwd") or _cwd_do_processo()).strip()
    prompt = _campo_str(data, "prompt")

    if not cwd or not os.path.isdir(cwd):
        return 0

    marker_path = os.path.join(cwd, MARKER)
    classificado = os.path.isfile(marker_path)

    # MODO 1 — reforco por turno em projeto ja classificado.
    if classificado:
        porte = read_porte(marker_path)
        emit(
            "[bigtech] BIGTECH ACTIVE (porte=" + porte + "). Cosimo plans; "
            "the main thread dispatches the agents.\n"
            "High-value decision: AskUserQuestion to the user. "
            "User instructions (CLAUDE.md) take precedence.",
            evento,
        )
        return 0

    # MODO 2 — roteamento quando o usuario pede a constelacao num projeto ainda
    # nao classificado. So dispara se o prompt casa um gatilho.
    if prompt and TRIGGER_RE.search(prompt):
        emit(
            "[bigtech] The user wants the C-level constellation. Route to "
            "/bigtech:bigtech (Cosimo plans; main thread dispatches).\n"
            "Engineering: /bigtech:proj_software. High-value decision: "
            "AskUserQuestion. User instructions (CLAUDE.md) take precedence.",
            evento,
        )
        return 0

    return 0


def main() -> int:
    """Fail-silent: qualquer erro inesperado vira exit 0 sem stdout (lembrete nunca bloqueia)."""
    try:
        return _main()
    except Exception:
        return 0


if __name__ == "__main__":
    sys.exit(main())
