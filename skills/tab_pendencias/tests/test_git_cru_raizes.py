"""SEC-ES1 / F3: acessor `git_cru.raizes(cwd)` (9.1.1, item 3).

`raizes` depende do modulo es_confinada, que entra na onda 1 pela F1. Enquanto
F1 nao estiver no ramo, este arquivo inteiro fica pulado (importorskip), e os
casos rodam no merge I1. Isso e cobertura pendente declarada, nao verde.
"""

import os
import subprocess
import sys

import pytest
from tab_helpers import ENV_GIT_TESTE, git_init_isolado

TOOLS = os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "tools")
sys.path.insert(0, TOOLS)

import git_cru

es = pytest.importorskip(
    "es_confinada",
    reason="F1 (onda 1) ainda nao entrou neste ramo; casos de raizes rodam no I1")


def _git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, env=ENV_GIT_TESTE,
                          capture_output=True, text=True, check=True).stdout


def _repo(caminho):
    caminho.mkdir(parents=True, exist_ok=True)
    git_init_isolado(caminho)
    (caminho / "a.txt").write_text("a\n", encoding="utf-8")
    _git(caminho, "add", "a.txt")
    _git(caminho, "commit", "-qm", "feat: base")
    return caminho


def test_repo_normal_devolve_tres_raizes_certas(tmp_path):
    repo = _repo(tmp_path / "r")
    r = git_cru.raizes(str(repo))
    assert r.worktree.tipo == "worktree"
    assert r.gitdir.tipo == "gitdir"
    assert r.commondir.tipo == "commondir"


def test_worktree_ligado_devolve_gitdir_proprio(tmp_path):
    repo = _repo(tmp_path / "r")
    ligado = tmp_path / "ligado"
    _git(repo, "worktree", "add", "-q", str(ligado))
    r = git_cru.raizes(str(ligado))
    assert r.worktree.tipo == "worktree"
    assert r.gitdir.tipo == "gitdir"
    assert r.commondir.tipo == "commondir"


def test_repo_recusado_levanta_gitcru_erro(tmp_path):
    """alternates como arquivo REGULAR (nao symlink): nao depende de symlink e
    o git_cru recusa pela existencia do arquivo."""
    repo = _repo(tmp_path / "r")
    info = repo / ".git" / "objects" / "info"
    info.mkdir(parents=True, exist_ok=True)
    (info / "alternates").write_text(str(tmp_path / "outro" / "objects") + "\n",
                                     encoding="utf-8")
    with pytest.raises(git_cru.GitCruErro):
        git_cru.raizes(str(repo))


def test_submodulo_devolve_tipos_certos(tmp_path):
    sub = _repo(tmp_path / "sub")
    pai = _repo(tmp_path / "pai")
    _git(pai, "-c", "protocol.file.allow=always", "submodule", "add", "-q",
         str(sub), "sub")
    _git(pai, "commit", "-qm", "feat: submodulo")
    r = git_cru.raizes(str(pai / "sub"))
    assert r.worktree.tipo == "worktree"
    assert r.gitdir.tipo == "gitdir"
    assert r.commondir.tipo == "commondir"


def test_fora_de_repo_levanta_sem_repositorio(tmp_path):
    with pytest.raises(git_cru.SemRepositorio):
        git_cru.raizes(str(tmp_path))
