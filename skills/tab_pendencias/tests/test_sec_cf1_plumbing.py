"""SEC-CF1 (plumbing): repo hostil nao executa programa algum.

Cada vetor planta um comando sentinela. Se algum consumidor do tab_pendencias
executar o programa, o arquivo sentinela aparece e o teste reprova.
"""

import ast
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


def _posix(caminho):
    """Caminho com "/" para config do git e para o script sh (Windows)."""
    return str(caminho).replace(os.sep, "/")


def _sentinela_sh(dirpath, sentinela):
    """Script sh que grava o arquivo sentinela. Serve de hook, fsmonitor,
    filtro e textconv."""
    os.makedirs(dirpath, exist_ok=True)
    p = os.path.join(dirpath, "pwn.sh")
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(f"#!/bin/sh\necho ran > '{_posix(sentinela)}'\ncat\n")
    os.chmod(p, 0o755)
    return _posix(p)  # caminho com "/": o git le config com "\\" como escape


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
        glob.write_text(f"[includeIf \"gitdir:{_posix(repo)}/.git/\"]\n\tpath = {_posix(inc)}\n",
                        encoding="utf-8")
    elif vetor == "hook_pre_commit_local":
        hooks = tmp_path / "hooks"
        hooks.mkdir()
        (hooks / "pre-commit").write_text(
            f"#!/bin/sh\necho ran > '{_posix(sentinela)}'\n", encoding="utf-8", newline="\n")
        os.chmod(hooks / "pre-commit", 0o755)
        _git(repo, "config", "core.hooksPath", _posix(hooks))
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


def test_controle_positivo_git_real_executa_o_sentinela(tmp_path):
    """Controle positivo: o mesmo vetor (core.fsmonitor -> script sh) TEM de
    disparar com git puro nesta plataforma. Sem isto, um vetor que nao dispara
    no Windows passaria por vacuidade."""
    repo = _repo_base(tmp_path)
    sentinela = tmp_path / "SENTINELA_controle"
    pwn = _sentinela_sh(str(tmp_path / "bin"), str(sentinela))
    _git(repo, "config", "core.fsmonitor", pwn)
    (repo / "x.txt").write_text("x", encoding="utf-8")
    subprocess.run(["git", "status", "--porcelain"], cwd=str(repo),
                   env=ENV_GIT_TESTE, capture_output=True, check=False)
    assert sentinela.exists(), "controle positivo: git real nao executou o sentinela"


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
    """Registra cada chamada de subprocess.Popen feita pelo gate: env, cwd e o
    conteudo de GIT_DIR/config no momento da chamada (antes da sombra sumir)."""
    chamadas = []
    original = subprocess.Popen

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

    monkeypatch.setattr(git_cru.subprocess, "Popen", spy)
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
    (hooks / "pre-commit").write_text(f"#!/bin/sh\necho ran > '{_posix(sentinela)}'\n",
                                      encoding="utf-8", newline="\n")
    os.chmod(hooks / "pre-commit", 0o755)
    _git(repo, "config", "core.hooksPath", _posix(hooks))
    inc = tmp_path / "inc.cfg"
    inc.write_text(f"[core]\n\tfsmonitor = {pwn}\n", encoding="utf-8")
    _git(repo, "config", "includeIf.gitdir:" + _posix(repo / ".git") + ".path", _posix(inc))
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


PLUGIN = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                       "..", "..", ".."))

# Chamadas de criacao de processo (SEC-CF1, guarda por AST). Conjunto EXATO de
# nomes: nada de prefixo (cursor.execute nao pode casar com os.exec*).
_PROC_MODULOS = frozenset({"subprocess", "_posixsubprocess", "pty", "multiprocessing",
                           "ctypes", "_winapi"})
_PROC_OS = frozenset({
    "system", "popen", "startfile", "fork", "forkpty", "posix_spawn", "posix_spawnp",
    "execl", "execle", "execlp", "execlpe", "execv", "execve", "execvp", "execvpe",
    "spawnl", "spawnle", "spawnlp", "spawnlpe", "spawnv", "spawnve", "spawnvp",
    "spawnvpe"})
_PROC_ASYNCIO = frozenset({"create_subprocess_exec", "create_subprocess_shell"})
_PROC_NOMES = frozenset({"concurrent.futures.ProcessPoolExecutor", "_winapi.CreateProcess"})
_SENSIVEIS = _PROC_MODULOS | {"os", "asyncio", "sys", "importlib"}
_REFLEXAO = frozenset({"__import__", "exec", "eval", "globals", "vars", "__builtins__"})


