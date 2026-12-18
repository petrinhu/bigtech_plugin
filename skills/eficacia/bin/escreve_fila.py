# escreve_fila.py - anexa stdin a fila.md sob o flock do lock, sem seguir symlink (SEC-EF1, SEC-EF1b).
# Uso:
#   python3 -I escreve_fila.py <caminho-de-fila.md>             anexa stdin a fila.md sob o lock
#   python3 -I escreve_fila.py --com-lock <.fila.lock> -- CMD    roda CMD (filho) com o lock tomado
# Compartilhado pelos hooks de permissao e de pergunta (lider dormindo), por vigia.sh registrar,
# por vigia.sh check (desvios na fila) e por vigia.sh entregar. Na ordem:
#   1. diretorio de estado: abertura por fd com O_DIRECTORY|O_NOFOLLOW, fstat no fd (dono = uid,
#      modo 700; senao recusa). Dai em diante todas as operacoes usam dir_fd, sem caminho
#      (sem janela entre checagem e abertura: TOCTOU fechado);
#   2. .fila.lock: openat(dir_fd) com O_NOFOLLOW|O_NONBLOCK, fstat (regular, dono = uid),
#      flock exclusivo, sem O_TRUNC;
#   3. (anexar) fila.md: openat(dir_fd) com O_NOFOLLOW|O_NONBLOCK|O_APPEND, fstat (regular, dono = uid),
#      fchmod 600, escrita pelo fd. O_NONBLOCK impede que um FIFO trave o open(); o fstat recusa o que nao e arquivo.
#   3. (--com-lock) o filho roda com o lock tomado: o fd do lock e passado ao filho (pass_fds),
#      entao o lock so cai quando o filho sair, mesmo que o helper receba SIGTERM.
#      O rc do filho e devolvido; sinal no filho vira 128+n.
# O shell nao abre o lock: sem exec 9>, que seguia symlink e truncava o alvo. Qualquer falha
# sai com codigo 1 e um aviso curto em stderr (fail-closed).
import fcntl
import os
import stat
import subprocess
import sys


def recusa(msg, fim="entrada nao gravada"):
    sys.stderr.write(f"eficacia: {msg}; {fim}\n")
    sys.exit(1)


def abre_regular(dir_fd, nome, flags):
    # O_NONBLOCK: abrir um FIFO para escrita sem leitor falha (ENXIO) em vez de travar o hook.
    try:
        fd = os.open(nome, flags | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600, dir_fd=dir_fd)
    except OSError as e:
        recusa(f"{nome} e symlink ou nao abre ({e.strerror})")
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid():
            recusa(f"{nome} nao e arquivo regular do dono")
        # Arquivo regular nao usa O_NONBLOCK; tira o flag para nao afetar as escritas seguintes.
        fcntl.fcntl(fd, fcntl.F_SETFL, fcntl.fcntl(fd, fcntl.F_GETFL) & ~os.O_NONBLOCK)
    except OSError as e:
        os.close(fd)
        recusa(f"{nome} inacessivel ({e.strerror})")
    except SystemExit:
        os.close(fd)
        raise
    return fd


def abre_diretorio(diretorio):
    # Abre a pasta uma vez e confere o proprio fd: nada de lstat por caminho.
    try:
        dfd = os.open(diretorio, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except OSError as e:
        recusa(f"pasta de estado inacessivel ou symlink ({e.strerror})")
    try:
        dst = os.fstat(dfd)
        if not stat.S_ISDIR(dst.st_mode) or dst.st_uid != os.getuid() or stat.S_IMODE(dst.st_mode) != 0o700:
            recusa("pasta de estado nao e do dono em modo 700")
    except OSError as e:
        os.close(dfd)
        recusa(f"pasta de estado inacessivel ({e.strerror})")
    except SystemExit:
        os.close(dfd)
        raise
    return dfd


def modo_com_lock(argv):
    # argv: [script, "--com-lock", <lock>, "--", <comando>...]
    if len(argv) < 5 or argv[3] != "--":
        recusa("uso: --com-lock <.fila.lock> -- <comando>", fim="nada executado")
    lock = argv[2]
    comando = argv[4:]
    if os.path.basename(lock) != ".fila.lock":
        recusa("o lock deve se chamar .fila.lock", fim="nada executado")
    dfd = abre_diretorio(os.path.dirname(os.path.abspath(lock)))
    try:
        lock_fd = abre_regular(dfd, ".fila.lock", os.O_WRONLY | os.O_CREAT)
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX)
            try:
                # pass_fds: o filho herda o fd do lock; o lock so cai quando o filho sair.
                rc = subprocess.run(comando, close_fds=True, pass_fds=(lock_fd,)).returncode
            except OSError as e:
                recusa(f"nao consegui rodar o comando ({e.strerror})", fim="nada executado")
        finally:
            os.close(lock_fd)
    finally:
        os.close(dfd)
    sys.exit(rc if rc >= 0 else 128 - rc)


def modo_anexar(argv):
    caminho = argv[1]
    diretorio = os.path.dirname(os.path.abspath(caminho))
    nome = os.path.basename(caminho)
    dados = sys.stdin.buffer.read()
    dfd = abre_diretorio(diretorio)
    try:
        lock_fd = abre_regular(dfd, ".fila.lock", os.O_WRONLY | os.O_CREAT)
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX)
            fila_fd = abre_regular(dfd, nome, os.O_WRONLY | os.O_APPEND | os.O_CREAT)
            try:
                os.fchmod(fila_fd, 0o600)
                v = memoryview(dados)
                while v:
                    v = v[os.write(fila_fd, v):]
            except OSError as e:
                recusa(f"fila.md: {e.strerror}")
            finally:
                os.close(fila_fd)
        finally:
            os.close(lock_fd)
    finally:
        os.close(dfd)


if len(sys.argv) >= 2 and sys.argv[1] == "--com-lock":
    modo_com_lock(sys.argv)
else:
    modo_anexar(sys.argv)
