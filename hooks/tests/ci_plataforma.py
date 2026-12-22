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
    "test_autopilot_guarda_alvo.py",
    "test_autopilot_guarda_alvo_settings_forma.py",
    "test_autopilot_guarda_baixos_r4.py",
    "test_autopilot_guarda_desempenho_r7.py",
    "test_autopilot_guarda_escritor_r4.py",
    "test_autopilot_guarda_falsos_positivos_242.py",
    "test_autopilot_guarda_falsos_positivos_cache.py",
    "test_autopilot_guarda_falsos_positivos_uso.py",
    "test_autopilot_guarda_flag_estado_r4.py",
    "test_autopilot_guarda_glob.py",
    "test_autopilot_guarda_leitura_r5b.py",
    "test_autopilot_guarda_mensagem_cd_243.py",
    "test_autopilot_guarda_perigo.py",
    "test_autopilot_guarda_pre240_r12.py",
    "test_autopilot_guarda_pre240_r12b.py",
    "test_autopilot_guarda_pre240_r13.py",
    "test_autopilot_guarda_pre240_r14.py",
    "test_autopilot_guarda_pre240_r14b_mut.py",
    "test_autopilot_guarda_r5.py",
    "test_autopilot_guarda_r5b.py",
    "test_autopilot_guarda_regressao_diferencial.py",
    "test_autopilot_guarda_resolucao.py",
    "test_autopilot_guarda_revisao.py",
    "test_autopilot_guarda_revisao2_r9.py",
    "test_autopilot_guarda_revisao3_r10.py",
    "test_autopilot_guarda_revisao_ap6.py",
    "test_autopilot_guarda_u07_esvaziar.py",
    "test_autopilot_guarda_u07_paridade.py",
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
