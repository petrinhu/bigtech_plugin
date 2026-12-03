"""E/S de arquivo confinada a raizes-capacidade (SEC-ES1, fatia F1).

Unica porta de arquivo da tab_pendencias e dos hooks dela. Nenhuma operacao
recebe caminho absoluto: toda operacao recebe (Raiz, rel). Recusa herda de
BaseException, de proposito, para nenhum `except Exception` antigo transformar
uma recusa em "vazio" (fail-open).

Decisao de desenho: CISO, SEC-ES1, secoes 3.1 a 3.6 (documento de desenho do time de seguranca).
API congelada: nao mudar assinatura sem voltar ao CISO.

Backend POSIX: cada componente e aberto com openat (dir_fd) e O_NOFOLLOW; a decisao
sobre o tipo sai do fstat do descritor. Backend Windows: es_confinada_win.py, com
handles fixados nos ancestrais (FILE_FLAG_OPEN_REPARSE_POINT).
"""
from __future__ import annotations

import errno
import fnmatch
import functools
import os
import re
import secrets
import stat
import tempfile
import time
from dataclasses import dataclass
from typing import Self

POSIX = os.name != "nt"
if POSIX:
    import fcntl
    _win = None
else:  # import condicionado: Linux nunca carrega o modulo Windows
    import es_confinada_win as _win

_UID = os.getuid() if POSIX else None
# Constantes de POSIX: getattr evita AttributeError em outro SO. Lidas em tempo de
# chamada (secao 7.4: a sabotagem troca estes nomes no processo de teste).
_O_NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)
_O_NONBLOCK = getattr(os, "O_NONBLOCK", 0)
_O_CLOEXEC = getattr(os, "O_CLOEXEC", 0)
_O_DIRECTORY = getattr(os, "O_DIRECTORY", 0)
_O_NOCTTY = getattr(os, "O_NOCTTY", 0)
_O_PATH = getattr(os, "O_PATH", 0)
_ATRIBUTO_REPARSE = 0x0400
_NOME_MAX = 255
_PROFUNDIDADE_MAX = 32

# --- tetos (secao 3.4) -------------------------------------------------------

TETOS = {"todo": 8 << 20, "config": 64 << 10, "ref": 1 << 10, "journal": 1 << 20,
         "inbox": 1 << 20, "estado": 64 << 10, "licenca": 4 << 10, "log": 1 << 20}


# --- recusa (principio 6: herda de BaseException) ------------------------------

_ACOES = {
    "link": "Substitua o link por um arquivo comum; o tab_pendencias nao segue links dentro do repositorio.",
    "nao_regular": "E FIFO, socket, dispositivo ou pasta; remova ou renomeie.",
    "nao_pasta": "Um componente do caminho nao e pasta real (link ou junction).",
    "hard_link": "O arquivo tem mais de um nome (hard link). Quebre o vinculo: cp <rel> <rel>.novo && mv <rel>.novo <rel>.",
    "grande": "Passa do teto de bytes permitido para este arquivo.",
    "dono": "Pertence a outro usuario (mesma regra do safe.directory do git).",
    "modo": "Pasta de estado com escrita de grupo ou outros; corrija com chmod 700.",
    "nome": "Nome invalido ou reservado nesta plataforma.",
    "fora_da_raiz": "Caminho fora do registro do modulo (defeito do plugin; reporte).",
    "muitos": "Pasta com entradas demais para varrer com seguranca.",
    "erro_es": "Erro de E/S; nada foi assumido no lugar do arquivo.",
    "nao_utf8": "O arquivo nao e UTF-8 valido; nada foi assumido no lugar dele.",
    "plataforma": "Operacao nao suportada nesta plataforma.",
}


def _detalhe_causa(causa: BaseException) -> str:
    """Classe e errno da causa, nunca str(exc) (pode trazer caminho de fora, O2)."""
    num = getattr(causa, "errno", None)
    nome = errno.errorcode.get(num) if isinstance(num, int) else None
    if nome is None:
        return f"({type(causa).__name__})"
    return f"({type(causa).__name__}, {nome})"


class Recusa(BaseException):
    """Recusa de confinamento. motivo: link | nao_regular | nao_pasta | hard_link |
    grande | dono | modo | nome | muitos | fora_da_raiz | plataforma | erro_es |
    nao_utf8. A causa original (OSError) fica em __cause__; nunca e exibida."""

    def __init__(self, motivo: str, raiz: str, rel: str) -> None:
        super().__init__(motivo, raiz, rel)
        self.motivo = motivo
        self.raiz = raiz
        self.rel = rel

    def mensagem(self) -> str:
        acao = _ACOES.get(self.motivo, _ACOES["erro_es"])
        if self.motivo == "modo" and not POSIX:
            acao = ("Pasta de estado fora do perfil do usuario; no Windows o tab_pendencias "
                    "so usa pastas dentro do perfil (ACL privada).")
        if self.motivo in ("erro_es", "nao_utf8") and self.__cause__ is not None:
            acao = f"{_ACOES[self.motivo]} {_detalhe_causa(self.__cause__)}"
        return (f"tab_pendencias: RECUSADO {self.raiz}:{self.rel} ({self.motivo}). Nada foi lido nem gravado nesse caminho. {acao}")


def _recusa(motivo: str, tipo: str, rel: str, causa: BaseException | None = None) -> Recusa:
    rec = Recusa(motivo, tipo, rel)
    if causa is not None:
        rec.__cause__ = causa
    return rec


_MAPA_ERRNO = {
    errno.ELOOP: "link",
    errno.EMLINK: "link",
    errno.ENOTDIR: "nao_pasta",
    errno.EISDIR: "nao_regular",
    errno.ENXIO: "nao_regular",
}
if hasattr(errno, "EFTYPE"):  # NetBSD: mesma leitura do open_nofollow do git
    _MAPA_ERRNO[errno.EFTYPE] = "link"


def _motivo_os(exc: OSError) -> str:
    return _MAPA_ERRNO.get(exc.errno, "erro_es")


def _dono_de(st: os.stat_result) -> int | None:
    """W4 (secao 6.3): o dono so e verificavel no POSIX. No nt sai None, declarado."""
    return st.st_uid if POSIX else None


def _perfil_canonico() -> str:
    """Perfil do usuario, canonico (W1, secao 6.3). Isolado para o teste injetar."""
    return os.path.realpath(os.path.expanduser("~"))


def _no_perfil(caminho: str, perfil: str) -> bool:
    """True se `caminho` esta dentro de `perfil`, comparando por componente e sem
    diferenca de caixa. Nunca por prefixo de string (C:\\Users\\ana != C:\\Users\\ana2)."""
    drv_a, resto_a = os.path.splitdrive(os.path.normcase(caminho))
    drv_b, resto_b = os.path.splitdrive(os.path.normcase(perfil))
    if drv_a != drv_b:
        return False
    partes_a = [p for p in resto_a.split(os.sep) if p]
    partes_b = [p for p in resto_b.split(os.sep) if p]
    return partes_a[:len(partes_b)] == partes_b


def _exige_no_perfil(caminho: str, tipo: str) -> None:
    """W1 (secao 6.3): no nt a base de estado, licenca e sombra precisa estar dentro do
    perfil (ACL privada). Fora dele, Recusa("modo") antes de qualquer criacao."""
    if POSIX:
        return
    if not _no_perfil(os.path.realpath(caminho), _perfil_canonico()):
        raise _recusa("modo", tipo, "")


