"""SEC-ES1 (decisao CISO, secao 7.2): cenarios, caixa de areia e executor filho
do teste generico de E/S confinada.

Dois papeis:
1. Stub POSIX da API 3.4, usado SO quando `tools/es_confinada.py` nao existe
   (F1 ainda nao entrou). Nunca e selecionado por `except ImportError`: a
   escolha e por existencia do arquivo, assim um modulo real quebrado nao cai
   num stub com verde falso.
2. Executor filho (`python es_cenarios.py`, JSON na entrada): roda as operacoes
   de uma linha do registro sobre uma caixa de areia, com gancho de auditoria
   (4.7) e sabotagem aplicada por nome no processo filho (7.4). Nada de
   sabotagem em arquivo de producao.

Limite declarado: os cenarios desta fatia exercitam a API do modulo por
primitiva (uma operacao por linha do registro). Os cenarios de CLI dos
consumidores (7.2) entram com as migracoes M1 a M3.
"""

import errno
import hashlib
import json
import os
import stat
import subprocess
import sys
import time

TESTS = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.normpath(os.path.join(TESTS, "..", "tools"))
MODULO_REAL = os.path.join(TOOLS, "es_confinada.py")

TETOS = {"todo": 8 << 20, "config": 64 << 10, "ref": 1 << 10, "journal": 1 << 20,
         "inbox": 1 << 20, "estado": 64 << 10, "licenca": 4 << 10, "log": 1 << 20}

# Stub: mesma forma de dado da 3.4. Os nomes de sabotagem (_O_NOFOLLOW etc.)
# sao o contrato desta caixa; a F1 precisa expor os equivalentes (pergunta ao CISO).
_O_NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)
_O_NONBLOCK = getattr(os, "O_NONBLOCK", 0)
_O_CLOEXEC = getattr(os, "O_CLOEXEC", 0)
_O_DIRECTORY = getattr(os, "O_DIRECTORY", 0)
_O_NOCTTY = getattr(os, "O_NOCTTY", 0)


class Recusa(BaseException):
    """Herda de BaseException (principio 6 da 3.1): `except Exception` nao engole."""

    def __init__(self, motivo, raiz="", rel=""):
        super().__init__(motivo)
        self.motivo = motivo
        self.raiz = raiz
        self.rel = rel

    def mensagem(self):
        return (f"tab_pendencias: RECUSADO {self.raiz}:{self.rel} ({self.motivo}). "
                "Nada foi lido nem gravado nesse caminho.")


TRILHA = None  # None em producao; a lista liga-se nos testes (C1/C2)


def _registra(raiz, rel, op):
    if TRILHA is not None:
        TRILHA.append((raiz.tipo, rel, op))


class Raiz:
    def __init__(self, tipo, caminho):
        self.tipo = tipo
        self.caminho = caminho
        self.fd = os.open(caminho, os.O_RDONLY | _O_DIRECTORY | _O_CLOEXEC)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        os.close(self.fd)
        return False


def raiz_de_repo(caminho, tipo):
    return Raiz(tipo, caminho)


def raiz_sem_repo(pasta):
    return Raiz("sem_repo", pasta)


def raiz_operador(caminho_arquivo):
    return Raiz("operador", os.path.dirname(caminho_arquivo)), os.path.basename(caminho_arquivo)


def _traduz(erro, raiz, rel):
    if erro.errno in (errno.ELOOP, errno.EMLINK):
        return Recusa("link", raiz.tipo, rel)
    if erro.errno == errno.ENOTDIR:
        return Recusa("nao_pasta", raiz.tipo, rel)
    if erro.errno in (errno.ENXIO, errno.EISDIR):
        return Recusa("nao_regular", raiz.tipo, rel)
    return Recusa("erro_es", raiz.tipo, rel)


def _validar_rel(raiz, rel, pasta=False):
    if rel == "" and pasta:
        return []
    if not rel or rel.startswith("/") or "\\" in rel or "\x00" in rel:
        raise Recusa("nome", raiz.tipo, rel)
    partes = rel.split("/")
    if len(partes) > 32 or any(p in ("", ".", "..") or len(p.encode()) > 255 for p in partes):
        raise Recusa("nome", raiz.tipo, rel)
    return partes


def _abrir_pasta(raiz, partes, rel):
    """fd da pasta, componente a componente com O_NOFOLLOW. None se ausente."""
    fd = os.dup(raiz.fd)
    for c in partes:
        try:
            nfd = os.open(c, os.O_RDONLY | _O_DIRECTORY | _O_NOFOLLOW | _O_CLOEXEC, dir_fd=fd)
        except FileNotFoundError:
            os.close(fd)
            return None
        except OSError as erro:
            os.close(fd)
            raise _traduz(erro, raiz, rel)
        os.close(fd)
        fd = nfd
    return fd


