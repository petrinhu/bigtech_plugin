# escreve_fila.py - anexa stdin a fila.md sob o flock do lock, sem seguir symlink (SEC-EF1).
# Uso: python3 -I escreve_fila.py <caminho-de-fila.md>. Compartilhado pelos hooks de permissao
# e de pergunta (lider dormindo). Tudo por fd aberto com O_NOFOLLOW, na ordem:
#   1. diretorio de estado: dono = uid e modo 700 (senao recusa);
#   2. .fila.lock: O_NOFOLLOW, fstat (regular, dono = uid), flock exclusivo, sem O_TRUNC;
#   3. fila.md: O_NOFOLLOW|O_APPEND, fstat (regular, dono = uid), fchmod 600, escrita pelo fd.
# O shell nao abre o lock: sem exec 9>, que seguia symlink e truncava o alvo. Qualquer falha
# sai com codigo 1 e um aviso curto em stderr (fail-closed).
import fcntl
import os
import stat
import sys

caminho = sys.argv[1]
diretorio = os.path.dirname(os.path.abspath(caminho))
dados = sys.stdin.buffer.read()


def recusa(msg):
    sys.stderr.write(f"eficacia: {msg}; entrada nao gravada\n")
    sys.exit(1)


def abre_regular(alvo, flags, nome):
    try:
        fd = os.open(alvo, flags | os.O_NOFOLLOW, 0o600)
    except OSError as e:
        recusa(f"{nome} e symlink ou nao abre ({e.strerror})")
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid():
            recusa(f"{nome} nao e arquivo regular do dono")
    except SystemExit:
        os.close(fd)
        raise
    return fd


try:
    dst = os.stat(diretorio)
except OSError as e:
    recusa(f"pasta de estado inacessivel ({e.strerror})")
if dst.st_uid != os.getuid() or stat.S_IMODE(dst.st_mode) != 0o700:
    recusa("pasta de estado nao e do dono em modo 700")

lock_fd = abre_regular(os.path.join(diretorio, ".fila.lock"), os.O_WRONLY | os.O_CREAT, ".fila.lock")
try:
    fcntl.flock(lock_fd, fcntl.LOCK_EX)
    fila_fd = abre_regular(caminho, os.O_WRONLY | os.O_APPEND | os.O_CREAT, "fila.md")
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