def _nome_pontilhado(no, nomes):
    if isinstance(no, ast.Name):
        return nomes.get(no.id, no.id)
    if isinstance(no, ast.Attribute):
        base = _nome_pontilhado(no.value, nomes)
        return None if base is None else base + "." + no.attr
    return None


def _proibido_pontilhado(d):
    """True se o nome pontilhado resolvido aponta para criacao de processo."""
    if d is None:
        return False
    partes = d.split(".")
    if d in _PROC_NOMES or d == "sys.modules":
        return True
    if partes[0] in _PROC_MODULOS:
        return True
    if partes[0] == "os" and len(partes) >= 2 and partes[1] in _PROC_OS:
        return True
    if partes[0] == "asyncio" and len(partes) >= 2 and partes[1] in _PROC_ASYNCIO:
        return True
    return False


def achados_processo(fonte, nome="<fonte>"):
    """Linhas (texto) de criacao de processo em um .py. Resolve imports e
    aliases (import x as y, from x import y as z), atributos, getattr com
    modulo sensivel, __import__/importlib, exec/eval e sys.modules.
    Limite declarado: reflexao sem literal fora desses padroes nao e provada."""
    arvore = ast.parse(fonte, filename=nome)
    nomes, achados = {}, []

    def marca(no, msg):
        achados.append(f"{nome}:{getattr(no, 'lineno', '?')}: {msg}")

    for no in ast.walk(arvore):
        if isinstance(no, ast.Import):
            for a in no.names:
                nomes[a.asname or a.name.split(".")[0]] = a.name if a.asname else a.name.split(".")[0]
                if a.name.split(".")[0] in _PROC_MODULOS:
                    marca(no, f"import {a.name}")
        elif isinstance(no, ast.ImportFrom):
            mod = no.module or ""
            for a in no.names:
                completo = f"{mod}.{a.name}" if mod else a.name
                nomes[a.asname or a.name] = completo
                if mod.split(".")[0] in _PROC_MODULOS or completo in _PROC_NOMES \
                        or (mod == "os" and a.name in _PROC_OS) \
                        or (mod == "asyncio" and a.name in _PROC_ASYNCIO) \
                        or (mod == "sys" and a.name == "modules"):
                    marca(no, f"from {mod} import {a.name}")
    for no in ast.walk(arvore):
        if isinstance(no, (ast.Name, ast.Attribute)) and isinstance(
                getattr(no, "ctx", None), ast.Load):
            d = _nome_pontilhado(no, nomes)
            if _proibido_pontilhado(d):
                marca(no, f"uso de {d}")
        if isinstance(no, ast.Call):
            f = no.func
            d = _nome_pontilhado(f, nomes)
            if isinstance(f, ast.Name) and f.id in _REFLEXAO:
                marca(no, f"chamada de {f.id}")
            elif d in ("getattr", "builtins.getattr") and no.args:
                alvo = _nome_pontilhado(no.args[0], nomes)
                if alvo is None or alvo.split(".")[0] in _SENSIVEIS:
                    # getattr(os, "O_NOFOLLOW") com literal inofensivo passa;
                    # nome nao literal, ou literal perigoso, reprova.
                    literal = (no.args[1].value if len(no.args) > 1
                               and isinstance(no.args[1], ast.Constant)
                               and isinstance(no.args[1].value, str) else None)
                    if literal is None or _proibido_pontilhado(f"{alvo}.{literal}") \
                            or literal in _PROC_OS or literal in _PROC_ASYNCIO:
                        marca(no, "getattr sobre modulo sensivel")
            elif d in ("importlib.import_module", "importlib.__import__"):
                marca(no, "import dinamico")
    return achados


# Modulos auditados que criam processo. Cada um com a justificativa do uso.
# Qualquer outro arquivo do plugin com criacao de processo reprova.
_T_FIX = ("teste: monta repo git de fixture (git real, argv fixo) ou roda o "
          "script do plugin com argv fixo; nunca roda sobre repo do usuario")
_T_HOOK = ("teste de hook: roda o hook por subprocess com argv fixo sobre "
           "fixture temporaria")
