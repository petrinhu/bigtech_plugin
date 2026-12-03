#!/usr/bin/env python3
# tools/todo_freshness.py -- hook post-commit warn-only de frescor da TODO.md
# SPDX-License-Identifier: Apache-2.0
# Licença: Apache-2.0 (ver NOTICE na raiz do plugin).
# Derivado do projeto standalone tab_pendencias, do mesmo autor, relicenciado sob Apache-2.0.
"""
tools/todo_freshness.py

Git hook (Camada 2 local) de frescor da TODO.md. Cross-platform (stdlib),
warn-only, nunca bloqueia. Chamado pelo shim `post-commit`. Logica compartilhada
em todo_lib.py.

Dois avisos, so quando ha lacuna acionavel (silencioso caso contrario):
1. O commit tocou codigo mas nao citou nenhum ID do TODO.md.
2. O commit cita um ID cujo Status ainda e "Pendente"/"Em andamento" (lembra:
   implementacao entregue -> "Pendente verificacao"; "Concluido" so apos a onda
   de teste/auditoria).

Registra adesao em $GIT_DIR/todo-freshness.log para medir antes de automatizar.

ENC-1: warn-only continua exit 0 SEMPRE, mas a excecao na leitura do TODO.md
deixa de ser engolida em silencio -- vai para stderr (tipo + mensagem) e para
o log de adesao (linha "erro=leitura_todo:<Tipo>", nunca "code=..."/"cited=..."
para nao contaminar a metrica de _adesao do todo_health.py). --verbose
acrescenta o traceback completo em stderr, sem mudar o exit code.
"""
import argparse
import os
import sys
import traceback
from datetime import datetime, timezone

import es_confinada as es
import git_cru
import todo_lib as L

LOG_ADESAO = "todo-freshness.log"  # na raiz gitdir (registro de es_confinada)

try:
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


class _AlwaysZeroParser(argparse.ArgumentParser):
    """Excecao de contrato (D-6/CLI-1): freshness roda como git hook
    warn-only, e um exit != 0 quebraria o commit de quem instalou. Ao
    contrario de todo_sync.py/todo_health.py, aqui NENHUM caminho do
    argparse (--help, flag desconhecida, valor faltando) pode alterar o
    exit code do processo -- so decide o texto impresso."""

    def exit(self, status=0, message=None):
        if message:
            self._print_message(message, sys.stderr)
        sys.exit(0)


def _build_parser():
    p = _AlwaysZeroParser(
        prog="todo_freshness.py",
        description=(
            "Git post-commit hook (local layer 2) for TODO.md freshness: "
            "warns, without EVER blocking the commit, when the commit touched "
            "code without citing a TODO.md ID, or cites an ID whose Status "
            "is still pending."
        ),
        epilog="Exit code: always 0 (warn-only; warnings go to stderr).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument(
        "-v", "--verbose", action="store_true",
        help="In addition to the short line (type + message), prints the "
             "full traceback of an exception while reading TODO.md to stderr. "
             "Does not change the exit code (warn-only stays always 0).")
    return p

# Re-export (compat de testes + clareza).
parse_todo = L.parse_status_map
is_pending = L.is_pending
cited_ids = L.cited_ids
touched_code = L.touched_code   # subiu p/ a lib: o todo_sync.py tambem usa


def build_warnings(message, files, items):
    warns = []
    cited = L.cited_ids(message, list(items.keys()))
    for i in cited:
        if L.is_pending(items[i]):
            warns.append(
                f"[todo-fresh] the commit cites {i}, but in TODO.md the Status is still "
                f"'{items[i]}'. If it was delivered, update the Status (implementation -> "
                "'Pendente verificacao'; 'Concluido' only after the "
                "test/audit wave)."
            )
    if touched_code(files) and not cited:
        exemplo = next(iter(items)) if items else "ID"
        warns.append(
            "[todo-fresh] the commit touched code but cites no item ID from "
            f"TODO.md. If it closes or advances an item, cite the ID (e.g. {exemplo}) "
            "in the message to track its status. (refactor/exploration may "
            "legitimately not map; this only warns, never blocks.)"
        )
    return warns, cited


def _raizes_do_repo(root):
    """RaizesRepo do repo (SEC-ES1 9.1.1), ou None com aviso se nao verificavel."""
    try:
        return git_cru.raizes(root)
    except git_cru.SemRepositorio:
        return None
    except git_cru.GitCruErro as exc:
        print(f"[todo-fresh] repo nao verificavel ({exc}); nada lido nem gravado.",
              file=sys.stderr)
        return None


