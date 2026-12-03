# tools/checks/chk_projeto.py -- CHK-21: checklist paralelo fora do TODO.md
# SPDX-License-Identifier: Apache-2.0
# Licença: Apache-2.0 (ver NOTICE na raiz do plugin).
# Derivado do projeto standalone tab_pendencias, do mesmo autor, relicenciado sob Apache-2.0.
"""
tools/checks/chk_projeto.py

CHK-21 (UNIQ-2): **uma tabela de checklist por PROJETO**, e ela vive no
`TODO.md`. Ordem do lider (2026-08-20): "so deve haver uma tabela checklist por
projeto". Enquanto CHK-19 olha para DENTRO do arquivo auditado, este olha para
o resto do projeto atras de fila de trabalho paralela.

Tres decisoes de desenho, todas com o mesmo motivo -- **falso positivo aqui e
caro**: um achado sobre o indice de ADR de um projeto vira ruido, e ruido faz o
usuario ignorar o audit inteiro.

  (a) DISCRIMINANTE ESTREITO (`todo_lib.checklist_tables`): a tabela so conta
      como checklist se tiver coluna de identificador, coluna Status E pelo
      menos uma linha cujo Status comeca com um dos 10 emojis do vocabulario
      fechado (D-1). Tabela de ADR com `Status = Aceito`, matriz de rotas e
      contagem de auditoria NAO casam. Limitacao declarada: checklist paralelo
      escrito sem emoji nao e detectado (falso negativo deliberado).
  (b) VARREDURA BARATA E DECLARADA: so arquivos `.md`, preferindo
      `git ls-files` (respeita `.gitignore` de graca e nao entra em
      `node_modules`/`build`); sem git, `os.walk` com lista de diretorios
      pulados. Tetos de arquivos e de tamanho, e o teto que for ATINGIDO e
      declarado como achado COSMETICO (no silent caps: "varri menos do que o
      projeto tem" nunca fica implicito).
  (c) DESLIGAVEL por `.tab_pendencias.ini` (`[audit] checklist_scan = off`) e
      com exclusoes extras por `checklist_exclude` -- projeto que mantem
      exemplos didaticos em `docs/` nao precisa conviver com achado eterno.

Severidade IMPORTANTE, nao CRITICO: um checklist paralelo divide a fonte da
verdade (o defeito real), mas NAO torna invisivel nenhum item do `TODO.md`
auditado -- CRITICO, nesta suite, e reservado a dado que sumiu de fato.
"""
from __future__ import annotations

import fnmatch
import os

import git_cru
import todo_lib as L

_CFG_SECTION = "audit"
MAX_ARQUIVOS = 400          # teto de arquivos lidos (declarado quando atingido)
MAX_BYTES = 1_000_000       # teto por arquivo (declarado quando atingido)

# Diretorios que nunca sao fila de trabalho de projeto: dependencia de
# terceiro, artefato de build, material de teste/exemplo (fixture com tabela
# canonica e o caso mais provavel de falso positivo).
_DIRS_PULADOS = frozenset({
    ".git", ".hg", ".svn", "node_modules", "vendor", "third_party",
    "site-packages", "__pycache__", ".venv", "venv", "env", "build", "dist",
    "target", ".tox", ".mypy_cache", ".pytest_cache", ".ruff_cache",
    "tests", "test", "fixtures", "corpus", "templates", "examples",
})


def _cfg(cfg, key, default=""):
    if cfg is None:
        return default
    try:
        return cfg.get(_CFG_SECTION, key, fallback=default)
    except Exception:
        return default


def _exclusoes_extra(cfg):
    bruto = _cfg(cfg, "checklist_exclude", "")
    return [g.strip() for g in bruto.replace("\n", ",").split(",") if g.strip()]


def _rel(root, caminho):
    try:
        return os.path.relpath(caminho, root).replace(os.sep, "/")
    except ValueError:                      # drives diferentes no Windows
        return caminho.replace(os.sep, "/")


_EXTS_MD = (".md", ".MD", ".Md", ".mD")