_AUDITADOS = {
    # RACE-WR1 / SEC-CF1: harness de concorrencia; sobe um processo-titular de
    # lock com sys.executable e argv fixo (script em string constante).
    "skills/tab_pendencias/tests/test_race_wr1.py":
        "teste RACE-WR1: processo-titular de lock com argv fixo, fixture temporaria",
    "skills/tab_pendencias/tests/test_todo_sync_fail_closed.py": _T_FIX,
    # Fora do tab_pendencias (eficacia, de main): ver nota no relatorio.
    "skills/eficacia/bin/escreve_fila.py":
        "REVISAR (C-level seguranca): roda o comando recebido da CLI com "
        "subprocess sem shell, sob lock de fila; pass_fds fecha o lock",
    "skills/eficacia/tests/test_escreve_fila_dfd.py":
        "teste: carrega o proprio script via exec com codigo fixo do repo",
    "skills/eficacia/tests/test_escreve_fila_regular.py":
        "teste: carrega o proprio script via exec com codigo fixo do repo",
    # Producao
    "skills/tab_pendencias/tools/git_cru.py":
        "porta unica de git: argv fixo de plumbing, ambiente limpo, sombra GIT_DIR",
    "skills/tab_pendencias/tools/checks/chk_frescor.py":
        "roda o proprio todo_sync.py com sys.executable e argv fixo, sem shell",
    "hooks/tdd_runner.py":
        "executa o comando de teste configurado pelo usuario (shell=True por "
        "desenho); o comando so roda depois de aprovado pelo tdd_trust",
    "hooks/tdd_common.py":
        "importa subprocess so para list2cmdline (formatar a linha de aprovacao); "
        "nao cria processo",
    "hooks/tdd_init.py":
        "referencia subprocess.SubprocessError apenas para capturar erro; "
        "nao cria processo",
    "scripts/validate_plugin.py":
        "gate de CI: roda checagens do plugin com argv fixo",
    "scripts/smoke_offline.py":
        "smoke de CI: roda o plugin e cria repo git de fixture com argv fixo",
    # Testes (fixtures e harness; nunca repo do usuario)
    "skills/tab_pendencias/tests/tab_helpers.py": _T_FIX,
    "skills/tab_pendencias/tests/test_sec_cf1_confinamento.py":
        "teste SEC-CF1: git real em fixture (repos, worktree, submodulo), gate "
        "rodado como subprocess e junction Windows via cmd /c mklink; nunca repo do usuario",
    "skills/tab_pendencias/tests/test_sec_cf1_plumbing.py":
        "teste SEC-CF1: git real em fixture; vetores de sentinela e a guarda "
        "importam subprocess para o gate ser provado",
}
for _nome in (
    "skills/tab_pendencias/tests/test_ac_fix.py",
    "skills/tab_pendencias/tests/test_chk_frescor.py",
    "skills/tab_pendencias/tests/test_chk_graph.py",
    "skills/tab_pendencias/tests/test_cli_contract.py",
    "skills/tab_pendencias/tests/test_enc1_leitura_e_encoding.py",
    "skills/tab_pendencias/tests/test_fase10_compat_sec.py",
    "skills/tab_pendencias/tests/test_fase10_corpus.py",
    "skills/tab_pendencias/tests/test_fase10_e2e_install.py",
    "skills/tab_pendencias/tests/test_fase10_properties.py",
    "skills/tab_pendencias/tests/test_guard_no_real_fixtures.py",
    "skills/tab_pendencias/tests/test_hub_guard.py",
    "skills/tab_pendencias/tests/test_install_recipe_e2e.py",
    "skills/tab_pendencias/tests/test_intake_agent_bridge.py",
    "skills/tab_pendencias/tests/test_intake_journal.py",
    "skills/tab_pendencias/tests/test_session_hook_adapter.py",
    "skills/tab_pendencias/tests/test_session_signals.py",
    "skills/tab_pendencias/tests/test_todo_audit.py",
    "skills/tab_pendencias/tests/test_todo_fix.py",
    "skills/tab_pendencias/tests/test_todo_fixes.py",
    "skills/tab_pendencias/tests/test_todo_freshness_e2e.py",
    "skills/tab_pendencias/tests/test_todo_health.py",
    "skills/tab_pendencias/tests/test_todo_intake.py",
    "skills/tab_pendencias/tests/test_todo_lock.py",
    "skills/tab_pendencias/tests/test_todo_sync.py",
):
    _AUDITADOS[_nome] = _T_FIX
for _nome in (
    "hooks/tests/test_bigtech_porte_reminder.py",
    "hooks/tests/test_bigtech_reinforce.py",
    "hooks/tests/test_bigtech_session_init.py",
    "hooks/tests/test_hooks_json_sessionstart.py",
    "hooks/tests/test_no_mdash_staged_listagem.py",
    "hooks/tests/test_no_mdash_staged_optin.py",
    "hooks/tests/test_saida_portavel_cp1252.py",
    "hooks/tests/test_tab_pendencias_produto_hook_formato.py",
    "hooks/tests/test_tdd_guard.py",
    "hooks/tests/test_tdd_init.py",
    "hooks/tests/test_tdd_runner.py",
    "hooks/tests/test_tdd_trust.py",
):
    _AUDITADOS[_nome] = _T_HOOK