def _converte(fn):
    """Todo OSError que escapa de uma operacao publica vira Recusa: nenhum erro de E/S
    chega cru aos tratadores largos. Recusa ja e BaseException: passa direto."""
    @functools.wraps(fn)
    def interno(raiz, rel, *args, **kwargs):
        try:
            return fn(raiz, rel, *args, **kwargs)
        except OSError as exc:
            raise _recusa(_motivo_os(exc), raiz.tipo, rel, exc) from exc
    return interno


# --- raiz (capacidade) --------------------------------------------------------

def _fechar_fd(fd: int) -> None:
    try:
        os.close(fd)
    except OSError:
        pass


class Raiz:
    """Raiz opaca. Use como context manager; __exit__ fecha o descritor."""

    def __init__(self, tipo: str, caminho: str, fd: int, *, exige_dono: bool) -> None:
        self.tipo = tipo
        self._caminho = caminho
        self._fd: int | None = fd
        self._exige_dono = exige_dono

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc) -> bool:
        self.fechar()
        return False

    def fechar(self) -> None:
        if self._fd is not None:
            _fechar_fd(self._fd)
            self._fd = None

    def _aberta(self) -> int:
        if self._fd is None:
            raise ValueError("raiz fechada")
        return self._fd


@dataclass(frozen=True)
class Info:
    tamanho: int
    mtime: float
    nlink: int
    dono: int | None
    modo: int


@dataclass(frozen=True)
class Entrada:
    nome: str
    tipo: str  # "arquivo" | "pasta" | "link" | "especial"


@dataclass(frozen=True)
class Varredura:
    arquivos: tuple[str, ...]
    recusados: tuple[tuple[str, str], ...]  # (rel, motivo)


@dataclass(frozen=True)
class Caminho:
    raiz: str
    padrao: str
    ops: frozenset
    teto: int
    consumidores: tuple
    dono_pasta: bool = False  # secao 13: a pasta do primeiro componente tem dono conferido


# --- validacao de rel (3.5) ---------------------------------------------------

def _nome_reservado_windows(nome: str) -> bool:
    """Regra de nomes da 3.3 como funcao pura: so Windows a aplica na producao."""
    if any(c in nome for c in ':<>"|?*') or any(ord(c) < 32 for c in nome):
        return True
    if nome.endswith((".", " ")):
        return True
    base = nome.split(".")[0].upper()
    if base in ("CON", "PRN", "AUX", "NUL"):
        return True
    return re.fullmatch(r"(COM|LPT)[0-9¹²³]", base) is not None


def _validar_rel(tipo: str, rel: str, *, raiz_ok: bool = False) -> list[str]:
    if not isinstance(rel, str):
        raise _recusa("nome", tipo, repr(rel))
    if rel == "":
        if raiz_ok:
            return []
        raise _recusa("nome", tipo, rel)
    if ("\\" in rel or "\x00" in rel or rel.startswith("/")
            or (len(rel) >= 2 and rel[1] == ":")):
        raise _recusa("nome", tipo, rel)
    partes = rel.split("/")
    if len(partes) > _PROFUNDIDADE_MAX:
        raise _recusa("nome", tipo, rel)
    for parte in partes:
        if parte in ("", ".", ".."):
            raise _recusa("nome", tipo, rel)
        if len(os.fsencode(parte)) > _NOME_MAX:
            raise _recusa("nome", tipo, rel)
        if not POSIX and _nome_reservado_windows(parte):
            raise _recusa("nome", tipo, rel)
    return partes


# --- registro: casamento por componente (** = zero ou mais componentes) ----------

def _padrao_partes(padrao: str) -> list[str]:
    return [] if padrao == "" else padrao.split("/")


def _casa(p: list[str], r: list[str], prefixo: bool) -> bool:
    if not r:
        return True if prefixo else all(x == "**" for x in p)
    if not p:
        return False
    if p[0] == "**":
        if len(p) == 1:
            return True
        return any(_casa(p[1:], r[i:], prefixo) for i in range(len(r) + 1))
    if p[0].startswith("re:"):  # casamento exato por regex (secao 11.2: so digitos)
        if re.fullmatch(p[0][3:], r[0]) is None:
            return False
        return _casa(p[1:], r[1:], prefixo)
    if fnmatch.fnmatchcase(r[0], p[0]):
        return _casa(p[1:], r[1:], prefixo)
    return False


def _autorizar(tipo: str, rel: str, partes: list[str], op: str, *, prefixo: bool = False) -> None:
    # BAIXA-2 (revisao 2a): a linha worktree '**' com ler_rastreado nao alcanca .git/**.
    if op == "ler_rastreado" and any(p.lower() == ".git" for p in partes):
        raise _recusa("fora_da_raiz", tipo, rel)
    for entrada in REGISTRO:
        if entrada.raiz == tipo and op in entrada.ops and _casa(
                _padrao_partes(entrada.padrao), partes, prefixo):
            if TRILHA is not None:
                TRILHA.append((tipo, rel, op))
            return
    raise _recusa("fora_da_raiz", tipo, rel)


# --- abertura de raiz e de cadeias ----------------------------------------------

def _wflags(nome: str) -> int:
    return getattr(_win, nome)


def _win_abrir(caminho: str, acesso: int, compartilha: int, criacao: int, atributos: int) -> int:
    return _win.abrir(caminho, acesso, compartilha, criacao, atributos)


def _classe(st: os.stat_result) -> str:
    if not POSIX and getattr(st, "st_file_attributes", 0) & _ATRIBUTO_REPARSE:
        return "link"
    modo = st.st_mode
    if stat.S_ISLNK(modo):
        return "link"
    if stat.S_ISREG(modo):
        return "arquivo"
    if stat.S_ISDIR(modo):
        return "pasta"
    return "especial"


def _verificar_pasta(fd: int, tipo: str, rel: str, *, exige_dono: bool) -> os.stat_result:
    st = os.fstat(fd)
    classe = _classe(st)
    if classe == "link":
        raise _recusa("link", tipo, rel)
    if classe != "pasta":
        raise _recusa("nao_pasta", tipo, rel)
    if exige_dono and POSIX and st.st_uid != _UID:
        raise _recusa("dono", tipo, rel)
    return st


def _checar_fd(fd: int, tipo: str, rel: str, *, regular: bool = True, nlink_ok: bool = False,
               dono: bool = False) -> os.stat_result:
    """Decisao tomada no descritor aberto: tipo, nlink e dono saem do fstat."""
    st = os.fstat(fd)
    classe = _classe(st)
    if classe == "link":
        raise _recusa("link", tipo, rel)
    if regular and classe != "arquivo":
        raise _recusa("nao_regular", tipo, rel)
    if classe == "arquivo" and not nlink_ok and st.st_nlink > 1:
        raise _recusa("hard_link", tipo, rel)
    if dono and POSIX and st.st_uid != _UID:
        raise _recusa("dono", tipo, rel)
    return st


def _abrir_raiz(caminho: str, tipo: str, *, exige_dono: bool = False,
                proibido_modo: int = 0) -> Raiz:
    canon = os.path.realpath(caminho)
    try:
        if POSIX:
            fd = os.open(canon, os.O_RDONLY | _O_DIRECTORY | _O_NOFOLLOW | _O_CLOEXEC)
        else:
            fd = _win_abrir(canon, _wflags("GENERIC_READ"),
                            _wflags("FILE_SHARE_READ") | _wflags("FILE_SHARE_WRITE"),
                            _wflags("OPEN_EXISTING"),
                            _wflags("FILE_FLAG_BACKUP_SEMANTICS")
                            | _wflags("FILE_FLAG_OPEN_REPARSE_POINT"))
    except FileNotFoundError:
        raise
    except OSError as exc:
        raise _recusa(_motivo_os(exc), tipo, "", exc) from exc
    try:
        st = _verificar_pasta(fd, tipo, "", exige_dono=exige_dono)
        if POSIX and proibido_modo and stat.S_IMODE(st.st_mode) & proibido_modo:
            raise _recusa("modo", tipo, "")
    except BaseException:
        _fechar_fd(fd)
        raise
    return Raiz(tipo, canon, fd, exige_dono=exige_dono)


