"""Porta unica de git do tab_pendencias (SEC-CF1, plumbing em pasta-sombra).

O repo auditado e dado nao confiavel. O git nunca abre o diretorio `.git` do
repo como GIT_DIR. Para cada chamada:

1. Cria uma pasta-sombra temporaria (modo 700 em POSIX) com um `config`
   minimo escrito por nos e um `objects/` vazio. Ela e apagada no finally.
2. Aponta o git para os DADOS do repo so por variaveis oficiais:
   GIT_OBJECT_DIRECTORY (objects do commondir; o git le objects/info/alternates
   sozinho), GIT_INDEX_FILE (indice do gitdir do worktree). Sem GIT_WORK_TREE.
   O arquivo `shallow` (clone raso) e copiado, validado, para a sombra.
3. HEAD e refs sao resolvidos em Python (texto, limite de tamanho, sem
   symlink, formato de hash validado). O git recebe so SHAs explicitos.
4. Config local do repo: o git NAO a le. Python le so `extensions.*` e
   `core.repositoryformatversion` para definir o formato do hash. Extensao
   desconhecida (ex.: refstorage=reftable) = "nao verificavel".

Subcomandos permitidos (plumbing): ls-files, ls-tree, cat-file, rev-parse,
rev-list. Cada um com allowlist de opcoes; o resto levanta GitCruErro.
Ambiente limpo: nenhum GIT_* herdado. Config global e de sistema desligadas.
Ver a secao SECURITY do git(1): rodar git dentro de um .git nao confiavel nao e seguro.

Nunca le a pasta de trabalho pelo git. A unica leitura do disco fora do git
e o hash de um arquivo do TODO.md em `arquivo_sujo`, sem nenhum filtro.
"""

from __future__ import annotations

import contextlib
import hashlib
import os
import re
import shutil
import stat
import subprocess
import tempfile

SUBCOMANDOS = frozenset({"ls-files", "ls-tree", "cat-file", "rev-parse",
                         "rev-list"})

# Opcoes aceitas por subcomando. Qualquer outra iniciada por "-" recusa.
# rev-parse sem --show-toplevel/--git-dir: a sombra nao e a pasta do repo.
_OPCOES = {
    "ls-files": frozenset({"-s", "--stage", "-z", "--cached", "--"}),
    "ls-tree": frozenset({"-r", "-z", "--"}),
    "cat-file": frozenset(),  # formas fixas, validadas abaixo
    "rev-parse": frozenset({"--verify", "--quiet", "--"}),
    "rev-list": frozenset({"-1", "--count", "--"}),
}

_EXTENSOES_OK = frozenset({"extensions.objectformat", "extensions.worktreeconfig"})
_LIMITE_REF = 4096
_LIMITE_PACKED = 4 * 1024 * 1024
_HEX = {"sha1": re.compile(r"^[0-9a-f]{40}$"), "sha256": re.compile(r"^[0-9a-f]{64}$")}
_REF_RE = re.compile(r"^refs/[A-Za-z0-9._/-]+$")
_NOME_RE = re.compile(r"^[A-Za-z0-9._/-]+$")

_CFG_SECAO_RE = re.compile(
    r'^\[([A-Za-z][A-Za-z0-9-]*)(?: "((?:[^"\\\n]|\\["\\])*)")?\]\s*(?:[#;].*)?$')
_CFG_CHAVE_RE = re.compile(r"^([A-Za-z][A-Za-z0-9-]*)\s*(?:=\s*(.*))?$")


class GitCruErro(RuntimeError):
    """Recusa do gate (nada foi executado) ou falha do plumbing."""


class _Repo:
    """Dados do repo, lidos sem executar git."""

    __slots__ = ("common", "fmt", "gd", "index", "wt")

    def __init__(self, gd, wt, common, index, fmt):
        self.gd, self.wt, self.common, self.index, self.fmt = gd, wt, common, index, fmt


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


# ------------------------------- leitura segura ----------------------------