def _fechar_raizes(r):
    r.worktree.fechar()
    r.gitdir.fechar()
    r.commondir.fechar()


def _anexar_log(root, linha):
    """Anexa ao log de adesao pela raiz gitdir confinada. Seguir link ou gravar em
    alvo de fora e recusado (SEC-ES1, achado 2); a recusa vira aviso em stderr e o
    post-commit segue com rc 0, como manda o contrato warn-only."""
    r = _raizes_do_repo(root)
    if r is None:
        return
    try:
        es.anexar(r.gitdir, LOG_ADESAO, linha.encode("utf-8"),
                  teto_arquivo=es.TETOS["log"])
    except es.Recusa as exc:
        print(f"[todo-fresh] log de adesao: {exc.mensagem()}", file=sys.stderr)
    finally:
        _fechar_raizes(r)


def _log_adesao(root, touched, n_cited, n_warns):
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    _anexar_log(root, f"{stamp} code={int(touched)} cited={n_cited} "
                      f"warns={n_warns}\n")


def _tipo_da_falha(exc):
    """Nome da falha de verdade: a causa de uma recusa do modulo (ex.: UnicodeDecodeError
    de um nao_utf8) ou o proprio tipo da excecao."""
    if isinstance(exc, es.Recusa) and exc.__cause__ is not None:
        return type(exc.__cause__).__name__
    return type(exc).__name__


def _texto_da_falha(exc):
    return exc.mensagem() if isinstance(exc, es.Recusa) else str(exc)


def _warn_leitura_falhou(root, exc, verbose):
    """ENC-1: a leitura do TODO.md pode falhar (arquivo ilegivel, encoding
    invalido, TODO.md e um diretorio etc.). O nucleo aqui continua warn-only
    (exit 0 SEMPRE -- isto NUNCA muda), mas a excecao deixa de ser engolida
    em silencio: uma linha curta (tipo + mensagem) sempre vai para stderr, e
    uma entrada para o log de adesao (formato "erro=leitura_todo:<Tipo>",
    deliberadamente sem os campos "code="/"cited="/"warns=" para o
    todo_health.py._adesao no filtrar por "code=1" continuar ignorando-a sem
    contorno especial). --verbose acrescenta o traceback completo."""
    print(f"[todo-fresh] reading TODO.md failed ({_tipo_da_falha(exc)}: "
          f"{_texto_da_falha(exc)}); freshness warnings skipped for this commit.",
          file=sys.stderr)
    if verbose:
        traceback.print_exc(file=sys.stderr)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    _anexar_log(root, f"{stamp} erro=leitura_todo:{_tipo_da_falha(exc)}\n")


def main(argv=None):
    args = _build_parser().parse_args(sys.argv[1:] if argv is None else argv)
    root = L.repo_root()
    if not root:
        return 0
    r = _raizes_do_repo(root)
    if r is None:
        return 0
    try:
        text = es.ler_texto(r.worktree, "TODO.md", teto=es.TETOS["todo"])
    except (Exception, es.Recusa) as exc:
        _fechar_raizes(r)
        _warn_leitura_falhou(root, exc, args.verbose)
        return 0
    _fechar_raizes(r)
    if text is None:
        return 0
    items = L.parse_status_map(text)
    if not items:
        return 0
    try:
        message = git_cru.mensagem_commit(root)
    except git_cru.GitCruErro:
        message = ""
    # ROOT-1: sem --root, 'git diff-tree' devolve saida VAZIA quando HEAD e o
    # commit RAIZ (sem pai) -- confirmado ao vivo com git real. Sem isto,
    # touched_code(files) era sempre False no 1o commit de qualquer repo, e o
    # aviso "tocou codigo mas nao citou ID" nunca disparava ali. --root so
    # afeta o caso do commit sem pai (trata-o como diff contra a arvore
    # vazia); nenhum outro commit muda de comportamento.
    try:
        files = git_cru.arquivos_do_commit(root)
    except git_cru.GitCruErro:
        files = []
    warns, cited = build_warnings(message, files, items)
    _log_adesao(root, touched_code(files), len(cited), len(warns))
    for w in warns:
        print(w, file=sys.stderr)
    return 0  # warn-only: NUNCA bloqueia


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