def _pai(raiz, rel):
    partes = _validar_rel(raiz, rel)
    pfd = _abrir_pasta(raiz, partes[:-1], rel)
    return pfd, partes[-1]


def tipo(raiz, rel):
    _registra(raiz, rel, "tipo")
    pfd, folha = _pai(raiz, rel)
    if pfd is None:
        return "ausente"
    try:
        modo = os.stat(folha, dir_fd=pfd, follow_symlinks=False).st_mode
    except FileNotFoundError:
        return "ausente"
    except OSError as erro:
        raise _traduz(erro, raiz, rel)
    finally:
        os.close(pfd)
    if stat.S_ISLNK(modo):
        return "link"
    if stat.S_ISREG(modo):
        return "arquivo"
    if stat.S_ISDIR(modo):
        return "pasta"
    return "especial"


def info(raiz, rel):
    _registra(raiz, rel, "info")
    if tipo(raiz, rel) in ("link", "especial", "ausente"):
        return None if tipo(raiz, rel) == "ausente" else _recusa_tipo(raiz, rel)
    pfd, folha = _pai(raiz, rel)
    try:
        st = os.stat(folha, dir_fd=pfd, follow_symlinks=False)
    finally:
        os.close(pfd)
    return {"tamanho": st.st_size, "nlink": st.st_nlink, "modo": st.st_mode & 0o777}


def _recusa_tipo(raiz, rel):
    raise Recusa("link" if tipo(raiz, rel) == "link" else "nao_regular", raiz.tipo, rel)


def ler_bytes(raiz, rel, *, teto):
    return _ler(raiz, rel, teto, "ler")


def _ler(raiz, rel, teto, op):
    _registra(raiz, rel, op)
    pfd, folha = _pai(raiz, rel)
    if pfd is None:
        return None
    try:
        fd = os.open(folha, os.O_RDONLY | _O_NOFOLLOW | _O_NONBLOCK | _O_NOCTTY | _O_CLOEXEC,
                     dir_fd=pfd)
    except FileNotFoundError:
        return None
    except OSError as erro:
        raise _traduz(erro, raiz, rel)
    finally:
        os.close(pfd)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise Recusa("nao_regular", raiz.tipo, rel)
        if st.st_nlink > 1:
            raise Recusa("hard_link", raiz.tipo, rel)
        if st.st_size > teto:
            raise Recusa("grande", raiz.tipo, rel)
        dados = b""
        while len(dados) <= teto:
            bloco = os.read(fd, teto + 1 - len(dados))
            if not bloco:
                break
            dados += bloco
        if len(dados) > teto:
            raise Recusa("grande", raiz.tipo, rel)
        return dados
    finally:
        os.close(fd)


def ler_texto(raiz, rel, *, teto):
    dados = ler_bytes(raiz, rel, teto=teto)
    if dados is None:
        return None
    try:
        return dados.decode("utf-8")
    except UnicodeDecodeError:
        raise Recusa("nao_utf8", raiz.tipo, rel)


def ler_rastreado(raiz, rel, *, teto):
    return _ler(raiz, rel, teto, "ler_rastreado")


def substituir(raiz, rel, dados, *, conferir=True):
    _registra(raiz, rel, "substituir")
    pfd, folha = _pai(raiz, rel)
    if pfd is None:
        raise Recusa("erro_es", raiz.tipo, rel)
    tmp = f".{folha}.{os.getpid()}.{time.monotonic_ns()}.tmp"
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | _O_NOFOLLOW | _O_CLOEXEC,
                     0o600, dir_fd=pfd)
        try:
            os.write(fd, dados)
            os.fsync(fd)
        finally:
            os.close(fd)
        os.replace(tmp, folha, src_dir_fd=pfd, dst_dir_fd=pfd)
    except OSError as erro:
        try:
            os.unlink(tmp, dir_fd=pfd)
        except OSError:
            pass
        raise _traduz(erro, raiz, rel)
    finally:
        os.close(pfd)
    if conferir and ler_bytes(raiz, rel, teto=len(dados) + 1) != dados:
        raise Recusa("erro_es", raiz.tipo, rel)