def _ler_texto_seguro(caminho, limite):
    """Texto do arquivo, ou None se nao existe. GitCruErro se for symlink,
    nao for arquivo regular, passar do limite ou nao for UTF-8."""
    try:
        st = os.lstat(caminho)
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise GitCruErro(f"nao verificavel: {type(exc).__name__}") from exc
    if stat.S_ISLNK(st.st_mode) or not stat.S_ISREG(st.st_mode):
        raise GitCruErro("nao verificavel: arquivo de ref nao regular")
    if st.st_size > limite:
        raise GitCruErro("nao verificavel: arquivo de ref grande demais")
    with open(caminho, "rb") as fh:
        dados = fh.read(limite + 1)
    if len(dados) > limite:
        raise GitCruErro("nao verificavel: arquivo de ref grande demais")
    try:
        return dados.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise GitCruErro("nao verificavel: ref nao-texto") from exc


def _hex_ok(valor, fmt):
    return bool(_HEX[fmt].match(valor or ""))


def _validar_refname(nome):
    if not _REF_RE.match(nome) or ".." in nome or "//" in nome \
            or nome.endswith(("/", ".lock")) \
            or any(p.startswith(".") for p in nome.split("/")):
        raise GitCruErro(f"nao verificavel: nome de ref recusado: {nome!r}")


def _sem_symlink_no_caminho(base, nome):
    """Recusa se algum diretorio intermediario entre base e nome for symlink."""
    atual = base
    for parte in nome.split("/")[:-1]:
        atual = os.path.join(atual, parte)
        if os.path.islink(atual):
            raise GitCruErro("nao verificavel: symlink no caminho de ref")


def _packed(repo, nome):
    texto = _ler_texto_seguro(os.path.join(repo.common, "packed-refs"),
                              _LIMITE_PACKED)
    if texto is None:
        return None
    for linha in texto.split("\n"):
        if not linha or linha[0] in "#^":
            continue
        partes = linha.split(" ", 1)
        if len(partes) != 2:
            raise GitCruErro("nao verificavel: packed-refs malformado")
        sha, ref = partes[0], partes[1].strip()
        if ref == nome:
            if not _hex_ok(sha, repo.fmt):
                raise GitCruErro("nao verificavel: hash em packed-refs")
            return sha
    return None


def _ref_resolve(repo, nome, prof=0):
    """SHA da ref (HEAD ou refs/...), ou None se a ref nao existe (HEAD
    nascido sem commit). Ordem: arquivo solto > packed-refs. Symref com
    profundidade limitada."""
    if prof > 5:
        raise GitCruErro("nao verificavel: cadeia de symref longa")
    if nome == "HEAD":
        base, arq_nome = repo.gd, "HEAD"
    else:
        _validar_refname(nome)
        base, arq_nome = repo.common, nome
        _sem_symlink_no_caminho(base, arq_nome)
    solto = _ler_texto_seguro(os.path.join(base, *arq_nome.split("/")),
                              _LIMITE_REF)
    if solto is not None:
        valor = solto.strip()
        if valor.startswith("ref: "):
            alvo = valor[5:].strip()
            _validar_refname(alvo)
            return _ref_resolve(repo, alvo, prof + 1)
        if _hex_ok(valor, repo.fmt):
            return valor
        raise GitCruErro("nao verificavel: ref malformada")
    if nome == "HEAD":
        return None
    return _packed(repo, nome)


def _resolver(repo, rev):
    """Traduz um rev de consumidor em SHA explicito. Nome que nao resolve
    levanta GitCruErro (nunca devolve a sombra nem um ref falso)."""
    if not isinstance(rev, str) or not rev or rev.startswith("-"):
        raise GitCruErro(f"git_cru: rev recusado: {rev!r}")
    base = rev.removesuffix("^{commit}") or "HEAD"
    if _hex_ok(base, repo.fmt):
        return base
    if base == "HEAD":
        sha = _ref_resolve(repo, "HEAD")
    else:
        if not _NOME_RE.match(base) or ".." in base:
            raise GitCruErro(f"git_cru: rev nao suportada: {rev!r}")
        candidatos = ([base] if base.startswith("refs/") else
                      [f"refs/{base}", f"refs/tags/{base}", f"refs/heads/{base}",
                       f"refs/remotes/{base}", f"refs/remotes/{base}/HEAD"])
        sha = None
        for cand in candidatos:
            sha = _ref_resolve(repo, cand)
            if sha:
                break
    if sha is None:
        raise GitCruErro(f"git_cru: rev sem resultado: {rev!r}")
    return sha


