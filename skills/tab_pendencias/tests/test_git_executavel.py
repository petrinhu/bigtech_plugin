"""A-1 (SEC-ES1, CWE-427/426): o git nunca e resolvido pelo diretorio atual.

No Windows o CreateProcess procura o executavel no diretorio da aplicacao e no
diretorio atual antes do PATH. Um git.exe plantado no repositorio rodaria no lugar
do git real (mesma classe do CVE-2020-27955, git-lfs). Fontes: bugs.python.org
issue18069 (subprocess procura diretorios especiais antes do PATH no Windows) e
GHSA-cx3w-xqmc-84g5 (git-lfs, busca pelo diretorio atual no Windows).
"""
import os
import shutil
import sys
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
import git_cru  # noqa: E402

NOME = "git.exe" if os.name == "nt" else "git"
GATE = TOOLS / "hooks" / "no_mdash_staged.py"


def _git_real_dir():
    achado = shutil.which("git")
    if achado is None:
        pytest.skip("git ausente no ambiente de teste")
    return os.path.dirname(os.path.realpath(achado))


def test_git_plantado_no_diretorio_atual_nao_e_resolvido(tmp_path, monkeypatch):
    plantado = tmp_path / "repo"
    plantado.mkdir()
    (plantado / NOME).write_text("marcador: nao pode rodar", encoding="utf-8")
    vazio = tmp_path / "vazio"
    vazio.mkdir()
    monkeypatch.chdir(plantado)
    # "." e entrada relativa do PATH: nunca vale. Sem nenhuma entrada absoluta com git,
    # a resolucao recusa em vez de cair no git.exe do diretorio atual.
    monkeypatch.setenv("PATH", os.pathsep.join([".", str(vazio)]))
    with pytest.raises(git_cru.GitCruErro):
        git_cru.git_executavel()


def test_git_resolvido_e_absoluto_e_fora_do_repositorio(tmp_path, monkeypatch):
    real = _git_real_dir()
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / NOME).write_text("marcador", encoding="utf-8")
    monkeypatch.chdir(repo)
    monkeypatch.setenv("PATH", os.pathsep.join([".", real]))
    achado = git_cru.git_executavel()
    assert os.path.isabs(achado)
    assert os.path.realpath(achado) != os.path.realpath(repo / NOME)
    assert not os.path.realpath(achado).startswith(os.path.realpath(repo) + os.sep)


def test_gate_sem_git_por_caminho_absoluto_falha_fechado(tmp_path, monkeypatch, capsys):
    import importlib.util
    vazio = tmp_path / "vazio"
    vazio.mkdir()
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.chdir(repo)
    monkeypatch.setenv("PATH", str(vazio))
    spec = importlib.util.spec_from_file_location("gate_b2", GATE)
    gate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gate)
    assert gate._executa() == 1
    erro = capsys.readouterr().err
    assert "gate disabled" not in erro
    assert "FAILED" in erro
