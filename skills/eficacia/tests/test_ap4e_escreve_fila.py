"""AP-4e: escritor da fila escreve_fila.py (Q03, Q06, Q07, Q08, Q09, Q10).

Each test forces one invariant of the writer to matter, so the matching mutant turns the test red:
  Q03  flock around the append: concurrent writers never interleave their blocks;
  Q06  partial writes: the loop writes the whole block even when os.write returns less;
  Q07  a write error is reported (rc 1 and a message), never swallowed;
  Q08  a child killed by a signal exits with 128+n, as the contract says;
  Q09  --com-lock accepts only a lock named .fila.lock;
  Q10  --com-lock requires the "--" separator before the command.
"""

import os
import pathlib
import resource
import signal
import subprocess
import sys
import textwrap

import pytest

HERE = pathlib.Path(__file__).resolve().parent
ESCREVE = HERE.parent / "bin" / "escreve_fila.py"

# Driver: os.write returns at most LIMITE bytes per call (a short write), with a pause between
# chunks when PAUSA is set. It runs escreve_fila.py in the same process, so the patch is in effect.
DRIVER = textwrap.dedent('''
    import os, runpy, sys, time
    LIMITE = int(os.environ.get("DRIVER_LIMITE", "3"))
    PAUSA = float(os.environ.get("DRIVER_PAUSA", "0"))
    orig = os.write
    def curto(fd, dados):
        if PAUSA:
            time.sleep(PAUSA)
        return orig(fd, bytes(dados)[:LIMITE])
    os.write = curto
    script = sys.argv[1]
    sys.argv = [script] + sys.argv[2:]
    runpy.run_path(script, run_name="__main__")
''')


def ambiente(**extra):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTHON", "GIT_"))}
    env.update(extra)
    return env


def escreve(fila, dados, *, env=None, comando=None):
    cmd = [sys.executable, "-I", str(ESCREVE), str(fila)] if comando is None else comando
    return subprocess.run(cmd, input=dados, capture_output=True, env=env or ambiente(), timeout=60, check=False)


def pasta_de_estado(tmp_path):
    pasta = tmp_path / "estado"
    pasta.mkdir(mode=0o700)
    return pasta


def test_bloco_com_escrita_curta_chega_inteiro(tmp_path):
    # Q06: o laco de escrita parcial completa o bloco mesmo quando o sistema devolve menos bytes
    driver = tmp_path / "driver.py"
    driver.write_text(DRIVER, encoding="utf-8")
    fila = pasta_de_estado(tmp_path) / "fila.md"
    dados = b"".join(b"linha %03d\n" % i for i in range(60))
    proc = subprocess.run(
        [sys.executable, str(driver), str(ESCREVE), str(fila)],
        input=dados, capture_output=True, env=ambiente(DRIVER_LIMITE="3"), timeout=60, check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert fila.read_bytes() == dados


def test_anexos_concorrentes_nao_se_misturam(tmp_path):
    # Q03: o flock serializa os anexos; cada bloco fica contiguo na fila
    driver = tmp_path / "driver.py"
    driver.write_text(DRIVER, encoding="utf-8")
    pasta = pasta_de_estado(tmp_path)
    fila = pasta / "fila.md"
    processos = []
    blocos = 6
    linhas = 30
    for i in range(blocos):
        dados = b"".join(b"p%02d-%03d\n" % (i, k) for k in range(linhas))
        processos.append(subprocess.Popen(
            [sys.executable, str(driver), str(ESCREVE), str(fila)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            env=ambiente(DRIVER_LIMITE="4", DRIVER_PAUSA="0.002"),
        ))
        processos[-1].stdin.write(dados)
        processos[-1].stdin.close()
    for p in processos:
        assert p.wait(timeout=120) == 0, p.stderr.read()
    ids = [linha.split(b"-")[0] for linha in fila.read_bytes().splitlines()]
    grupos = [ids[0]] + [ids[k] for k in range(1, len(ids)) if ids[k] != ids[k - 1]]
    assert len(ids) == blocos * linhas
    assert len(grupos) == blocos, "os blocos se misturaram na fila"


def test_erro_de_escrita_e_recusa_com_mensagem(tmp_path):
    # Q07: limite de tamanho do arquivo no meio da escrita -> rc 1 e mensagem, nunca rc 0
    def limita():
        resource.setrlimit(resource.RLIMIT_FSIZE, (10, 10))
    fila = pasta_de_estado(tmp_path) / "fila.md"
    proc = subprocess.Popen(
        [sys.executable, "-I", str(ESCREVE), str(fila)],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        env=ambiente(), preexec_fn=limita,
    )
    _, erro = proc.communicate(b"x" * 1000, timeout=60)
    assert proc.returncode == 1
    assert b"fila.md:" in erro


def test_filho_morto_por_sinal_sai_com_128_mais_n(tmp_path):
    # Q08: contrato do --com-lock: sinal no filho vira 128+n
    pasta = pasta_de_estado(tmp_path)
    cmd = [sys.executable, "-I", str(ESCREVE), "--com-lock", str(pasta / ".fila.lock"), "--",
           "sh", "-c", "kill -9 $$"]
    proc = subprocess.run(cmd, capture_output=True, env=ambiente(), timeout=60, check=False)
    assert proc.returncode == 128 + signal.SIGKILL


def test_filho_com_rc_normal_e_devolvido(tmp_path):
    pasta = pasta_de_estado(tmp_path)
    cmd = [sys.executable, "-I", str(ESCREVE), "--com-lock", str(pasta / ".fila.lock"), "--", "sh", "-c", "exit 5"]
    proc = subprocess.run(cmd, capture_output=True, env=ambiente(), timeout=60, check=False)
    assert proc.returncode == 5


def test_lock_com_outro_nome_e_recusado(tmp_path):
    # Q09: so .fila.lock e aceito; nada e executado
    pasta = pasta_de_estado(tmp_path)
    marca = tmp_path / "executou"
    cmd = [sys.executable, "-I", str(ESCREVE), "--com-lock", str(pasta / "outro.lock"), "--",
           "sh", "-c", f"touch {marca}"]
    proc = subprocess.run(cmd, capture_output=True, env=ambiente(), timeout=60, check=False)
    assert proc.returncode == 1
    assert b"o lock deve se chamar .fila.lock" in proc.stderr
    assert not marca.exists()


def test_com_lock_sem_separador_e_recusado(tmp_path):
    # Q10: sem "--" o comando nao roda
    pasta = pasta_de_estado(tmp_path)
    marca = tmp_path / "executou"
    cmd = [sys.executable, "-I", str(ESCREVE), "--com-lock", str(pasta / ".fila.lock"),
           "sh", "-c", f"touch {marca}"]
    proc = subprocess.run(cmd, capture_output=True, env=ambiente(), timeout=60, check=False)
    assert proc.returncode == 1
    assert b"uso: --com-lock" in proc.stderr
    assert not marca.exists()