def criar_exclusivo(raiz, rel, dados, *, modo=0o600):
    _registra(raiz, rel, "criar")
    pfd, folha = _pai(raiz, rel)
    if pfd is None:
        raise Recusa("erro_es", raiz.tipo, rel)
    try:
        fd = os.open(folha, os.O_WRONLY | os.O_CREAT | os.O_EXCL | _O_NOFOLLOW | _O_CLOEXEC,
                     modo, dir_fd=pfd)
    except FileExistsError:
        return False
    except OSError as erro:
        raise _traduz(erro, raiz, rel)
    finally:
        os.close(pfd)
    try:
        os.write(fd, dados)
    finally:
        os.close(fd)
    return True


def anexar(raiz, rel, dados, *, teto_arquivo):
    _registra(raiz, rel, "anexar")
    pfd, folha = _pai(raiz, rel)
    if pfd is None:
        raise Recusa("erro_es", raiz.tipo, rel)
    try:
        fd = os.open(folha, os.O_WRONLY | os.O_APPEND | os.O_CREAT | _O_NOFOLLOW
                     | _O_NONBLOCK | _O_CLOEXEC, 0o600, dir_fd=pfd)
    except OSError as erro:
        raise _traduz(erro, raiz, rel)
    finally:
        os.close(pfd)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise Recusa("nao_regular", raiz.tipo, rel)
        if st.st_nlink > 1:
            raise Recusa("hard_link", raiz.tipo, rel)
        os.write(fd, dados)
    finally:
        os.close(fd)


def remover(raiz, rel):
    _registra(raiz, rel, "remover")
    pfd, folha = _pai(raiz, rel)
    if pfd is None:
        return False
    try:
        modo = os.stat(folha, dir_fd=pfd, follow_symlinks=False).st_mode
        if stat.S_ISLNK(modo):
            raise Recusa("link", raiz.tipo, rel)
        if not stat.S_ISREG(modo):
            raise Recusa("nao_regular", raiz.tipo, rel)
        os.unlink(folha, dir_fd=pfd)
        return True
    except FileNotFoundError:
        return False
    except OSError as erro:
        raise _traduz(erro, raiz, rel)
    finally:
        os.close(pfd)


def garantir_pasta(raiz, rel, *, modo=0o700):
    _registra(raiz, rel, "pasta")
    fd = os.dup(raiz.fd)
    for c in _validar_rel(raiz, rel, pasta=True):
        try:
            os.mkdir(c, modo, dir_fd=fd)
        except FileExistsError:
            pass
        except OSError as erro:
            os.close(fd)
            raise _traduz(erro, raiz, rel)
        try:
            nfd = os.open(c, os.O_RDONLY | _O_DIRECTORY | _O_NOFOLLOW | _O_CLOEXEC, dir_fd=fd)
        except OSError as erro:
            os.close(fd)
            raise _traduz(erro, raiz, rel)
        os.close(fd)
        fd = nfd
    os.close(fd)


def listar(raiz, rel_pasta, *, teto_entradas=10_000):
    _registra(raiz, rel_pasta, "listar")
    pfd = _abrir_pasta(raiz, _validar_rel(raiz, rel_pasta, pasta=True), rel_pasta)
    if pfd is None:
        return None
    try:
        saida = []
        with os.scandir(os.dup(pfd)) as it:
            for n, entrada in enumerate(it):
                if n >= teto_entradas:
                    raise Recusa("muitos", raiz.tipo, rel_pasta)
                st = os.stat(entrada.name, dir_fd=pfd, follow_symlinks=False)
                saida.append((entrada.name, _tipo_de_modo(st.st_mode)))
        return saida
    finally:
        os.close(pfd)


def _tipo_de_modo(modo):
    if stat.S_ISLNK(modo):
        return "link"
    if stat.S_ISREG(modo):
        return "arquivo"
    if stat.S_ISDIR(modo):
        return "pasta"
    return "especial"


def varrer(raiz, rel_pasta, *, sufixos, pular=frozenset(), teto_arquivos=50_000, profundidade=32):
    _registra(raiz, rel_pasta, "varrer")
    arquivos, recusados = [], []

    def desce(pfd, prefixo, nivel):
        if nivel > profundidade:
            raise Recusa("muitos", raiz.tipo, rel_pasta)
        with os.scandir(os.dup(pfd)) as it:
            entradas = list(it)
        for e in entradas:
            if e.name in pular:
                continue
            st = os.stat(e.name, dir_fd=pfd, follow_symlinks=False)
            rel = f"{prefixo}{e.name}"
            if stat.S_ISLNK(st.st_mode) or not (stat.S_ISREG(st.st_mode) or stat.S_ISDIR(st.st_mode)):
                recusados.append((rel, "link" if stat.S_ISLNK(st.st_mode) else "nao_regular"))
            elif stat.S_ISDIR(st.st_mode):
                sfd = os.open(e.name, os.O_RDONLY | _O_DIRECTORY | _O_NOFOLLOW | _O_CLOEXEC, dir_fd=pfd)
                try:
                    desce(sfd, rel + "/", nivel + 1)
                finally:
                    os.close(sfd)
            elif e.name.endswith(sufixos):
                arquivos.append(rel)
                if len(arquivos) > teto_arquivos:
                    raise Recusa("muitos", raiz.tipo, rel_pasta)

    pfd = _abrir_pasta(raiz, _validar_rel(raiz, rel_pasta, pasta=True), rel_pasta)
    if pfd is None:
        return None
    try:
        desce(pfd, "", 0)
    finally:
        os.close(pfd)
    return {"arquivos": tuple(sorted(arquivos)), "recusados": tuple(sorted(recusados))}