def _traduzir(repo, args):
    """Troca revs por SHAs explicitos conforme o subcomando. Paths (depois de
    `--`, ou o que nao e rev) passam sem tocar."""
    sub, resto = args[0], list(args[1:])
    if sub == "cat-file":
        forma, alvo = resto
        if forma == "blob":
            if not _hex_ok(alvo, repo.fmt):
                raise GitCruErro("git_cru: cat-file blob exige OID")
            return [sub, forma, alvo]
        return [sub, forma, _resolver(repo, alvo)]
    if sub == "ls-files":
        return list(args)
    saida, apos_fim, ja_rev = [sub], False, False
    for a in resto:
        if apos_fim or a.startswith("-") or ja_rev and sub == "ls-tree":
            if a == "--":
                apos_fim = True
            saida.append(a)
            continue
        if sub == "rev-parse":
            saida.append(_resolver(repo, a))
        elif sub == "rev-list" and ".." in a and not a.startswith("^"):
            esq, _sep, dir_ = a.partition("..")
            if "." in dir_[:1]:
                raise GitCruErro("git_cru: range de tres pontos recusado")
            saida.append("^" + _resolver(repo, esq or "HEAD"))
            saida.append(_resolver(repo, dir_ or "HEAD"))
        elif sub in ("rev-list", "ls-tree"):
            saida.append(_resolver(repo, a))
            ja_rev = sub == "ls-tree"
        else:
            saida.append(a)
    return saida


def _formato_e_extensoes(common):
    """'sha1' ou 'sha256' do repo. Le so o texto de `config` do commondir.
    Extensao fora da allowlist, reftable/ ou formato desconhecido levantam
    GitCruErro (nao verificavel)."""
    if os.path.isdir(os.path.join(common, "reftable")):
        raise GitCruErro("nao verificavel: refs em reftable")
    texto = _ler_texto_seguro(os.path.join(common, "config"), 1024 * 1024) or ""
    fmt, versao, vistos = "sha1", "0", set()
    for nome, valor in _nomes_chaves_config(texto):
        if nome.startswith("extensions."):
            if nome not in _EXTENSOES_OK:
                raise GitCruErro(f"nao verificavel: extensao {nome}")
            if nome in vistos:
                raise GitCruErro(f"nao verificavel: {nome} repetida")
            vistos.add(nome)
            if nome == "extensions.objectformat":
                fmt = valor.strip().lower()
        elif nome == "core.repositoryformatversion":
            versao = valor.strip()
    if fmt not in _HEX:
        raise GitCruErro("nao verificavel: objectformat desconhecido")
    if fmt == "sha256" and versao != "1":
        raise GitCruErro("nao verificavel: sha256 exige repositoryformatversion 1")
    if versao not in ("0", "1"):
        raise GitCruErro("nao verificavel: repositoryformatversion")
    return fmt


def _nomes_chaves_config(texto):
    """[(nome 'secao.sub.chave', valor)] de um arquivo de config. GitCruErro
    se a forma nao for a simples e conhecida (falha fechada)."""
    pares, secao = [], None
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
        nome = sec + ("" if sub is None else "." + sub) + "." + m.group(1).lower()
        pares.append((nome, (m.group(2) or "").strip().strip('"')))
    return pares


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


def _repo(cwd):
    """(gitdir, worktree, index_file, commondir, fmt). GitCruErro fora de repo
    ou nao verificavel. Le so texto."""
    base = os.path.abspath(cwd or os.getcwd())
    achado = _achar_repo(base)
    if achado is None:
        raise GitCruErro("nao e repositorio git (sem .git no diretorio nem acima)")
    gd, wt = achado
    gd_real = os.path.realpath(gd)
    common = gd_real
    cd = os.path.join(gd_real, "commondir")
    if os.path.isfile(cd):
        rel = _ler_texto_seguro(cd, 4096).strip()
        common = os.path.realpath(rel if os.path.isabs(rel)
                                  else os.path.join(gd_real, rel))
    fmt = _formato_e_extensoes(common)
    index = os.path.join(gd_real, "index")
    alvo = os.environ.get("GIT_INDEX_FILE", "")
    if alvo:
        alvo_real = os.path.realpath(alvo if os.path.isabs(alvo)
                                     else os.path.join(wt, alvo))
        if os.path.commonpath([alvo_real, gd_real]) == gd_real:
            index = alvo_real
    return gd_real, wt, index, common, fmt


