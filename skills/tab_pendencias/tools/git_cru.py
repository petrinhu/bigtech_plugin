"""Porta unica de git do tab_pendencias (SEC-CF1, plumbing em pasta-sombra).

O repo auditado e dado nao confiavel. O git nunca abre o diretorio `.git` do
repo como GIT_DIR. Para cada chamada:

1. Cria uma pasta-sombra temporaria (modo 700 em POSIX) com um `config`
   minimo escrito por nos e um `objects/` vazio. Ela e apagada no finally.
2. Aponta o git para os DADOS do repo so por variaveis oficiais:
   GIT_OBJECT_DIRECTORY (objects do commondir, confinado: repo com
   objects/info/alternates ou http-alternates e "nao verificavel", sem abrir o
   arquivo; objects/ so pode ter arquivo regular e pasta real; ver
   _loja_confinada), GIT_INDEX_FILE (COPIA validada do indice, feita na
   pasta-sombra com O_NOFOLLOW e fstat no descritor: regular, nlink == 1,
   dono do commondir, teto de tamanho; ver _copia_indice). Sem GIT_WORK_TREE.

Premissa de ameaca (declarada, fora do modelo): o atacante controla o CONTEUDO
do repositorio (arquivos, links, hard links, FIFOs), nao um processo vivo na
maquina da vitima. Uma troca de arquivo entre a validacao da loja de objetos
(_loja_confinada) e a execucao do git NAO e coberta; o indice e coberto pela
copia validada. Limite conhecido e registrado no relatorio da SEC-CF1.
   Decisao CISO 02/12 (opcao C ampliada, SEC-CF1): alternates e a loja e o
   indice fora do repo viram "nao verificavel" em vez de serem lidos.
   O arquivo `shallow` (clone raso) e copiado, validado, para a sombra.
3. HEAD e refs sao resolvidos em Python (texto, limite de tamanho, sem
   symlink, formato de hash validado). O git recebe so SHAs explicitos.
4. Config local do repo: o git NAO a le. Python le so `extensions.*` e
   `core.repositoryformatversion` para definir o formato do hash. Extensao
   desconhecida (ex.: refstorage=reftable) = "nao verificavel".

Confinamento (achado 1): o gitdir e o commondir reais ficam dentro da raiz do
repo; fora disso, so se forem um worktree ligado cujo back-link
(`commondir/worktrees/<id>/gitdir`) aponta de volta para este `.git` (e, em
POSIX, do mesmo dono). Qualquer outra coisa e "nao verificavel".

Leitura confinada (achado 4): cada componente do caminho e aberto com
openat(dir_fd) + O_NOFOLLOW em POSIX; no Windows, lstat por componente mais a
conferencia do caminho real (junction). Arquivo nao regular ou acima do teto
recusa. A saida do git tem teto e o processo e morto ao estourar.

Fail-open: SemRepositorio (nenhum .git acima) e o unico caso em que o gate
libera. Qualquer outra recusa e GitCruErro com motivo.

Subcomandos permitidos (plumbing): ls-files, ls-tree, cat-file, rev-parse,
rev-list. Cada um com allowlist de opcoes; o resto levanta GitCruErro.
Ambiente limpo: nenhum GIT_* herdado. Config global e de sistema desligadas.
Ver a secao SECURITY do git(1): rodar git dentro de um .git nao confiavel nao e seguro.

Nunca le a pasta de trabalho pelo git. A unica leitura do disco fora do git
e o hash de um arquivo do TODO.md em `arquivo_sujo`, confinada como as refs.

Fontes: git-scm gitrepository-layout (commondir relativo ao gitdir;
worktrees/<id>/gitdir); docs do Python os (O_NOFOLLOW, dir_fd, supports_dir_fd);
openat2(2) RESOLVE_BENEATH (Linux 5.6+), que nao usamos por ser so Linux.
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
import threading
from dataclasses import dataclass
from typing import TYPE_CHECKING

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

# relativeworktrees: git 2.48+ grava isto quando worktree.useRelativePaths=true.
# So muda o formato do back-link/commondir, que _repo ja confina.
_EXTENSOES_OK = frozenset({"extensions.objectformat", "extensions.worktreeconfig",
                           "extensions.relativeworktrees"})
_LIMITE_REF = 4096
_LIMITE_PACKED = 4 * 1024 * 1024
_LIMITE_GITFILE = 4096
_LIMITE_CONFIG = 1024 * 1024
_LIMITE_ARQUIVO = 16 * 1024 * 1024   # TODO.md lido para o hash em arquivo_sujo
_LIMITE_SAIDA = 32 * 1024 * 1024     # stdout do git (ls-files de repo grande)
_LIMITE_ERRO = 64 * 1024             # stderr do git (so motivo de recusa)
_LIMITE_ENTRADAS_OBJETOS = 1_000_000  # teto da varredura de objects/ (~1000x os repos medidos)
_LIMITE_INDICE = 64 * 1024 * 1024    # index copiado para a sombra (acima disso recusa)
_LIMITE_ENTRADAS_INDICE = 10_000_000  # teto de entradas no parse do index (SEC-ES1)
_LIMITE_NOME_INDICE = 4096           # teto do nome de uma entrada do index (SEC-ES1)
_PROFUNDIDADE_OBJETOS = 3            # objects/<xx>/ e objects/pack|info/ bastam; mais fundo recusa
_ATRIB_REPARSE = 0x400               # FILE_ATTRIBUTE_REPARSE_POINT (junction, link no Windows)
_ALTERNATES_ARQUIVOS = (("objects", "info", "alternates"),
                        ("objects", "info", "http-alternates"))
_HEX = {"sha1": re.compile(r"^[0-9a-f]{40}$"), "sha256": re.compile(r"^[0-9a-f]{64}$")}
_REF_RE = re.compile(r"^refs/[A-Za-z0-9._/-]+$")
_NOME_RE = re.compile(r"^[A-Za-z0-9._/-]+$")

_CFG_SECAO_RE = re.compile(
    r'^\[([A-Za-z][A-Za-z0-9-]*)(?: "((?:[^"\\\n]|\\["\\])*)")?\]\s*(?:[#;].*)?$')
_CFG_CHAVE_RE = re.compile(r"^([A-Za-z][A-Za-z0-9-]*)\s*(?:=\s*(.*))?$")

_O_DIR = getattr(os, "O_DIRECTORY", 0)
_O_NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)
_O_NONBLOCK = getattr(os, "O_NONBLOCK", 0)
_O_BINARIO = getattr(os, "O_BINARY", 0)
# openat por componente so onde o SO oferece (POSIX). Windows: fallback lstat.
_USA_OPENAT = bool(_O_NOFOLLOW and _O_DIR and os.open in os.supports_dir_fd)


class GitCruErro(RuntimeError):
    """Recusa do gate (nada foi executado) ou falha do plumbing."""


class SemRepositorio(GitCruErro):
    """Nenhum `.git` no diretorio nem acima. O unico caso em que o gate libera."""


class RevSemResultado(GitCruErro):
    """O nome existe na forma, mas nao resolve neste repo (ou nao e um nome
    aceito). Diferente de recusa do gate: o repo e verificavel, so o rev nao."""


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


# ------------------------------- leitura confinada -------------------------

def _dentro(caminho, raiz):
    """True se caminho esta dentro de raiz (ambos ja resolvidos). Sem ValueError
    entre unidades (Windows)."""
    a = os.path.normcase(os.path.abspath(caminho))
    r = os.path.normcase(os.path.abspath(raiz))
    try:
        return os.path.commonpath([a, r]) == r
    except ValueError:
        return False


def _mesmo(a, b):
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def _ler_fd(fd, limite):
    pedacos, total = [], 0
    while True:
        bloco = os.read(fd, min(65536, limite + 1 - total))
        if not bloco:
            break
        total += len(bloco)
        pedacos.append(bloco)
        if total > limite:
            raise GitCruErro("nao verificavel: arquivo grande demais")
    return b"".join(pedacos)


def _ler_openat(base, partes, limite):
    """POSIX: cada componente aberto contra o dir_fd anterior, com O_NOFOLLOW.
    Um symlink em QUALQUER componente falha (ELOOP/ENOTDIR), nao so no final."""
    try:
        fd = os.open(base, os.O_RDONLY | _O_DIR | _O_NOFOLLOW)
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise GitCruErro(f"nao verificavel: raiz {type(exc).__name__}") from exc
    try:
        for parte in partes[:-1]:
            try:
                nfd = os.open(parte, os.O_RDONLY | _O_DIR | _O_NOFOLLOW, dir_fd=fd)
            except FileNotFoundError:
                return None
            except OSError as exc:
                raise GitCruErro("nao verificavel: componente e symlink ou nao e pasta") \
                    from exc
            os.close(fd)
            fd = nfd
        try:
            ffd = os.open(partes[-1], os.O_RDONLY | _O_NOFOLLOW | _O_NONBLOCK
                          | _O_BINARIO, dir_fd=fd)
        except FileNotFoundError:
            return None
        except OSError as exc:
            raise GitCruErro("nao verificavel: arquivo e symlink ou nao abre") from exc
        try:
            st = os.fstat(ffd)
            if not stat.S_ISREG(st.st_mode):
                raise GitCruErro("nao verificavel: nao e arquivo regular")
            if st.st_size > limite:
                raise GitCruErro("nao verificavel: arquivo grande demais")
            return _ler_fd(ffd, limite)
        finally:
            os.close(ffd)
    finally:
        os.close(fd)


def _ler_por_componente(base, partes, limite):
    """Sem dir_fd (Windows): lstat por componente e conferencia do caminho real
    (junction e symlink resolvidos por realpath). Mais fraco que openat: o
    intervalo entre lstat e open e TOCTOU, declarado no relatorio."""
    raiz = os.path.realpath(base)
    atual = raiz
    for parte in partes[:-1]:
        atual = os.path.join(atual, parte)
        try:
            st = os.lstat(atual)
        except FileNotFoundError:
            return None
        except OSError as exc:
            raise GitCruErro(f"nao verificavel: {type(exc).__name__}") from exc
        if stat.S_ISLNK(st.st_mode) or not stat.S_ISDIR(st.st_mode) \
                or not _dentro(os.path.realpath(atual), raiz):
            raise GitCruErro("nao verificavel: componente nao e pasta real")
    caminho = os.path.join(atual, partes[-1])
    try:
        st = os.lstat(caminho)
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise GitCruErro(f"nao verificavel: {type(exc).__name__}") from exc
    if stat.S_ISLNK(st.st_mode) or not stat.S_ISREG(st.st_mode) \
            or not _dentro(os.path.realpath(caminho), raiz):
        raise GitCruErro("nao verificavel: arquivo nao regular ou fora da raiz")
    if st.st_size > limite:
        raise GitCruErro("nao verificavel: arquivo grande demais")
    fd = os.open(caminho, os.O_RDONLY | _O_BINARIO)
    try:
        return _ler_fd(fd, limite)
    finally:
        os.close(fd)


def _ler_confinado(base, partes, limite):
    """Bytes de base/partes..., ou None se nao existe. `base` deve ser caminho
    real. GitCruErro se algum componente for symlink, o arquivo nao for regular
    ou passar do teto."""
    if not partes or any(p in ("", ".", "..") for p in partes):
        raise GitCruErro("nao verificavel: caminho interno invalido")
    if _USA_OPENAT:
        return _ler_openat(base, partes, limite)
    return _ler_por_componente(base, partes, limite)


def _ler_texto(base, partes, limite):
    dados = _ler_confinado(base, partes, limite)
    if dados is None:
        return None
    try:
        return dados.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise GitCruErro("nao verificavel: arquivo nao-texto") from exc


def _hex_ok(valor, fmt):
    return bool(_HEX[fmt].match(valor or ""))


def _validar_refname(nome):
    if not _REF_RE.match(nome) or ".." in nome or "//" in nome \
            or nome.endswith(("/", ".lock")) \
            or any(p.startswith(".") for p in nome.split("/")):
        raise GitCruErro(f"nao verificavel: nome de ref recusado: {nome!r}")


def _packed(repo, nome):
    texto = _ler_texto(repo.common, ["packed-refs"], _LIMITE_PACKED)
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
        base, partes = repo.gd, ["HEAD"]
    else:
        _validar_refname(nome)
        base, partes = repo.common, nome.split("/")
    solto = _ler_texto(base, partes, _LIMITE_REF)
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
            raise RevSemResultado(f"git_cru: rev nao suportada: {rev!r}")
        candidatos = ([base] if base.startswith("refs/") else
                      [f"refs/{base}", f"refs/tags/{base}", f"refs/heads/{base}",
                       f"refs/remotes/{base}", f"refs/remotes/{base}/HEAD"])
        sha = None
        for cand in candidatos:
            sha = _ref_resolve(repo, cand)
            if sha:
                break
    if sha is None:
        raise RevSemResultado(f"git_cru: rev sem resultado: {rev!r}")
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
    if os.path.lexists(os.path.join(common, "reftable")):
        raise GitCruErro("nao verificavel: refs em reftable (formato que o gate nao le)")
    texto = _ler_texto(common, ["config"], _LIMITE_CONFIG) or ""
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


_PREFIXO_GITFILE = "gitdir: "


def _parse_gitfile(texto, pasta):
    """Caminho do gitdir de um arquivo `.git`, como o git le (read_gitfile_gently):
    prefixo "gitdir: " exato, uma linha (so \\r e \\n do fim saem), sem NUL, caminho
    nao vazio; relativo resolve contra a pasta do `.git`. Qualquer outra forma e
    "nao verificavel": o parser nunca e mais frouxo que o do git (SEC-ES1, 9.2)."""
    if not texto.startswith(_PREFIXO_GITFILE):
        raise GitCruErro("nao verificavel: arquivo .git invalido (sem 'gitdir: ')")
    bruto = texto[len(_PREFIXO_GITFILE):].rstrip("\r\n")
    if "\n" in bruto or "\r" in bruto or "\x00" in bruto:
        raise GitCruErro("nao verificavel: arquivo .git invalido (mais de uma linha ou NUL)")
    if not bruto:
        raise GitCruErro("nao verificavel: arquivo .git invalido (caminho vazio)")
    return bruto if os.path.isabs(bruto) else os.path.normpath(os.path.join(pasta, bruto))


def _achar_repo(start):
    """(gitdir_bruto, worktree, ponto_de_entrada) do repo que contem start, SEM executar
    git. A descoberta passa pela porta (SEC-ES1, decisao 9): em cada ancestral, a raiz
    worktree confinada diz o tipo de `.git` (tipo, sem seguir) e, se for arquivo, le o
    gitfile (ler, teto). Link, especial e recusa viram "nao verificavel", nunca
    SemRepositorio. None se nao ha `.git` nenhum acima."""
    import es_confinada as es
    d = os.path.abspath(start)
    while True:
        cand = os.path.join(d, ".git")
        texto = None
        try:
            with es.raiz_de_repo(d, "worktree") as w:
                tipo = es.tipo(w, ".git")
                if tipo == "pasta":
                    return cand, d, cand
                if tipo == "arquivo":
                    texto = es.ler_texto(w, ".git", teto=_LIMITE_GITFILE)
                    if texto is None:
                        raise GitCruErro("nao verificavel: .git sumiu durante a leitura")
                elif tipo == "link":
                    raise GitCruErro("nao verificavel: .git e link")
                elif tipo != "ausente":
                    raise GitCruErro("nao verificavel: .git nao e pasta nem arquivo")
        except FileNotFoundError:
            pass                 # pasta inexistente: sem .git aqui, sobe (como o lstat de antes)
        except es.Recusa as exc:
            raise GitCruErro(f"nao verificavel: .git ({exc.motivo})") from exc
        if texto is not None:
            return _parse_gitfile(texto, d), d, cand
        pai = os.path.dirname(d)
        if pai == d:
            return None
        d = pai


def _mesmo_dono(caminho):
    """POSIX: dono do caminho == usuario atual. Windows sem st_uid: a
    contencao por caminho ja foi exigida antes (ver _repo)."""
    if not hasattr(os, "getuid"):
        return True
    return os.stat(caminho).st_uid == os.getuid()


def _eh_worktree_ligado(gd, common, ponto):
    """gd = <common>/worktrees/<id>, back-link <gd>/gitdir aponta para este
    `.git`, e (POSIX) dono do usuario. Modelo do git para worktrees."""
    pai = os.path.dirname(gd)
    if os.path.basename(pai) != "worktrees" or not _mesmo(os.path.dirname(pai), common):
        return False
    back = _ler_texto(gd, ["gitdir"], _LIMITE_REF)
    if back is None:
        return False
    back = back.strip()
    alvo = os.path.realpath(back if os.path.isabs(back) else os.path.join(gd, back))
    if not _mesmo(alvo, os.path.realpath(ponto)):
        return False
    return _mesmo_dono(gd) and _mesmo_dono(common)


def _eh_submodulo(gd, common, wt):
    """gd = <super>/.git/modules/<nome> (aninhados: /modules/ repetido). O
    core.worktree do proprio gitdir tem de resolver para a raiz atual (o git
    grava relativo ao gitdir), e o .git do superprojeto e o do usuario (POSIX).
    Sem commondir: o submodulo nao tem worktrees."""
    if not _mesmo(common, gd) or os.path.basename(os.path.dirname(gd)) != "modules":
        return False
    atual = gd
    while os.path.basename(atual) != ".git":
        if os.path.basename(os.path.dirname(atual)) != "modules":
            return False
        atual = os.path.dirname(os.path.dirname(atual))
    cfg = _ler_texto(gd, ["config"], _LIMITE_CONFIG)
    if cfg is None:
        return False
    valores = [v for n, v in _nomes_chaves_config(cfg) if n == "core.worktree"]
    if len(valores) != 1:
        return False
    cw = valores[0].strip()
    alvo = os.path.realpath(cw if os.path.isabs(cw) else os.path.join(gd, cw))
    if not _mesmo(alvo, wt):
        return False
    return _mesmo_dono(gd) and _mesmo_dono(atual)


def _reparse(st):
    """Ponto de reparse do Windows (junction ou link). Em POSIX nunca e True."""
    return bool(getattr(st, "st_file_attributes", 0) & _ATRIB_REPARSE)


def _varre_objetos(caminho, profundidade, conta):
    """Cada entrada de `caminho` tem de ser arquivo regular ou pasta real, por
    lstat (nada e seguido nem aberto). Symlink, FIFO, socket, dispositivo e
    ponto de reparse recusam. Regra por TIPO, nao por nome: o layout do git
    cresce (commit-graph, multi-pack-index, .rev, .bitmap, .mtimes)."""
    try:
        it = os.scandir(caminho)
    except OSError as exc:
        raise GitCruErro(f"nao verificavel: objects/ ilegivel ({type(exc).__name__})") from exc
    with it:
        for entrada in it:
            conta[0] += 1
            if conta[0] > _LIMITE_ENTRADAS_OBJETOS:
                raise GitCruErro("nao verificavel: objects/ grande demais")
            try:
                st = entrada.stat(follow_symlinks=False)
            except OSError as exc:
                raise GitCruErro(f"nao verificavel: objects/ ({type(exc).__name__})") from exc
            if _reparse(st):
                raise GitCruErro("nao verificavel: objects/ tem ponto de reparse")
            if stat.S_ISDIR(st.st_mode):
                if profundidade >= _PROFUNDIDADE_OBJETOS:
                    raise GitCruErro("nao verificavel: objects/ mais fundo que o previsto")
                _varre_objetos(entrada.path, profundidade + 1, conta)
            elif not stat.S_ISREG(st.st_mode):
                raise GitCruErro("nao verificavel: objects/ tem entrada que nao e arquivo nem pasta")


def _loja_confinada(common):
    """Opcao C ampliada (decisao CISO 02/12, SEC-CF1). A loja de objetos tem de
    ficar dentro do proprio commondir:
    - objects/ tem de ser pasta real (lstat);
    - objects/info/alternates e http-alternates recusam POR EXISTENCIA
      (lexists): o arquivo nao e aberto, entao um FIFO nao trava o git;
    - cada entrada de objects/ tem de ser arquivo regular ou pasta real.
    Recusa = GitCruErro "nao verificavel"; o conserto esta na mensagem."""
    obj = os.path.join(common, "objects")
    try:
        st = os.lstat(obj)
    except OSError as exc:
        raise GitCruErro(f"nao verificavel: objects/ ausente ou ilegivel ({type(exc).__name__})") from exc
    if stat.S_ISLNK(st.st_mode) or not stat.S_ISDIR(st.st_mode) or _reparse(st):
        raise GitCruErro("nao verificavel: objects/ nao e pasta real")
    for partes in _ALTERNATES_ARQUIVOS:
        if os.path.lexists(os.path.join(common, *partes)):
            raise GitCruErro("nao verificavel: objetos fora do repo (objects/info/alternates "
                             "ou http-alternates); rode `git repack -a -d` e remova o arquivo")
    _varre_objetos(obj, 0, [0])


def _indice_confinado(caminho):
    """Index escolhido (gitdir/index ou GIT_INDEX_FILE), pelo caminho BRUTO: lstat,
    nunca so realpath. Ausente pode (repo sem index). Link, ponto de reparse ou
    nao-arquivo regular recusa."""
    try:
        st = os.lstat(caminho)
    except FileNotFoundError:
        return
    except OSError as exc:
        raise GitCruErro(f"nao verificavel: indice ilegivel ({type(exc).__name__})") from exc
    if stat.S_ISLNK(st.st_mode) or not stat.S_ISREG(st.st_mode) or _reparse(st):
        raise GitCruErro("nao verificavel: indice nao e arquivo regular (link ou especial)")


def _dono_do_commondir(common):
    """uid do dono do commondir (POSIX); None no Windows, sem st_uid."""
    if not hasattr(os, "getuid"):
        return None
    return os.stat(common).st_uid


def _erro_indice(motivo):
    return GitCruErro(f"nao verificavel: indice {motivo}")


def _erro_split(hexa, motivo):
    """Recusa do split index: sempre com o desligamento sugerido (SEC-ES1, 8.3)."""
    return GitCruErro(f"nao verificavel: split index: sharedindex.{hexa} {motivo}; "
                      "para desligar: git update-index --no-split-index")


def _erro_skip_hash():
    """Split index + index.skipHash (CISO onda 1, F3.1): o git nao le o indice.
    Texto sem acento de proposito (mensagens do git_cru sao ASCII, F3.7)."""
    return GitCruErro(
        "nao verificavel: split index com index.skipHash: o git nao le este indice; "
        "desligue um dos dois (`git config index.skipHash false` ou "
        "`git update-index --no-split-index`) e refaca o indice "
        "(`git read-tree HEAD` e `git add`).")


def _erro_link(motivo):
    return GitCruErro(f"nao verificavel: split index: extensao link {motivo}; "
                      "para desligar: git update-index --no-split-index")


def _ler_validado(caminho, common, limite, erro):
    """Bytes de um index ou sharedindex, validados: lstat antes (link, ponto de
    reparse e nao-regular recusam: e o que vale no Windows, onde O_NOFOLLOW e 0);
    depois open com O_NOFOLLOW e O_NONBLOCK, e fstat NO PROPRIO DESCRITOR
    (regular, nlink == 1, dono do commondir, teto). Os bytes lidos desse
    descritor sao os usados, sem janela. None se o arquivo nao existe."""
    try:
        st = os.lstat(caminho)
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise erro(f"ilegivel ({type(exc).__name__})") from exc
    if stat.S_ISLNK(st.st_mode) or _reparse(st) or not stat.S_ISREG(st.st_mode):
        raise erro("nao e arquivo regular (link ou especial)")
    flags = os.O_RDONLY | _O_BINARIO | _O_NOFOLLOW | _O_NONBLOCK
    try:
        fd = os.open(caminho, flags)
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise erro(f"ilegivel ({type(exc).__name__})") from exc
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise erro("nao e arquivo regular (link ou especial)")
        if st.st_nlink != 1:
            raise erro("tem hard link (nlink != 1)")
        dono = _dono_do_commondir(common)
        if dono is not None and st.st_uid != dono:
            raise erro("e de outro dono")
        if st.st_size > limite:
            raise erro("grande demais")
        return _ler_fd(fd, limite)
    finally:
        os.close(fd)


def _tam_hash(fmt):
    return 32 if fmt == "sha256" else 20


def _pula_entrada(dados, pos, fim, versao, h, prev_len):
    """Uma entrada do index (formato git: v2/v3 com padding ate multiplo de 8;
    v4 com prefixo comprimido). So o TAMANHO do nome anterior e guardado: o
    nome em si nao e reconstruido (cada entrada e O(1), sem copia quadratica).
    Devolve (posicao seguinte, tamanho do nome desta entrada)."""
    base = 40 + h + 2                       # metadados (40) + oid + flags (2)
    if pos + base > fim:
        raise _erro_indice("truncado (entrada)")
    flags = int.from_bytes(dados[pos + 40 + h:pos + base], "big")
    tam_fixo = base
    if versao >= 3 and flags & 0x4000:     # extended flags (2 bytes)
        tam_fixo += 2
        if pos + tam_fixo > fim:
            raise _erro_indice("truncado (entrada)")
    ini = pos + tam_fixo
    if versao == 4:
        tirar, ini = _varint(dados, ini, fim)
        if tirar > prev_len:
            raise _erro_indice("prefixo comprimido invalido")
        fim_nome = dados.find(b"\0", ini, fim)
        if fim_nome < 0 or fim_nome - ini > _LIMITE_NOME_INDICE:
            raise _erro_indice("nome de entrada invalido")
        nlen = prev_len - tirar + (fim_nome - ini)
        if nlen > _LIMITE_NOME_INDICE:
            raise _erro_indice("nome de entrada invalido (nome completo acima do teto)")
        return fim_nome + 1, nlen
    nlen = flags & 0x0FFF
    if nlen == 0x0FFF:
        fim_nome = dados.find(b"\0", ini, fim)
        if fim_nome < 0 or fim_nome - ini > _LIMITE_NOME_INDICE:
            raise _erro_indice("nome de entrada invalido")
        nlen = fim_nome - ini
    else:
        fim_nome = ini + nlen
        if fim_nome >= fim or dados[fim_nome] != 0:
            raise _erro_indice("nome de entrada invalido")
    if nlen > _LIMITE_NOME_INDICE:
        raise _erro_indice("nome de entrada invalido")
    novo = pos + ((tam_fixo + nlen + 8) & ~7)
    if novo > fim:
        raise _erro_indice("truncado (entrada)")
    return novo, nlen


def _varint(dados, pos, fim):
    """Inteiro de tamanho variavel do index v4 (mesmo codigo do git)."""
    if pos >= fim:
        raise _erro_indice("truncado (varint)")
    c = dados[pos]
    pos += 1
    val = c & 127
    while c & 128:
        if pos >= fim or val > (1 << 40):
            raise _erro_indice("varint invalido")
        val += 1
        c = dados[pos]
        pos += 1
        val = (val << 7) + (c & 127)
    return val, pos


def _analisa_indice(dados, fmt):
    """Le o index so o bastante para achar a extensao `link` (SEC-ES1, decisao
    D3(1)). Devolve o hex do sharedindex, ou None (sem split, ou link de hash
    zero). Qualquer desvio do formato e GitCruErro, nunca excecao crua.
    Checksum: conferido quando o trailer nao e zero. Trailer zero e o que
    index.skipHash (e feature.manyFiles) grava; nao e corrupcao.
    Nao executa nada: so leitura de bytes."""
    h = _tam_hash(fmt)
    if len(dados) < 12 + h or dados[:4] != b"DIRC":
        raise _erro_indice("com cabecalho invalido")
    versao = int.from_bytes(dados[4:8], "big")
    n = int.from_bytes(dados[8:12], "big")
    if versao not in (2, 3, 4):
        raise _erro_indice(f"com versao nao suportada ({versao})")
    if n > _LIMITE_ENTRADAS_INDICE:
        raise _erro_indice("com entradas demais")
    fim = len(dados) - h
    trailer = dados[fim:]
    if trailer != b"\0" * h and hashlib.new(fmt, dados[:fim]).digest() != trailer:
        raise _erro_indice("com checksum divergente")
    try:
        pos, prev_len = 12, 0
        for _ in range(n):
            pos, prev_len = _pula_entrada(dados, pos, fim, versao, h, prev_len)
        link = None
        while pos < fim:
            if fim - pos < 8:
                raise _erro_indice("com extensao truncada")
            sig = dados[pos:pos + 4]
            tam = int.from_bytes(dados[pos + 4:pos + 8], "big")
            if tam > _LIMITE_INDICE:
                raise _erro_indice("com extensao grande demais")
            ini = pos + 8
            if ini + tam > fim:
                raise _erro_indice("com extensao truncada")
            if sig == b"link":
                # Hash base (h bytes) seguido dos bitmaps de delecao e de
                # substituicao: o tamanho passa de h de proposito. Menor que h = truncada.
                if link is not None or tam < h:
                    raise _erro_link("truncada ou repetida")
                link = dados[ini:ini + h]
            pos = ini + tam
        if pos != fim:
            raise _erro_indice("com bytes sobrando")
    except (IndexError, ValueError) as exc:
        raise _erro_indice("invalido (formato)") from exc
    if link is None:
        return None
    if link == b"\0" * h:
        # Medido: com index.skipHash + split, o git grava hash zero e o proprio
        # `ls-files` lista entradas `./`. Recusa explicita, nunca lista isso.
        raise _erro_skip_hash()
    return link.hex()


def _escreve_na_sombra(pasta, nome, dados):
    """Unico ponto de escrita na sombra para index e sharedindex (CISO F3.8: um
    escritor so, criacao exclusiva "xb")."""
    with open(os.path.join(pasta, nome), "xb") as fh:
        fh.write(dados)
    return os.path.join(pasta, nome)


def _copia_compartilhado(pasta_origem, common, pasta_destino, hexa, fmt):
    """Copia o sharedindex.<hex> para a sombra, ao lado da copia do index (e onde
    o git procura, medido). O nome vem do index e so e aceito com hex do tamanho
    do hash; o conteudo tem de hashar para o proprio nome."""
    nome = "sharedindex." + hexa
    def erro(motivo):
        return _erro_split(hexa, motivo)
    if not _hex_ok(hexa, fmt):
        raise erro("nome invalido")
    dados = _ler_validado(os.path.join(pasta_origem, nome), common, _LIMITE_INDICE, erro)
    if dados is None:
        raise erro("ausente")
    h = _tam_hash(fmt)
    fim = len(dados) - h
    if fim <= 0 or dados[fim:] != bytes.fromhex(hexa) \
            or hashlib.new(fmt, dados[:fim]).digest() != dados[fim:]:
        raise erro("invalido (hash divergente)")
    _escreve_na_sombra(pasta_destino, nome, dados)


def _copia_indice(caminho, common, pasta, fmt):
    """Copia validada do index para a pasta-sombra (privada, modo 700). Ver
    _ler_validado: os bytes validados do descritor viram a copia que o git le.
    Com split index (extensao link de hash nao zero), o sharedindex vai junto,
    validado da mesma forma. Ausente: devolve o caminho da copia, sem arquivo
    (repo sem index, como antes). Qualquer falha e recusa, nunca fail-open."""
    destino = os.path.join(pasta, "index")
    dados = _ler_validado(caminho, common, _LIMITE_INDICE, _erro_indice)
    if dados is None:
        return destino
    hexa = _analisa_indice(dados, fmt)
    _escreve_na_sombra(pasta, "index", dados)
    if hexa is not None:
        _copia_compartilhado(os.path.dirname(caminho), common, pasta, hexa, fmt)
    return destino


def _repo(cwd):
    """(gitdir, worktree, index_file, commondir, fmt). SemRepositorio se nao
    ha `.git`; GitCruErro se ha mas nao se verifica. Le so texto, confinado."""
    base = os.path.abspath(cwd or os.getcwd())
    achado = _achar_repo(base)
    if achado is None:
        raise SemRepositorio("nao e repositorio git (sem .git no diretorio nem acima)")
    gd_bruto, wt, ponto = achado
    wt_real = os.path.realpath(wt)
    gd_real = os.path.realpath(gd_bruto)
    common = gd_real
    rel = _ler_texto(gd_real, ["commondir"], _LIMITE_GITFILE)
    if rel is not None:
        rel = rel.strip()
        common = os.path.realpath(rel if os.path.isabs(rel)
                                  else os.path.join(gd_real, rel))
    if not (_dentro(gd_real, wt_real) and _dentro(common, wt_real)):
        if not (_eh_worktree_ligado(gd_real, common, ponto)
                or _eh_submodulo(gd_real, common, wt_real)):
            raise GitCruErro("nao verificavel: gitdir fora da raiz sem back-link de "
                             "worktree nem core.worktree de submodulo")
    fmt = _formato_e_extensoes(common)
    _loja_confinada(common)
    index = os.path.join(gd_real, "index")
    _indice_confinado(index)
    alvo = os.environ.get("GIT_INDEX_FILE", "")
    if alvo:
        alvo_bruto = alvo if os.path.isabs(alvo) else os.path.join(wt, alvo)
        alvo_real = os.path.realpath(alvo_bruto)
        if _dentro(alvo_real, gd_real):
            _indice_confinado(alvo_bruto)
            index = alvo_real
    return gd_real, wt, index, common, fmt


def _ler_shallow(repo):
    """Conteudo de `shallow` (limite de clone raso) validado, ou None. O git le
    esse arquivo do GIT_DIR, entao a sombra recebe uma copia validada. Grafts
    (info/grafts) mudam a historia e nao sao suportados: nao verificavel."""
    if os.path.lexists(os.path.join(repo.common, "info", "grafts")):
        raise GitCruErro("nao verificavel: info/grafts (historia reescrita)")
    texto = _ler_texto(repo.common, ["shallow"], _LIMITE_PACKED)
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


def _encerra(threads, proc):
    for t in threads:
        t.join(timeout=5)
    for pipe in (proc.stdout, proc.stderr):
        if pipe is not None:
            pipe.close()


def _executa(argv, cwd, env, timeout):
    """Roda o git com a saida limitada: estourou o teto, o processo e morto e
    nada e devolvido. Timeout mata o processo. Retorna (rc, stdout, stderr).
    Todo processo e esperado e fechado antes de voltar (a sombra so e apagada
    depois disso)."""
    try:
        proc = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except (OSError, ValueError) as exc:
        raise GitCruErro(f"{type(exc).__name__}: {exc}") from exc
    estouro, dados = {}, {}

    def ler(pipe, limite, chave):
        pedacos, total = [], 0
        try:
            while True:
                bloco = pipe.read(65536)
                if not bloco:
                    break
                total += len(bloco)
                if total > limite:
                    estouro[chave] = True
                    proc.kill()
                    break
                pedacos.append(bloco)
        finally:
            dados[chave] = b"".join(pedacos)

    threads = [threading.Thread(target=ler, args=(proc.stdout, _LIMITE_SAIDA, "out"),
                                daemon=True),
               threading.Thread(target=ler, args=(proc.stderr, _LIMITE_ERRO, "err"),
                                daemon=True)]
    for t in threads:
        t.start()
    try:
        proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        proc.kill()
        proc.wait()
        _encerra(threads, proc)
        raise GitCruErro("git: tempo esgotado") from exc
    _encerra(threads, proc)
    if estouro:
        raise GitCruErro("nao verificavel: saida do git acima do teto")
    return proc.returncode, dados.get("out", b""), dados.get("err", b"")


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
        # O git le uma COPIA validada do index, dentro da sombra privada: a
        # validacao e a leitura usam o mesmo descritor (sem janela de troca).
        copia = _copia_indice(index, common, sombra, fmt)
        argv = ["git", *_flags_neutras(), *traduzidos]
        rc, out, err = _executa(argv, sombra, _ambiente(sombra, repo, copia), timeout)
    if rc != 0:
        msg = err.decode("utf-8", "replace").strip()
        raise GitCruErro(msg or f"git {args[0]} falhou (rc={rc})")
    return out


def git_cru_texto(args, cwd=None, timeout=15):
    return git_cru(args, cwd=cwd, timeout=timeout).decode("utf-8", "replace")


if TYPE_CHECKING:  # pragma: no cover
    import es_confinada as es


@dataclass(frozen=True)
class RaizesRepo:
    """As tres raizes do repo, para os modulos que usam es_confinada (SEC-ES1, 9.1.1)."""
    worktree: es.Raiz
    gitdir: es.Raiz
    commondir: es.Raiz


def raizes(cwd=None):
    """Raizes do repo. Levanta SemRepositorio ou GitCruErro (repo recusado);
    nunca devolve vazio. O import de es_confinada e feito aqui dentro: o modulo
    entra na onda 1 (F1); sem ele, esta funcao falha alto (ImportError)."""
    import es_confinada as es
    gd, wt, _index, common, _fmt = _repo(cwd)
    return RaizesRepo(
        worktree=es.raiz_de_repo(os.path.realpath(wt), "worktree"),
        gitdir=es.raiz_de_repo(gd, "gitdir"),
        commondir=es.raiz_de_repo(common, "commondir"),
    )


def raiz_do_repo(cwd=None):
    """Caminho da worktree (sem executar git), ou None fora de repo/recusado.
    Quem precisa distinguir 'nao e repo' de 'nao verificavel' usa
    raiz_verificavel."""
    try:
        return _repo(cwd)[1]
    except GitCruErro:
        return None


def raiz_verificavel(cwd=None):
    """Caminho da worktree. None SO se nao ha `.git` nenhum acima
    (SemRepositorio). Repo que existe e nao se verifica levanta GitCruErro:
    o gate de travessao bloqueia, nunca libera."""
    try:
        return _repo(cwd)[1]
    except SemRepositorio:
        return None


def diretorio_git(cwd=None):
    try:
        return _repo(cwd)[0]
    except GitCruErro:
        return None


def _caminho_de_entrada(bruto):
    """Caminho de entrada do indice/arvore: relativo, sem '..', sem '.' nem
    componente vazio. Entrada fora disso e nao verificavel."""
    c = os.fsdecode(bruto)
    partes = c.split("/")
    if (not c or c.startswith("/") or any(p in ("", ".", "..") for p in partes)
            or (os.sep == "\\" and "\\" in c)
            or (os.name == "nt" and re.match(r"^[A-Za-z]:", c))):
        raise GitCruErro("nao verificavel: caminho de entrada invalido")
    return c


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
        out[_caminho_de_entrada(caminho)] = (modo, oid)
    return out


def _head_confinado(gd):
    """Bytes de HEAD lidos pela porta (gitdir/HEAD, ler). None se ausente (HEAD nascido
    sem commit tambem e um arquivo). Recusa da porta (link, especial, grande) SOBE:
    entradas_head nao pode transformar HEAD recusado em arvore vazia (SEC-ES1, 9.4)."""
    import es_confinada as es
    with es.raiz_de_repo(gd, "gitdir") as raiz:
        return es.ler_bytes(raiz, "HEAD", teto=_LIMITE_REF)


def entradas_head(cwd, rel=None):
    """{caminho: (modo, oid)} da arvore de HEAD. {} so se o HEAD existe e nao tem
    commit (nascido). HEAD recusado levanta (es.Recusa ou GitCruErro), nunca {}."""
    try:
        gd = _repo(cwd)[0]
    except SemRepositorio:
        gd = None                # sem repo: segue como antes (o plumbing decide)
    if gd is not None:
        _head_confinado(gd)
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
        out[_caminho_de_entrada(caminho)] = (modo, oid)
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
    filtro. Com CRLF normalizado para LF tambem conta como limpo. A leitura da
    pasta de trabalho e confinada: symlink, nao-regular ou acima do teto conta
    como sujo (falha fechada)."""
    rel = rel.replace(os.sep, "/")
    idx = entradas_indice(root, rel)
    if rel not in idx:
        # nao rastreado: status --porcelain mostrava "??" e contava como sujo
        return True, "arquivo nao rastreado (fora do indice)"
    _modo, oid = idx[rel]
    head = entradas_head(root, rel)
    if head.get(rel, (None, None))[1] != oid:
        return True, "mudanca staged (indice differs de HEAD)"
    try:
        dados = _ler_confinado(os.path.realpath(root), rel.split("/"), _LIMITE_ARQUIVO)
    except GitCruErro as exc:
        return True, f"arquivo da pasta de trabalho {exc}"
    if dados is None:
        return True, "arquivo removido da pasta de trabalho"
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


def commit_existe(rev, cwd=None):
    """True se `rev` resolve para um commit neste repo; False se o nome nao
    resolve. GitCruErro (recusa) propaga: nunca vira False em silencio."""
    try:
        _resolver(_repo_obj(cwd), f"{rev}^{{commit}}")
    except RevSemResultado:
        return False
    return True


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
            out[_caminho_de_entrada(caminho)] = (modo, oid)
        return out
    novo = _arvore(rev)
    velho = _arvore(pais[0]) if pais else {}
    return sorted(c for c in set(novo) | set(velho)
                  if novo.get(c) != velho.get(c))