class _Cadeia:
    """Pasta alcancada por componentes abertos. Dona apenas dos fds que abriu."""

    def __init__(self, fd: int, caminho: str, fds: list[int]) -> None:
        self.fd = fd
        self.caminho = caminho
        self._fds = fds

    def fechar(self) -> None:
        for fd in self._fds:
            _fechar_fd(fd)
        self._fds = []


def _motivo_componente(pai_fd: int, pai_cam: str, nome: str, exc: OSError) -> str:
    """Com O_DIRECTORY|O_NOFOLLOW, um symlink de pasta da ENOTDIR no Linux, nao ELOOP.
    O lstat do componente so separa "link" de "nao_pasta" para a mensagem (secao 3.2)."""
    try:
        if POSIX:
            st = os.stat(nome, dir_fd=pai_fd, follow_symlinks=False)
        else:
            st = os.stat(os.path.join(pai_cam, nome), follow_symlinks=False)
    except OSError:
        return _motivo_os(exc)
    return "link" if stat.S_ISLNK(st.st_mode) or _classe(st) == "link" else "nao_pasta"


def _abrir_pasta_direto(raiz: Raiz, rel: str, pai_fd: int, pai_cam: str, nome: str) -> int:
    try:
        if POSIX:
            fd = os.open(nome, os.O_RDONLY | _O_DIRECTORY | _O_NOFOLLOW | _O_CLOEXEC,
                         dir_fd=pai_fd)
        else:
            fd = _win_abrir(os.path.join(pai_cam, nome), _wflags("GENERIC_READ"),
                            _wflags("FILE_SHARE_READ") | _wflags("FILE_SHARE_WRITE"),
                            _wflags("OPEN_EXISTING"),
                            _wflags("FILE_FLAG_BACKUP_SEMANTICS")
                            | _wflags("FILE_FLAG_OPEN_REPARSE_POINT"))
    except FileNotFoundError:
        raise
    except OSError as exc:
        motivo = _motivo_componente(pai_fd, pai_cam, nome, exc) \
            if exc.errno in (errno.ELOOP, errno.ENOTDIR) else _motivo_os(exc)
        raise _recusa(motivo, raiz.tipo, rel, exc) from exc
    try:
        _verificar_pasta(fd, raiz.tipo, rel, exige_dono=raiz._exige_dono)
    except BaseException:
        _fechar_fd(fd)
        raise
    return fd


def _criar_pasta(raiz: Raiz, rel: str, pai_fd: int, pai_cam: str, nome: str, modo: int) -> None:
    try:
        if POSIX:
            os.mkdir(nome, modo, dir_fd=pai_fd)
        else:
            os.mkdir(os.path.join(pai_cam, nome), modo)
    except FileExistsError:
        pass
    except OSError as exc:
        raise _recusa(_motivo_os(exc), raiz.tipo, rel, exc) from exc


def _pastas_com_dono(tipo: str) -> frozenset[str]:
    """Pastas do primeiro componente marcadas com dono_pasta no REGISTRO (secao 13)."""
    return frozenset(c.padrao.split("/")[0] for c in REGISTRO if c.dono_pasta and c.raiz == tipo)


def _cadeia(raiz: Raiz, rel: str, partes: list[str], *, criar: bool = False,
            modo: int = 0o700) -> _Cadeia | None:
    """Abre as pastas de `partes` a partir da raiz. None quando falta um componente
    e criar=False (ausente, nao recusa)."""
    fds: list[int] = []
    pai_fd, pai_cam = raiz._aberta(), raiz._caminho
    try:
        for i, nome in enumerate(partes):
            try:
                fd = _abrir_pasta_direto(raiz, rel, pai_fd, pai_cam, nome)
            except FileNotFoundError:
                if not criar:
                    for antigo in fds:
                        _fechar_fd(antigo)
                    return None
                _criar_pasta(raiz, rel, pai_fd, pai_cam, nome, modo)
                fd = _abrir_pasta_direto(raiz, rel, pai_fd, pai_cam, nome)
            fds.append(fd)
            parcial = "/".join(partes[:i + 1])
            if parcial in _pastas_com_dono(raiz.tipo):
                # secao 13: dono da pasta no descritor aberto, antes de qualquer operacao
                _verificar_pasta(fd, raiz.tipo, parcial, exige_dono=True)
            pai_fd, pai_cam = fd, os.path.join(pai_cam, nome)
        return _Cadeia(pai_fd, pai_cam, fds)
    except BaseException:
        for antigo in fds:
            _fechar_fd(antigo)
        raise


def _filho(raiz: Raiz, cad: _Cadeia, nome: str, rel: str) -> _Cadeia:
    fd = _abrir_pasta_direto(raiz, rel, cad.fd, cad.caminho, nome)
    return _Cadeia(fd, os.path.join(cad.caminho, nome), [fd])


def _abrir(cad: _Cadeia, tipo: str, rel: str, nome: str, kind: str,
                 mode: int = 0o600) -> int:
    """Abre a folha sem seguir link. kind: meta | ler | criar | anexar | trava."""
    try:
        if POSIX:
            base = {
                # Nenhum open pode bloquear em FIFO nem virar terminal de controle,
                # com ou sem O_PATH: o fallback de "meta" tambem e nao bloqueante.
                "meta": _O_PATH or (os.O_RDONLY | _O_NONBLOCK | _O_NOCTTY),
                "ler": os.O_RDONLY | _O_NONBLOCK | _O_NOCTTY,
                "criar": os.O_RDWR | os.O_CREAT | os.O_EXCL | _O_NONBLOCK | _O_NOCTTY,
                "anexar": os.O_RDWR | os.O_APPEND | os.O_CREAT | _O_NONBLOCK | _O_NOCTTY,
                "trava": os.O_RDWR | os.O_CREAT | _O_NONBLOCK | _O_NOCTTY,
            }[kind]
            return os.open(nome, base | _O_NOFOLLOW | _O_CLOEXEC,
                           mode if kind in ("criar", "anexar", "trava") else 0,
                           dir_fd=cad.fd)
        acesso, criacao = {
            "meta": (_wflags("FILE_READ_ATTRIBUTES"), _wflags("OPEN_EXISTING")),
            "ler": (_wflags("GENERIC_READ"), _wflags("OPEN_EXISTING")),
            "criar": (_wflags("GENERIC_READ") | _wflags("GENERIC_WRITE"), _wflags("CREATE_NEW")),
            "anexar": (_wflags("GENERIC_READ") | _wflags("GENERIC_WRITE"), _wflags("OPEN_ALWAYS")),
            "trava": (_wflags("GENERIC_READ") | _wflags("GENERIC_WRITE"), _wflags("OPEN_ALWAYS")),
        }[kind]
        return _win_abrir(os.path.join(cad.caminho, nome), acesso,
                          _wflags("FILE_SHARE_READ") | _wflags("FILE_SHARE_WRITE")
                          | _wflags("FILE_SHARE_DELETE"), criacao,
                          _wflags("FILE_FLAG_OPEN_REPARSE_POINT")
                          | (_wflags("FILE_FLAG_BACKUP_SEMANTICS") if kind == "meta" else 0))
    except (FileNotFoundError, FileExistsError):
        raise
    except OSError as exc:
        if not POSIX and kind in ("ler", "criar", "anexar", "trava") \
                and getattr(exc, "winerror", None) == 5:
            _reclassifica_eacces_nt(cad, tipo, rel, nome, exc)
        raise _recusa(_motivo_os(exc), tipo, rel, exc) from exc


