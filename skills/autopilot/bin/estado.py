#!/usr/bin/env python3
"""Read-only gate for the eficacia hooks: is the leader asleep for this cwd?

It calls the flag reader CLI (hooks/autopilot_flag.py, `estado <cwd>`, contract
skills/autopilot/references/flag-v2.md) and applies the sleeping rule:

    the project is SLEEPING only when status is ACTIVE, efetivo.dormindo is true,
    efetivo.nivel is "on" or "yolo", and project_root is a usable path.

Output: ONE tab-separated line on stdout, exit code always 0:

    DORMINDO<TAB><project_root>   sleeping: the hooks deny and enqueue with that root
    ACORDADO<TAB><reason>         anything else: the hooks do nothing new (fail-open)
    ERRO<TAB><reason>             the reader failed: fail-open, one line on stderr

Usage:
    estado.py <cwd>
    estado.py --evento            hook event JSON on stdin, the "cwd" key is used

Read-only: this script never writes a file. Test seam: the environment variable
AUTOPILOT_READER replaces the reader path (used by the eficacia tests only).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys

READER_TIMEOUT_S = 3
READER_ENV = "AUTOPILOT_READER"
NIVEIS_DORMINDO = ("on", "yolo")
LOG_PREFIX = "eficacia: leitor de autopilot falhou"


def reader_path() -> str:
    override = os.environ.get(READER_ENV)
    if override:
        return override
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.normpath(os.path.join(here, "..", "..", "..", "hooks", "autopilot_flag.py"))


def usable_root(raiz: object) -> bool:
    if not isinstance(raiz, str) or not raiz:
        return False
    return not any(ch in raiz for ch in ("\t", "\n", "\r"))


def classify(saida: dict) -> tuple[str, str]:
    """Maps the reader's documented keys to a verdict (contract section 8, sleeping rule)."""
    if saida.get("status") != "ACTIVE":
        return ("ACORDADO", "SEM_BANDEIRA_VALIDA")
    efetivo = saida.get("efetivo")
    if not isinstance(efetivo, dict):
        return ("ACORDADO", "SEM_EFETIVO")
    if efetivo.get("dormindo") is not True:
        return ("ACORDADO", "NAO_DORMINDO_OU_JANELA_VENCIDA")
    if efetivo.get("nivel") not in NIVEIS_DORMINDO:
        return ("ACORDADO", "NIVEL_SEM_DORMIR")
    raiz = saida.get("project_root")
    if raiz is None:
        return ("ACORDADO", "SEM_RAIZ_DE_PROJETO")
    if not usable_root(raiz):
        return ("ERRO", "RAIZ_INVALIDA")
    return ("DORMINDO", raiz)


def consulta(cwd: str) -> tuple[str, str]:
    try:
        proc = subprocess.run(
            [sys.executable, "-I", reader_path(), "estado", cwd],
            capture_output=True,
            text=True,
            timeout=READER_TIMEOUT_S,
            check=False,
        )
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        return ("ERRO", f"LEITOR_NAO_EXECUTOU:{type(exc).__name__}")
    if proc.returncode != 0:
        return ("ERRO", f"LEITOR_RC_{proc.returncode}")
    try:
        saida = json.loads(proc.stdout)
    except ValueError:
        return ("ERRO", "LEITOR_SAIDA_NAO_JSON")
    if not isinstance(saida, dict):
        return ("ERRO", "LEITOR_SAIDA_NAO_OBJETO")
    return classify(saida)


def cwd_do_evento(texto: str) -> str | None:
    try:
        dados = json.loads(texto or "{}")
    except ValueError:
        return None
    if not isinstance(dados, dict):
        return None
    cwd = dados.get("cwd")
    return cwd if isinstance(cwd, str) and cwd else None


def decide(argv: list[str]) -> tuple[str, str]:
    if argv == ["--evento"]:
        cwd = cwd_do_evento(sys.stdin.read())
        return consulta(cwd) if cwd is not None else ("ACORDADO", "SEM_CWD")
    if len(argv) == 1 and argv[0]:
        return consulta(argv[0])
    return ("ERRO", "USO")


def main(argv: list[str]) -> int:
    try:
        tipo, detalhe = decide(argv)
    except Exception as exc:  # fail open: the gate must never raise into a hook
        tipo, detalhe = ("ERRO", f"EXCECAO:{type(exc).__name__}")
    sys.stdout.write(f"{tipo}\t{detalhe}\n")
    if tipo == "ERRO":
        sys.stderr.write(f"{LOG_PREFIX} ({detalhe}); tratado como acordado\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
