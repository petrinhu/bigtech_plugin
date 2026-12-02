"""Porta unica de git do tab_pendencias (SEC-CF1, plumbing).

O repo auditado e dado nao confiavel. Comandos de porcelana (status, diff,
log, show) leem a config e rodam programas: hooks, core.fsmonitor, filtros e
textconv declarados em .gitattributes, includeIf. Por isso NENHUM git do
plugin passa por subprocess direto: tudo sai por `git_cru(args)`.

Regras do gate:
- So cinco subcomandos de plumbing: ls-files, ls-tree, cat-file, rev-parse,
  rev-list. Cada um com allowlist de opcoes; o resto levanta GitCruErro.
- Ambiente limpo: nenhum GIT_* herdado. Entram so os que o gate define.
  GIT_INDEX_FILE do chamador e repassado apenas se resolver dentro do
  gitdir (o pre-commit com `commit -a` aponta para um indice temporario).
- Config global e de sistema desligadas; flags -c neutralizam fsmonitor,
  hooks, filtros, protocolos e bare repos.
- A descoberta do repo e feita em Python (le so texto: `.git`, `commondir`,
  config). Config LOCAL com chave fora da allowlist recusa tudo (defesa em
  profundidade, a segunda camada sao as flags).
- Nunca le a pasta de trabalho pelo git. A unica leitura do disco fora do git
  e o hash de um arquivo do TODO.md em `arquivo_sujo`, sem nenhum filtro.
"""

from __future__ import annotations

import hashlib
import os
import re
import subprocess

SUBCOMANDOS = frozenset({"ls-files", "ls-tree", "cat-file", "rev-parse",
                         "rev-list"})

# Opcoes aceitas por subcomando. Qualquer outra iniciada por "-" recusa.
_OPCOES = {
    "ls-files": frozenset({"-s", "--stage", "-z", "--cached", "--"}),
    "ls-tree": frozenset({"-r", "-z", "--"}),
    "cat-file": frozenset(),  # formas fixas, validadas abaixo
    "rev-parse": frozenset({"--show-toplevel", "--git-dir",
                            "--git-common-dir", "--verify", "--quiet", "--"}),
    "rev-list": frozenset({"-1", "--count", "--"}),
}

_CFG_PERMITIDAS_FIXAS = frozenset({
    "core.repositoryformatversion", "core.filemode", "core.bare",
    "core.logallrefupdates", "core.ignorecase", "core.precomposeunicode",
    "core.autocrlf", "core.eol", "core.safecrlf", "core.longpaths",
    "core.symlinks", "pull.rebase", "init.defaultbranch",
    "user.name", "user.email", "core.hookspath",
    "extensions.objectformat", "extensions.worktreeconfig",
    "extensions.refstorage",
})
_CFG_PERMITIDAS_RE = (
    re.compile(r"^remote\..+\.(url|fetch|pushurl|tagopt|prune|mirror)$"),
    re.compile(r"^branch\..+\.(remote|merge|rebase|pushremote|description"
               r"|vscode-merge-base)$"),
    re.compile(r"^submodule\..+\.(url|path|active|branch)$"),
)

_CFG_SECAO_RE = re.compile(
    r'^\[([A-Za-z][A-Za-z0-9-]*)(?: "((?:[^"\\\n]|\\["\\])*)")?\]\s*(?:[#;].*)?$')
_CFG_CHAVE_RE = re.compile(r"^([A-Za-z][A-Za-z0-9-]*)\s*(?:=.*)?$")


class GitCruErro(RuntimeError):
    """Recusa do gate (nada foi executado) ou falha do plumbing."""


def _flags_neutras():
    nulo = os.devnull
    return [
        "-c", "core.fsmonitor=false",
        "-c", f"core.hooksPath={nulo}",
        "-c", "core.untrackedCache=false",
        "-c", "protocol.allow=never",
        "-c", f"core.attributesFile={nulo}",
        "-c", "safe.bareRepository=explicit",
    ]


