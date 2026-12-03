#!/usr/bin/env python3
# tools/diretorio_seguro.py -- diretorio de escrita do tab_pendencias sem symlink alheio (CONS-05S)
# SPDX-License-Identifier: Apache-2.0
# Licença: Apache-2.0 (ver NOTICE na raiz do plugin).
"""
Conferencia de diretorio antes de gravar estado.

Recusa, com erro claro e sem gravar nada:
  - symlink (lstat, nunca stat: o alvo do link nao e confiado);
  - caminho que existe mas nao e diretorio;
  - diretorio cujo dono nao e o usuario do processo (POSIX).

Limite declarado: a checagem e lstat no ultimo componente. Quem ja roda como
o mesmo usuario tem escrita no repo e nao e o adversario modelado aqui; a
checagem fecha o caso de repo clonado de terceiro (symlink versionado) e de
diretorio plantado por outro usuario.
"""
from __future__ import annotations

import os
import random
import stat
import time


class DiretorioInseguro(PermissionError):
    """Diretorio de escrita recusado (symlink, nao-diretorio ou dono alheio)."""


def verificar_diretorio_proprio(path: str) -> str:
    """Confere `path` com lstat. Devolve `path` se estiver ok; senão levanta
    DiretorioInseguro. Nunca segue symlink."""
    st = os.lstat(path)
    if stat.S_ISLNK(st.st_mode):
        raise DiretorioInseguro(
            f"diretorio {path!r} e symlink; recusado, nada foi gravado")
    if not stat.S_ISDIR(st.st_mode):
        raise DiretorioInseguro(
            f"{path!r} nao e diretorio; recusado, nada foi gravado")
    if hasattr(os, "getuid") and st.st_uid != os.getuid():
        raise DiretorioInseguro(
            f"diretorio {path!r} pertence a outro usuario (uid {st.st_uid}); "
            "recusado, nada foi gravado")
    return path


def garantir_diretorio_proprio(path: str, mode: int = 0o700) -> str:
    """Cria `path` se faltar (com `mode`) e confere com
    verificar_diretorio_proprio. Um symlink ja existente e recusado, mesmo que
    aponte para um diretorio valido."""
    try:
        os.makedirs(path, mode=mode, exist_ok=True)
    except FileExistsError:
        # symlink pendurado ou arquivo no lugar: a conferencia abaixo diz o motivo
        pass
    return verificar_diretorio_proprio(path)


# RACE-WR1: retry do os.replace SOMENTE no Windows e SOMENTE para
# PermissionError (sharing violation: o destino esta aberto por outro processo
# sem FILE_SHARE_DELETE). O temporario segue integro apos a falha, entao repetir
# e seguro. POSIX: rename e atomico e nao produz esse erro -> sem retry.
# Replicado de hooks/tdd_common.py do ramo fix/atomic-write-races (ainda nao
# mergeado): quando aquele ramo for mergeado, convergir para este helper.
_REPLACE_TENTATIVAS = 5
_REPLACE_ESPERA_MIN_S = 0.010
_REPLACE_ESPERA_MAX_S = 0.050
_IS_WINDOWS = os.name == "nt"  # seam de teste: monkeypatch sem mexer em os.name
_sleep = time.sleep  # indirecao para teste (monkeypatch)


def replace_com_retry(origem: str, destino: str, *, nt: bool | None = None) -> None:
    """os.replace com retry limitado a PermissionError no Windows (jitter).

    `nt` e o seam de teste (como em tdd_runner.py): None = os.name == "nt".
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
