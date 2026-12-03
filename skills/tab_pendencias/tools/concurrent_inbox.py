#!/usr/bin/env python3
# tools/concurrent_inbox.py -- inbox/ por descoberta entre sessoes (TAB-CONC-002)
# SPDX-License-Identifier: Apache-2.0
# Licença: Apache-2.0 (ver NOTICE na raiz do plugin).
# Derivado do projeto standalone tab_pendencias, do mesmo autor, relicenciado sob Apache-2.0.
"""
concurrent_inbox -- fallback de concorrencia entre sessoes/worktrees.

NAO e backlog normal. Quando nao ha orquestrador comum e duas sessoes
descobrem itens em paralelo, cada descoberta vira um arquivo:

  inbox/YYYYMMDD-HHMMSS-<session>-<slug>.md

O dreno automatico (session principal / --drain / bridge+intake) consome
esses arquivos. Health emite TAB_CONCURRENT_INBOX_PRESENT se houver .md.

API:
  write_discovery(root, session_id, slug, body_md) -> path
  list_pending(root) -> list[path]
  read_discovery(path) -> dict  (parse DISCOVERED_WORK se presente)

stdlib only; encoding utf-8 e newline explicitos.
"""
from __future__ import annotations

import contextlib
import os
import re
from datetime import datetime, timezone

import es_confinada as es
import git_cru
import todo_lib as L

_WINDOWS_FORBIDDEN = '<>:"/\\|?*'
_RESERVED = frozenset(
    {"CON", "PRN", "AUX", "NUL"}
    | {f"COM{i}" for i in range(1, 10)}
    | {f"LPT{i}" for i in range(1, 10)}
)
_MAX_SLUG = 60
_INBOX_DIRNAME = "inbox"

# reusa o parser mecanico se disponivel (mesmo processo tools/)
try:
    import intake_agent_bridge as _bridge
except ImportError:  # pragma: no cover - import flat em testes
    _bridge = None

_FRONTMATTER = re.compile(
    r"\A---\s*\n(.*?)\n---\s*\n?(.*)\Z", re.DOTALL
)


class ConcurrentInboxError(Exception):
    """Erro de uso deste modulo."""


def sanitize_slug(raw: str) -> str:
    """Slug seguro para nome de arquivo em Windows e POSIX."""
    text = (raw or "").strip()
    out = []
    for ch in text:
        cp = ord(ch)
        if ch in _WINDOWS_FORBIDDEN or cp < 0x20 or ch.isspace():
            out.append("-")
        elif ch in "._-":
            out.append(ch)
        elif ch.isalnum():
            out.append(ch)
        else:
            out.append("-")
    safe = "".join(out)
    while "--" in safe:
        safe = safe.replace("--", "-")
    safe = safe.strip(".-_") or "item"
    if safe.upper() in _RESERVED:
        safe = f"{safe}_"
    if len(safe) > _MAX_SLUG:
        safe = safe[:_MAX_SLUG].rstrip(".-_") or "item"
    return safe


def sanitize_session(raw: str) -> str:
    return sanitize_slug(raw or "session")


def _timestamp_compact() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")


TETO_DESCOBERTA = 1 << 20  # teto da leitura de um arquivo de descoberta (1 MiB)


def inbox_dir(root: str) -> str:
    return os.path.join(os.path.abspath(root), _INBOX_DIRNAME)


@contextlib.contextmanager
def _worktree(root: str):
    """Raiz da inbox pela raiz do TODO (SEC-ES1, decisao CISO item 11): `raiz_do_todo`
    devolve o worktree do repo, ou a raiz `sem_repo` fora de git (o registro cobre o
    `inbox` nas duas). `root` tem de ser a raiz do TODO: uma pasta interna do repo daria
    outro inbox, e raiz_do_todo recusa esse caso. Recusa e GitCruErro viram
    ConcurrentInboxError, para o fail-open de quem conta (session_signals)."""
    if root is None or not str(root).strip():
        raise ConcurrentInboxError("root obrigatorio")
    try:
        raiz, _folha = L.raiz_do_todo(os.path.join(root, "TODO.md"))
    except es.Recusa as exc:
        raise ConcurrentInboxError(f"inbox recusada: {exc.mensagem()}") from exc
    except git_cru.GitCruErro as exc:
        raise ConcurrentInboxError(f"inbox: repo nao verificavel ({exc})") from exc
    try:
        yield raiz
    finally:
        raiz.fechar()


