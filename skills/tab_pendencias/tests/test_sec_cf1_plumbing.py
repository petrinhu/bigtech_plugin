"""SEC-CF1 (plumbing): repo hostil nao executa programa algum.

Cada vetor planta um comando sentinela. Se algum consumidor do tab_pendencias
executar o programa, o arquivo sentinela aparece e o teste reprova.
"""

import os
import stat
import subprocess
import sys
import tempfile

import pytest

from tab_helpers import ENV_GIT_TESTE

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "tools"))

import git_cru  # noqa: E402
import todo_lib as L  # noqa: E402

TOOLS = os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "tools")
HOOKS = os.path.normpath(os.path.join(TOOLS, "..", "..", "..", "hooks"))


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
@pytest.mark.skipif(os.name == "nt", reason="vetores usam scripts sh")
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


def _spy_run(monkeypatch):
    """Registra cada chamada de subprocess.run feita pelo gate: env, cwd e o
    conteudo de GIT_DIR/config no momento da chamada (antes da sombra sumir)."""
    chamadas = []
    original = subprocess.run

    def spy(argv, *a, **kw):
        if argv and argv[0] == "git":
            env = kw.get("env") or {}
            gd = env.get("GIT_DIR", "")
            cfg = ""
            if gd and os.path.isfile(os.path.join(gd, "config")):
                with open(os.path.join(gd, "config"), encoding="utf-8") as fh:
                    cfg = fh.read()
            chamadas.append({"gd": gd, "cwd": kw.get("cwd", ""),
                             "cfg": cfg, "argv": list(argv)})
        return original(argv, *a, **kw)

    monkeypatch.setattr(git_cru.subprocess, "run", spy)
    return chamadas


def _repo_hostil(tmp_path, sentinela):
    """Repo com config LOCAL e atributos hostis. Os arquivos sao staged ANTES
    de a config hostil existir: o setup usa git real e nao pode disparar o
    vetor que o teste quer provar que o gate nao dispara."""
    repo = _repo_base(tmp_path)
    (repo / ".gitattributes").write_text("*.zz filter=x diff=x\n", encoding="utf-8")
    _git(repo, "add", ".gitattributes")
    (repo / "NEW.md").write_text("texto\n", encoding="utf-8")
    _git(repo, "add", "NEW.md")
    pwn = _sentinela_sh(str(tmp_path / "bin"), str(sentinela))
    _git(repo, "config", "core.fsmonitor", pwn)
    # hook.<nome>.command so dispara com hook.<nome>.event (verificado no git 2.56)
    _git(repo, "config", "hook.sec.event", "pre-commit")
    _git(repo, "config", "hook.sec.command", pwn)
    _git(repo, "config", "filter.x.clean", pwn)
    _git(repo, "config", "diff.x.textconv", pwn)
    hooks = tmp_path / "hooks_hostil"
    hooks.mkdir()
    (hooks / "pre-commit").write_text(f"#!/bin/sh\necho ran > '{sentinela}'\n",
                                      encoding="utf-8")
    os.chmod(hooks / "pre-commit", 0o755)
    _git(repo, "config", "core.hooksPath", str(hooks))
    inc = tmp_path / "inc.cfg"
    inc.write_text(f"[core]\n\tfsmonitor = {pwn}\n", encoding="utf-8")
    _git(repo, "config", "includeIf.gitdir:" + str(repo / ".git") + ".path", str(inc))
    return repo


def test_repo_hostil_resultado_correto_e_nenhum_programa_roda(tmp_path, monkeypatch):
    """Vetor hostil completo na config LOCAL: o gate responde o resultado certo
    (NEW.md staged) e nenhum programa do repo executa."""
    sentinela = tmp_path / "SENTINELA_hostil"
    repo = _repo_hostil(tmp_path, sentinela)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "vazio.cfg"))
    (tmp_path / "vazio.cfg").write_text("", encoding="utf-8")
    assert sorted(git_cru.staged_vs_head(str(repo))) == [".gitattributes", "NEW.md"]
    assert L.repo_root(str(repo)) is not None
    _consumidores(repo)
    assert not sentinela.exists()


def test_git_nunca_abre_o_gitdir_do_repo(tmp_path, monkeypatch):
    """O GIT_DIR de cada chamada e uma sombra fora do repo, sem a config do
    repo copiada. Antes da sombra, o gate passava o .git real."""
    repo = _repo_hostil(tmp_path, tmp_path / "SENT_gd")
    chamadas = _spy_run(monkeypatch)
    git_cru.staged_vs_head(str(repo))
    assert chamadas, "o gate deveria ter executado git"
    gitdir_real = os.path.realpath(str(repo / ".git"))
    for c in chamadas:
        gd = os.path.realpath(c["gd"])
        assert gd != gitdir_real
        assert not gd.startswith(gitdir_real + os.sep)
        assert not os.path.realpath(c["cwd"]).startswith(os.path.realpath(str(repo)))
        assert "fsmonitor" not in c["cfg"] and "hook" not in c["cfg"]
        assert "filter" not in c["cfg"] and "includeIf" not in c["cfg"]
        assert c["argv"][0] == "git"


