"""Stub of the autopilot reader CLI (`estado <cwd>`) for the eficacia tests.

Used through the test seam AUTOPILOT_READER of skills/autopilot/bin/estado.py (AUTOPILOT_TEST=1).
The mode comes from STUB_LEITOR_MODO; the project root from STUB_LEITOR_RAIZ, or from the cwd
argument (the last argv) when that variable is unset. It prints the documented keys of the reader
(status, arquivo, efetivo, candidatos, project_root, slug) and never touches the disk.

Modes beyond the sleeping/awake verdicts exist to pin the gate's schema rules (AP4B-02, AP4B-10)
and the mutants of AP4B-07:
  nao_ativo_dormindo  status NONE_VALID with efetivo dormindo true (must read as awake)
  nivel_off           ACTIVE, dormindo true, nivel off (must read as awake)
  raiz_tab            ACTIVE, dormindo, project_root with a tab (invalid root: ERRO)
  raiz_vt             ACTIVE, dormindo, project_root with a vertical tab U+000B (ERRO)
  raiz_ponto          ACTIVE, dormindo, project_root "/a/./b" (not canonical: ERRO)
  status_novo         status outside the six documented values (ERRO)
  sem_efetivo         ACTIVE without the efetivo key (ERRO)
  efetivo_renomeado   ACTIVE, efetivo renamed to efetivo_atual (ERRO)
  sem_raiz_chave      ACTIVE, dormindo, project_root key absent (ERRO)
  eco                 ACTIVE, dormindo, project_root = the cwd argument (tells cwd apart from root)
  seletivo            sleeps only for the cwd listed in STUB_DORME (colon-separated)
  lento               sleeps past the reader timeout, then answers dormindo (must not be waited for)
  sem_raiz_nula       NO_FLAG with project_root null (outside git, no valid flag over the cwd; AP-4d)
"""

import json
import os
import sys
import time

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


saida = None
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
elif modo == "nao_ativo_dormindo":
    saida = {"status": "NONE_VALID", "arquivo": None,
             "efetivo": {"nivel": "on", "dormindo": True, "escopos": [], "irreversivel": []},
             "candidatos": [], "project_root": raiz, "slug": "stub"}
elif modo == "nivel_off":
    saida = ativo("off", True, raiz)
elif modo == "raiz_tab":
    saida = ativo("on", True, "/a\tb")
elif modo == "raiz_vt":
    saida = ativo("on", True, "/a/\u000bb")
elif modo == "raiz_ponto":
    saida = ativo("on", True, "/a/./b")
elif modo == "status_novo":
    saida = ativo("on", True, raiz)
    saida["status"] = "ACTIVE_NOVO"
elif modo == "sem_efetivo":
    saida = ativo("on", True, raiz)
    del saida["efetivo"]
elif modo == "efetivo_renomeado":
    saida = ativo("on", True, raiz)
    saida["efetivo_atual"] = saida.pop("efetivo")
elif modo == "sem_raiz_chave":
    saida = ativo("on", True, raiz)
    del saida["project_root"]
elif modo == "eco":
    saida = ativo("on", True, sys.argv[-1])
elif modo == "seletivo":
    # Dorme so os cwds listados em STUB_DORME (separados por dois-pontos): um veredito por projeto.
    dorme = sys.argv[-1] in os.environ.get("STUB_DORME", "").split(":")
    saida = ativo("on", True, sys.argv[-1]) if dorme else {"status": "NO_FLAG", "arquivo": None, "efetivo": None,
                                                       "candidatos": [], "project_root": sys.argv[-1], "slug": "stub"}
elif modo == "sem_raiz_nula":
    # Outside git with no valid flag over the cwd: the reader reports no root (AP-4d, --raiz).
    saida = {"status": "NO_FLAG", "arquivo": None, "efetivo": None, "candidatos": [],
             "project_root": None, "slug": None}
elif modo == "lento":
    time.sleep(7)
    saida = ativo("on", True, raiz)
else:
    saida = {"status": "NO_FLAG", "arquivo": None, "efetivo": None, "candidatos": [],
             "project_root": raiz, "slug": "stub"}

sys.stdout.write(json.dumps(saida, sort_keys=True) + "\n")