def _validar(args):
    """Valida argv do plumbing. Levanta GitCruErro se a forma nao for a
    permitida. Nunca executa nada."""
    if not args or not isinstance(args, (list, tuple)):
        raise GitCruErro("git_cru: argv vazio ou nao-lista")
    sub, resto = args[0], list(args[1:])
    if sub not in SUBCOMANDOS:
        raise GitCruErro(f"git_cru: subcomando recusado: {sub!r}")
    if any(not isinstance(a, str) for a in resto):
        raise GitCruErro("git_cru: argumento nao-texto")
    if sub == "cat-file":
        if len(resto) == 2 and resto[0] in ("blob", "commit") \
                and not resto[1].startswith("-"):
            return
        if len(resto) == 2 and resto[0] in ("-t", "-e") \
                and not resto[1].startswith("-"):
            return
        raise GitCruErro(f"git_cru: forma de cat-file recusada: {resto[:1]}")
    permitidas = _OPCOES[sub]
    apos_fim = False
    for a in resto:
        if apos_fim:
            if a.startswith(":") and sub != "ls-files":
                raise GitCruErro("git_cru: pathspec magico recusado")
            continue
        if a == "--":
            apos_fim = True
            continue
        if a.startswith("-"):
            if a not in permitidas:
                raise GitCruErro(f"git_cru: opcao recusada {sub} {a}")
        elif a.startswith(":"):
            raise GitCruErro("git_cru: pathspec magico recusado")
    if sub == "ls-files" and any(a in ("-m", "-o", "-d", "--eol",
                                       "--modified", "--others",
                                       "--deleted", "--debug")
                                 for a in resto):
        raise GitCruErro("git_cru: ls-files so aceita -s/-z/--cached")


def _achar_repo(start):
    """(gitdir, worktree) do repo que contem start, SEM executar git. Procura
    `.git` (diretorio ou arquivo gitdir:) subindo a partir de start."""
    d = os.path.abspath(start)
    while True:
        cand = os.path.join(d, ".git")
        if os.path.isdir(cand):
            return cand, d
        if os.path.isfile(cand):
            with open(cand, "rb") as fh:
                primeira = fh.readline().decode("utf-8", errors="replace").strip()
            if not primeira.startswith("gitdir:"):
                raise GitCruErro("arquivo .git invalido")
            gd = primeira[len("gitdir:"):].strip()
            gd = gd if os.path.isabs(gd) else os.path.normpath(os.path.join(d, gd))
            return gd, d
        pai = os.path.dirname(d)
        if pai == d:
            return None
        d = pai


def _nomes_chaves_config(texto):
    """Nomes 'secao.sub.chave' de um arquivo de config. GitCruErro se a forma
    nao for a simples e conhecida (falha fechada)."""
    nomes, secao = [], None
    for linha in texto.split("\n"):
        s = linha.strip()
        if not s or s[0] in "#;":
            continue
        if s.endswith("\\"):
            raise GitCruErro("continuacao de linha na config")
        if s.startswith("["):
            m = _CFG_SECAO_RE.match(s)
            if not m:
                raise GitCruErro("cabecalho de secao na config")
            sub = m.group(2)
            if sub is not None:
                sub = sub.replace('\\"', '"').replace("\\\\", "\\")
            secao = (m.group(1).lower(), sub)
            continue
        if secao is None:
            raise GitCruErro("chave fora de secao")
        m = _CFG_CHAVE_RE.match(s)
        if not m:
            raise GitCruErro("linha de chave na config")
        sec, sub = secao
        nomes.append(sec + ("" if sub is None else "." + sub) + "."
                     + m.group(1).lower())
    return nomes


def _chave_permitida(nome):
    return nome in _CFG_PERMITIDAS_FIXAS or any(r.match(nome) for r in _CFG_PERMITIDAS_RE)


def _config_bloqueio(gd):
    """None se a config LOCAL do repo so tem chaves permitidas; senao o motivo.
    Le so texto. Ignora config global (ela nao entra no ambiente do gate)."""
    arquivos = [os.path.join(gd, "config"), os.path.join(gd, "config.worktree")]
    cd = os.path.join(gd, "commondir")
    if os.path.isfile(cd):
        with open(cd, "rb") as fh:
            rel = fh.read().decode("utf-8", errors="replace").strip()
        common = rel if os.path.isabs(rel) else os.path.normpath(os.path.join(gd, rel))
        arquivos += [os.path.join(common, "config")]
    try:
        for arq in arquivos:
            if not os.path.isfile(arq):
                continue
            with open(arq, "rb") as fh:
                texto = fh.read().decode("utf-8", errors="replace")
            for nome in _nomes_chaves_config(texto):
                if not _chave_permitida(nome):
                    return f"nao verificavel: config local com chave nao permitida {nome}"
    except (OSError, GitCruErro) as exc:
        return f"nao verificavel: config local ilegivel ({type(exc).__name__})"
    return None