def _ler_shallow(repo):
    """Conteudo de `shallow` (limite de clone raso) validado, ou None. O git le
    esse arquivo do GIT_DIR, entao a sombra recebe uma copia validada. Grafts
    (info/grafts) mudam a historia e nao sao suportados: nao verificavel."""
    if os.path.lexists(os.path.join(repo.common, "info", "grafts")):
        raise GitCruErro("nao verificavel: info/grafts (historia reescrita)")
    texto = _ler_texto_seguro(os.path.join(repo.common, "shallow"), _LIMITE_PACKED)
    if texto is None:
        return None
    linhas = [ln for ln in texto.split("\n") if ln]
    if not all(_hex_ok(ln, repo.fmt) for ln in linhas):
        raise GitCruErro("nao verificavel: linha de shallow malformada")
    return "".join(ln + "\n" for ln in linhas)


@contextlib.contextmanager
def _sombra(fmt, shallow=None):
    """Pasta-sombra: GIT_DIR temporario com config minimo escrito por nos."""
    pasta = tempfile.mkdtemp(prefix="git-sombra-")
    try:
        os.chmod(pasta, 0o700)
        os.mkdir(os.path.join(pasta, "objects"))
        os.mkdir(os.path.join(pasta, "refs"))
        with open(os.path.join(pasta, "HEAD"), "w", encoding="ascii") as fh:
            fh.write("ref: refs/heads/sombra\n")
        if shallow is not None:
            with open(os.path.join(pasta, "shallow"), "w", encoding="ascii") as fh:
                fh.write(shallow)
        if fmt == "sha256":
            cfg = ("[core]\n\trepositoryformatversion = 1\n\tbare = true\n"
                   "[extensions]\n\tobjectformat = sha256\n")
        else:
            cfg = "[core]\n\trepositoryformatversion = 0\n\tbare = true\n"
        with open(os.path.join(pasta, "config"), "w", encoding="ascii") as fh:
            fh.write(cfg)
        yield pasta
    finally:
        shutil.rmtree(pasta, ignore_errors=True)


def _ambiente(sombra, repo, index):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update({
        "GIT_DIR": sombra,
        "GIT_OBJECT_DIRECTORY": os.path.join(repo.common, "objects"),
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
    gd, wt, index, common, fmt = _repo(cwd)
    repo = _Repo(gd, wt, common, index, fmt)
    traduzidos = _traduzir(repo, list(args))
    shallow = _ler_shallow(repo)
    with _sombra(fmt, shallow) as sombra:
        argv = ["git", *_flags_neutras(), *traduzidos]
        try:
            r = subprocess.run(argv, cwd=sombra, env=_ambiente(sombra, repo, index),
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
    _modo, oid = idx[rel]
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
        return _repo(cwd)[3]
    except GitCruErro:
        return None


def _info_commit(cwd, rev):
    """(pais, codificacao, corpo_bytes, linha_committer) de um commit, lido pelo
    `cat-file commit` (objeto cru, sem reescrita de encoding)."""
    repo = _repo_obj(cwd)
    sha = _resolver(repo, rev)
    raw = git_cru(["cat-file", "commit", sha], cwd=cwd)
    cabecalho, _sep, corpo = raw.partition(b"\n\n")
    pais, enc, committer = [], None, b""
    for linha in cabecalho.split(b"\n"):
        if linha.startswith(b"parent "):
            pais.append(linha[7:].decode("ascii", "replace"))
        elif linha.startswith(b"encoding "):
            enc = linha[9:].decode("ascii", "replace")
        elif linha.startswith(b"committer "):
            committer = linha
    # Commit na borda de clone raso: os pais nao existem localmente (o git
    # trata a borda como raiz; a sombra precisa do mesmo tratamento).
    if sha in (_ler_shallow(repo) or "").split():
        pais = []
    return pais, enc, corpo, committer


def _repo_obj(cwd):
    gd, wt, index, common, fmt = _repo(cwd)
    return _Repo(gd, wt, common, index, fmt)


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
