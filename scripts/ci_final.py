#!/usr/bin/env python3
"""Job final da CI: confere o que foi decidido contra o resultado de cada job (fail closed).

Reprova se algum job terminou em `failure` ou `cancelled`, se um job esperado nao terminou em
`success` (pulado por condicao errada conta), ou se uma decisao do job mudanca se perdeu.
Um job esperado pode ficar `skipped` so quando a camada dele foi reusada (scripts/ci_reuso.py).

Entrada por variaveis de ambiente:
  NEEDS   toJSON(needs) do job final: resultados, e as decisoes nas saidas do job mudanca
  GITHUB_EVENT_NAME, GITHUB_REF   preenchidas pelo Actions
"""

from __future__ import annotations

import json
import os
import sys

from ci_reuso import JOB_DA_CAMADA

RUIM = ("failure", "cancelled")
CAMADA_DA_JOB = {job: camada for camada, job in JOB_DA_CAMADA.items()}


def conferir(needs: dict, evento: str, ref: str) -> list[str]:
    """Lista de motivos de reprovacao (vazia = aprovado)."""
    saidas = (needs.get("mudanca") or {}).get("outputs") or {}
    modo, tag = saidas.get("modo"), ref.startswith("refs/tags/")
    motivos = [f"decisao perdida: {nome}={saidas.get(nome)!r}"
               for nome in ("fechamento", "sabotagem", "cve") if saidas.get(nome) not in ("true", "false")]
    if evento == "push" and saidas.get("fechamento") != "true":
        motivos.append("push em main ou tag sem a matriz inteira")
    espera = {"mudanca", "privacidade", "secrets-scan"}
    if modo in ("md", "completo"):
        espera.add("md" if modo == "md" else "test")
    elif not (modo == "cve" and evento == "schedule"):
        motivos.append(f"modo desconhecido: {modo!r}")
    if saidas.get("sabotagem") != "false" or tag:
        espera.add("sabotagem")
    if saidas.get("cve") != "false":
        espera.add("cve")
    if tag:
        espera.add("test-distros")
    for job, info in sorted(needs.items()):
        resultado = (info or {}).get("result")
        if resultado in RUIM:
            motivos.append(f"{job} terminou em {resultado}")
    for job in sorted(espera):
        resultado = (needs.get(job) or {}).get("result")
        camada = CAMADA_DA_JOB.get(job)
        reusado = saidas.get(f"reuso_{camada}") == "true" and not (tag and camada == "sabotagem")
        if resultado != "success" and not (resultado == "skipped" and reusado):
            motivos.append(f"{job} esperado em success para o modo {modo}, veio {resultado!r}")
    return motivos


def main() -> int:
    try:
        needs = json.loads(os.environ.get("NEEDS", ""))
    except json.JSONDecodeError as exc:
        print(f"REPROVADO: NEEDS nao e JSON ({exc})", file=sys.stderr)
        return 1
    if not isinstance(needs, dict):
        print("REPROVADO: NEEDS nao e um objeto", file=sys.stderr)
        return 1
    motivos = conferir(needs, os.environ.get("GITHUB_EVENT_NAME", ""), os.environ.get("GITHUB_REF", ""))
    for job, info in sorted(needs.items()):
        print(f"{job}: {(info or {}).get('result')}")
    if motivos:
        for m in motivos:
            print(f"REPROVADO: {m}", file=sys.stderr)
        return 1
    print("APROVADO")
    return 0


if __name__ == "__main__":
    sys.exit(main())