def _repo(cwd):
    """(gitdir, worktree, index_file). GitCruErro fora de repo ou recusado."""
    base = os.path.abspath(cwd or os.getcwd())
    achado = _achar_repo(base)
    if achado is None:
        raise GitCruErro("nao e repositorio git (sem .git no diretorio nem acima)")
    gd, wt = achado
    motivo = _config_bloqueio(gd)
    if motivo:
        raise GitCruErro(motivo)
    gd_real = os.path.realpath(gd)
    index = os.path.join(gd_real, "index")
    alvo = os.environ.get("GIT_INDEX_FILE", "")
    if alvo:
        alvo_real = os.path.realpath(alvo if os.path.isabs(alvo)
                                     else os.path.join(wt, alvo))
        if os.path.commonpath([alvo_real, gd_real]) == gd_real:
            index = alvo_real
    return gd, wt, index


def _ambiente(gd, wt, index):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update({
        "GIT_DIR": gd,
        "GIT_WORK_TREE": wt,
        "GIT_CEILING_DIRECTORIES": os.path.dirname(wt),
        "GIT_INDEX_FILE": index,
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_NO_LAZY_FETCH": "1",
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_ATTR_NOSYSTEM": "1",
        "GIT_NO_REPLACE_OBJECTS": "1",
        "GIT_OPTIONAL_LOCKS": "0",
        "GIT_PAGER": "cat",
        "PAGER": "cat",
    })
    return env


def git_cru(args, cwd=None, timeout=15):
    """Unico ponto de execucao de git do tab_pendencias. args[0] e o
    subcomando de plumbing. Retorna stdout em bytes. GitCruErro se recusar
    (nada executado) ou se o plumbing falhar (rc != 0)."""
    _validar(args)
    gd, wt, index = _repo(cwd)
    argv = ["git", *_flags_neutras(), *args]
    try:
        r = subprocess.run(argv, cwd=wt, env=_ambiente(gd, wt, index),
                           capture_output=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError) as exc:
        raise GitCruErro(f"{type(exc).__name__}: {exc}") from exc
    if r.returncode != 0:
        msg = (r.stderr or b"").decode("utf-8", "replace").strip()
        raise GitCruErro(msg or f"git {args[0]} falhou (rc={r.returncode})")
    return r.stdout


def git_cru_texto(args, cwd=None, timeout=15):
    return git_cru(args, cwd=cwd, timeout=timeout).decode("utf-8", "replace")


def raiz_do_repo(cwd=None):
    """Caminho da worktree (sem executar git), ou None fora de repo/recusado."""
    try:
        return _repo(cwd)[1]
    except GitCruErro:
        return None


def diretorio_git(cwd=None):
    try:
        return _repo(cwd)[0]
    except GitCruErro:
        return None


def entradas_indice(cwd, rel=None):
    """{caminho: (modo, oid)} do indice, so entradas de stage 0."""
    args = ["ls-files", "-s", "-z", "--cached"]
    if rel is not None:
        args += ["--", rel]
    out = {}
    for item in git_cru(args, cwd=cwd).split(b"\x00"):
        if not item:
            continue
        meta, _, caminho = item.partition(b"\t")
        modo, oid, stage = meta.decode().split(" ")
        if stage != "0":
            raise GitCruErro("nao verificavel (conflito em andamento)")
        out[os.fsdecode(caminho)] = (modo, oid)
    return out


def entradas_head(cwd, rel=None):
    """{caminho: (modo, oid)} da arvore de HEAD. {} se ainda nao ha commit."""
    try:
        git_cru(["rev-parse", "--verify", "--quiet", "HEAD"], cwd=cwd)
    except GitCruErro:
        return {}
    args = ["ls-tree", "-r", "-z", "HEAD"]
    if rel is not None:
        args += ["--", rel]
    out = {}
    for item in git_cru(args, cwd=cwd).split(b"\x00"):
        if not item:
            continue
        meta, _, caminho = item.partition(b"\t")
        modo, _tipo, oid = meta.decode().split(" ")
        out[os.fsdecode(caminho)] = (modo, oid)
    return out


def staged_vs_head(cwd=None):
    """Caminhos de blob cujo oid no indice difere do HEAD (ou novos)."""
    idx = entradas_indice(cwd)
    head = entradas_head(cwd)
    return sorted(c for c, (modo, oid) in idx.items()
                  if modo != "160000" and head.get(c, (None, None))[1] != oid)


