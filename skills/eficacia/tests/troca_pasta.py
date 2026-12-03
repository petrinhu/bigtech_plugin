# Driver de teste (SEC-EF1b): troca a pasta de estado por symlink logo apos a primeira
# checagem ou abertura dela, e roda o escreve_fila.py. Uso:
#   python3 -I troca_pasta.py <pasta> <decoy> <escreve_fila.py> <argumentos...>
import os
import runpy
import sys

pasta, decoy, script = sys.argv[1], sys.argv[2], sys.argv[3]
alvo = os.path.abspath(pasta)
feito = [False]


def troca():
    if feito[0]:
        return
    feito[0] = True
    os.rename(alvo, alvo + ".orig")
    os.symlink(decoy, alvo)


real_lstat = os.lstat
real_open = os.open


def lstat_marcado(p, *a, **k):
    r = real_lstat(p, *a, **k)
    if os.path.abspath(str(p)) == alvo:
        troca()
    return r


def open_marcado(p, flags, *a, **k):
    fd = real_open(p, flags, *a, **k)
    if (flags & os.O_DIRECTORY) and os.path.abspath(str(p)) == alvo:
        troca()
    return fd


os.lstat = lstat_marcado
os.open = open_marcado
sys.argv = [script] + sys.argv[4:]
runpy.run_path(script, run_name="__main__")
