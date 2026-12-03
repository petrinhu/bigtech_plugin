"""SEC-CF1 (confinamento e fail-open): o gate so le o que pertence ao repo
auditado; o que nao pode provar vira "nao verificavel" (recusa com motivo),
nunca sucesso silencioso.

Fontes do desenho: git-scm gitrepository-layout (commondir relativo ao gitdir;
worktrees/<id>/gitdir = back-link absoluto ou relativo com
worktree.useRelativePaths); docs do Python os (O_NOFOLLOW, dir_fd,
supports_dir_fd); openat2(2) RESOLVE_BENEATH (Linux 5.6+) para a classe
"caminho que escapa por symlink".
"""

import importlib.util
import os
import subprocess
import sys

import pytest

from tab_helpers import ENV_GIT_TESTE

TESTS = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.normpath(os.path.join(TESTS, "..", "tools"))
HOOKS = os.path.normpath(os.path.join(TESTS, "..", "..", "..", "hooks"))
GATE = os.path.join(TOOLS, "hooks", "no_mdash_staged.py")
sys.path.insert(0, TOOLS)

import git_cru  # noqa: E402
import todo_lib as L  # noqa: E402

SEGREDO = "SEGREDO-VITIMA-msg"


def _git(cwd, *args):
    return subprocess.run(["git", *args], cwd=str(cwd), env=ENV_GIT_TESTE,
                          capture_output=True, text=True, check=True).stdout


def _repo(caminho, msg="feat: base A"):
    caminho.mkdir(parents=True, exist_ok=True)
    _git(caminho, "init", "-q")
    _git(caminho, "symbolic-ref", "HEAD", "refs/heads/main")
    (caminho / "TODO.md").write_text("| ID | Status |\n|---|---|\n| A | 🔄 |\n",
                                     encoding="utf-8")
    _git(caminho, "add", "TODO.md")
    _git(caminho, "commit", "-qm", msg)
    return caminho


def _vitima(tmp):
    """Repo alheio com mensagem sigilosa: nunca pode vazar pelo gate."""
    return _repo(tmp / "vitima", msg=SEGREDO)


def _recusa(fn, *args, **kw):
    """Chamada que TEM de recusar (GitCruErro) e cuja mensagem nao vaza a vitima."""
    with pytest.raises(git_cru.GitCruErro) as info:
        fn(*args, **kw)
    assert SEGREDO not in str(info.value)
    return str(info.value)


# ------------------------------ achado 1 ------------------------------------

def test_gitfile_para_gitdir_alheio_nao_le_mensagem(tmp_path):
    vit = _vitima(tmp_path)
    atk = tmp_path / "atacante"
    atk.mkdir()
    (atk / ".git").write_text(f"gitdir: {vit}/.git\n", encoding="utf-8")
    _recusa(git_cru.mensagem_commit, str(atk))
    _recusa(git_cru.entradas_indice, str(atk))
    _recusa(git_cru.arquivos_do_commit, str(atk))


def test_symlink_de_git_para_gitdir_alheio_recusa(tmp_path):
    vit = _vitima(tmp_path)
    atk = tmp_path / "atacante"
    atk.mkdir()
    try:
        os.symlink(f"{vit}/.git", atk / ".git")
    except OSError:
        pytest.skip("sem privilegio para criar symlink nesta plataforma")
    _recusa(git_cru.mensagem_commit, str(atk))


