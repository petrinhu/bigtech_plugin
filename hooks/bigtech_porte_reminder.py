#!/usr/bin/env python3
"""
bigtech_porte_reminder.py

Hook SessionStart. Em projeto ja classificado, ancora o MODO DE OPERACAO
bigtech no inicio da sessao. Em projeto de codigo sem classificacao, da um
lembrete leve, anti-ruido, para classificar o PORTE via /bigtech:bigtech (que
invoca o Cosimo / Chief of Staff) e dimensionar a constelacao de agents.

Logica:
- Com o marcador `.bigtech-porte` na raiz do projeto, ANCORA o modo de
  operacao e cita o porte gravado no marcador. Vale em qualquer diretorio com
  o marcador, de codigo ou nao. O marcador e relativo ao PROJETO do usuario
  (cwd), nao ao plugin.
- Sem o marcador, so dispara em diretorio que parece PROJETO DE CODIGO (tem
  marcador de build ou manifesto, como CMakeLists.txt, package.json,
  pyproject.toml, go.mod, Cargo.toml, Makefile ou *.csproj; lista completa em
  CODE_MARKERS e CODE_GLOBS). CLAUDE.md ou .git sozinhos NAO contam (amplo
  demais, pegaria pastas de doc). Ai lembra de classificar o porte.
- Fora disso, fica em silencio.
- Quando /bigtech:bigtech classifica o porte, grava `.bigtech-porte`: o
  lembrete de classificar para e o hook passa a ancorar o modo.

Saida: JSON com hookSpecificOutput.additionalContext quando dispara; nada caso
contrario. Sempre exit 0 (lembrete, nunca bloqueia).
"""
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from bigtech_hook_io import nome_evento

MARKER = ".bigtech-porte"
MAX_MARKER_BYTES = 4096
# Valores canônicos de porte arquitetural. `solo` é alias deprecado → early.
DEPRECATED_PORTE_ALIASES = {"solo": "early"}

# Manifestos/marcadores que caracterizam projeto de codigo (basenames exatos).
CODE_MARKERS = (
    "CMakeLists.txt",
    "package.json",
    "pyproject.toml",
    "go.mod",
    "Cargo.toml",
    "composer.json",
    "build.gradle",
    "build.gradle.kts",
    "Makefile",
    "setup.py",
)

# Marcadores por glob (extensoes de projeto).
CODE_GLOBS = ("*.csproj", "*.pro", "*.sln", "*.xcodeproj")


def is_code_project(d: str) -> bool:
    for m in CODE_MARKERS:
        if os.path.isfile(os.path.join(d, m)):
            return True
    for g in CODE_GLOBS:
        if glob.glob(os.path.join(d, g)):
            return True
    return False


def normalize_porte(raw: str) -> str:
    """Normaliza valor de porte. `solo` (deprecado) → early."""
    p = (raw or "").strip().lower()
    if not p:
        return "classificado"
    if p in DEPRECATED_PORTE_ALIASES:
        return DEPRECATED_PORTE_ALIASES[p]
    return p


def read_porte(marker_path: str) -> str:
    """Le 'porte=<x>' do marcador; normaliza alias deprecado solo→early."""
    try:
        with open(marker_path, "r", encoding="utf-8", errors="replace") as fh:
            head = fh.read(MAX_MARKER_BYTES)
        m = re.search(r"porte\s*=\s*([A-Za-z]+)", head)
        if m:
            return normalize_porte(m.group(1))
    except Exception:
        pass
    return "classificado"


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

    evento = nome_evento(data, "SessionStart")
    cwd = (_campo_str(data, "cwd") or _cwd_do_processo()).strip()
    if not cwd or not os.path.isdir(cwd):
        return 0

    marker_path = os.path.join(cwd, MARKER)

    # Ja classificado: em vez de silencio, ANCORAR o modo de operacao bigtech
    # logo no inicio da sessao. O reforco por turno fica no hook
    # bigtech_reinforce.py (UserPromptSubmit).
    if os.path.isfile(marker_path):
        porte = read_porte(marker_path)
        msg = (
            "[bigtech] Project classified (porte=" + porte + "). BIGTECH OPERATING "
            "MODE ACTIVE: operate as the bigtech constellation - business/product/"
            "leadership via C-levels. PLANNER = Cosimo (Chief of Staff): "
            "classifies the porte (early|scale|bigtech; floor early; headcount does "
            "not define porte), returns the activation map; the main thread is who "
            "dispatches the agents. To MANAGE the project or the dev agents: Cosimo "
            "(plans) + Cosmo (COO, cross-functional execution) + engineering-manager "
            "+ scrum-master. Engineering via /bigtech:proj_software. Calibrate the "
            "constellation by complexity/criticality (anti over-engineering; most "
            "C-levels stay dormant in early/small projects). High-value decisions "
            "(architecture/scope/stack/go-no-go/spending/irreversible) -> ALWAYS "
            "AskUserQuestion to the user, who is the supreme leader (CEO) of the "
            "bigtech itself. Agents must argue against destructive decisions. "
            "User instructions (CLAUDE.md) take precedence over this reminder. "
            "Governance in the plugin manuals (docs/house/ORG.md, ...); the absolute "
            "path is injected into the session context (docs-bootstrap)."
        )
        out = {
            "hookSpecificOutput": {
                "hookEventName": evento,
                "additionalContext": msg,
            }
        }
        print(json.dumps(out))
        return 0

    if not is_code_project(cwd):
        return 0

    msg = (
        "[bigtech] Code project without a classified porte (no .bigtech-porte "
        "file). Consider running /bigtech:bigtech. Cosimo (Chief of Staff) "
        "classifies the porte (early|scale|bigtech; floor early; headcount does "
        "not define porte), selects the pipeline variant (anti over-engineering) "
        "and assembles the agent constellation. After classifying, write the "
        ".bigtech-porte marker at the root (porte=early|scale|bigtech) to silence "
        "this reminder. The deprecated alias porte=solo is read as early. "
        "Governance: docs/house/ORG.md (plugin manuals; absolute path injected "
        "into the context via docs-bootstrap). User instructions (CLAUDE.md) take "
        "precedence over this reminder."
    )
    out = {
        "hookSpecificOutput": {
            "hookEventName": evento,
            "additionalContext": msg,
        }
    }
    print(json.dumps(out))
    return 0


def main() -> int:
    """Fail-silent: qualquer erro inesperado vira exit 0 sem stdout (lembrete nunca bloqueia)."""
    try:
        return _main()
    except Exception:
        return 0


if __name__ == "__main__":
    sys.exit(main())