def arquivo_sujo(root, rel):
    """(sujo, motivo). Compara o indice com HEAD e a pasta de trabalho com o
    indice, pelo hash do blob (sha1 ou sha256 conforme o tamanho do oid), sem
    filtro. Com CRLF normalizado para LF tambem conta como limpo."""
    rel = rel.replace(os.sep, "/")
    idx = entradas_indice(root, rel)
    if rel not in idx:
        # nao rastreado: status --porcelain mostrava "??" e contava como sujo
        return True, "arquivo nao rastreado (fora do indice)"
    modo, oid = idx[rel]
    head = entradas_head(root, rel)
    if head.get(rel, (None, None))[1] != oid:
        return True, "mudanca staged (indice differs de HEAD)"
    caminho = os.path.join(root, rel)
    if not os.path.isfile(caminho):
        return True, "arquivo removido da pasta de trabalho"
    with open(caminho, "rb") as fh:
        dados = fh.read()
    algo = hashlib.sha256 if len(oid) == 64 else hashlib.sha1
    def _oid(b):
        return algo(b"blob %d\x00" % len(b) + b).hexdigest()
    if _oid(dados) == oid or _oid(dados.replace(b"\r\n", b"\n")) == oid:
        return False, None
    return True, "mudanca nao staged na pasta de trabalho"


def diretorio_comum(cwd=None):
    """Caminho absoluto do common dir (worktree ligado -> repo principal), lido
    do disco sem executar git. None fora de repo ou recusado."""
    try:
        gd = _repo(cwd)[0]
    except GitCruErro:
        return None
    cd = os.path.join(gd, "commondir")
    if os.path.isfile(cd):
        with open(cd, "rb") as fh:
            rel = fh.read().decode("utf-8", errors="replace").strip()
        gd = rel if os.path.isabs(rel) else os.path.join(gd, rel)
    return os.path.normpath(os.path.abspath(gd))


def _info_commit(cwd, rev):
    """(pais, codificacao, corpo_bytes, linha_committer) de um commit, lido pelo
    `cat-file commit` (objeto cru, sem reescrita de encoding)."""
    raw = git_cru(["cat-file", "commit", rev], cwd=cwd)
    cabecalho, _sep, corpo = raw.partition(b"\n\n")
    pais, enc, committer = [], None, b""
    for linha in cabecalho.split(b"\n"):
        if linha.startswith(b"parent "):
            pais.append(linha[7:].decode("ascii", "replace"))
        elif linha.startswith(b"encoding "):
            enc = linha[9:].decode("ascii", "replace")
        elif linha.startswith(b"committer "):
            committer = linha
    return pais, enc, corpo, committer


def mensagem_commit(cwd=None, rev="HEAD"):
    """Corpo da mensagem do commit, decodificado pelo header encoding."""
    _pais, enc, corpo, _c = _info_commit(cwd, rev)
    try:
        return corpo.decode(enc or "utf-8", "replace")
    except LookupError:
        return corpo.decode("utf-8", "replace")


def timestamp_commit(cwd=None, rev="HEAD"):
    """Epoca do committer, ou None. Nome com < ou > e tratado pelo ultimo '>'."""
    _p, _e, _b, committer = _info_commit(cwd, rev)
    fim = committer.rfind(b">")
    resto = committer[fim + 1:].split() if fim >= 0 else []
    return int(resto[0]) if resto and resto[0].isdigit() else None


def arquivos_do_commit(cwd=None, rev="HEAD"):
    """Caminhos cujo (modo, oid) difere do pai (ou presentes em um lado so).
    Raiz: contra arvore vazia. Merge: lista vazia (como diff-tree sem -m).
    Sem renomeacao: caminho antigo e novo aparecem, como antes."""
    pais, _e, _b, _c = _info_commit(cwd, rev)
    if len(pais) > 1:
        return []
    def _arvore(objeto):
        out = {}
        for item in git_cru(["ls-tree", "-r", "-z", objeto], cwd=cwd).split(b"\x00"):
            if not item:
                continue
            meta, _, caminho = item.partition(b"\t")
            modo, _tipo, oid = meta.decode().split(" ")
            out[os.fsdecode(caminho)] = (modo, oid)
        return out
    novo = _arvore(rev)
    velho = _arvore(pais[0]) if pais else {}
    return sorted(c for c in set(novo) | set(velho)
                  if novo.get(c) != velho.get(c))