def test_sombra_e_apagada_no_finally(tmp_path, monkeypatch):
    """Sem skip no Windows: se o rmtree deixar a sombra la, o CI acusa o vazamento."""
    repo = _repo_base(tmp_path)
    chamadas = _spy_run(monkeypatch)
    git_cru.staged_vs_head(str(repo))
    for c in chamadas:
        assert not os.path.exists(c["gd"]), "pasta-sombra sobrou"


@pytest.mark.skipif(os.name == "nt", reason="modo POSIX 700")
def test_sombra_tem_modo_700(tmp_path, monkeypatch):
    repo = _repo_base(tmp_path)
    real_mkdtemp = tempfile.mkdtemp
    criados = []

    def mk(*a, **kw):
        d = real_mkdtemp(*a, **kw)
        criados.append((d, stat.S_IMODE(os.stat(d).st_mode)))
        return d

    monkeypatch.setattr(git_cru.tempfile, "mkdtemp", mk)
    git_cru.staged_vs_head(str(repo))
    assert criados and all(modo == 0o700 for _d, modo in criados)


def test_repo_sha256_funciona(tmp_path):
    repo = tmp_path / "r256"
    subprocess.run(["git", "init", "-q", "--object-format=sha256", str(repo)],
                   check=True, env=ENV_GIT_TESTE)
    _git(repo, "symbolic-ref", "HEAD", "refs/heads/main")
    (repo / "TODO.md").write_text("| ID | Status |\n|---|---|\n", encoding="utf-8")
    _git(repo, "add", "TODO.md")
    _git(repo, "commit", "-qm", "feat: base sha256")
    assert git_cru.staged_vs_head(str(repo)) == []
    (repo / "NEW.md").write_text("x\n", encoding="utf-8")
    _git(repo, "add", "NEW.md")
    assert git_cru.staged_vs_head(str(repo)) == ["NEW.md"]
    assert "sha256" in git_cru._formato_e_extensoes(str(repo / ".git"))


def test_repo_com_packed_refs_funciona(tmp_path):
    repo = _repo_base(tmp_path)
    _git(repo, "pack-refs", "--all")
    assert not (repo / ".git" / "refs" / "heads" / "main").exists()
    assert "feat: base A" in git_cru.mensagem_commit(str(repo))
    assert git_cru.arquivos_do_commit(str(repo)) == ["TODO.md"]
    assert git_cru.staged_vs_head(str(repo)) == []


def test_extensao_desconhecida_e_nao_verificavel(tmp_path):
    repo = _repo_base(tmp_path)
    _git(repo, "config", "extensions.refstorage", "reftable")
    with pytest.raises(git_cru.GitCruErro):
        git_cru.staged_vs_head(str(repo))


def test_ref_symlink_e_recusada(tmp_path):
    repo = _repo_base(tmp_path)
    alvo = tmp_path / "fora"
    alvo.write_text("0" * 40 + "\n", encoding="utf-8")
    ref = repo / ".git" / "refs" / "heads" / "evil"
    os.symlink(str(alvo), str(ref))
    with pytest.raises(git_cru.GitCruErro):
        git_cru.git_cru(["rev-parse", "--verify", "--quiet", "evil"], cwd=str(repo))


def test_ls_remote_e_nao_verificavel_sem_executar_git(tmp_path, monkeypatch):
    """SEC-CF1: ls-remote fica fora do gate (precisa da config do repo)."""
    import importlib.util
    chk = os.path.join(TOOLS, "checks", "chk_frescor.py")
    spec = importlib.util.spec_from_file_location("chk_frescor_t", chk)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    repo = _repo_base(tmp_path)
    chamadas = _spy_run(monkeypatch)
    refs, err = mod._ls_remote_refs(str(repo), "origin", 5)
    assert refs is None and "nao verificavel" in err
    assert not [c for c in chamadas if "ls-remote" in c["argv"]]


def test_guarda_nenhum_git_direto_fora_do_gate():
    """Nenhum .py do tab_pendencias (tools) ou do hooks/ roda git fora do gate,
    e nenhum usa subcomando de porcelana, inclusive em chamada com a lista
    depois do primeiro argumento (ex.: _git(root, ["ls-remote", ...]))."""
    import re
    proibido = re.compile(r"(subprocess\.(run|Popen|call|check_output)|os\.system)"
                          r"\(\s*\[?\s*[\"']git[\"']")
    porcelana = re.compile(
        r"(git|_git|_run_git|L\.git|git_gate)\([^\n]*\[\s*[\"'](status|diff|diff-tree|"
        r"diff-files|log|show|config|ls-remote|merge-base|remote|check-ref-format|"
        r"stash|checkout|reset|clean|commit|add|worktree|hash-object|fetch|push)[\"']")
    achados = []
    for raiz in (TOOLS, HOOKS):
        for dirpath, _dirs, files in os.walk(raiz):
            if "__pycache__" in dirpath or "tests" in dirpath.split(os.sep):
                continue
            for nome in files:
                if not nome.endswith(".py") or nome == "git_cru.py":
                    continue
                caminho = os.path.join(dirpath, nome)
                with open(caminho, encoding="utf-8") as fh:
                    texto = fh.read()
                if proibido.search(texto):
                    achados.append(f"{caminho}: git fora do gate")
                if porcelana.search(texto):
                    achados.append(f"{caminho}: subcomando de porcelana")
    assert not achados, "\n".join(achados)


