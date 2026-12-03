"""Carimbo de sessao do hook da raiz em diretorio privado do usuario (CONS-14B,
reescrito sobre es_confinada na SEC-ES1).

Contrato testado:
  - o carimbo nunca vai para `tempfile.gettempdir()` (/tmp e compartilhado);
  - o diretorio de estado e `$XDG_RUNTIME_DIR/<nome>` ou `~/.cache/<nome>`,
    criado com modo 0700 pela raiz confinada;
  - symlink no diretorio, diretorio de outro dono e modo frouxo sao RECUSADOS
    com motivo (es.Recusa): nada e gravado, nada e consertado por fora;
  - no SessionStart a recusa vira nota em additionalContext, sem exit != 0.

Todo teste isola HOME, XDG_RUNTIME_DIR e o tempdir compartilhado em tmp_path.
Nada e escrito fora dele.
"""

import io
import json
import os
import stat
import sys
import tempfile

import pytest
import tab_pendencias_reminder as t

NOME_DIR = "bigtech_tab_sessao"  # diretorio dedicado, diferente do da skill

# CONS-R11: modo POSIX (0o700, 0o755) e dono (getuid) nao existem no Windows.
# Ali o produto nao distingue dono nem recusa por modo: o diretorio fica no
# perfil do usuario, protegido pelo ACL. Pular com motivo, sem esconder defeito.
SO_POSIX = pytest.mark.skipif(
    sys.platform == "win32",
    reason="modo POSIX e dono (getuid) nao existem no Windows; o ACL do perfil faz o papel",
)


@pytest.fixture(autouse=True)
def _modo_padrao(monkeypatch):
    monkeypatch.delenv(t.MODO_ENV, raising=False)


@pytest.fixture
def ambiente(tmp_path, monkeypatch):
    """HOME e XDG em tmp_path; tempdir compartilhado simulado em tmp_path."""
    home = tmp_path / "home"
    home.mkdir()
    run = home / "run"  # dentro do perfil: W1 no nt (secao 6.3)
    run.mkdir(mode=0o700)
    compartilhado = tmp_path / "tmp_compartilhado"
    compartilhado.mkdir()
    monkeypatch.setenv("HOME", str(home))
    # Windows: expanduser("~") le USERPROFILE, nao HOME (CONS-R11).
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(run))
    monkeypatch.setattr(tempfile, "gettempdir", lambda: str(compartilhado))
    return {"home": home, "run": run, "compartilhado": compartilhado}


def _vazio(d):
    return os.listdir(d) == []


def _arquivo_do_carimbo(base, sid):
    return base / t.nome_sessao(sid)


# ------------------------------ local do estado ------------------------------

def test_carimbo_nao_vai_para_tempdir_compartilhado(ambiente):
    t.carimbar_sessao("s1", 1.0)
    p = _arquivo_do_carimbo(ambiente["run"] / NOME_DIR, "s1")
    assert p.is_file()
    assert _vazio(ambiente["compartilhado"])


def test_sem_xdg_cai_em_home_cache(ambiente, monkeypatch):
    monkeypatch.delenv("XDG_RUNTIME_DIR", raising=False)
    t.carimbar_sessao("s2", 1.0)
    p = ambiente["home"] / ".cache" / NOME_DIR / t.nome_sessao("s2")
    assert p.is_file()
    assert _vazio(ambiente["compartilhado"])


@SO_POSIX
def test_diretorio_criado_com_modo_0700(ambiente):
    t.carimbar_sessao("s3", 1.0)
    d = ambiente["run"] / NOME_DIR
    assert stat.S_IMODE(os.stat(d).st_mode) == 0o700


# ----------------------- recusa: modo, symlink e dono alheio -----------------

@SO_POSIX
def test_diretorio_frouxo_e_recusado_sem_consertar(ambiente):
    """Escrita de grupo ou outros e recusa 'modo' (6.2); nao corrige por fora."""
    d = ambiente["run"] / NOME_DIR
    d.mkdir(mode=0o700)
    os.chmod(d, 0o775)  # escrita de grupo: a regra do desenho (6.2) recusa
    with pytest.raises(t.es.Recusa) as ei:
        t.carimbar_sessao("s4", 1.0)
    assert ei.value.motivo == "modo"
    assert stat.S_IMODE(os.stat(d).st_mode) == 0o775
    assert _vazio(d)


def test_symlink_no_diretorio_e_recusado_sem_gravar(ambiente, tmp_path):
    alvo = tmp_path / "alvo"
    alvo.mkdir()
    (ambiente["run"] / NOME_DIR).symlink_to(alvo, target_is_directory=True)
    with pytest.raises(t.es.Recusa) as ei:
        t.carimbar_sessao("s5", 1.0)
    assert ei.value.motivo == "link"
    assert _vazio(alvo)
    assert _vazio(ambiente["compartilhado"])


@SO_POSIX
def test_diretorio_de_outro_dono_e_recusado_sem_gravar(ambiente, monkeypatch):
    d = ambiente["run"] / NOME_DIR
    d.mkdir(mode=0o700)
    # A conferencia de dono e da raiz (es): o uid de referencia dela e o do processo.
    monkeypatch.setattr(t.es, "_UID", os.getuid() + 1)
    with pytest.raises(t.es.Recusa) as ei:
        t.carimbar_sessao("s6", 1.0)
    assert ei.value.motivo == "dono"
    assert _vazio(d)
    assert _vazio(ambiente["compartilhado"])


def test_carimbo_symlink_nao_e_seguido(ambiente, tmp_path):
    vitima = tmp_path / "vitima.txt"
    vitima.write_text("NAO PODE MUDAR\n")
    d = ambiente["run"] / NOME_DIR
    d.mkdir(mode=0o700)
    os.symlink(vitima, d / t.nome_sessao("s7"))
    t.carimbar_sessao("s7", 1.0)  # o nome existe (link): nao cria nem segue
    assert vitima.read_text() == "NAO PODE MUDAR\n"
    with pytest.raises(t.es.Recusa) as ei:
        t.ler_sessao("s7")
    assert ei.value.motivo == "link"


def test_session_start_com_diretorio_recusado_sai_zero(ambiente, tmp_path, monkeypatch, capsys):
    alvo = tmp_path / "alvo2"
    alvo.mkdir()
    (ambiente["run"] / NOME_DIR).symlink_to(alvo, target_is_directory=True)
    entrada = json.dumps({"hook_event_name": "SessionStart", "session_id": "s8",
                          "cwd": str(tmp_path)})
    monkeypatch.setattr("sys.stdin", io.StringIO(entrada))
    assert t.main() == 0
    assert _vazio(alvo)
    assert _vazio(ambiente["compartilhado"])
    saida = capsys.readouterr().out
    assert "recusado (link)" in saida, saida


def test_ambiente_de_estado_fica_dentro_do_perfil(ambiente):
    """W1 (secao 6.3, CI 47111333326, windows): no nt a base de estado tem de estar dentro
    do perfil (USERPROFILE). O fixture punha XDG_RUNTIME_DIR fora dele e a raiz dava modo."""
    perfil = os.path.normcase(os.path.realpath(os.environ["USERPROFILE"]))
    base = os.path.normcase(os.path.realpath(os.environ["XDG_RUNTIME_DIR"]))
    assert base == perfil or base.startswith(perfil + os.sep), (base, perfil)
