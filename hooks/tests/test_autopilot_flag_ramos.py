"""Ramos padrao do projeto (contrato skills/autopilot/references/flag-v2.md, 5.4, revisao 7).

O conjunto e a uniao de main, master, do HEAD de cada remoto e de init.defaultBranch. Cada
fonte so acrescenta nomes: nunca tira um e nunca amplia um merge. Um alvo que nao vira nome
de ramo e tratado como padrao (ramo_padrao_sem_nome).
"""

from __future__ import annotations

import os
import subprocess
import sys

import autopilot_flag as af
import pytest

pytestmark = pytest.mark.skipif(sys.platform not in ("linux", "darwin"), reason=(
    "git e leitura POSIX: so Linux e macOS (secao 16)"))

SEMPRE = frozenset({"main", "master"})


@pytest.fixture
def repo(tmp_path, monkeypatch):
    # HOME isolado: o ~/.gitconfig da maquina, com init.defaultBranch, nao pode entrar no teste.
    casa = tmp_path / "casa"
    casa.mkdir()
    monkeypatch.setenv("HOME", str(casa))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(casa / ".config"))
    raiz = tmp_path / "proj"
    raiz.mkdir()
    _git(["init", "-q", "-b", "main"], raiz)
    _git(["-c", "user.name=t", "-c", "user.email=t@example.invalid",
          "commit", "-q", "--allow-empty", "-m", "init"], raiz)
    return os.path.realpath(raiz)


def _git(args, cwd):
    subprocess.run(["git", *args], cwd=cwd, check=True, stdin=subprocess.DEVNULL,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60,
                   env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")})


def test_sem_remoto_e_sem_config_so_main_e_master(repo):
    assert af.ramos_padrao(repo) == SEMPRE


def test_head_do_remoto_origin_entra(repo):
    _git(["update-ref", "refs/remotes/origin/develop", "HEAD"], repo)
    _git(["symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/develop"], repo)
    assert "develop" in af.ramos_padrao(repo)


def test_head_de_qualquer_remoto_entra_inclusive_com_barra_no_nome(repo):
    # Nome de remoto com barra: o ramo sai do prefixo do proprio remoto, nunca do primeiro segmento.
    _git(["update-ref", "refs/remotes/team/fork/trunk", "HEAD"], repo)
    _git(["symbolic-ref", "refs/remotes/team/fork/HEAD", "refs/remotes/team/fork/trunk"], repo)
    assert "trunk" in af.ramos_padrao(repo)
    assert "fork/trunk" not in af.ramos_padrao(repo)


def test_init_default_branch_do_repositorio_entra(repo):
    _git(["config", "init.defaultBranch", "release"], repo)
    assert "release" in af.ramos_padrao(repo)


@pytest.mark.parametrize("valor", ["-x", "a..b", "a b", "rel.lock", "ramo/"])
def test_init_default_branch_invalido_nao_entra(repo, valor):
    _git(["config", "init.defaultBranch", valor], repo)
    assert af.ramos_padrao(repo) == SEMPRE


def test_falha_do_git_nao_acrescenta_nada(repo, monkeypatch):
    def estoura(*args, **kwargs):
        raise subprocess.TimeoutExpired(cmd=args[0], timeout=5)

    monkeypatch.setattr(af.subprocess, "run", estoura)
    assert af.ramos_padrao(repo) == SEMPRE


def test_fora_de_repositorio_so_o_padrao(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    pasta = tmp_path / "nao-git"
    pasta.mkdir()
    assert af.ramos_padrao(os.path.realpath(pasta)) == SEMPRE


def test_git_roda_com_as_precaucoes_da_secao_22(repo, monkeypatch):
    # 2.2, passo 1: sem variaveis GIT_*, entrada padrao fechada e tempo limite de 5 s.
    chamadas = []
    real = subprocess.run

    def espiona(*args, **kwargs):
        chamadas.append(kwargs)
        return real(*args, **kwargs)

    monkeypatch.setattr(af.subprocess, "run", espiona)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/nao/existe")
    af.ramos_padrao(repo)
    assert chamadas, "nenhum comando git foi executado"
    for kwargs in chamadas:
        assert kwargs["timeout"] == 5
        assert kwargs["stdin"] is subprocess.DEVNULL
        assert not [k for k in kwargs["env"] if k.startswith("GIT_")]


def test_alvo_que_nao_virou_nome_de_ramo_conta_como_padrao():
    # 5.4: o que o leitor nao resolve para um nome de ramo e tratado como padrao.
    assert af.e_ramo_nao_padrao(None, SEMPRE) is False


def test_nome_fora_do_conjunto_e_nao_padrao_e_nome_do_conjunto_e_padrao():
    conjunto = SEMPRE | {"develop"}
    assert af.e_ramo_nao_padrao("develop", conjunto) is False
    assert af.e_ramo_nao_padrao("feature-x", conjunto) is True
