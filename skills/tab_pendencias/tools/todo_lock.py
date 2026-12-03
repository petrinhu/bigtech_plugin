#!/usr/bin/env python3
# tools/todo_lock.py -- lock de escrita do TODO.md (TAB-CONC-004)
# SPDX-License-Identifier: Apache-2.0
# Licença: Apache-2.0 (ver NOTICE na raiz do plugin).
# Derivado do projeto standalone tab_pendencias, do mesmo autor, relicenciado sob Apache-2.0.
"""
todo_lock -- lock exclusivo de escrita do TODO.md (stdlib only).

Lugar do lockfile (o registro de es_confinada, SEC-ES1):
  1. <git-common-dir>/tab-pendencias/todo.write.lock  (compartilhado entre
     worktrees do mesmo repo)
  2. fora de repo: <dir-do-TODO>/.TODO.md.lock

A trava e `es_confinada.Trava`: flock em POSIX, msvcrt.locking no Windows.
O kernel solta a trava quando o dono morre, por isso nao ha arquivo de
"stale" nem reclaim por idade. A folha do lock nunca e seguida por link e
nunca e truncada antes da trava (SEC-ES1, achado 1).

Reentrant no mesmo thread: aninhamento (ex.: drain que chama intake) so
incrementa contador; so a saida mais externa libera a trava.

Timeout default 10s; em falha levanta TodoLockError com mensagem clara.
"""
from __future__ import annotations

import os
import threading

import es_confinada as es
import git_cru
import todo_lib as L

DEFAULT_TIMEOUT = 10.0
# Sem efeito desde a trava por flock (SEC-ES1): o kernel libera a trava quando o
# dono morre, nao existe mais arquivo "stale" por idade. Mantido na assinatura.
DEFAULT_STALE_SECONDS = 120.0
_LOCK_DIR = "tab-pendencias"
_LOCK_NAME = "todo.write.lock"
_SIDE_CAR_NAME = ".TODO.md.lock"

# reentrancy por path absoluto do lockfile, por thread
_local = threading.local()


class TodoLockError(Exception):
    """Nao conseguiu adquirir o lock a tempo (ou erro de SO)."""


def resolve_git_common_dir(cwd=None):
    """Caminho absoluto do git common dir, ou None."""
    base = cwd if cwd is not None else os.getcwd()
    return git_cru.diretorio_comum(base)


def default_lock_path(todo_path: str) -> str:
    """Caminho (texto) do lockfile de um TODO.md: o lugar do registro, sem tocar
    no disco. A abertura e feita pela raiz em `_alvo_do_lock`."""
    abs_todo = os.path.abspath(todo_path)
    parent = os.path.dirname(abs_todo) or os.getcwd()
    common = resolve_git_common_dir(cwd=parent)
    if common:
        return os.path.join(common, _LOCK_DIR, _LOCK_NAME)
    return os.path.join(parent, _SIDE_CAR_NAME)


def _alvo_do_lock(todo_path: str):
    """(raiz, rel) do lock pelo modulo de E/S. Repo: commondir, rel do registro.
    Fora de repo: a raiz do proprio TODO (sem_repo) com o sidecar. A raiz devolvida
    e aberta: quem chama a fecha. Repo nao verificavel e recusa atravessam."""
    parent = os.path.dirname(os.path.abspath(todo_path)) or os.getcwd()
    try:
        raizes = git_cru.raizes(parent)
    except git_cru.SemRepositorio:
        raiz, _folha = L.raiz_do_todo(todo_path)
        return raiz, _SIDE_CAR_NAME
    raizes.worktree.fechar()
    raizes.gitdir.fechar()
    return raizes.commondir, f"{_LOCK_DIR}/{_LOCK_NAME}"


def _held_map():
    if not hasattr(_local, "held"):
        _local.held = {}
    return _local.held


class TodoWriteLock:
    """Context manager: adquire lock de escrita do TODO.md.

    Parameters
    ----------
    path:
        Caminho do TODO.md (ou qualquer path cuja escrita deva serializar).
    timeout:
        Segundos maximos esperando o lock (default 10).
    stale_seconds:
        Sem efeito (ver DEFAULT_STALE_SECONDS). Mantido por compatibilidade.
    lock_path:
        Aceito por compatibilidade, mas so o caminho do registro e valido
        (`default_lock_path`). Outro caminho reprova na entrada (SEC-ES1: o
        lock nao sai do registro).
    poll_interval:
        Intervalo entre tentativas (default 0.05s).
    """

    def __init__(
        self,
        path: str,
        *,
        timeout: float = DEFAULT_TIMEOUT,
        stale_seconds: float = DEFAULT_STALE_SECONDS,
        lock_path: str | None = None,
        poll_interval: float = 0.05,
    ):
        self.todo_path = os.path.abspath(path)
        self.timeout = float(timeout)
        self.stale_seconds = float(stale_seconds)
        self.poll_interval = float(poll_interval)
        self.lock_path = default_lock_path(self.todo_path)
        self._pedido_lock_path = os.path.abspath(lock_path) if lock_path else None
        self._raiz = None
        self._trava = None
        self._mode = None  # "trava" enquanto segurado
        self._nested = False

    def __enter__(self):
        held = _held_map()
        key = self.lock_path
        if key in held and held[key] > 0:
            held[key] += 1
            self._nested = True
            return self
        self._acquire()
        held[key] = 1
        self._nested = False
        return self

    def __exit__(self, exc_type, exc, tb):
        held = _held_map()
        key = self.lock_path
        if self._nested or (key in held and held[key] > 1):
            held[key] = held.get(key, 1) - 1
            if held[key] <= 0:
                held.pop(key, None)
            return False
        held.pop(key, None)
        self._release()
        return False

    def _acquire(self) -> None:
        if self._pedido_lock_path is not None and self._pedido_lock_path != self.lock_path:
            raise TodoLockError(
                f"todo_lock: lock_path {self._pedido_lock_path!r} fora do registro "
                f"({self.lock_path!r}); o lock nao sai da raiz confinada")
        try:
            raiz, rel = _alvo_do_lock(self.todo_path)
        except (es.Recusa, git_cru.GitCruErro) as exc:
            raise TodoLockError(f"lock recusado: {_texto(exc)}") from exc
        try:
            if "/" in rel:
                es.garantir_pasta(raiz, _LOCK_DIR)
            trava = es.Trava(raiz, rel, timeout=self.timeout, intervalo=self.poll_interval)
            trava.__enter__()
        except TimeoutError as exc:
            raiz.fechar()
            raise TodoLockError(
                f"todo_lock: timeout ({self.timeout}s) ao adquirir "
                f"lock {self.lock_path!r} para {self.todo_path!r}"
            ) from exc
        except (es.Recusa, git_cru.GitCruErro) as exc:
            raiz.fechar()
            raise TodoLockError(f"lock recusado: {_texto(exc)}") from exc
        self._raiz, self._trava, self._mode = raiz, trava, "trava"

    def _release(self) -> None:
        trava, raiz = self._trava, self._raiz
        self._trava = self._raiz = self._mode = None
        if trava is not None:
            trava.__exit__(None, None, None)
        if raiz is not None:
            raiz.fechar()


def _texto(exc: BaseException) -> str:
    return exc.mensagem() if isinstance(exc, es.Recusa) else str(exc)