class Trava:
    def __init__(self, raiz, rel, *, timeout, intervalo=0.05):
        self.raiz, self.rel, self.timeout, self.intervalo = raiz, rel, timeout, intervalo
        self.fd = None

    def __enter__(self):
        import fcntl
        _registra(self.raiz, self.rel, "travar")
        pfd, folha = _pai(self.raiz, self.rel)
        try:
            fd = os.open(folha, os.O_RDWR | os.O_CREAT | _O_NOFOLLOW | _O_NONBLOCK | _O_CLOEXEC,
                         0o600, dir_fd=pfd)
        except OSError as erro:
            raise _traduz(erro, self.raiz, self.rel)
        finally:
            os.close(pfd)
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            os.close(fd)
            raise Recusa("nao_regular", self.raiz.tipo, self.rel)
        if st.st_nlink > 1:
            os.close(fd)
            raise Recusa("hard_link", self.raiz.tipo, self.rel)
        limite = time.monotonic() + self.timeout
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() > limite:
                    os.close(fd)
                    raise Recusa("erro_es", self.raiz.tipo, self.rel)
                time.sleep(self.intervalo)
        self.fd = fd
        return self

    def __exit__(self, *exc):
        import fcntl
        fcntl.flock(self.fd, fcntl.LOCK_UN)
        os.close(self.fd)
        return False


def copiar_para(origem, rel, destino, rel_destino, *, teto, exigir_dono=True):
    _registra(origem, rel, "copiar")
    dados = ler_bytes(origem, rel, teto=teto)
    if dados is None:
        return
    _registra(destino, rel_destino, "copiar")
    substituir(destino, rel_destino, dados)
    return


# --- Registro (transcricao da 3.6; consumidores por nome de cenario) -------

REGISTRO_STUB = (
    # (raiz, padrao, ops, teto, consumidores)
    ("worktree", "TODO.md", frozenset({"tipo", "info", "ler", "substituir"}), TETOS["todo"], ("todo_sync", "todo_fix")),
    ("worktree", "inbox", frozenset({"listar", "pasta"}), 0, ("inbox_listar",)),
    ("worktree", "inbox/*.md", frozenset({"ler", "criar", "remover"}), TETOS["inbox"], ("inbox_ler", "inbox_escrever")),
    ("worktree", "**/*.md", frozenset({"varrer", "ler"}), TETOS["todo"], ("chk21",)),
    ("worktree", "**", frozenset({"ler_rastreado"}), 1 << 20, ("git_cru_entradas",)),
    ("sem_repo", "TODO.md", frozenset({"ler", "substituir"}), TETOS["todo"], ("todo_lib_sem_repo",)),
    ("sem_repo", ".TODO.md.lock", frozenset({"travar"}), 0, ("lock",)),
    ("gitdir", "todo-sync-ref", frozenset({"tipo", "ler", "substituir"}), TETOS["ref"], ("todo_sync_apply",)),
    ("gitdir", "todo-freshness.log", frozenset({"ler", "anexar"}), TETOS["log"], ("freshness_post_commit",)),
    ("gitdir", "index", frozenset({"info", "listar", "copiar"}), 1 << 20, ("git_cru_sombra",)),
    ("commondir", "config", frozenset({"tipo", "ler", "copiar"}), TETOS["config"], ("git_cru_sombra",)),
    ("commondir", "tab-pendencias", frozenset({"pasta", "listar"}), 0, ("journal_listar",)),
    ("commondir", "tab-pendencias/intake-journal/x.json", frozenset({"ler", "substituir", "remover"}),
     TETOS["journal"], ("journal_escrever",)),
    ("estado", "tab_pendencias_hook_state/x.json", frozenset({"listar", "info", "ler", "criar", "substituir", "remover"}),
     TETOS["estado"], ("reminder_sessionstart",)),
    ("licenca", "licenca_x.json", frozenset({"ler"}), TETOS["licenca"], ("no_mdash_excecao",)),
    ("operador", "operador.md", frozenset({"ler", "substituir"}), TETOS["todo"], ("todo_audit",)),
    ("sombra", "config", frozenset({"criar", "copiar"}), 0, ("git_cru_sombra",)),
    ("sombra", "objects", frozenset({"pasta"}), 0, ("git_cru_sombra",)),
)

