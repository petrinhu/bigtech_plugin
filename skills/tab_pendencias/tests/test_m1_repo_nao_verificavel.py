"""M-1 (decisao 8.1 item 4): repo que existe e nao se verifica nao vira varredura do disco."""
import sys
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(TOOLS / "checks"))
import chk_projeto  # noqa: E402
import git_cru  # noqa: E402


def test_via_git_repo_nao_verificavel_levanta_sem_varrer(tmp_path, monkeypatch):
    def nao_verifica(_root):
        raise git_cru.GitCruErro("nao verificavel: .git e link")
    monkeypatch.setattr(git_cru, "raiz_verificavel", nao_verifica)
    with pytest.raises(git_cru.GitCruErro):
        chk_projeto._via_git(str(tmp_path))


def test_via_git_sem_repositorio_devolve_none(tmp_path, monkeypatch):
    def sem_repo(_root):
        raise git_cru.SemRepositorio("sem .git")
    monkeypatch.setattr(git_cru, "raiz_verificavel", sem_repo)
    assert chk_projeto._via_git(str(tmp_path)) is None
