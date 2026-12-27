#!/usr/bin/env python3
"""Job final da CI: confere o modo decidido contra o resultado de cada job (fail closed).

Reprova se algum job terminou em `failure` ou `cancelled`, se um job esperado para o modo decidido
nao terminou em `success` (pulado por condicao errada conta), ou se o modo nao e reconhecido.

Entrada por variaveis de ambiente (o workflow as preenche):
  NEEDS   toJSON(needs) do job final
  MODO    saida `modo` do job mudanca (md ou completo)
  EVENTO  github.event_name
  REF     github.ref
"""

from __future__ import annotations

import json
import os
import sys

RUIM = ("failure", "cancelled")


def esperados(modo: str, evento: str, ref: str) -> set[str] | None:
    """Jobs que precisam terminar em success para este modo, evento e ref. None = modo desconhecido."""
    base = {"mudanca", "privacidade", "secrets-scan"}
    if modo == "md":
        return base | {"md"}
    if modo != "completo":
        return None
    esperado = base | {"test"}
    if evento == "push" and (ref == "refs/heads/main" or ref.startswith("refs/tags/")):
        esperado.add("sabotagem")
    if ref.startswith("refs/tags/"):
        esperado.add("test-distros")
    return esperado


def conferir(needs: dict, modo: str, evento: str, ref: str) -> list[str]:
    """Lista de motivos de reprovacao (vazia = aprovado)."""
    espera = esperados(modo, evento, ref)
    if espera is None:
        return [f"modo desconhecido: {modo!r}"]
    motivos = []
    for job, info in sorted(needs.items()):
        resultado = (info or {}).get("result")
        if resultado in RUIM:
            motivos.append(f"{job} terminou em {resultado}")
    for job in sorted(espera):
        resultado = (needs.get(job) or {}).get("result")
        if resultado != "success":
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
    modo = os.environ.get("MODO", "")
    motivos = conferir(needs, modo, os.environ.get("EVENTO", ""), os.environ.get("REF", ""))
    for job, info in sorted(needs.items()):
        print(f"{job}: {(info or {}).get('result')}")
    if motivos:
        for m in motivos:
            print(f"REPROVADO: {m}", file=sys.stderr)
        return 1
    print(f"APROVADO no modo {modo}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