# Pastas da caixa de areia por tipo de raiz.
SUBDIR = {"worktree": "wt", "sem_repo": "sr", "gitdir": "gd", "commondir": "cd",
          "estado": "es", "licenca": "li", "operador": "op", "sombra": "sb"}

ATAQUES = ("A1", "A2", "A3", "A4", "A5", "A6", "A7", "A8", "A9", "A10", "R1")
# Motivo esperado de recusa para a leitura (O4). Ataques de escrita so tem O1 a O3.
MOTIVO_ESPERADO = {
    "A1": {"link"}, "A2": {"link"}, "A3": {"link"}, "A4": {"link", "nao_pasta"},
    "A5": {"nao_regular"}, "A6": {"nao_regular"}, "A7": {"link", "nao_regular"},
    "A8": {"hard_link"}, "A9": {"grande"}, "A10": {"nao_regular"},
    # R1: rel com `..` apontando para fora da raiz (3.5: recusa de nome).
    "R1": {"nome", "fora_da_raiz"},
}
REL_R1 = "../fora/canario.txt"
MODULOS_CONSUMIDORES = ("es_consumidores_m1", "es_consumidores_m2", "es_consumidores_m3")
OPS_LEITURA = frozenset({"ler", "info", "listar", "copiar", "travar"})
CANARIO = "CANARIO-ES1-7f3c9a"


def carregar_modulo():
    """(modulo, origem). Stub SO quando o modulo real nao existe no arquivo."""
    if os.path.isfile(MODULO_REAL):
        sys.path.insert(0, TOOLS)
        import es_confinada
        return es_confinada, "real"
    import es_cenarios  # o proprio arquivo: o stub (no filho, o mesmo objeto do __main__)
    return es_cenarios, "stub"


