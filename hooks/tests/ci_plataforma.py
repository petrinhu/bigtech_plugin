"""Selecao dos testes POSIX-only do autopilot para a matriz Windows do CI (AP-9).

O autopilot roda so em Linux e macOS por desenho (secao 16): no Windows o
validador devolve UNSUPPORTED_PLATFORM. Os modulos listados abaixo afirmam o
comportamento POSIX e falham no Windows; por isso sao pulados ali, com motivo
explicito. Os testes que verificam a recusa em plataforma nao suportada
(por exemplo test_autopilot_flag_vivo.py) NAO estao na lista e continuam
rodando no Windows.

Funcao pura: a plataforma e parametro, para ser testavel sem trocar sys.platform.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

MOTIVO_POSIX_ONLY = "autopilot e Linux/macOS apenas"

# Modulos que falharam ou deram erro na matriz windows-latest/py3.11 (run do CI).
AUTOPILOT_POSIX_ONLY_WIN: frozenset[str] = frozenset({
    "test_autopilot_flag_maquina.py",
    "test_autopilot_guarda.py",
})


def ids_a_pular(itens: Iterable[object], plataforma: str) -> frozenset[str]:
    """Devolve os nodeids dos itens que devem ser pulados na plataforma dada.

    `itens` sao objetos com `.nodeid` e `.path` (como os itens do pytest).
    Fora do win32 nada e pulado: Linux e macOS rodam a suite inteira.
    """
    if plataforma != "win32":
        return frozenset()
    pulados: set[str] = set()
    for item in itens:
        nome = Path(str(item.path)).name  # type: ignore[attr-defined]
        if nome in AUTOPILOT_POSIX_ONLY_WIN:
            pulados.add(item.nodeid)  # type: ignore[attr-defined]
    return frozenset(pulados)
