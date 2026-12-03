"""SEC-EF1b (follow-up BAIXO): abre_diretorio deve fechar o dfd em todo caminho de erro,
inclusive quando o fstat do fd da pasta falha com OSError (antes vazava o fd)."""
import errno
import os

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "bin", "escreve_fila.py")


def _carrega_funcoes():
    # O modulo despacha no fim (modo_anexar/modo_com_lock pelo argv); carregamos so as definicoes.
    with open(SCRIPT, encoding="utf-8") as f:
        src = f.read()
    corte = src.index("\nif len(sys.argv) >= 2")
    ns = {"__file__": SCRIPT, "__name__": "escreve_fila_teste"}
    # Carga de teste do proprio script (sem dispatch do fim); nao ha entrada externa aqui.
    exec(compile(src[:corte], SCRIPT, "exec"), ns)  # noqa: S102
    return ns


def test_abre_diretorio_fecha_dfd_quando_fstat_falha(tmp_path, monkeypatch):
    ns = _carrega_funcoes()
    pasta = tmp_path / "estado"
    pasta.mkdir(mode=0o700)
    os.chmod(pasta, 0o700)

    abertos = []
    real_open = os.open
    real_fstat = os.fstat

    def registra_open(path, flags, *a, **kw):
        fd = real_open(path, flags, *a, **kw)
        if flags & os.O_DIRECTORY:
            abertos.append(fd)
        return fd

    def fstat_quebrado(fd):
        if fd in abertos:
            raise OSError(errno.EIO, "fstat simulado")
        return real_fstat(fd)

    monkeypatch.setattr(os, "open", registra_open)
    monkeypatch.setattr(os, "fstat", fstat_quebrado)

    with pytest.raises(SystemExit) as saiu:
        ns["abre_diretorio"](str(pasta))
    assert saiu.value.code == 1
    assert len(abertos) == 1
    with pytest.raises(OSError) as fechado:
        real_fstat(abertos[0])   # fd deve estar fechado: EBADF
    assert fechado.value.errno == errno.EBADF
