"""Stub of the autopilot reader CLI (`estado <cwd>`) for the eficacia tests.

Used through the test seam AUTOPILOT_READER of skills/autopilot/bin/estado.py. The
mode comes from STUB_LEITOR_MODO; the project root from STUB_LEITOR_RAIZ, or from the
cwd argument when that variable is unset. It prints the documented keys of the
reader (status, efetivo, project_root) and never touches the disk.
"""

import json
import os
import sys

modo = os.environ.get("STUB_LEITOR_MODO", "acordado")
raiz = os.environ.get("STUB_LEITOR_RAIZ") or sys.argv[-1]

if modo == "erro":
    sys.stderr.write("stub: falha simulada do leitor\n")
    sys.exit(3)
if modo == "lixo":
    sys.stdout.write("isto nao e json\n")
    sys.exit(0)

def ativo(nivel, dormindo, root):
    return {
        "status": "ACTIVE",
        "arquivo": "stub.json",
        "efetivo": {"nivel": nivel, "dormindo": dormindo, "escopos": ["push"], "irreversivel": []},
        "candidatos": [],
        "project_root": root,
        "slug": "stub",
    }

if modo == "dormindo":
    saida = ativo("on", True, raiz)
elif modo == "yolo":
    saida = ativo("yolo", True, raiz)
elif modo == "janela_vencida":
    saida = ativo("on", False, raiz)
elif modo == "sem_raiz":
    saida = ativo("on", True, None)
elif modo == "ambiguo":
    saida = {"status": "AMBIGUOUS", "arquivo": None, "efetivo": None, "candidatos": [],
             "project_root": raiz, "slug": "stub"}
else:
    saida = {"status": "NO_FLAG", "arquivo": None, "efetivo": None, "candidatos": [],
             "project_root": raiz, "slug": "stub"}

sys.stdout.write(json.dumps(saida, ensure_ascii=False, sort_keys=True) + "\n")