def _reclassifica_eacces_nt(cad: _Cadeia, tipo: str, rel: str, nome: str,
                            exc: OSError) -> None:
    """W-A10 (secao 6.2): ERROR_ACCESS_DENIED na leitura de folha pode ser pasta, porque
    a leitura nao usa BACKUP_SEMANTICS. Um handle so de metadado classifica e e fechado;
    nunca e devolvido nem le dados. Pasta vira nao_regular; link vira link; o resto
    mantem erro_es (retorna sem levantar)."""
    try:
        fd = _win_abrir(os.path.join(cad.caminho, nome), _wflags("FILE_READ_ATTRIBUTES"),
                        _wflags("FILE_SHARE_READ") | _wflags("FILE_SHARE_WRITE")
                        | _wflags("FILE_SHARE_DELETE"),
                        _wflags("OPEN_EXISTING"),
                        _wflags("FILE_FLAG_BACKUP_SEMANTICS")
                        | _wflags("FILE_FLAG_OPEN_REPARSE_POINT"))
    except OSError:
        return
    try:
        classe = _classe(os.fstat(fd))
    except OSError:
        return
    finally:
        _fechar_fd(fd)
    if classe == "link":
        raise _recusa("link", tipo, rel, exc) from exc
    if classe == "pasta":
        raise _recusa("nao_regular", tipo, rel, exc) from exc


def _stat_nome(cad: _Cadeia, nome: str) -> os.stat_result:
    if POSIX:
        return os.stat(nome, dir_fd=cad.fd, follow_symlinks=False)
    return os.stat(os.path.join(cad.caminho, nome), follow_symlinks=False)


TETO_ENTRADAS = 1_000_000  # M-2 (revisao final): entradas totais de uma varredura


def _nomes(raiz: Raiz, cad: _Cadeia, rel: str, teto: int) -> list[str]:
    """Nomes da pasta por scandir em fluxo. Passar de `teto` entradas = Recusa("muitos")
    antes de guardar tudo (M-2). Em POSIX lista por uma abertura nova de "." relativa ao fd:
    o offset de um fd compartilhado (dup) ja pode estar no fim e devolver lista vazia."""
    if not POSIX:
        return _colhe_nomes(raiz, rel, os.scandir(cad.caminho), teto)
    fd = os.open(".", os.O_RDONLY | _O_DIRECTORY | _O_CLOEXEC, dir_fd=cad.fd)
    try:
        return _colhe_nomes(raiz, rel, os.scandir(fd), teto)
    finally:
        _fechar_fd(fd)


def _colhe_nomes(raiz: Raiz, rel: str, it, teto: int) -> list[str]:
    nomes: list[str] = []
    with it:
        for entrada in it:
            if len(nomes) >= teto:
                raise _recusa("muitos", raiz.tipo, rel)
            nomes.append(entrada.name)
    return nomes


def _unlink_nome(cad: _Cadeia, nome: str) -> None:
    if POSIX:
        os.unlink(nome, dir_fd=cad.fd)
    else:
        os.remove(os.path.join(cad.caminho, nome))


_TENTATIVAS_REPLACE_NT = 5
_ERROS_REPLACE_NT = (5, 32)  # ACCESS_DENIED, SHARING_VIOLATION (secao 8.1, item 9b)


def _replace_nome(cad: _Cadeia, origem: str, destino: str) -> None:
    """POSIX: renomeia pelo fd da pasta. nt: dir_fd nao existe, o caminho fica protegido
    pelos ancestrais fixados (3.3). No nt repete ate 5 vezes so em PermissionError com
    winerror 5 ou 32, com espera curta; qualquer outro OSError sobe na hora."""
    if POSIX:
        os.replace(origem, destino, src_dir_fd=cad.fd, dst_dir_fd=cad.fd)
        return
    src, dst = os.path.join(cad.caminho, origem), os.path.join(cad.caminho, destino)
    for tentativa in range(_TENTATIVAS_REPLACE_NT):
        try:
            os.replace(src, dst)
            return
        except PermissionError as exc:
            if getattr(exc, "winerror", None) not in _ERROS_REPLACE_NT:
                raise
            if tentativa == _TENTATIVAS_REPLACE_NT - 1:
                codigo = _classe_destino_nt(dst)
                if codigo is not None:
                    raise OSError(codigo, "destino e pasta ou link") from exc
                raise
            time.sleep(0.05 * (tentativa + 1))


def _classe_destino_nt(caminho: str) -> int | None:
    """Errno do destino que bloqueou o replace: ELOOP para reparse (link), EISDIR para
    pasta; None para qualquer outra coisa (o PermissionError original sobe)."""
    try:
        st = os.lstat(caminho)
    except OSError:
        return None
    if getattr(st, "st_file_attributes", 0) & 0x400:  # FILE_ATTRIBUTE_REPARSE_POINT
        return errno.ELOOP
    if stat.S_ISDIR(st.st_mode):
        return errno.EISDIR
    return None


def _escrever_tudo(fd: int, dados: bytes) -> None:
    visao = memoryview(dados)
    while visao:
        n = os.write(fd, visao)
        visao = visao[n:]


def _ler_ate(fd: int, limite: int) -> bytes:
    buf = bytearray()
    while len(buf) <= limite:
        pedaco = os.read(fd, min(1 << 16, limite + 1 - len(buf)))
        if not pedaco:
            break
        buf += pedaco
    return bytes(buf)


# --- fabricas -----------------------------------------------------------------

def raiz_de_repo(caminho_canonico: str, tipo: str) -> Raiz:
    if tipo not in ("worktree", "gitdir", "commondir"):
        raise ValueError(f"tipo de raiz de repo invalido: {tipo}")
    return _abrir_raiz(caminho_canonico, tipo, exige_dono=tipo != "worktree")


def raiz_sem_repo(pasta: str) -> Raiz:
    return _abrir_raiz(pasta, "sem_repo")


# Conjunto fechado (decisao CISO, F1.3): as duas pastas de estado de hoje.
_ESTADOS_PERMITIDOS = frozenset({"tab_pendencias_hook_state", "bigtech_tab_sessao"})


def _abrir_raiz_em_base(base: str, nome: str, tipo: str, *, exige_dono: bool = False,
                        proibido_modo: int = 0) -> Raiz:
    """J1 (decisao CISO onda 1, secao 5): o nome fixo da raiz e aberto a partir do fd da
    base, sem seguir link. A base segue por realpath (~/.cache pode ser link legitimo).
    Link no componente final vira Recusa("link") sem abrir o alvo."""
    _exige_no_perfil(base, tipo)
    with _abrir_raiz(base, "base") as b:
        base_fd, base_cam = b._aberta(), b._caminho
        canon = os.path.join(base_cam, nome)
        try:
            if POSIX:
                fd = os.open(nome, os.O_RDONLY | _O_DIRECTORY | _O_NOFOLLOW | _O_CLOEXEC,
                             dir_fd=base_fd)
            else:
                fd = _win_abrir(canon, _wflags("GENERIC_READ"),
                                _wflags("FILE_SHARE_READ") | _wflags("FILE_SHARE_WRITE"),
                                _wflags("OPEN_EXISTING"),
                                _wflags("FILE_FLAG_BACKUP_SEMANTICS")
                                | _wflags("FILE_FLAG_OPEN_REPARSE_POINT"))
        except FileNotFoundError:
            raise
        except OSError as exc:
            motivo = _motivo_componente(base_fd, base_cam, nome, exc) \
                if exc.errno in (errno.ELOOP, errno.ENOTDIR) else _motivo_os(exc)
            raise _recusa(motivo, tipo, nome, exc) from exc
        try:
            st = _verificar_pasta(fd, tipo, nome, exige_dono=exige_dono)
            if POSIX and proibido_modo and stat.S_IMODE(st.st_mode) & proibido_modo:
                raise _recusa("modo", tipo, nome)
        except BaseException:
            _fechar_fd(fd)
            raise
        return Raiz(tipo, canon, fd, exige_dono=exige_dono)


