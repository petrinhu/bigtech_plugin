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

    estado.py --varios            one cwd per line on stdin, one verdict line per cwd

Usage:
    estado.py <cwd>
    estado.py --evento            hook event JSON on stdin, the "cwd" key is used
    estado.py --varios            batch: one verdict line per cwd read from stdin
    estado.py --raiz <dir>        AP-4d, awake or asleep: RAIZ<TAB><project_root> when a flag covers dir,
                                  SEM_RAIZ<TAB><status> when none does, ERRO<TAB><reason> on reader failure

Read-only: this script never writes a file. Test seam: AUTOPILOT_READER replaces the
reader path, but ONLY when AUTOPILOT_TEST=1 is also set, so an agent's environment cannot
swap the reader in production. The reader is found next to this file (a copy installed
with the vigia timer) or at the plugin's hooks/ directory (the repository layout).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys

# Contract 2.2 gives git up to 5 s; the reader's own budget must cover that plus the Python start.
# In the three hooks, hooks.json cuts first (5 s) and the cut is fail-open too.
READER_TIMEOUT_S = 6
READER_ENV = "AUTOPILOT_READER"
TEST_ENV = "AUTOPILOT_TEST"
NIVEIS_DORMINDO = ("on", "yolo")
NIVEIS_VALIDOS = ("on", "yolo", "off")
STATUS_VALIDOS = ("ACTIVE", "NO_FLAG", "NONE_VALID", "AMBIGUOUS", "UNSUPPORTED_PLATFORM", "DIR_UNSAFE")
CANONICO = re.compile(r"(/[^/\x00-\x1f\x7f]+)+")
LOG_PREFIX = "eficacia: leitor de autopilot falhou"


def reader_path() -> str:
    # The seam is honoured only in a test run; production ignores the environment variable.
    if os.environ.get(TEST_ENV) == "1":
        override = os.environ.get(READER_ENV)
        if override:
            return override
    here = os.path.dirname(os.path.abspath(__file__))
    beside = os.path.join(here, "autopilot_flag.py")
    if os.path.isfile(beside):
        return beside
    return os.path.normpath(os.path.join(here, "..", "..", "..", "hooks", "autopilot_flag.py"))


def usable_root(raiz: object) -> bool:
    """Contract 4.1: a canonical path, no control character, no "." or ".." component."""
    if not isinstance(raiz, str) or CANONICO.fullmatch(raiz) is None:
        return False
    return not any(parte in (".", "..") for parte in raiz.split("/"))


def classify(saida: dict) -> tuple[str, str]:
    """Maps the reader's documented output to a verdict (protocolo.md section 10, sleeping rule).

    Any output off that schema is ERRO: logged, and still fail-open for the hooks (AP4B-02).
    """
    status = saida.get("status")
    if status not in STATUS_VALIDOS:
        return ("ERRO", "SCHEMA_STATUS")
    if "project_root" not in saida or not (saida["project_root"] is None or isinstance(saida["project_root"], str)):
        return ("ERRO", "SCHEMA_PROJECT_ROOT")
    if status != "ACTIVE":
        return ("ACORDADO", "SEM_BANDEIRA_VALIDA")
    efetivo = saida.get("efetivo")
    if not isinstance(efetivo, dict):
        return ("ERRO", "SCHEMA_EFETIVO")
    nivel = efetivo.get("nivel")
    dormindo = efetivo.get("dormindo")
    if nivel not in NIVEIS_VALIDOS or not isinstance(dormindo, bool):
        return ("ERRO", "SCHEMA_EFETIVO")
    if dormindo is not True:
        return ("ACORDADO", "NAO_DORMINDO_OU_JANELA_VENCIDA")
    if nivel not in NIVEIS_DORMINDO:
        return ("ACORDADO", "NIVEL_SEM_DORMIR")
    raiz = saida["project_root"]
    if raiz is None:
        return ("ERRO", "SCHEMA_PROJECT_ROOT")
    if not usable_root(raiz):
        return ("ERRO", "RAIZ_INVALIDA")
    return ("DORMINDO", raiz)


def chama_leitor(cwd: str) -> tuple[str, object]:
    """Runs the reader CLI for cwd. ("OK", saida) or ("ERRO", motivo). Read-only."""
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
    return ("OK", saida)


def consulta(cwd: str) -> tuple[str, str]:
    if not os.path.isabs(cwd):
        return ("ERRO", "CWD_NAO_ABSOLUTO")
    estado, dado = chama_leitor(cwd)
    if estado != "OK":
        return ("ERRO", str(dado))
    return classify(dado)


def raiz_do_leitor(cwd: str) -> tuple[str, str]:
    """AP-4d (contract 2.2, 6.4): the project_root the reader reports for cwd, awake or asleep.

    ("RAIZ", raiz)        the canonical root of the flag that covers cwd;
    ("SEM_RAIZ", status)  the reader answered and no root covers cwd (outside git, no valid flag);
    ("ERRO", motivo)      reader failure or an answer off the documented schema: the caller refuses.
    """
    if not os.path.isabs(cwd):
        return ("ERRO", "CWD_NAO_ABSOLUTO")
    estado, saida = chama_leitor(cwd)
    if estado != "OK":
        return ("ERRO", str(saida))
    status = saida.get("status")
    if status not in STATUS_VALIDOS:
        return ("ERRO", "SCHEMA_STATUS")
    if "project_root" not in saida or not (saida["project_root"] is None or isinstance(saida["project_root"], str)):
        return ("ERRO", "SCHEMA_PROJECT_ROOT")
    raiz = saida["project_root"]
    if raiz is None:
        return ("SEM_RAIZ", status)
    if not usable_root(raiz):
        return ("ERRO", "RAIZ_INVALIDA")
    return ("RAIZ", raiz)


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


def decide_varios() -> list[tuple[str, str]]:
    """One verdict per non-empty cwd line on stdin. A failure of one cwd does not hide the others."""
    veredictos = []
    for linha in sys.stdin.read().split("\n"):
        # Only the line feed separates cwds: a trailing space is part of the path (AP4B-11).
        if linha:
            veredictos.append(consulta(linha))
    return veredictos


def main(argv: list[str]) -> int:
    if len(argv) == 2 and argv[0] == "--raiz":
        try:
            tipo, detalhe = raiz_do_leitor(argv[1])
        except Exception as exc:  # fail open: callers treat ERRO as refusal, never as a crash
            tipo, detalhe = ("ERRO", f"EXCECAO:{type(exc).__name__}")
        sys.stdout.write(f"{tipo}\t{detalhe}\n")
        if tipo == "ERRO":
            sys.stderr.write(f"{LOG_PREFIX} ({detalhe}); --raiz recusado\n")
        return 0
    if argv == ["--varios"]:
        try:
            resultados = decide_varios()
        except Exception as exc:  # fail open: the gate must never raise into a hook
            resultados = [("ERRO", f"EXCECAO:{type(exc).__name__}")]
        for tipo, detalhe in resultados:
            sys.stdout.write(f"{tipo}\t{detalhe}\n")
        erro = next((d for t, d in resultados if t == "ERRO"), None)
        if erro is not None:
            sys.stderr.write(f"{LOG_PREFIX} ({erro}); tratado como acordado\n")
        return 0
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