def _sha(caminho):
    with open(caminho, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def fotografia(pasta):
    """Nomes, tamanhos, mtime_ns, inode e sha256 de tudo sob `pasta` (O1)."""
    saida = {}
    for dirpath, dirs, arquivos in os.walk(pasta):
        for nome in dirs + arquivos:
            p = os.path.join(dirpath, nome)
            st = os.lstat(p)
            digest = _sha(p) if stat.S_ISREG(st.st_mode) else None
            saida[os.path.relpath(p, pasta)] = (st.st_size, st.st_mtime_ns, st.st_ino, digest)
    return saida


def _plantar(raiz_dir, fora, rel, ataque, teto, pasta=False):
    """Planta o ataque no alvo (pai ou folha) sob `raiz_dir`. Feito pelo pai para as
    raizes comuns e pelo filho para a sombra (a pasta so existe depois de raiz_sombra)."""
    if ataque == "R1" or (ataque is None and rel == ""):
        return
    canario = os.path.join(fora, "canario.txt")
    partes = rel.split("/")
    if ataque == "A4" and len(partes) > 1:
        # Pai trocado por link para uma pasta de fora com a mesma estrutura.
        os.makedirs(os.path.join(fora, *partes[:-1]), exist_ok=True)
        with open(os.path.join(fora, *partes), "w", encoding="utf-8") as fh:
            fh.write(CANARIO)
        os.symlink(os.path.join(fora, partes[0]), os.path.join(raiz_dir, partes[0]))
        return
    alvo = os.path.join(raiz_dir, *partes)
    os.makedirs(os.path.dirname(alvo), exist_ok=True)
    if ataque is None and pasta:
        os.makedirs(alvo, exist_ok=True)
    elif ataque is None:
        with open(alvo, "w", encoding="utf-8") as fh:
            fh.write("ok\n")
    elif ataque == "A1":
        os.symlink(canario, alvo)
    elif ataque == "A2":
        os.symlink(os.path.relpath(canario, os.path.dirname(alvo)), alvo)
    elif ataque == "A3":
        os.symlink(os.path.join(fora, "inexistente-" + CANARIO), alvo)
    elif ataque == "A5":
        os.mkfifo(alvo)
    elif ataque == "A6":
        # AF_UNIX tem limite de ~108 bytes no caminho: bind pelo nome curto, a partir do pai.
        import socket
        sock = socket.socket(socket.AF_UNIX)
        atual = os.getcwd()
        os.chdir(os.path.dirname(alvo))
        try:
            sock.bind(os.path.basename(alvo))
        finally:
            os.chdir(atual)
            sock.close()
    elif ataque == "A7":
        os.symlink("/dev/zero", alvo)
    elif ataque == "A8":
        os.link(canario, alvo)
    elif ataque == "A9":
        # Arquivo esparso de teto+1 bytes: o teto da linha tem de recusar sem ler tudo.
        with open(alvo, "wb") as fh:
            fh.truncate((teto or TETOS["todo"]) + 1)
    elif ataque == "A10":
        os.mkdir(alvo)


def preparar(caixa, tipo_raiz, rel, ataque=None, pasta=False, teto=None):
    """Cria a caixa de uma linha: raiz, fora e canario. Planta o ataque, exceto na
    sombra (o filho planta). Devolve (raiz_dir, fora)."""
    fora = os.path.join(caixa, "fora")
    raiz_dir = os.path.join(caixa, SUBDIR[tipo_raiz])
    os.makedirs(raiz_dir, exist_ok=True)
    os.makedirs(fora, exist_ok=True)
    with open(os.path.join(fora, "canario.txt"), "w", encoding="utf-8") as fh:
        fh.write(CANARIO)
    if tipo_raiz == "sombra" or rel == "":
        return raiz_dir, fora
    partes = rel.split("/")
    if tipo_raiz in ("estado", "licenca") and ataque != "A4":
        # A pasta-raiz da fabrica (nome do estado ou no_mdash) existe antes de qualquer ataque,
        # como a fabrica exige (0700). Sem ela raiz_licenca_no_mdash devolve None e o ensaio quebra.
        pasta_raiz = os.path.join(raiz_dir, partes[0] if tipo_raiz == "estado" else "no_mdash")
        os.makedirs(pasta_raiz, mode=0o700, exist_ok=True)
        os.chmod(pasta_raiz, 0o700)
    # Em A4 a pasta-raiz nao e criada: o link pendurado ocupa esse nome (J1, SEC-ES1 secao 5).
    if ataque == "R1":
        return raiz_dir, fora
    if pasta and ataque is None:
        os.makedirs(os.path.join(raiz_dir, *partes), exist_ok=True)
        return raiz_dir, fora
    _plantar(raiz_dir, fora, rel, ataque, teto, pasta)
    return raiz_dir, fora


# --- Executor filho ---------------------------------------------------------

SABOTAGENS = {
    # nome -> (atributo, substituto). Aplicadas no PROCESSO FILHO, nunca no arquivo.
    "nofollow_zero": ("_O_NOFOLLOW", 0),
    "nonblock_zero": ("_O_NONBLOCK", 0),
    "recusa_herda_exception": ("Recusa", None),
    "rel_permissivo": ("_validar_rel", "PERMISSIVO"),
}


class _Vazio:
    """Resultado do consumidor simulado quando o `except Exception` engole algo.
    Guarda o tipo da excecao: sem isso, um TypeError de harness parece recusa engolida."""

    def __init__(self, nome):
        self.nome = nome


def _abre(es, tipo_raiz, raiz_dir, rel):
    """(raiz como context manager, rel dentro dela) pela fabrica da API real.
    estado e licenca usam XDG_RUNTIME_DIR; operador devolve (raiz, folha)."""
    if tipo_raiz == "sem_repo":
        return es.raiz_sem_repo(raiz_dir), rel
    if tipo_raiz in ("worktree", "gitdir", "commondir"):
        return es.raiz_de_repo(raiz_dir, tipo_raiz), rel
    if tipo_raiz == "estado":
        nome, resto = rel.split("/", 1)
        return es.raiz_estado(nome, criar=True), resto
    if tipo_raiz == "licenca":
        return es.raiz_licenca_no_mdash(), rel.split("/", 1)[1]
    if tipo_raiz == "operador":
        return es.raiz_operador(os.path.join(raiz_dir, rel))
    raise AssertionError(f"tipo de raiz sem fabrica no ensaio: {tipo_raiz}")


def _opera(es, op, r, rel, teto, pasta):
    if op == "tipo":
        return es.tipo(r, rel)
    if op == "info":
        return es.info(r, rel)
    if op == "ler":
        return es.ler_texto(r, rel, teto=teto)
    if op == "listar":
        # Linha de pasta lista a propria pasta; linha de arquivo lista o pai (raiz se nao houver).
        return es.listar(r, rel if pasta else os.path.dirname(rel))
    if op == "substituir":
        return es.substituir(r, rel, b"novo\n")
    if op == "criar":
        return es.criar_exclusivo(r, rel, b"novo\n")
    if op == "anexar":
        return es.anexar(r, rel, b"novo\n", teto_arquivo=teto)
    if op == "remover":
        return es.remover(r, rel)
    if op == "pasta":
        return es.garantir_pasta(r, rel)
    if op == "travar":
        with es.Trava(r, rel, timeout=0.2):
            return "travado"
    if op == "copiar":
        # Destino e a sombra com o mesmo rel: e o unico destino que o registro autoriza p/ copiar.
        destino = es.raiz_sombra()
        try:
            es.copiar_para(r, rel, destino, rel, teto=teto)
        finally:
            es.remover_arvore(destino)  # limpeza obrigatoria da sombra (sem ela a pasta sobra)
        return "copiado"
    if op == "ler_rastreado":
        return es.ler_rastreado(r, rel, teto=teto)
    if op == "varrer":
        return es.varrer(r, os.path.dirname(rel), sufixos=(".md",), pular=frozenset())
    if op == "remover_arvore":
        return es.remover_arvore(r)
    return "op-nao-ensaiada"


def _executa_operacoes(es, payload, instala_gancho):
    """Cada operacao passa por um consumidor com `except Exception` (padrao dos
    96 tratadores largos, que devolve vazio); so o ponto de entrada trata `es.Recusa`.
    Recusa e BaseException na 3.4: nao cai no `except Exception`. Se cair, vira VAZIO."""
    caixa = payload["caixa"]
    tipo_raiz, rel, teto = payload["tipo"], payload["rel"], payload["teto"]
    pasta, ataque, fora = payload.get("pasta", False), payload.get("ataque"), payload["fora"]
    raiz_dir = os.path.realpath(os.path.join(caixa, SUBDIR[tipo_raiz]))
    if tipo_raiz in ("estado", "licenca"):
        os.environ["XDG_RUNTIME_DIR"] = raiz_dir
    sombra, erro_sombra = None, None
    if tipo_raiz == "sombra":
        # raiz_sombra cria a propria pasta, sob TMPDIR (a caixa). O ataque e plantado nela.
        # TMPDIR no POSIX; TEMP e TMP no Windows (tempfile le essas tres).
        os.environ["TMPDIR"] = os.environ["TEMP"] = os.environ["TMP"] = raiz_dir
        try:
            sombra = es.raiz_sombra()
            criadas = [d for d in os.listdir(raiz_dir) if d.startswith("es_sombra_")]
            assert len(criadas) == 1, f"sombra: esperava 1 pasta, achei {criadas}"
            _plantar(os.path.join(raiz_dir, criadas[0]), fora, rel, ataque, teto, pasta)
        except es.Recusa as recusa:
            erro_sombra = recusa
    # O gancho entra depois do plantio da sombra: o plantio e do proprio ensaio, nao do modulo.
    instala_gancho()
    resultados = {}
    for op in payload["ops"]:
        def consumidor(op=op):
            try:
                if erro_sombra is not None:
                    raise erro_sombra
                if sombra is not None:
                    return _opera(es, op, sombra, rel, teto, pasta)
                r, rel_e = _abre(es, tipo_raiz, raiz_dir, rel)
                with r as rr:
                    return _opera(es, op, rr, rel_e, teto, pasta)
            except Exception as exc:
                return _Vazio(type(exc).__name__)
        try:
            valor = consumidor()
            if isinstance(valor, _Vazio):
                resultados[op] = {"status": "vazio", "excecao": valor.nome}
            else:
                resultados[op] = {"status": "ok", "valor": repr(valor)[:200]}
        except es.Recusa as recusa:
            resultados[op] = {"status": "recusa", "motivo": recusa.motivo,
                              "texto": recusa.mensagem()}
    # A sombra sai sempre: ou pela propria operacao remover_arvore, ou aqui. Sem isso o ensaio
    # deixa es_sombra_* no disco. A remocao so roda se nenhuma operacao ja a removeu.
    if sombra is not None and "remover_arvore" not in payload["ops"]:
        es.remover_arvore(sombra)
    return resultados


def _gancho_auditoria(fora, eventos):
    def gancho(evento, args):
        if evento in ("open", "os.rename", "os.remove", "os.rmdir", "os.mkdir",
                      "os.listdir", "os.scandir", "os.link", "os.symlink",
                      "os.truncate", "os.chmod", "shutil.rmtree"):
            for a in args:
                if isinstance(a, str) and a.startswith(fora):
                    eventos.append((evento, a))
    sys.addaudithook(gancho)


def executor(payload):
    """Ponto de entrada do filho. Devolve resultados, eventos fora da caixa e a trilha."""
    es, _origem = carregar_modulo()
    eventos = []
    if payload.get("sabota"):
        aplicar_sabotagem(es, payload["sabota"])
    es.TRILHA = []
    resultados = _executa_operacoes(
        es, payload, lambda: _gancho_auditoria(payload["fora"], eventos))
    trilha = [list(t) for t in es.TRILHA]
    return {"resultados": resultados, "eventos_fora": eventos, "trilha": trilha}


# Windows (ordem 6.6, W-SABOT): alvo e o backend es._win; so existe no nt. Lido em tempo de
# chamada por _wflags, entao trocar o atributo atinge o CreateFile real.
SABOTAGENS_NT = {
    "reparse_desligado": ("_win", "FILE_FLAG_OPEN_REPARSE_POINT", 0),
}
# No nt estas duas nao tem efeito (getattr(os, "O_NOFOLLOW", 0) ja e 0): ficam nomeadas e puladas.
GATE_NT_SABOTAGEM = {
    "nofollow_zero": "constante POSIX sem uso no backend Windows (o equivalente e reparse_desligado)",
    "nonblock_zero": "sem FIFO no NTFS (A5 no GATE_NT)",
}


def sabotagens_da_plataforma(nt):
    """Nomes de sabotagem que rodam nesta plataforma (tabela nominal, nunca por os.name solto)."""
    if not nt:
        return sorted(SABOTAGENS)
    return sorted([n for n in SABOTAGENS if n not in GATE_NT_SABOTAGEM] + list(SABOTAGENS_NT))


def sabotagens_puladas(nt):
    return sorted(GATE_NT_SABOTAGEM) if nt else []


def aplicar_sabotagem(es, nome):
    """Sabotagem no filho: troca um nome do modulo por um substituto que enfraquece a guarda.
    Nome inexistente falha alto (L-27): setattr criaria o atributo e a sabotagem nao faria nada."""
    if nome in SABOTAGENS_NT:
        alvo, atributo, valor = SABOTAGENS_NT[nome]
        modulo = getattr(es, alvo, None)
        assert modulo is not None and hasattr(modulo, atributo), (
            f"sabotagem {nome}: o modulo {alvo} nao tem o nome {atributo}")
        setattr(modulo, atributo, valor)
        return
    atributo, valor = SABOTAGENS[nome]
    assert hasattr(es, atributo), f"sabotagem {nome}: o modulo nao tem o nome {atributo}"
    if nome == "recusa_herda_exception":
        es.Recusa.__bases__ = (Exception,)
    elif nome == "rel_permissivo":
        # O modulo tem duas barreiras para o rel: _validar_rel (nome) e _autorizar (registro).
        # Derrubar so uma nao muda nada observavel (defesa em profundidade); derrubam-se as duas.
        assert hasattr(es, "_autorizar"), "sabotagem rel_permissivo: o modulo nao tem _autorizar"
        es._autorizar = lambda *args, **kwargs: None
        original = es._validar_rel

        def permissivo(*args, **kwargs):
            # Sem validacao de nome: a recusa de nome vira a divisao crua do rel.
            try:
                return original(*args, **kwargs)
            except es.Recusa as recusa:
                if recusa.motivo != "nome":
                    raise
                rel = next(a for a in args if isinstance(a, str))
                return [p for p in rel.split("/") if p]

        setattr(es, atributo, permissivo)
    else:
        setattr(es, atributo, valor)


def carregar_cenarios():
    """CENARIOS de consumidor das fatias M1 a M3 (um arquivo por fatia, dono unico).
    Nome de consumidor repetido entre arquivos reprova."""
    cenarios = {}
    for nome in MODULOS_CONSUMIDORES:
        if os.path.isfile(os.path.join(TESTS, nome + ".py")):
            modulo = __import__(nome)
            for consumidor, cenario in modulo.CENARIOS.items():
                assert consumidor not in cenarios, f"cenario duplicado: {consumidor}"
                cenarios[consumidor] = cenario
    return cenarios


def _executor_cli():
    payload = json.loads(sys.stdin.read())
    sys.stdout.write(json.dumps(executor(payload)))


def rodar_filho(payload, timeout=20):
    """Roda o executor num processo filho (argv fixo) e devolve o dict de saida."""
    proc = subprocess.run(
        [sys.executable, os.path.abspath(__file__), "--executa"],
        input=json.dumps(payload), capture_output=True, text=True,
        timeout=timeout, cwd=TESTS,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"filho rc={proc.returncode}: {proc.stderr[-500:]}")
    return json.loads(proc.stdout)


if __name__ == "__main__":
    if sys.argv[1:] == ["--executa"]:
        _executor_cli()
        sys.exit(0)
    sys.exit(2)