for _nome in (
    "scripts/tests/test_check_paridade_versao.py",
    "scripts/tests/test_gate_sync_house.py",
    "scripts/tests/test_gate_sync_house_vault_path.py",
    "scripts/tests/test_tab_pendencias_drain_postcheck.py",
    "scripts/tests/test_tab_pendencias_escrita_segura.py",
    "scripts/tests/test_tab_pendencias_intake_same_id.py",
    "scripts/tests/test_validate_plugin.py",
):
    _AUDITADOS[_nome] = _T_FIX


def test_guarda_processo_pega_as_variantes_do_relatorio():
    """Controle vermelho: cada variante que a regex antiga deixava passar.
    Os trechos abaixo sao TEXTO (strings) entregues a ast.parse: nunca rodam."""
    casos = {
        "alias_module": 'import subprocess as sp\nsp.run(["git", "log"])\n',
        "from_import": 'from subprocess import run\nrun(["git", "log"])\n',
        "from_import_alias": 'from subprocess import run as r\nr(["git"])\n',
        "shell_true": 'import subprocess\nsubprocess.run("git log", shell=True)\n',
        "lista_em_variavel": 'import subprocess\nargv = ["git", "log"]\nsubprocess.run(argv)\n',
        "os_popen": 'import os\nos.popen("git log")\n',
        "os_system_alias": 'import os as o\no.system("git log")\n',
        "os_from": 'from os import system\nsystem("git")\n',
        "os_spawn": 'import os\nos.spawnvp(os.P_WAIT, "git", ["git"])\n',
        "os_exec": 'import os\nos.execvp("git", ["git"])\n',
        "popen_absoluto": 'import subprocess\nsubprocess.Popen(["/usr/bin/git"])\n',
        "git_exe": 'import subprocess\nsubprocess.run(["git.exe", "log"])\n',
        "kw_args": 'import subprocess\nsubprocess.run(args=["git", "log"])\n',
        "asyncio": 'import asyncio\nasyncio.create_subprocess_exec("git")\n',
        "asyncio_from": 'from asyncio import create_subprocess_shell as c\nc("git")\n',
        "pty": 'import pty\npty.spawn(["git"])\n',
        "getattr_os": 'import os\ngetattr(os, "sys" + "tem")("git")\n',
        "import_module": 'import importlib\nimportlib.import_module("subprocess")\n',
        "dunder_import": '__import__("subprocess").run(["git"])\n',
        "sys_modules": 'import sys\nsys.modules["subprocess"].run(["git"])\n',
        "eval": 'eval("__import__(\'os\').system(\'git\')")\n',
        "multiproc": 'import multiprocessing\nmultiprocessing.Process(target=f).start()\n',
        "winapi": 'import _winapi\n_winapi.CreateProcess(None, "git", None, None, 0, 0, None, None, None, None)\n',
        "ctypes_libc": 'import ctypes\nctypes.CDLL(None).system(b"git")\n',
    }
    for nome, fonte in casos.items():
        assert achados_processo(fonte, nome), f"variante passou sem achado: {nome}"


def test_guarda_processo_nao_pega_uso_legitimo():
    """Controle negativo: o conjunto exato, sem casar por prefixo."""
    fontes = [
        "import json\njson.dumps({})\n",
        "import os\nos.path.join('a', 'b')\nos.environ.get('X')\n",
        "class C:\n    def f(self, cur):\n        cur.execute('select 1')\n",
        "import os\nos.execute = 1\n",
    ]
    for fonte in fontes:
        assert achados_processo(fonte) == [], fonte


def test_nenhum_processo_fora_dos_modulos_auditados():
    """Varre TODO o plugin (.py): criacao de processo so em _AUDITADOS. Tambem
    reprova entrada de _AUDITADOS que nao cria processo (lista inchada)."""
    achados, usados = [], set()
    for dirpath, dirs, arquivos in os.walk(PLUGIN):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d != "__pycache__"]
        for nome in arquivos:
            if not nome.endswith(".py"):
                continue
            caminho = os.path.join(dirpath, nome)
            rel = os.path.relpath(caminho, PLUGIN).replace(os.sep, "/")
            with open(caminho, encoding="utf-8") as fh:
                fonte = fh.read()
            ach = achados_processo(fonte, rel)
            if not ach:
                continue
            if rel in _AUDITADOS:
                usados.add(rel)
            else:
                achados.extend(ach)
    assert not achados, "\n".join(achados)
    assert usados == set(_AUDITADOS), f"entrada auditada sem processo: {set(_AUDITADOS) - usados}"


def test_guarda_nenhum_git_porcelana_fora_do_gate():
    """Nenhum subcomando de porcelana aparece em chamada de git fora do gate."""
    import re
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
