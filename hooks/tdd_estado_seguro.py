#!/usr/bin/env python3
# hooks/tdd_estado_seguro.py -- retry do os.replace do estado do tdd (RACE-WR1)
# SPDX-License-Identifier: Apache-2.0
# Licença: Apache-2.0 (ver NOTICE na raiz do plugin).
"""
Retry do os.replace usado pelo hooks/tdd_common.py para gravar o trust store e o
estado da ultima execucao (~/.claude/state/tdd-guard/).

Movido de skills/tab_pendencias/tools/diretorio_seguro.py (SEC-ES1, onda 2,
decisao 10, opcao 3): o tdd nao depende mais da skill tab_pendencias. Sem mudar
comportamento: so o retry, limitado a PermissionError no Windows.
"""
from __future__ import annotations

import os
import random
import time

# RACE-WR1: retry do os.replace SOMENTE no Windows e SOMENTE para
# PermissionError (sharing violation: o destino esta aberto por outro processo
# sem FILE_SHARE_DELETE). O temporario segue integro apos a falha, entao repetir
# e seguro. POSIX: rename e atomico e nao produz esse erro -> sem retry.
_REPLACE_TENTATIVAS = 5
_REPLACE_ESPERA_MIN_S = 0.010
_REPLACE_ESPERA_MAX_S = 0.050
_IS_WINDOWS = os.name == "nt"  # seam de teste: monkeypatch sem mexer em os.name
_sleep = time.sleep  # indirecao para teste (monkeypatch)


def replace_com_retry(origem: str, destino: str, *, nt: bool | None = None) -> None:
    """os.replace com retry limitado a PermissionError no Windows (jitter).

    `nt` e o seam de teste: None = os.name == "nt".
    """
    windows = _IS_WINDOWS if nt is None else nt
    tentativa = 1
    while True:
        try:
            os.replace(origem, destino)
            return
        except PermissionError:
            if not windows or tentativa >= _REPLACE_TENTATIVAS:
                raise
            _sleep(random.uniform(_REPLACE_ESPERA_MIN_S, _REPLACE_ESPERA_MAX_S))
            tentativa += 1