def _via_git(root):
    """(worktree, caminhos) dos .md do indice que ficam sob `root`, ou None sem repo.

    Caminhos relativos a worktree (o que a raiz confinada le). `git ls-files` foi
    trocado pelo indice lido por git_cru (SEC-ES1): sem a porta de saida vazia.
    Repo que existe e nao se verifica: None (a rota sem git decide); erro do indice
    depois de verificado levanta GitCruErro (vira achado no chk21)."""
    import es_confinada as es  # local: o modulo nao precisa existir para importar o check (py3.9)
    try:
        wt = git_cru.raiz_verificavel(root)
    except git_cru.SemRepositorio:
        return None      # sem .git nenhum acima: a rota sem git decide (decisao 8.1 item 4)
    # Repo que existe e nao se verifica (M-1): GitCruErro sobe e vira achado
    # "nao verificavel" em _chk21/run, sem varrer o disco.
    if wt is None:
        return None
    prefixo = os.path.relpath(es.caminho_canonico(root), es.caminho_canonico(wt))
    prefixo = "" if prefixo == "." else prefixo.replace(os.sep, "/") + "/"
    saida = []
    for caminho, (modo, _oid) in git_cru.entradas_indice(wt).items():
        if modo == "160000" or not caminho.lower().endswith(".md"):
            continue
        if prefixo and not caminho.startswith(prefixo):
            continue
        saida.append(caminho)
    return wt, saida


def _pula_dir(rel):
    """Pastas que nunca sao fila de trabalho: lista fixa e qualquer pasta com ponto."""
    partes = rel.split("/")[:-1]
    return any(p in _DIRS_PULADOS or p.startswith(".") for p in partes)


def _raiz_sem_git(ctx):
    """Raiz confinada do TODO quando nao ha git (costura todo_lib.raiz_do_todo, M1).

    Sem git, so varre se a pasta do TODO e a propria raiz do projeto: senao nao
    ha raiz que a guarda deixe abrir, e o achado diz isso (nada e varrido)."""
    import es_confinada as es
    if not ctx.todo_path:
        return None
    if es.caminho_canonico(os.path.dirname(os.path.abspath(ctx.todo_path))) != es.caminho_canonico(ctx.root):
        return None
    raiz, _folha = L.raiz_do_todo(ctx.todo_path)
    return raiz


def _candidatos(rels_git, cfg):
    """(rels, origem, truncado) -- filtrados e ordenados (rels relativos a worktree)."""
    extras = _exclusoes_extra(cfg)
    filtrados = []
    for rel in sorted(set(rels_git)):
        if _pula_dir(rel):
            continue
        if any(fnmatch.fnmatch(rel, g) for g in extras):
            continue
        filtrados.append(rel)
    truncado = len(filtrados) > MAX_ARQUIVOS
    return filtrados[:MAX_ARQUIVOS], truncado


def _achado(msg, severidade="IMPORTANTE"):
    from todo_audit import Finding
    return Finding(check_id="CHK-21", severity=severidade, message=msg,
                   line_no=None, fixable=False)


def chk21(ctx):
    """CHK-21: tabela de checklist FORA do TODO.md, no mesmo projeto.

    Leitura confinada (SEC-ES1): nada de open() cru. Arquivo recusado (link,
    FIFO, de outro dono, grande ou nao UTF-8) vira achado e o resto continua;
    nunca segue link para fora da raiz e nunca trava em FIFO."""
    import es_confinada as es
    try:
        return _chk21(ctx)
    except es.Recusa as exc:
        return [_achado(
            f"CHK-21 nao verificavel ({exc.motivo}): a varredura do checklist "
            "nao rodou neste projeto; nada foi lido fora da raiz.",
            severidade="COSMÉTICO")]
    except git_cru.GitCruErro as exc:
        return [_achado(
            f"CHK-21 nao verificavel: repositorio recusado ({exc}); a varredura "
            "do checklist nao rodou.", severidade="COSMÉTICO")]


