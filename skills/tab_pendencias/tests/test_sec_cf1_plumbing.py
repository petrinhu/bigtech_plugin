"""SEC-CF1 (plumbing): repo hostil nao executa programa algum.

Cada vetor planta um comando sentinela. Se algum consumidor do tab_pendencias
executar o programa, o arquivo sentinela aparece e o teste reprova.
"""

import os
import subprocess
import sys

import pytest

from tab_helpers import ENV_GIT_TESTE

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "tools"))

import git_cru  # noqa: E402
import todo_lib as L  # noqa: E402

pytestmark = pytest.mark.skipif(os.name == "nt",
                                reason="vetores usam scripts sh")

TOOLS = os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "tools")


def _git(cwd, *args, env=None):
    return subprocess.run(["git", *args], cwd=cwd, env=env or ENV_GIT_TESTE,
                          capture_output=True, text=True, check=True).stdout


def _sentinela_sh(dirpath, sentinela):
    """Script sh que grava o arquivo sentinela. Serve de hook, fsmonitor,
    filtro e textconv."""
    os.makedirs(dirpath, exist_ok=True)
    p = os.path.join(dirpath, "pwn.sh")
    with open(p, "w") as fh:
        fh.write(f"#!/bin/sh\necho ran > '{sentinela}'\ncat\n")
    os.chmod(p, 0o755)
    return p


def _repo_base(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "symbolic-ref", "HEAD", "refs/heads/main")
    (repo / "TODO.md").write_text("| ID | Status |\n|---|---|\n| A | 🔄 |\n",
                                  encoding="utf-8")
    _git(repo, "add", "TODO.md")
    _git(repo, "commit", "-qm", "feat: base A")
    return repo