def test_commondir_sem_backlink_recusa(tmp_path):
    vit = _vitima(tmp_path)
    atk = tmp_path / "atacante"
    gd = atk / ".git"
    (gd / "refs").mkdir(parents=True)
    (gd / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
    (gd / "commondir").write_text(f"{vit}/.git\n", encoding="utf-8")
    _recusa(git_cru.mensagem_commit, str(atk))


def test_backlink_que_aponta_para_outro_lugar_recusa(tmp_path):
    vit = _vitima(tmp_path)
    atk = tmp_path / "atacante"
    atk.mkdir()
    gd_falso = vit / ".git" / "worktrees" / "x"
    gd_falso.mkdir(parents=True)
    (gd_falso / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
    (gd_falso / "commondir").write_text("../..\n", encoding="utf-8")
    (gd_falso / "gitdir").write_text(str(tmp_path / "outro" / ".git") + "\n",
                                     encoding="utf-8")
    (atk / ".git").write_text(f"gitdir: {gd_falso}\n", encoding="utf-8")
    _recusa(git_cru.mensagem_commit, str(atk))


def test_worktree_ligado_absoluto_funciona(tmp_path):
    main = _repo(tmp_path / "principal")
    wt = tmp_path / "wt"
    _git(main, "worktree", "add", "-q", "-b", "ramo-abs", str(wt))
    (wt / "NEW.md").write_text("n\n", encoding="utf-8")
    _git(wt, "add", "NEW.md")
    assert git_cru.staged_vs_head(str(wt)) == ["NEW.md"]
    assert "feat: base A" in git_cru.mensagem_commit(str(wt))


def test_worktree_ligado_relativo_funciona(tmp_path):
    main = _repo(tmp_path / "principal")
    _git(main, "config", "worktree.useRelativePaths", "true")
    wt = tmp_path / "wt"
    _git(main, "worktree", "add", "-q", "-b", "ramo-rel", str(wt))
    back = (main / ".git" / "worktrees" / "wt" / "gitdir").read_text(encoding="utf-8")
    if os.path.isabs(back.strip()):
        pytest.skip("git sem worktree.useRelativePaths (exige git 2.48+)")
    assert git_cru.staged_vs_head(str(wt)) == []
    assert "feat: base A" in git_cru.mensagem_commit(str(wt))


def test_separate_git_dir_fora_da_raiz_nao_verificavel(tmp_path):
    """Pina o comportamento: gitdir fora da raiz sem back-link de worktree e
    'nao verificavel' (regra estrita da SEC-CF1). Regressao aceita e declarada."""
    raiz = tmp_path / "repo"
    raiz.mkdir()
    _git(tmp_path, "init", "-q", "--separate-git-dir", str(tmp_path / "gd_fora"), str(raiz))
    _git(raiz, "symbolic-ref", "HEAD", "refs/heads/main")
    (raiz / "TODO.md").write_text("x\n", encoding="utf-8")
    _git(raiz, "add", "TODO.md")
    _git(raiz, "commit", "-qm", "feat: sep")
    # Controle: o repo e valido para o git; so a regra de confinamento recusa.
    assert _git(raiz, "rev-parse", "HEAD").strip()
    _recusa(git_cru.mensagem_commit, str(raiz))


def _submodulo(tmp):
    """Superprojeto com um submodulo commitado; devolve (super, submodulo_path)."""
    sup = _repo(tmp / "super")
    sub = _repo(tmp / "sub_origem", msg="feat: sub base")
    _git(sup, "-c", "protocol.file.allow=always", "submodule", "add", "-q",
         str(sub), "modulo")
    _git(sup, "commit", "-qm", "feat: add submodule")
    return sup, sup / "modulo"


def _gd_do_submodulo(sub):
    """gitdir real do submodulo: <super>/.git/modules/<nome>."""
    gitfile = (sub / ".git").read_text(encoding="utf-8").strip()
    alvo = gitfile.split("gitdir:", 1)[1].strip()
    return os.path.normpath(os.path.join(str(sub), alvo))


def test_submodulo_legitimo_funciona(tmp_path):
    """Regressao corrigida: o gitdir de submodulo fica em <super>/.git/modules,
    fora da raiz do submodulo, e o gate e o --audit tem de funcionar la dentro."""
    _sup, sub = _submodulo(tmp_path)
    assert "feat: sub base" in git_cru.mensagem_commit(str(sub))
    assert git_cru.staged_vs_head(str(sub)) == []
    (sub / "NEW.md").write_text("texto simples\n", encoding="utf-8")
    _git(sub, "add", "NEW.md")
    assert git_cru.staged_vs_head(str(sub)) == ["NEW.md"]
    res = subprocess.run([sys.executable, GATE], cwd=str(sub), capture_output=True,
                         text=True, env=ENV_GIT_TESTE)
    assert res.returncode == 0, res.stdout + res.stderr


def test_submodulo_core_worktree_divergente_recusa(tmp_path):
    """A ligacao core.worktree do modulo e o back-link: aponta para outra pasta
    -> nao verificavel."""
    _sup, sub = _submodulo(tmp_path)
    cfg = os.path.join(_gd_do_submodulo(sub), "config")
    texto = open(cfg, encoding="utf-8").read()
    outro = str(tmp_path / "outra")
    novo = "\n".join(
        f"\tworktree = {outro}" if "worktree" in ln else ln for ln in texto.split("\n"))
    open(cfg, "w", encoding="utf-8", newline="\n").write(novo)
    _recusa(git_cru.mensagem_commit, str(sub))


def test_submodulo_sem_core_worktree_recusa(tmp_path):
    _sup, sub = _submodulo(tmp_path)
    cfg = os.path.join(_gd_do_submodulo(sub), "config")
    texto = open(cfg, encoding="utf-8").read()
    open(cfg, "w", encoding="utf-8", newline="\n").write(
        "\n".join(ln for ln in texto.split("\n") if "worktree" not in ln))
    _recusa(git_cru.mensagem_commit, str(sub))


def test_gitfile_para_repo_comum_com_core_worktree_forjado_recusa(tmp_path):
    """Um .git que aponta para o .git de um repo comum (nao modules/) nao vira
    submodulo, mesmo que o config desse repo declare core.worktree de volta."""
    vit = _vitima(tmp_path)
    atk = tmp_path / "atacante"
    atk.mkdir()
    _git(vit, "config", "core.worktree", str(atk))
    (atk / ".git").write_text(f"gitdir: {vit}/.git\n", encoding="utf-8")
    _recusa(git_cru.mensagem_commit, str(atk))


@pytest.mark.skipif(os.name == "nt", reason="dono POSIX (st_uid)")
def test_submodulo_de_superprojeto_de_outro_dono_recusa(tmp_path, monkeypatch):
    _sup, sub = _submodulo(tmp_path)
    alvo = str(_sup / ".git")

    class _Dono:
        def __init__(self, st):
            self._st = st
        st_uid = 4242424

        def __getattr__(self, n):
            return getattr(self._st, n)

    real = os.stat

    def falso(c, *a, **kw):
        st = real(c, *a, **kw)
        return _Dono(st) if str(c).startswith(alvo) else st
    monkeypatch.setattr(git_cru.os, "stat", falso)
    _recusa(git_cru.mensagem_commit, str(sub))


def test_mensagem_de_repo_nao_verificavel_nao_diz_nao_e_repo(tmp_path):
    """Repo que existe e nao se verifica nao pode ser descrito como 'nao e um
    repositorio git' (confunde quem esta num repo de verdade)."""
    import todo_lib
    r = _repo_reftable(tmp_path / "msg", com_travessao=False)
    motivo = todo_lib.motivo_sem_repo(str(r))
    assert motivo and "nao pode ser verificado" in motivo and "reftable" in motivo
    assert "nao e um repositorio" not in motivo.lower()
    solto = tmp_path / "solto"
    solto.mkdir()
    assert "nao e um repositorio" in todo_lib.motivo_sem_repo(str(solto)).lower()


@pytest.mark.skipif(os.name == "nt", reason="dono POSIX (st_uid)")
def test_linked_de_outro_dono_nao_verificavel(tmp_path, monkeypatch):
    main = _repo(tmp_path / "principal")
    wt = tmp_path / "wt"
    _git(main, "worktree", "add", "-q", "-b", "ramo-uid", str(wt))
    real_stat = os.stat
    real_lstat = os.lstat
    alvo = str(main / ".git")  # texto puro: realpath dentro do patch recursaria

    class _Dono:
        def __init__(self, st):
            self._st = st
        st_uid = 4242424

        def __getattr__(self, n):
            return getattr(self._st, n)

    def falso(real):
        def f(c, *a, **kw):
            st = real(c, *a, **kw)
            return _Dono(st) if str(c).startswith(alvo) else st
        return f

    monkeypatch.setattr(git_cru.os, "stat", falso(real_stat))
    monkeypatch.setattr(git_cru.os, "lstat", falso(real_lstat))
    _recusa(git_cru.mensagem_commit, str(wt))


@pytest.mark.skipif(os.name != "nt", reason="junction so existe no Windows")
def test_junction_que_escapa_da_raiz_nao_verificavel(tmp_path):
    vit = _vitima(tmp_path)
    atk = tmp_path / "atacante"
    atk.mkdir()
    jun = atk / "gdj"
    subprocess.run(["cmd", "/c", "mklink", "/J", str(jun), str(vit / ".git")],
                   check=True, capture_output=True)
    (atk / ".git").write_text(f"gitdir: {jun.as_posix()}\n", encoding="utf-8")
    _recusa(git_cru.mensagem_commit, str(atk))


def test_gate_gitfile_externo_bloqueia_sem_vazar(tmp_path):
    vit = _vitima(tmp_path)
    atk = tmp_path / "atacante"
    atk.mkdir()
    (atk / ".git").write_text(f"gitdir: {vit}/.git\n", encoding="utf-8")
    r = subprocess.run([sys.executable, GATE], cwd=str(atk), capture_output=True,
                       text=True, env=ENV_GIT_TESTE)
    assert r.returncode == 1, r.stderr
    assert SEGREDO not in r.stdout + r.stderr


# ------------------------------ achado 2 ------------------------------------

def _repo_reftable(tmp, com_travessao=True):
    """Repo com travessao staged; depois vira reftable FABRICADO (config +
    pasta), sem depender da versao do git do runner."""
    r = tmp / "rt"
    _repo(r)
    if com_travessao:
        (r / "doc.md").write_text("linha com travessao — aqui\n", encoding="utf-8")
    else:
        (r / "doc.md").write_text("texto simples\n", encoding="utf-8")
    (r / ".no_mdash.json").write_text('{"publico": ["doc.md"]}', encoding="utf-8")
    _git(r, "add", "doc.md", ".no_mdash.json")
    _git(r, "config", "core.repositoryformatversion", "1")
    _git(r, "config", "extensions.refstorage", "reftable")
    (r / ".git" / "reftable").mkdir()
    return r


def test_gate_reftable_bloqueia_com_motivo(tmp_path):
    r = _repo_reftable(tmp_path)
    res = subprocess.run([sys.executable, GATE], cwd=str(r), capture_output=True,
                         text=True, env=ENV_GIT_TESTE)
    assert res.returncode == 1, res.stdout + res.stderr
    assert "gate disabled" not in res.stderr
    assert "reftable" in (res.stdout + res.stderr)


def test_gate_fora_de_repo_continua_liberando(tmp_path):
    solto = tmp_path / "solto"
    solto.mkdir()
    res = subprocess.run([sys.executable, GATE], cwd=str(solto), capture_output=True,
                         text=True, env=ENV_GIT_TESTE)
    assert res.returncode == 0
    assert "gate disabled" in res.stderr


def test_gate_repo_normal_com_travessao_continua_bloqueando(tmp_path):
    r = _repo_reftable(tmp_path / "n", com_travessao=True)
    (r / ".git" / "reftable").rmdir()
    _git(r, "config", "--unset", "extensions.refstorage")
    _git(r, "config", "core.repositoryformatversion", "0")
    res = subprocess.run([sys.executable, GATE], cwd=str(r), capture_output=True,
                         text=True, env=ENV_GIT_TESTE)
    assert res.returncode == 1


def test_consumidor_reftable_nunca_vira_sucesso(tmp_path):
    """Um teste por consumidor: em repo nao verificavel, nenhum consumidor
    declara sucesso onde o caminho certo era barrar."""
    r = _repo_reftable(tmp_path / "c", com_travessao=False)
    todo = str(r / "TODO.md")

    import todo_fix
    import todo_intake
    import todo_lock
    import checks.chk_frescor as chk_frescor
    import checks.chk_projeto as chk_projeto
    import session_signals

    sujo, _motivo = todo_fix._working_tree_status(str(r), todo)
    assert sujo is True, "todo_fix --apply deve barrar"

    sujo, _motivo = todo_intake._working_tree_dirty(todo)
    assert sujo is True, "todo_intake --apply deve barrar"

    assert L.repo_root(str(r)) is None, "raiz nao verificavel e None, nunca um caminho"
    # SEC-ES1 achado 7: a recusa PROPAGA (nunca "" = sucesso ou varredura).
    with pytest.raises(git_cru.GitCruErro):
        L.git(["rev-parse", "HEAD"], cwd=str(r))

    ok, _out = chk_frescor._git(str(r), ["rev-parse", "HEAD"], 5)
    assert ok is False

    assert chk_projeto._via_git(str(r)) is None, "cai na varredura, nao em lista vazia"
    assert todo_lock.resolve_git_common_dir(str(r)) is None
    assert git_cru.diretorio_comum(str(r)) is None

    session_signals.collect_signals(str(r))  # nao pode lancar nem afirmar git

    spec = importlib.util.spec_from_file_location(
        "tdd_init_t", os.path.join(HOOKS, "tdd_init.py"))
    tdd = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tdd)
    assert "TODO.md" in tdd._files(str(r)), "tdd cai na listagem do disco, nao em vazio"


def test_todo_sync_nao_grava_em_repo_nao_verificavel(tmp_path):
    """todo_sync esta fora do escopo deste ramo (outro agente). Este teste so
    fixa que --apply nao reescreve o TODO.md de um repo nao verificavel."""
    r = _repo_reftable(tmp_path / "s", com_travessao=False)
    antes = (r / "TODO.md").read_text(encoding="utf-8")
    import todo_sync
    try:
        todo_sync.run(["--apply", "--since", "HEAD"], root=str(r))
    except SystemExit:
        pass
    assert (r / "TODO.md").read_text(encoding="utf-8") == antes


# ------------------------------ achado 4 ------------------------------------

def test_arquivo_sujo_nao_segue_symlink_com_mesmo_conteudo(tmp_path):
    r = _repo(tmp_path / "r")
    conteudo = (r / "TODO.md").read_bytes()
    externo = tmp_path / "externo.md"
    externo.write_bytes(conteudo)
    (r / "TODO.md").unlink()
    try:
        os.symlink(str(externo), r / "TODO.md")
    except OSError:
        pytest.skip("sem privilegio para symlink")
    sujo, motivo = git_cru.arquivo_sujo(str(r), "TODO.md")
    assert sujo is True, motivo


def test_arquivo_sujo_recusa_diretorio_intermediario_symlink(tmp_path):
    r = tmp_path / "r"
    r.mkdir()
    _git(r, "init", "-q")
    _git(r, "symbolic-ref", "HEAD", "refs/heads/main")
    (r / "sub").mkdir()
    (r / "sub" / "x.md").write_text("ok\n", encoding="utf-8")
    _git(r, "add", "sub/x.md")
    _git(r, "commit", "-qm", "feat: sub")
    fora = tmp_path / "fora"
    fora.mkdir()
    (fora / "x.md").write_text("ok\n", encoding="utf-8")
    (r / "sub" / "x.md").unlink()
    (r / "sub").rmdir()
    try:
        os.symlink(str(fora), r / "sub")
    except OSError:
        pytest.skip("sem privilegio para symlink")
    sujo, _ = git_cru.arquivo_sujo(str(r), "sub/x.md")
    assert sujo is True


def test_arquivo_sujo_teto_de_tamanho(tmp_path, monkeypatch):
    r = _repo(tmp_path / "r")
    monkeypatch.setattr(git_cru, "_LIMITE_ARQUIVO", 8)
    sujo, motivo = git_cru.arquivo_sujo(str(r), "TODO.md")
    assert sujo is True and "grande" in motivo


def test_gitfile_com_tamanho_excessivo_recusa(tmp_path):
    atk = tmp_path / "atk"
    atk.mkdir()
    (atk / ".git").write_text("gitdir: " + "A" * 10_000 + "\n", encoding="utf-8")
    _recusa(git_cru.mensagem_commit, str(atk))


def test_saida_do_git_tem_teto(tmp_path, monkeypatch):
    r = _repo(tmp_path / "r")
    for i in range(30):
        (r / f"f{i}.md").write_text("x\n", encoding="utf-8")
        _git(r, "add", f"f{i}.md")
    monkeypatch.setattr(git_cru, "_LIMITE_SAIDA", 64)
    _recusa(git_cru.git_cru, ["ls-files", "-s"], cwd=str(r))


def test_entradas_indice_rejeita_absoluto_e_pai(monkeypatch):
    def falso(args, cwd=None, timeout=15):
        if args[0] == "ls-files":
            return b"100644 " + b"a" * 40 + b" 0\t../fora.md\x00"
        return b""
    monkeypatch.setattr(git_cru, "git_cru", falso)
    with pytest.raises(git_cru.GitCruErro):
        git_cru.entradas_indice("/qualquer")
    monkeypatch.setattr(git_cru, "git_cru", lambda a, cwd=None, timeout=15: (
        b"100644 " + b"a" * 40 + b" 0\t/etc/hostname\x00" if a[0] == "ls-files" else b""))
    with pytest.raises(git_cru.GitCruErro):
        git_cru.entradas_indice("/qualquer")


def test_arvore_do_head_rejeita_pai_e_absoluto(monkeypatch):
    def falso(args, cwd=None, timeout=15):
        if args[0] == "rev-parse":
            return b"a" * 40 + b"\n"
        if args[0] == "ls-tree":
            return b"100644 blob " + b"b" * 40 + b"\t../x.md\x00"
        return b""
    monkeypatch.setattr(git_cru, "git_cru", falso)
    with pytest.raises(git_cru.GitCruErro):
        git_cru.entradas_head("/qualquer")


def test_intake_nao_checa_repo_do_cwd_quando_o_todo_e_de_outro(tmp_path, monkeypatch):
    """Fallback pelo cwd: um repo LIMPO no cwd nao pode provar a arvore de um
    TODO que esta em repo nao verificavel. Antes: checava o repo errado (e,
    entre volumes, lancava ValueError no relpath)."""
    todo_repo = _repo_reftable(tmp_path / "todo", com_travessao=False)
    cwd_repo = _repo(tmp_path / "limpo")
    monkeypatch.chdir(cwd_repo)
    import todo_intake
    sujo, _motivo = todo_intake._working_tree_dirty(str(todo_repo / "TODO.md"))
    assert sujo is True
