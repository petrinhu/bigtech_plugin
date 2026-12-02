# escreve_fila.py - anexa stdin a um arquivo de fila sem seguir symlink (SEC-EF1).
# Uso: python3 -I escreve_fila.py <caminho-de-fila.md>. Compartilhado pelos hooks de permissao
# e de pergunta (lider dormindo). Um so open(O_NOFOLLOW): o kernel recusa symlink na abertura,
# entao nao ha janela entre checar e usar. Depois: fstat (regular, dono = uid), fchmod 600 e
# escrita pelo mesmo fd. Qualquer falha sai com codigo 1 e aviso em stderr (fail-closed).
import os
import stat
import sys

caminho = sys.argv[1]
dados = sys.stdin.buffer.read()
try:
    fd = os.open(caminho, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW, 0o600)
except OSError as e:
    sys.stderr.write("eficacia: fila.md e symlink ou nao abre (%s); entrada nao gravada\n" % e.strerror)
    sys.exit(1)
try:
    st = os.fstat(fd)
    if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid():
        sys.stderr.write("eficacia: fila.md nao e arquivo regular do dono; entrada nao gravada\n")
        sys.exit(1)
    os.fchmod(fd, 0o600)
    v = memoryview(dados)
    while v:
        v = v[os.write(fd, v):]
except OSError as e:
    sys.stderr.write("eficacia: fila.md: %s; entrada nao gravada\n" % e.strerror)
    sys.exit(1)
finally:
    os.close(fd)