def raiz_estado(nome: str, *, criar: bool) -> Raiz | None:
    if nome not in _ESTADOS_PERMITIDOS:
        raise _recusa("nome", "estado", nome)
    _validar_rel("estado", nome)
    base = os.environ.get("XDG_RUNTIME_DIR") or os.path.join(os.path.expanduser("~"), ".cache")
    try:
        return _abrir_raiz_em_base(base, nome, "estado", exige_dono=True, proibido_modo=0o022)
    except FileNotFoundError:
        if not criar:
            return None
    os.makedirs(base, mode=0o700, exist_ok=True)
    try:
        os.mkdir(os.path.join(base, nome), 0o700)  # link pendurado: EEXIST, depois recusa link
    except FileExistsError:
        pass
    return _abrir_raiz_em_base(base, nome, "estado", exige_dono=True, proibido_modo=0o022)


def raiz_licenca_no_mdash() -> Raiz | None:
    base = os.environ.get("XDG_RUNTIME_DIR")
    if not base:
        return None
    try:
        return _abrir_raiz_em_base(base, "no_mdash", "licenca", exige_dono=True,
                                   proibido_modo=0o077)
    except FileNotFoundError:
        return None


def raiz_operador(caminho_arquivo: str) -> tuple[Raiz, str]:
    absoluto = os.path.abspath(caminho_arquivo)
    pasta, folha = os.path.split(absoluto)
    _validar_rel("operador", folha)
    try:
        raiz = _abrir_raiz(pasta, "operador")
    except FileNotFoundError as exc:
        raise _recusa("erro_es", "operador", folha, exc) from exc
    return raiz, folha


def caminho_da_sombra(raiz: Raiz) -> str:
    """Secao 12 (a): o unico caminho de raiz que sai da porta, e so o da sombra (GIT_DIR
    privado escrito por nos). Qualquer outra raiz e fora_da_raiz."""
    if raiz.tipo != "sombra":
        raise _recusa("fora_da_raiz", raiz.tipo, "")
    return raiz._caminho


def raiz_sombra() -> Raiz:
    _exige_no_perfil(tempfile.gettempdir(), "sombra")  # W1: antes de criar a pasta
    pasta = tempfile.mkdtemp(prefix="es_sombra_")
    base, nome = os.path.split(pasta)
    return _abrir_raiz_em_base(base, nome, "sombra", exige_dono=True, proibido_modo=0o077)


def procurar_acima(inicio: str, nome: str) -> str | None:
    """So metadado (lstat): devolve a pasta, a partir de `inicio`, que contem `nome`."""
    # MEDIA-1 (porta; git canoniza o ponto de partida com realpath): um cwd por link sobe
    # pelos pais FISICOS, como o git.
    atual = os.path.realpath(inicio)
    while True:
        try:
            os.lstat(os.path.join(atual, nome))
            return atual
        except FileNotFoundError:
            pass
        except OSError as exc:
            raise _recusa("erro_es", "sem_repo", nome, exc) from exc
        pai = os.path.dirname(atual)
        if pai == atual:
            return None
        atual = pai


def caminho_canonico(caminho: str) -> str:
    return os.path.realpath(caminho)


# --- operacoes ----------------------------------------------------------------

def _pais(raiz: Raiz, rel: str, partes: list[str], *, criar: bool = False) -> _Cadeia | None:
    return _cadeia(raiz, rel, partes[:-1], criar=criar)


def _meta_da_folha(raiz: Raiz, rel: str, partes: list[str]) -> tuple[_Cadeia, int] | None:
    cad = _pais(raiz, rel, partes)
    if cad is None:
        return None
    try:
        fd = _abrir(cad, raiz.tipo, rel, partes[-1], "meta")
    except FileNotFoundError:
        cad.fechar()
        return None
    except BaseException:
        cad.fechar()
        raise
    return cad, fd


@_converte
def tipo(raiz: Raiz, rel: str) -> str:
    partes = _validar_rel(raiz.tipo, rel)
    _autorizar(raiz.tipo, rel, partes, "tipo")
    achado = _meta_da_folha(raiz, rel, partes)
    if achado is None:
        return "ausente"
    cad, fd = achado
    try:
        return _classe(os.fstat(fd))
    finally:
        _fechar_fd(fd)
        cad.fechar()


@_converte
def info(raiz: Raiz, rel: str) -> Info | None:
    partes = _validar_rel(raiz.tipo, rel, raiz_ok=True)
    _autorizar(raiz.tipo, rel, partes, "info", prefixo=True)
    if not partes:
        st = _verificar_pasta(raiz._aberta(), raiz.tipo, rel, exige_dono=False)
    else:
        achado = _meta_da_folha(raiz, rel, partes)
        if achado is None:
            return None
        cad, fd = achado
        try:
            st = os.fstat(fd)
        finally:
            _fechar_fd(fd)
            cad.fechar()
        classe = _classe(st)
        if classe == "link":
            raise _recusa("link", raiz.tipo, rel)
        if classe == "especial":
            raise _recusa("nao_regular", raiz.tipo, rel)
    return Info(tamanho=st.st_size, mtime=st.st_mtime, nlink=st.st_nlink,
                dono=_dono_de(st), modo=st.st_mode)


def _ler(raiz: Raiz, rel: str, teto: int, op: str, *, dono: bool) -> bytes | None:
    partes = _validar_rel(raiz.tipo, rel)
    _autorizar(raiz.tipo, rel, partes, op)
    cad = _pais(raiz, rel, partes)
    if cad is None:
        return None
    try:
        try:
            fd = _abrir(cad, raiz.tipo, rel, partes[-1], "ler")
        except FileNotFoundError:
            return None
        try:
            st = _checar_fd(fd, raiz.tipo, rel, dono=dono)
            if st.st_size > teto:
                raise _recusa("grande", raiz.tipo, rel)
            dados = _ler_ate(fd, teto)
            if len(dados) > teto:
                raise _recusa("grande", raiz.tipo, rel)
            return dados
        finally:
            _fechar_fd(fd)
    finally:
        cad.fechar()


def ler_bytes(raiz: Raiz, rel: str, *, teto: int) -> bytes | None:
    return _ler(raiz, rel, teto, "ler", dono=raiz._exige_dono)


def ler_texto(raiz: Raiz, rel: str, *, teto: int) -> str | None:
    dados = ler_bytes(raiz, rel, teto=teto)
    if dados is None:
        return None
    try:
        return dados.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise _recusa("nao_utf8", raiz.tipo, rel, exc) from exc


def ler_rastreado(raiz: Raiz, rel: str, *, teto: int) -> bytes | None:
    return _ler(raiz, rel, teto, "ler_rastreado", dono=raiz._exige_dono)


@_converte
def listar(raiz: Raiz, rel_pasta: str, *, teto_entradas: int = 10_000) -> list[Entrada] | None:
    partes = _validar_rel(raiz.tipo, rel_pasta, raiz_ok=True)
    _autorizar(raiz.tipo, rel_pasta, partes, "listar", prefixo=True)
    cad = _cadeia(raiz, rel_pasta, partes)
    if cad is None:
        return None
    try:
        saida: list[Entrada] = []
        for nome in sorted(_nomes(raiz, cad, rel_pasta, teto_entradas)):
            if len(saida) >= teto_entradas:
                raise _recusa("muitos", raiz.tipo, rel_pasta)
            saida.append(Entrada(nome, _classe(_stat_nome(cad, nome))))
        return saida
    finally:
        cad.fechar()