def _chk21(ctx):
    from todo_audit import Finding
    import es_confinada as es
    if _cfg(ctx.config, "checklist_scan", "on").strip().lower() in (
            "off", "false", "0", "no"):
        return []
    root = ctx.root
    if not root:
        return []
    alvo = os.path.abspath(ctx.todo_path) if ctx.todo_path else None

    git = _via_git(root)
    sem_git_recusados = []
    if git is not None:
        wt, rels_git = git
        origem = "indice do git"
        raizes = git_cru.raizes(wt)
        raiz = raizes.worktree
        for r in (raizes.gitdir, raizes.commondir):
            r.fechar()
        arquivos, truncado = _candidatos(rels_git, ctx.config)
    else:
        raiz = _raiz_sem_git(ctx)
        if raiz is None:
            return [_achado(
                "CHK-21 nao verificavel: sem git, a pasta do TODO nao e a raiz "
                "do projeto; nada foi varrido. Rode a partir da raiz do projeto.",
                severidade="COSMÉTICO")]
        wt = os.path.dirname(os.path.abspath(ctx.todo_path))
        origem = "varredura sem git (raiz confinada)"
        with raiz:
            varredura = es.varrer(raiz, "", sufixos=_EXTS_MD, pular=_DIRS_PULADOS)
        arquivos, truncado = _candidatos(list(varredura.arquivos), ctx.config)
        # FIFO, link e especial na varredura viram recusa (nao somem em silencio)
        sem_git_recusados = list(varredura.recusados)

    out = []
    grandes = []
    recusados = list(sem_git_recusados)
    with raiz:
        for rel in arquivos:
            if alvo and os.path.abspath(os.path.join(wt, rel.replace("/", os.sep))) == alvo:
                continue
            try:
                texto = es.ler_texto(raiz, rel, teto=MAX_BYTES)
            except es.Recusa as exc:
                if exc.motivo == "grande":
                    grandes.append(rel)
                else:
                    recusados.append((rel, exc.motivo))
                continue
            if texto is None:
                continue                  # sumiu entre a listagem e a leitura
            for tab in L.checklist_tables(texto):
                out.append(Finding(
                    check_id="CHK-21", severity="IMPORTANTE",
                    message=(
                        f"Tabela de checklist FORA do TODO.md: "
                        f"{rel}, linha {tab['line_no'] + 1} "
                        f"({tab['n_rows']} linha(s) de dado, "
                        f"{tab['n_status_canonicos']} com status do vocabulario "
                        "desta skill). O projeto tem UMA tabela de pendencias e "
                        "ela vive no TODO.md: checklist paralelo divide a fonte "
                        "da verdade (dois lugares para marcar a mesma coisa, e "
                        "nenhum dos dois confiavel). Funda os itens na tabela do "
                        "TODO.md e deixe no lugar antigo, se precisar, so um "
                        "ponteiro em prosa. Documentacao de produto com coluna "
                        "Status (indice de ADR, matriz, contagem) NAO cai aqui: "
                        "so casa tabela com ID + Status + status do vocabulario "
                        "fechado."),
                    line_no=None, fixable=False))
    for rel, motivo in recusados:
        out.append(_achado(
            f"Arquivo recusado pela leitura confinada: {rel} ({motivo}). Nada foi "
            "lido nele; o checklist desse arquivo nao foi verificado.",
            severidade="IMPORTANTE"))
    if truncado or grandes:
        detalhe = []
        if truncado:
            detalhe.append(f"varredura limitada aos {MAX_ARQUIVOS} primeiros "
                           "arquivos .md (em ordem alfabetica)")
        if grandes:
            detalhe.append(f"{len(grandes)} arquivo(s) acima de "
                           f"{MAX_BYTES} bytes nao lido(s): "
                           f"{', '.join(grandes[:3])}")
        out.append(Finding(
            check_id="CHK-21", severity="COSMÉTICO",
            message=("Escopo da varredura (no silent caps) -- origem da "
                     f"lista: {origem}; " + "; ".join(detalhe) +
                     ". Pode haver checklist paralelo fora do que foi lido."),
            line_no=None, fixable=False))
    return out