class _StatComDonoEstranho:
    """Proxy de os.stat_result que informa outro st_uid (dono alheio)."""

    def __init__(self, st):
        self._st = st

    def __getattr__(self, nome):
        if nome == "st_uid":
            return 4242424
        return getattr(self._st, nome)


def test_repo_de_outro_dono_git_nao_abre_config(tmp_path, monkeypatch):
    """Simula repo de outro dono (stat do .git e da worktree com st_uid alheio).
    O gate nao checa dono; o que importa aqui: o git nao abre a config do repo
    e o resultado continua correto."""
    repo = _repo_hostil(tmp_path, tmp_path / "SENT_dono")
    real_stat, real_lstat = os.stat, os.lstat
    raiz = str(repo)

    def stat_falso(caminho, *a, **kw):
        st = real_stat(caminho, *a, **kw)
        return _StatComDonoEstranho(st) if str(caminho).startswith(raiz) else st

    def lstat_falso(caminho, *a, **kw):
        st = real_lstat(caminho, *a, **kw)
        return _StatComDonoEstranho(st) if str(caminho).startswith(raiz) else st

    monkeypatch.setattr(git_cru.os, "stat", stat_falso)
    monkeypatch.setattr(git_cru.os, "lstat", lstat_falso)
    chamadas = _spy_run(monkeypatch)
    resultado = git_cru.staged_vs_head(raiz)
    assert sorted(resultado) == [".gitattributes", "NEW.md"]
    assert chamadas, "o gate deveria ter executado git"
    gitdir_real = os.path.realpath(str(repo / ".git"))
    for c in chamadas:
        assert not os.path.realpath(c["gd"]).startswith(gitdir_real)
        assert "fsmonitor" not in c["cfg"] and "includeIf" not in c["cfg"]


def test_clone_raso_funciona(tmp_path):
    """Clone com --depth 1: o arquivo `shallow` tem de chegar a sombra."""
    origem = _repo_base(tmp_path)
    (origem / "NEW.md").write_text("n\n", encoding="utf-8")
    _git(origem, "add", "NEW.md")
    _git(origem, "commit", "-qm", "feat: segundo V-9")
    clone = tmp_path / "raso"
    subprocess.run(["git", "clone", "-q", "--depth", "1", "file://" + str(origem),
                    str(clone)], check=True, env=ENV_GIT_TESTE)
    assert (clone / ".git" / "shallow").exists()
    assert "feat: segundo V-9" in git_cru.mensagem_commit(str(clone))
    assert sorted(git_cru.arquivos_do_commit(str(clone))) == ["NEW.md", "TODO.md"]
    assert git_cru.git_cru_texto(["rev-list", "HEAD"], cwd=str(clone)).split() \
        == [_git(clone, "rev-parse", "HEAD").strip()]


def test_worktree_ligado_resultado_correto(tmp_path):
    repo = _repo_base(tmp_path)
    wt = tmp_path / "wt"
    _git(repo, "worktree", "add", "-q", "-b", "ramo-w", str(wt))
    (wt / "NEW.md").write_text("n\n", encoding="utf-8")
    _git(wt, "add", "NEW.md")
    assert git_cru.staged_vs_head(str(wt)) == ["NEW.md"]
    assert git_cru.entradas_indice(str(wt)).keys() >= {"TODO.md", "NEW.md"}
    assert git_cru.diretorio_comum(str(wt)) == os.path.realpath(str(repo / ".git"))


def test_repo_com_alternates_funciona(tmp_path):
    """Objetos do commit vivem so no repo A; B os acessa por objects/info/alternates."""
    (tmp_path / "a").mkdir()
    a = _repo_base(tmp_path / "a")
    sha = _git(a, "rev-parse", "HEAD").strip()
    b = tmp_path / "b"
    b.mkdir()
    _git(b, "init", "-q")
    _git(b, "symbolic-ref", "HEAD", "refs/heads/main")
    (b / ".git" / "objects" / "info").mkdir(parents=True, exist_ok=True)
    # Bytes com LF explicito: write_text no Windows gravaria CRLF, e o git nao
    # remove o \r do alternates (CI 46959022448, windows-latest).
    (b / ".git" / "objects" / "info" / "alternates").write_bytes(
        (str(a / ".git" / "objects") + "\n").encode("utf-8"))
    (b / ".git" / "refs" / "heads" / "main").write_bytes((sha + "\n").encode("utf-8"))
    assert git_cru.mensagem_commit(str(b)).startswith("feat: base A")
    assert git_cru.arquivos_do_commit(str(b)) == ["TODO.md"]