@_converte
def varrer(raiz: Raiz, rel_pasta: str, *, sufixos: tuple[str, ...], pular: frozenset[str],
           teto_arquivos: int = 50_000, profundidade: int = 32,
           teto_pastas: int = 10_000, teto_entradas: int = TETO_ENTRADAS) -> Varredura:
    """Teto de pastas (MEDIA-2 da revisao): como o git, um limite duro de travessia.
    Passar dele e Recusa("muitos"), que o chamador trata como nao verificavel."""
    partes = _validar_rel(raiz.tipo, rel_pasta, raiz_ok=True)
    _autorizar(raiz.tipo, rel_pasta, partes, "varrer", prefixo=True)
    cad = _cadeia(raiz, rel_pasta, partes)
    if cad is None:
        return Varredura((), ())
    arquivos: list[str] = []
    recusados: list[tuple[str, str]] = []
    prefixo = "/".join(partes)
    try:
        _varre(raiz, cad, prefixo, sufixos, pular, teto_arquivos, profundidade, 0,
               arquivos, recusados, [0], teto_pastas, [0], teto_entradas)
    finally:
        cad.fechar()
    return Varredura(tuple(sorted(arquivos)), tuple(sorted(recusados)))


def _hard_link_objeto(tipo: str, rel: str, uid: int) -> bool:
    """Secao 14 (hard link em objects/ no NT): aceito so em commondir/objects/** e so na
    varredura (_varre). No POSIX exige dono igual ao do processo (D2). No NT o dono nao e
    verificavel (W4), entao a regra e por caminho. Leitura e escrita nao passam por aqui."""
    if tipo != "commondir" or not (rel == "objects" or rel.startswith("objects/")):
        return False
    return uid == _UID if POSIX else True


def _varre(raiz: Raiz, cad: _Cadeia, prefixo: str, sufixos: tuple[str, ...],
           pular: frozenset[str], teto: int, profundidade: int, nivel: int,
           arquivos: list[str], recusados: list[tuple[str, str]],
           pastas: list[int], teto_pastas: int, entradas: list[int],
           teto_entradas: int) -> None:
    for nome in sorted(_nomes(raiz, cad, prefixo, teto_entradas - entradas[0])):
        entradas[0] += 1  # M-2: conta toda entrada (arquivo, pasta, link, especial, recusada)
        if entradas[0] > teto_entradas:
            raise _recusa("muitos", raiz.tipo, prefixo)
        rel = nome if not prefixo else prefixo + "/" + nome
        try:
            st = _stat_nome(cad, nome)
        except FileNotFoundError:
            continue  # sumiu entre listar e olhar: nao e achado
        classe = _classe(st)
        if classe == "pasta":
            if nome in pular:
                continue
            if nivel + 1 > profundidade:
                recusados.append((rel, "muitos"))
                continue
            pastas[0] += 1
            if pastas[0] > teto_pastas:
                raise _recusa("muitos", raiz.tipo, rel)
            try:
                sub = _filho(raiz, cad, nome, rel)
            except Recusa as rec:
                recusados.append((rel, rec.motivo))
                continue
            except FileNotFoundError:
                continue  # sumiu entre listar e abrir
            try:
                _varre(raiz, sub, rel, sufixos, pular, teto, profundidade, nivel + 1,
                       arquivos, recusados, pastas, teto_pastas, entradas, teto_entradas)
            finally:
                sub.fechar()
        elif classe == "arquivo":
            if not nome.endswith(sufixos):
                continue
            if st.st_nlink > 1 and not _hard_link_objeto(raiz.tipo, rel, st.st_uid):
                recusados.append((rel, "hard_link"))
                continue
            arquivos.append(rel)
            if len(arquivos) > teto:
                raise _recusa("muitos", raiz.tipo, rel)
        elif classe == "link":
            recusados.append((rel, "link"))
        else:
            recusados.append((rel, "nao_regular"))


def _modo_do_destino(raiz: Raiz, cad: _Cadeia, rel: str, folha: str, padrao: int) -> int:
    """Preserva o modo do arquivo regular existente; sem arquivo regular, usa o padrao."""
    try:
        fd = _abrir(cad, raiz.tipo, rel, folha, "meta")
    except FileNotFoundError:
        return padrao
    try:
        st = os.fstat(fd)
        if _classe(st) == "arquivo":
            return stat.S_IMODE(st.st_mode)
        return padrao
    finally:
        _fechar_fd(fd)


def _substituir_em(raiz: Raiz, cad: _Cadeia, rel: str, folha: str, dados: bytes,
                   conferir: bool) -> None:
    padrao = 0o644 if raiz.tipo in ("worktree", "sem_repo", "operador") else 0o600
    modo = _modo_do_destino(raiz, cad, rel, folha, padrao) if POSIX else padrao
    tmp = f".{folha}.{secrets.token_hex(8)}.tmp"
    fd = _abrir(cad, raiz.tipo, rel, tmp, "criar", mode=0o600)
    try:
        try:
            _escrever_tudo(fd, dados)
            if POSIX:
                os.fchmod(fd, modo)
            os.fsync(fd)
            if conferir:
                os.lseek(fd, 0, os.SEEK_SET)
                if _ler_ate(fd, len(dados) + 1) != dados:
                    raise _recusa("erro_es", raiz.tipo, rel,
                                  OSError(errno.EIO, "conferencia da escrita"))
        finally:
            _fechar_fd(fd)
        _replace_nome(cad, tmp, folha)
        if POSIX:
            os.fsync(cad.fd)
    except BaseException:
        try:
            _unlink_nome(cad, tmp)
        except OSError:
            pass
        raise


@_converte
def substituir(raiz: Raiz, rel: str, dados: bytes, *, conferir: bool = True) -> None:
    partes = _validar_rel(raiz.tipo, rel)
    _autorizar(raiz.tipo, rel, partes, "substituir")
    _gravar_registrado(raiz, rel, partes, dados, conferir)


def _gravar_registrado(raiz: Raiz, rel: str, partes: list[str], dados: bytes,
                       conferir: bool) -> None:
    cad = _pais(raiz, rel, partes, criar=False)
    if cad is None:
        raise _recusa("erro_es", raiz.tipo, rel, FileNotFoundError(errno.ENOENT, "pasta"))
    try:
        _substituir_em(raiz, cad, rel, partes[-1], dados, conferir)
    finally:
        cad.fechar()


@_converte
def criar_exclusivo(raiz: Raiz, rel: str, dados: bytes, *, modo: int = 0o600) -> bool:
    partes = _validar_rel(raiz.tipo, rel)
    _autorizar(raiz.tipo, rel, partes, "criar")
    cad = _pais(raiz, rel, partes)
    if cad is None:
        raise _recusa("erro_es", raiz.tipo, rel, FileNotFoundError(errno.ENOENT, "pasta"))
    try:
        try:
            fd = _abrir(cad, raiz.tipo, rel, partes[-1], "criar", mode=modo)
        except FileExistsError:
            return False
        try:
            if POSIX:
                os.fchmod(fd, modo)
            _escrever_tudo(fd, dados)
            os.fsync(fd)
        except BaseException:
            _fechar_fd(fd)
            try:
                _unlink_nome(cad, partes[-1])
            except OSError:
                pass
            raise
        _fechar_fd(fd)
        return True
    finally:
        cad.fechar()