def write_discovery(
    root: str,
    session_id: str,
    slug: str,
    body_md: str,
    *,
    timestamp: str | None = None,
) -> str:
    """Grava `inbox/YYYYMMDD-HHMMSS-<session>-<slug>.md` e devolve o path.

    `timestamp` so para testes (formato YYYYMMDD-HHMMSS). Se o nome colidir,
    acrescenta sufixo -2, -3, ... A publicacao e `criar_exclusivo` (O_EXCL no
    descritor da pasta): o nome e reservado sem janela de sobrescrita.
    """
    body = body_md if body_md is not None else ""
    sess = sanitize_session(session_id)
    slug_s = sanitize_slug(slug)
    ts = timestamp or _timestamp_compact()
    # so digitos e hifen no ts
    ts = re.sub(r"[^0-9-]", "", ts) or _timestamp_compact()
    base = f"{ts}-{sess}-{slug_s}.md"
    texto = body if body.endswith("\n") or body == "" else body + "\n"
    dados = texto.encode("utf-8")

    with _worktree(root) as wt:
        try:
            es.garantir_pasta(wt, _INBOX_DIRNAME, modo=0o755)
        except es.Recusa as exc:
            # inbox/ recusada (link, nao pasta): erro de inbox, nao BaseException (fronteira).
            raise ConcurrentInboxError(f"inbox recusada: {exc.mensagem()}") from exc
        for n in range(1, 1001):
            nome = base if n == 1 else f"{base[:-3]}-{n}.md"
            if es.criar_exclusivo(wt, f"{_INBOX_DIRNAME}/{nome}", dados, modo=0o644):
                return os.path.join(inbox_dir(root), nome)
    raise ConcurrentInboxError(f"write_discovery: colisao excessiva em {inbox_dir(root)!r}")


def _eh_pendente(nome: str) -> bool:
    if not nome.endswith(".md") or nome.startswith("."):
        return False
    return not (nome.endswith(".tmp.md") or nome.endswith(".tmp"))


def varredura_pending(root: str) -> tuple[list[str], list[tuple[str, str]]]:
    """(pendentes, recusados) de `inbox/*.md`.

    Pendentes: arquivos comuns, em ordem. Recusados: (nome, motivo) para link,
    FIFO, socket ou pasta com nome de `.md`. Nada e descartado em silencio: o
    chamador decide se a recusa e aviso ou falha. Inbox ausente = vazio."""
    d_abs = inbox_dir(root)
    with _worktree(root) as wt:
        try:
            entradas = es.listar(wt, _INBOX_DIRNAME)
        except es.Recusa as exc:
            # A pasta inbox/ em si recusada (link, nao pasta). Vira ConcurrentInboxError
            # (Exception) para o chamador de contagem fazer fail-open como nos outros erros:
            # um BaseException escaparia do `except Exception` do session_signals e do hook.
            raise ConcurrentInboxError(
                f"inbox recusada: {exc.mensagem()}") from exc
        if entradas is None:
            return [], []
        pendentes: list[str] = []
        recusados: list[tuple[str, str]] = []
        for entrada in entradas:
            if not _eh_pendente(entrada.nome):
                continue
            if entrada.tipo == "arquivo":
                pendentes.append(os.path.join(d_abs, entrada.nome))
            else:
                recusados.append((entrada.nome, entrada.tipo))
    pendentes.sort()
    return pendentes, recusados


def list_pending(root: str) -> list[str]:
    """Paths absolutos de `inbox/*.md` pendentes (ordenados).

    Ignora `*.tmp`, ocultos e entradas recusadas (link, FIFO, pasta): a lista
    dos recusados vem de `varredura_pending`. Inbox ausente = lista vazia."""
    return varredura_pending(root)[0]


def count_pending(root: str) -> int:
    return len(list_pending(root))


def _parse_simple_frontmatter(text: str) -> tuple[dict, str]:
    m = _FRONTMATTER.match(text)
    if not m:
        return {}, text
    meta: dict = {}
    for line in m.group(1).splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        meta[k.strip()] = v.strip()
    return meta, m.group(2)


def read_discovery(path: str) -> dict:
    """Le um arquivo de descoberta `<raiz>/inbox/<nome>.md`.

    A raiz sai do caminho (dois niveis acima do arquivo) e a leitura e feita pela
    raiz do worktree com o nome `inbox/<nome>`: o conteudo vem so do arquivo
    comum dentro do inbox. Link, FIFO ou arquivo grande levanta `es.Recusa`.

    Devolve dict com:
      path, body, frontmatter (dict), discovered (list[dict] do DISCOVERED_WORK),
      text
    Se o corpo tiver blocos DISCOVERED_WORK, `discovered` e preenchido via
    intake_agent_bridge (quando importavel).
    """
    p = os.path.abspath(path)
    pasta, nome = os.path.split(p)
    if os.path.basename(pasta) != _INBOX_DIRNAME or not _eh_pendente(nome):
        raise ConcurrentInboxError(f"read_discovery: {nome!r} nao esta em inbox/*.md")
    with _worktree(os.path.dirname(pasta)) as wt:
        text = es.ler_texto(wt, f"{_INBOX_DIRNAME}/{nome}", teto=TETO_DESCOBERTA)
    if text is None:
        raise ConcurrentInboxError(f"read_discovery: {nome!r} ausente")

    meta, body = _parse_simple_frontmatter(text)
    discovered: list[dict] = []
    if _bridge is not None:
        try:
            discovered = _bridge.parse_discovered_work(body or text)
        except Exception:
            discovered = []
    else:
        # fallback minimo: se comecar com DISCOVERED_WORK, devolve o body cru
        if re.search(r"(?m)^DISCOVERED_WORK\s*$", body or text):
            discovered = [{"raw": body or text}]

    return {
        "path": p,
        "body": body if meta else text,
        "frontmatter": meta,
        "discovered": discovered,
        "text": text,
    }