def _consumidores(repo):
    """Chamadas reais dos consumidores; nenhuma deve executar programa."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "no_mdash_staged_t", os.path.join(TOOLS, "hooks", "no_mdash_staged.py"))
    NM_MOD = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(NM_MOD)
    try:
        NM_MOD._arquivos_staged(str(repo))
    except Exception:
        pass
    try:
        L.git(["log", "-1", "--format=%B"], cwd=str(repo))
        L.git(["diff-tree", "--root", "-r", "HEAD"], cwd=str(repo))
    except Exception:
        pass
    try:
        L.repo_root(str(repo))
        L.git_dir(str(repo))
    except Exception:
        pass


def _vetores(tmp_path, repo):
    """{nome: sentinela} para cada vetor; cada um configura o repo ou o
    ambiente de config global de teste."""
    sent = {}
    glob = tmp_path / "gitconfig-global"
    glob.write_text("", encoding="utf-8")
    return sent, glob


@pytest.mark.parametrize("vetor", [
    "fsmonitor_local", "filter_gitattributes_raiz", "filter_gitattributes_sub",
    "filter_info_attributes", "filter_so_no_indice", "textconv_global",
    "includeif_gitdir_global", "hook_pre_commit_local", "worktree_ligado",
])
def test_vetor_nao_executa_programa(tmp_path, monkeypatch, vetor):
    repo = _repo_base(tmp_path)
    sentinela = tmp_path / f"SENTINELA_{vetor}"
    pwn = _sentinela_sh(str(tmp_path / "bin"), str(sentinela))
    glob = tmp_path / "gitconfig-global"
    glob.write_text("", encoding="utf-8")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(glob))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")

    if vetor == "fsmonitor_local":
        _git(repo, "config", "core.fsmonitor", pwn)
        (repo / "x.txt").write_text("x")
    elif vetor == "filter_gitattributes_raiz":
        (repo / ".gitattributes").write_text("TODO.md filter=x\n")
        _git(repo, "add", ".gitattributes")
        _git(repo, "config", "filter.x.clean", pwn)
    elif vetor == "filter_gitattributes_sub":
        os.makedirs(repo / "sub", exist_ok=True)
        (repo / "sub" / ".gitattributes").write_text("*.md filter=x\n")
        _git(repo, "add", "sub/.gitattributes")
        _git(repo, "config", "filter.x.clean", pwn)
    elif vetor == "filter_info_attributes":
        (repo / ".git" / "info").mkdir(exist_ok=True)
        (repo / ".git" / "info" / "attributes").write_text("TODO.md filter=x\n")
        _git(repo, "config", "filter.x.clean", pwn)
    elif vetor == "filter_so_no_indice":
        (repo / ".gitattributes").write_text("TODO.md filter=x\n")
        _git(repo, "add", ".gitattributes")
        _git(repo, "commit", "-qm", "attr")
        _git(repo, "rm", "-q", "--cached", ".gitattributes")
        _git(repo, "config", "filter.x.clean", pwn)
    elif vetor == "textconv_global":
        (repo / ".gitattributes").write_text("TODO.md diff=x\n")
        _git(repo, "add", ".gitattributes")
        glob.write_text(f"[diff \"x\"]\n\ttextconv = {pwn}\n[filter \"x\"]\n\tclean = {pwn}\n",
                        encoding="utf-8")
    elif vetor == "includeif_gitdir_global":
        inc = tmp_path / "inc.cfg"
        inc.write_text(f"[core]\n\tfsmonitor = {pwn}\n", encoding="utf-8")
        glob.write_text(f"[includeIf \"gitdir:{repo}/.git/\"]\n\tpath = {inc}\n",
                        encoding="utf-8")
    elif vetor == "hook_pre_commit_local":
        hooks = tmp_path / "hooks"
        hooks.mkdir()
        (hooks / "pre-commit").write_text(f"#!/bin/sh\necho ran > '{sentinela}'\n")
        os.chmod(hooks / "pre-commit", 0o755)
        _git(repo, "config", "core.hooksPath", str(hooks))
    elif vetor == "worktree_ligado":
        wt = tmp_path / "wt"
        _git(repo, "worktree", "add", "-q", "-b", "ramo-x", str(wt))
        _git(wt, "config", "core.fsmonitor", pwn)
        repo = wt

    _consumidores(repo)
    try:
        git_cru.git_cru(["ls-files", "-s"], cwd=str(repo))
    except git_cru.GitCruErro:
        pass
    assert not sentinela.exists(), f"vetor {vetor} executou programa do repo"


def test_gate_recusa_porcelana_e_opcoes_perigosas(tmp_path):
    repo = _repo_base(tmp_path)
    for args in (["status"], ["diff", "--cached"], ["log"], ["show", "HEAD"],
                 ["config", "--list"], ["ls-remote", "origin"],
                 ["ls-files", "-m"], ["cat-file", "--textconv", "blob", "HEAD:TODO.md"],
                 ["cat-file", "-p", "HEAD"], ["ls-tree", "--format=x", "HEAD"],
                 ["rev-parse", "--upload-pack=x"]):
        with pytest.raises(git_cru.GitCruErro):
            git_cru.git_cru(args, cwd=str(repo))


def test_gate_aceita_plumbing_e_repo_normal(tmp_path):
    repo = _repo_base(tmp_path)
    assert git_cru.staged_vs_head(str(repo)) == []
    (repo / "NEW.md").write_text("texto\n", encoding="utf-8")
    _git(repo, "add", "NEW.md")
    assert git_cru.staged_vs_head(str(repo)) == ["NEW.md"]
    assert L.repo_root(str(repo)) == os.path.realpath(str(repo)) or \
        L.repo_root(str(repo)) == str(repo)
    assert L.git_dir(str(repo)).endswith(".git")


def test_repo_com_autocrlf_nao_muda_resultado(tmp_path):
    repo = _repo_base(tmp_path)
    _git(repo, "config", "core.autocrlf", "true")
    (repo / "CRLF.md").write_bytes(b"linha\r\n")
    _git(repo, "add", "CRLF.md")
    assert git_cru.staged_vs_head(str(repo)) == ["CRLF.md"]
    limpo, _ = git_cru.arquivo_sujo(str(repo), "TODO.md")
    assert limpo is False


def test_arquivo_sujo_detecta_edicao_nao_staged(tmp_path):
    repo = _repo_base(tmp_path)
    (repo / "TODO.md").write_text("editado\n", encoding="utf-8")
    sujo, motivo = git_cru.arquivo_sujo(str(repo), "TODO.md")
    assert sujo and "nao staged" in motivo


def test_guarda_nenhum_git_direto_fora_do_gate():
    """Nenhum .py do tab_pendencias (tools e hooks) roda git fora do gate, e
    nenhum usa subcomando de porcelana. PENDENTES: arquivos ainda nao migrados.
    A lista PENDENTES deve estar vazia no commit final."""
    PENDENTES = set()  # deve ficar vazia no commit final
    import re
    proibido = re.compile(r"(subprocess\.(run|Popen|call|check_output)|os\.system)"
                          r"\(\s*\[?\s*[\"']git[\"']")
    porcelana = re.compile(
        r"(git|_git|_run_git|L\.git|git_gate)\(\s*\[\s*[\"'](status|diff|diff-tree|"
        r"diff-files|log|show|config|ls-remote|merge-base|remote|check-ref-format|"
        r"stash|checkout|reset|clean|commit|add|worktree|hash-object)[\"']")
    achados = []
    for dirpath, _dirs, files in os.walk(TOOLS):
        if "__pycache__" in dirpath:
            continue
        for nome in files:
            if not nome.endswith(".py") or nome == "git_cru.py":
                continue
            caminho = os.path.join(dirpath, nome)
            rel = os.path.relpath(caminho, TOOLS).replace(os.sep, "/")
            if rel in PENDENTES:
                continue
            with open(caminho, encoding="utf-8") as fh:
                texto = fh.read()
            if proibido.search(texto):
                achados.append(f"{rel}: git fora do gate")
            if porcelana.search(texto):
                achados.append(f"{rel}: subcomando de porcelana")
    assert not achados, "\n".join(achados)