@_converte
def anexar(raiz: Raiz, rel: str, dados: bytes, *, teto_arquivo: int) -> None:
    partes = _validar_rel(raiz.tipo, rel)
    _autorizar(raiz.tipo, rel, partes, "anexar")
    cad = _pais(raiz, rel, partes, criar=False)
    if cad is None:
        raise _recusa("erro_es", raiz.tipo, rel, FileNotFoundError(errno.ENOENT, "pasta"))
    try:
        fd = _abrir(cad, raiz.tipo, rel, partes[-1], "anexar", mode=0o600)
        rotacionou = False
        try:
            st = _checar_fd(fd, raiz.tipo, rel, dono=raiz._exige_dono)
            if st.st_size + len(dados) > teto_arquivo:
                rotacionou = True
                manter = max(0, min(st.st_size, teto_arquivo // 2))
                os.lseek(fd, st.st_size - manter, os.SEEK_SET)
                cauda = _ler_ate(fd, manter)
                if st.st_size - manter > 0 and b"\n" in cauda:
                    cauda = cauda.split(b"\n", 1)[1]  # descarta a linha cortada no inicio
                novo = (cauda + dados)[-teto_arquivo:]
            else:
                os.lseek(fd, 0, os.SEEK_END)
                _escrever_tudo(fd, dados)
        finally:
            _fechar_fd(fd)
        if rotacionou:
            _gravar_registrado_sem_registro(raiz, cad, rel, partes[-1], novo)
    finally:
        cad.fechar()


def _gravar_registrado_sem_registro(raiz: Raiz, cad: _Cadeia, rel: str, folha: str,
                                    dados: bytes) -> None:
    """Rotacao do log: a substituicao e a mesma operacao, ja autorizada pelo anexar."""
    _substituir_em(raiz, cad, rel, folha, dados, True)


@_converte
def remover(raiz: Raiz, rel: str) -> bool:
    partes = _validar_rel(raiz.tipo, rel)
    _autorizar(raiz.tipo, rel, partes, "remover")
    achado = _meta_da_folha(raiz, rel, partes)
    if achado is None:
        return False
    cad, fd = achado
    try:
        classe = _classe(os.fstat(fd))
    finally:
        _fechar_fd(fd)
    try:
        if classe == "link":
            raise _recusa("link", raiz.tipo, rel)
        if classe != "arquivo":
            raise _recusa("nao_regular", raiz.tipo, rel)
        try:
            _unlink_nome(cad, partes[-1])
        except FileNotFoundError:
            return False
        return True
    finally:
        cad.fechar()


@_converte
def garantir_pasta(raiz: Raiz, rel: str, *, modo: int = 0o700) -> None:
    partes = _validar_rel(raiz.tipo, rel)
    _autorizar(raiz.tipo, rel, partes, "pasta")
    cad = _cadeia(raiz, rel, partes, criar=True, modo=modo)
    if cad is not None:
        cad.fechar()


def copiar_para(origem: Raiz, rel: str, destino: Raiz, rel_destino: str, *, teto: int,
                exigir_dono: bool = True) -> None:
    partes_origem = _validar_rel(origem.tipo, rel)
    _autorizar(origem.tipo, rel, partes_origem, "copiar")
    dados = _ler(origem, rel, teto, "copiar", dono=exigir_dono)
    if dados is None:
        return
    partes_destino = _validar_rel(destino.tipo, rel_destino)
    _autorizar(destino.tipo, rel_destino, partes_destino, "copiar")
    _gravar_registrado(destino, rel_destino, partes_destino, dados, True)


def remover_arvore(raiz: Raiz) -> None:
    if raiz.tipo != "sombra":
        raise _recusa("fora_da_raiz", raiz.tipo, "")
    _autorizar(raiz.tipo, "", [], "remover_arvore")
    cad = _Cadeia(raiz._aberta(), raiz._caminho, [])
    _esvazia(raiz, cad)
    raiz.fechar()
    os.rmdir(raiz._caminho)


def _esvazia(raiz: Raiz, cad: _Cadeia) -> None:
    for nome in _nomes(raiz, cad, "", TETO_ENTRADAS):
        st = _stat_nome(cad, nome)
        if _classe(st) == "pasta":
            sub = _filho(raiz, cad, nome, nome)
            try:
                _esvazia(raiz, sub)
            finally:
                sub.fechar()
            if POSIX:
                os.rmdir(nome, dir_fd=cad.fd)
            else:
                os.rmdir(os.path.join(cad.caminho, nome))
        else:
            _unlink_nome(cad, nome)  # link e removido como link, nunca seguido


class Trava:
    """Trava exclusiva por flock (POSIX) ou msvcrt.locking (Windows). Sem truncar
    e sem criar por caminho: a folha e aberta sem seguir link (achado 1)."""

    def __init__(self, raiz: Raiz, rel: str, *, timeout: float, intervalo: float = 0.05):
        self._raiz = raiz
        self._rel = rel
        self._timeout = timeout
        self._intervalo = intervalo
        self._cad: _Cadeia | None = None
        self._fd: int | None = None

    def __enter__(self) -> Self:
        partes = _validar_rel(self._raiz.tipo, self._rel)
        _autorizar(self._raiz.tipo, self._rel, partes, "travar")
        cad = _pais(self._raiz, self._rel, partes)
        if cad is None:
            raise _recusa("erro_es", self._raiz.tipo, self._rel,
                          FileNotFoundError(errno.ENOENT, "pasta"))
        try:
            fd = _abrir(cad, self._raiz.tipo, self._rel, partes[-1], "trava", mode=0o600)
            try:
                _checar_fd(fd, self._raiz.tipo, self._rel, dono=self._raiz._exige_dono)
            except BaseException:
                _fechar_fd(fd)
                raise
            prazo = time.monotonic() + self._timeout
            while True:
                try:
                    self._tranca(fd)
                    break
                except OSError:
                    if time.monotonic() >= prazo:
                        _fechar_fd(fd)
                        raise TimeoutError(f"trava ocupada: {self._rel}")
                    time.sleep(self._intervalo)
        except BaseException:
            cad.fechar()
            raise
        self._fd, self._cad = fd, cad
        return self

    def _tranca(self, fd: int) -> None:
        if POSIX:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        else:
            import msvcrt
            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)

    def __exit__(self, *exc) -> bool:
        if self._fd is not None:
            _fechar_fd(self._fd)
            self._fd = None
        if self._cad is not None:
            self._cad.fechar()
            self._cad = None
        return False



# Tetos git_cru espelhados como literais (git_cru segue dono dos valores reais;
# a F2 trava a igualdade). Ver _LIMITE_* em git_cru.py.
_L_INDICE = 64 * 1024 * 1024
_L_CONFIG = 1024 * 1024
_L_PACKED = 4 * 1024 * 1024
_L_REF = 4096
_L_GITFILE = 4096
_L_ARQUIVO = 16 * 1024 * 1024
_MAX_BYTES_CHK = 1_000_000

REGISTRO: tuple[Caminho, ...] = (
    Caminho("worktree", "TODO.md", frozenset({"tipo", "info", "ler", "substituir"}),
            TETOS["todo"], ("todo_sync", "todo_intake", "todo_fix", "todo_audit",
                            "todo_health", "todo_freshness", "session_signals")),
    Caminho("worktree", ".tab_pendencias.ini", frozenset({"tipo", "ler"}), TETOS["config"],
            ("todo_lib", "todo_intake", "todo_audit", "wsjf")),
    Caminho("worktree", ".tab-staleness.json", frozenset({"ler"}), TETOS["config"],
            ("reminder_topo",)),
    Caminho("worktree", ".no_mdash.json", frozenset({"tipo", "ler"}), TETOS["config"],
            ("no_mdash_staged", "no_mdash")),
    Caminho("worktree", ".bigtech-porte", frozenset({"tipo"}), 0, ("reminder_topo",)),
    Caminho("worktree", "inbox", frozenset({"listar", "pasta"}), 0,
            ("concurrent_inbox", "todo_migrate_inbox"), dono_pasta=True),
    Caminho("worktree", "inbox/*.md", frozenset({"ler", "criar", "remover"}), TETOS["inbox"],
            ("concurrent_inbox",), dono_pasta=True),
    Caminho("worktree", "**/*.[mM][dD]", frozenset({"varrer", "ler"}), _MAX_BYTES_CHK,
            ("chk21",)),
    Caminho("worktree", ".git", frozenset({"tipo", "ler"}), _L_GITFILE, ("git_cru_descoberta",)),
    Caminho("worktree", "**", frozenset({"ler_rastreado"}), _L_ARQUIVO,
            ("git_cru_entradas",)),
    Caminho("sem_repo", "TODO.md", frozenset({"tipo", "info", "ler", "substituir", "travar"}),
            TETOS["todo"], ("todo_lib",)),
    Caminho("sem_repo", ".tab_pendencias.ini", frozenset({"tipo", "ler"}), TETOS["config"],
            ("todo_lib", "todo_intake", "todo_audit", "wsjf")),
    Caminho("sem_repo", "inbox", frozenset({"listar", "pasta"}), 0,
            ("concurrent_inbox",), dono_pasta=True),
    Caminho("sem_repo", "inbox/*.md", frozenset({"ler", "criar", "remover"}), TETOS["inbox"],
            ("concurrent_inbox",), dono_pasta=True),
    Caminho("sem_repo", "**/*.[mM][dD]", frozenset({"varrer", "ler"}), _MAX_BYTES_CHK,
            ("chk21",)),
    Caminho("sem_repo", ".TODO.md.lock", frozenset({"travar"}), 0, ("lock",)),
    Caminho("gitdir", "todo-sync-ref", frozenset({"tipo", "ler", "substituir"}), TETOS["ref"],
            ("todo_sync",)),
    Caminho("gitdir", "todo-freshness.log", frozenset({"ler", "anexar"}), TETOS["log"],
            ("todo_freshness", "todo_health")),
    # Secao 11.2 e 12.1 (indice pela porta): so ler no gitdir, sem tipo, info, listar, copiar.
    # Nomes fechados: sharedindex hex 40 ou 64 em UMA linha re:; locks so index.lock e
    # next-index-<digitos>.lock (regex, nunca glob solto).
    Caminho("gitdir", "index", frozenset({"ler"}), _L_INDICE, ("git_cru_sombra",)),
    Caminho("gitdir", "index.lock", frozenset({"ler"}), _L_INDICE, ("git_cru_sombra",)),
    Caminho("gitdir", r"re:next-index-[0-9]+\.lock", frozenset({"ler"}), _L_INDICE,
            ("git_cru_sombra",)),
    Caminho("gitdir", r"re:sharedindex\.(?:[0-9a-f]{40}|[0-9a-f]{64})", frozenset({"ler"}),
            _L_INDICE, ("git_cru_sombra",)),
    Caminho("gitdir", "HEAD", frozenset({"ler"}), _L_GITFILE, ("git_cru_entradas",)),
    Caminho("gitdir", "commondir", frozenset({"ler"}), _L_GITFILE, ("git_cru_entradas",)),
    Caminho("gitdir", "gitdir", frozenset({"ler"}), _L_GITFILE, ("git_cru_entradas",)),
    Caminho("commondir", "config", frozenset({"tipo", "ler"}), _L_CONFIG,
            ("git_cru_sombra",)),
    Caminho("commondir", "packed-refs", frozenset({"tipo", "ler"}), _L_PACKED,
            ("git_cru_sombra",)),
    Caminho("commondir", "refs/**", frozenset({"tipo", "ler"}), _L_REF,
            ("git_cru_sombra",)),
    Caminho("commondir", "shallow", frozenset({"tipo", "ler"}), _L_REF,
            ("git_cru_sombra",)),
    Caminho("commondir", "objects/**", frozenset({"varrer"}), 0, ("git_cru_entradas",)),
    Caminho("commondir", "objects/info/alternates", frozenset({"tipo"}), 0,
            ("git_cru_entradas",)),
    Caminho("commondir", "objects/info/http-alternates", frozenset({"tipo"}), 0,
            ("git_cru_entradas",)),
    Caminho("commondir", "objects", frozenset({"tipo"}), 0, ("git_cru_entradas",)),
    Caminho("commondir", "reftable", frozenset({"tipo"}), 0, ("git_cru_descoberta",)),
    Caminho("commondir", "info/grafts", frozenset({"tipo"}), 0, ("git_cru_entradas",)),
    Caminho("commondir", "worktrees/*/gitdir", frozenset({"ler"}), _L_GITFILE,
            ("git_cru_entradas",)),
    Caminho("commondir", "tab-pendencias", frozenset({"pasta", "listar"}), 0, ("journal_escrever",)),
    Caminho("commondir", "tab-pendencias/intake-journal", frozenset({"pasta", "listar"}), 0,
            ("journal_escrever", "journal_listar")),
    Caminho("commondir", "tab-pendencias/todo.write.lock", frozenset({"travar"}), 0, ("lock",)),
    Caminho("commondir", "tab-pendencias/intake-journal/*.json",
            frozenset({"ler", "substituir", "remover"}), TETOS["journal"],
            ("journal_escrever", "journal_listar")),
    Caminho("estado", "*.json",
            frozenset({"listar", "info", "ler", "criar", "substituir", "remover"}),
            TETOS["estado"], ("reminder_sessionstart", "reminder_userprompt")),
    Caminho("estado", "claude-tab-sess-*.json",
            frozenset({"listar", "info", "ler", "criar", "substituir", "remover"}),
            TETOS["estado"], ("reminder_sessionstart",)),
    Caminho("licenca", "licenca_*.json", frozenset({"ler"}), TETOS["licenca"],
            ("no_mdash",)),
    # Folha dada pelo operador. Desvio registrado no relatorio da F1: "tipo" entra
    # porque o irmao do no_mdash (excecao_de_origem) precisa de tipo antes de ler.
    Caminho("operador", "*", frozenset({"tipo", "ler", "substituir"}), TETOS["todo"],
            ("todo_audit", "todo_intake", "todo_migrate_inbox", "no_mdash")),
    Caminho("sombra", "config", frozenset({"criar"}), 0, ("git_cru_sombra",)),
    Caminho("sombra", "HEAD", frozenset({"criar"}), 0, ("git_cru_sombra",)),
    Caminho("sombra", "shallow", frozenset({"criar"}), 0, ("git_cru_sombra",)),
    Caminho("sombra", "objects", frozenset({"pasta"}), 0, ("git_cru_sombra",)),
    Caminho("sombra", "refs", frozenset({"pasta"}), 0, ("git_cru_sombra",)),
    Caminho("sombra", "index", frozenset({"criar"}), _L_INDICE, ("git_cru_sombra",)),
    Caminho("sombra", r"re:sharedindex\.(?:[0-9a-f]{40}|[0-9a-f]{64})", frozenset({"criar"}),
            _L_INDICE, ("git_cru_sombra",)),
    Caminho("sombra", "", frozenset({"remover_arvore"}), 0, ("git_cru_sombra",)),
)

# Traco de operacoes (raiz.tipo, rel, op). None em producao; o teste liga para provar
# completude (C2 da secao 7.2).
TRILHA: list | None = None
