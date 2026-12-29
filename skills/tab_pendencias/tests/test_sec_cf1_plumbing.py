"""SEC-CF1 (plumbing): repo hostil nao executa programa algum.

Cada vetor planta um comando sentinela. Se algum consumidor do tab_pendencias
executar o programa, o arquivo sentinela aparece e o teste reprova.
"""

import ast
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time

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
        if argv and os.path.basename(argv[0]) in ("git", "git.exe"):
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
        assert os.path.basename(c["argv"][0]) in ("git", "git.exe")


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

    monkeypatch.setattr(tempfile, "mkdtemp", mk)  # a sombra e criada pela porta (CISO 12 a)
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
    # Fora do tab_pendencias (eficacia). Decisao da lista de liberacao (02/12,
    # SEC-CF1 onda 2.3.14): FICA. Justificativa: subprocess.run sem shell
    # (argv em lista); o unico chamador, vigia.sh (acordar), passa argv
    # LITERAL (bash -c com script constante), nunca texto do modelo ou do
    # usuario; pass_fds passa so o fd do lock. Sair exigiria mover a trava da
    # fila para um modulo auditado, o que e redesenho da SEC-EF1 (fora desta onda).
    "skills/eficacia/bin/escreve_fila.py":
        "roda sem shell o argv de --com-lock, passado por vigia.sh (argv literal, "
        "nao vem do modelo); pass_fds passa so o fd do lock",
    # Estes dois NAO criam processo: o gatilho e o exec builtin, que a guarda
    # trata como reflexao. Fica: exec sobre o codigo fixo do proprio script do repo.
    "skills/eficacia/tests/test_escreve_fila_dfd.py":
        "teste: carrega o proprio script via exec com codigo fixo do repo (nao cria processo)",
    "skills/eficacia/tests/test_escreve_fila_regular.py":
        "teste: carrega o proprio script via exec com codigo fixo do repo (nao cria processo)",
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
    # P1 (decisao da CI): git diff com argv fixo e sem shell; a base vem do CI, validada por regex de SHA
    "scripts/ci_selecao.py":
        "decisao da CI: roda git diff com argv fixo, sem shell; a base e um SHA validado por regex",
    # Reuso da rodada verde (CI): git ls-tree e gh api com argv fixo em lista, sem shell; o
    # repositorio e o id vem do ambiente do Actions, a rodada e a chave sao inteiros/hex validados
    "scripts/ci_reuso.py":
        "decisao da CI: roda git ls-tree e gh api com argv fixo, sem shell; repositorio, "
        "id de rodada e chave vem do ambiente do Actions ou de hex validado",
    "scripts/tests/test_ci_reuso.py": _T_FIX,
    # Modelo de CI que os projetos copiam: um unico subprocess.run (funcao rodar), so com git e gh,
    # argv em lista, sem shell, timeout 60 s e check=True; qualquer erro roda tudo (fail closed).
    # Nome de arquivo do PR nunca entra em argv: so SHA do git ou do contexto do Actions e o id da
    # rodada vindo da API. O motivo impresso nao carrega comando do runner (`##[`).
    "skills/proj_software/templates/ci/ci_modo.py":
        "decisao da CI (modelo): git e gh com argv em lista, sem shell, timeout 60 s; so SHA e "
        "id de rodada variam, nunca nome de arquivo; erro roda tudo",
    # O bash roda so o texto dos passos do ci.yml do proprio modelo, em tmp_path, com PATH
    # restrito e curl, pipx e python falsos; GIT_* do chamador sai do ambiente (fixture autouse).
    "scripts/tests/test_ci_modo.py":
        "teste do modelo de CI: git real em fixture temporaria e passos do ci.yml do repo em "
        "bash com argv fixo, PATH restrito e programas falsos; nunca repo do usuario",
    # Testes (fixtures e harness; nunca repo do usuario)
    "skills/tab_pendencias/tests/tab_helpers.py": _T_FIX,
    # SEC-ES1 (M3, proposta da propria fatia): git real para fixture com argv fixo.
    "skills/tab_pendencias/tests/test_m3_confinamento.py":
        "teste SEC-ES1 M3: git real para fixture (argv fixo) e filho sys.executable "
        "com timeout para o FIFO; script constante",
    "skills/tab_pendencias/tests/es_consumidores_m3.py":
        "cenario SEC-ES1 M3: git real para fixture (argv fixo), filho sys.executable "
        "com timeout e gate de pre-commit (argv fixo, caixa temporaria)",
    # SEC-ES1 (M1): mede os modulos carregados por tdd_common em filho limpo;
    # sys.executable e codigo constante, sem shell, sem entrada do usuario.
    "hooks/tests/test_tdd_common.py":
        "prova SEC-ES1 M1: filho sys.executable com codigo constante e argv fixo "
        "mede os modulos carregados por tdd_common (nao carrega nada de skills/)",
    "skills/tab_pendencias/tests/test_sec_cf1_confinamento.py":
        "teste SEC-CF1: git real em fixture (repos, worktree, submodulo), gate "
        "rodado como subprocess e junction Windows via cmd /c mklink; nunca repo do usuario",
    "skills/tab_pendencias/tests/test_sec_cf1_plumbing.py":
        "teste SEC-CF1: git real em fixture; vetores de sentinela e a guarda "
        "importam subprocess para o gate ser provado",
    # SEC-ES1 (onda 1, merge I1): entradas dos arquivos novos das fatias F1, F2 e F3,
    # conforme /var/tmp/verif_cons/decisao_ciso_onda1.md (F1.7, F2.9, F3).
    "skills/tab_pendencias/tools/es_confinada_win.py":
        "SEC-ES1: API Win32 de arquivo via _winapi, so CreateFile, GetFileType e "
        "CloseHandle (sem CreateProcess); o conjunto exato e fixado por "
        "test_winapi_win_so_tem_os_tres_simbolos",
    "skills/tab_pendencias/tests/test_es_confinada.py":
        "SEC-ES1 teste es_confinada: subprocess so com sys.executable e script "
        "constante, timeout de 10 a 20 s (FIFO); _winapi.CreateJunction so no "
        "Windows, sem shell; fixture temporaria, nunca repo do usuario",
    "skills/tab_pendencias/tests/es_cenarios.py":
        "SEC-ES1 harness de cenarios: subprocess so com sys.executable, script "
        "constante e timeout de 20 s para o filho executor; __import__ sobre lista "
        "constante de nomes de modulo de consumidor, nunca entrada externa",
    "skills/tab_pendencias/tests/test_es_confinada_generico.py":
        "SEC-ES1 teste generico de E/S confinada: subprocess com git (argv fixo, "
        "fixture temporaria) e sys.executable nos casos de timeout; "
        "TimeoutExpired so captura",
    "skills/tab_pendencias/tests/test_guarda_es_confinada.py":
        "SEC-ES1 guarda de sabotagem: subprocess so com sys.executable e argv "
        "fixo, roda a sabotagem num filho com timeout; nunca repo do usuario",
    "skills/tab_pendencias/tests/test_guarda_shims.py":
        "SEC-ES1 teste dos shims de shell: roda o shim com argv fixo sobre "
        "fixture temporaria; nunca repo do usuario",
    "skills/tab_pendencias/tests/test_git_cru_raizes.py":
        "SEC-ES1 teste de git_cru.raizes: git real em fixture (argv fixo de "
        "plumbing, ambiente limpo); nunca repo do usuario",
    "skills/tab_pendencias/tests/test_git_cru_split_index.py":
        "SEC-ES1 teste do split index: git real em fixture (argv fixo de "
        "plumbing) para montar o indice; nunca repo do usuario",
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
# Bandeira v2 do autopilot (AP-3b): o modulo cria processo so para git (argv literal
# em lista, sem shell, GIT_* removido do ambiente, stdin fechado, timeout 5 s); os
# testes de conformidade montam repo git de fixture ou rodam a CLI estado por argv fixo.
_T_AF_MOD = ("bandeira v2 do autopilot: subprocess so para git rev-parse "
             "--git-common-dir, argv literal em lista, sem shell, GIT_* removido, "
             "stdin fechado, timeout 5 s; nunca escreve fora da pasta de bandeiras")
_T_AF_TESTE = ("teste da bandeira v2: repo git de fixture temporaria ou CLI "
               "estado por argv fixo; nunca roda sobre repo do usuario")
_AUDITADOS["hooks/autopilot_flag.py"] = _T_AF_MOD
# Leitor de estado do autopilot (AP-3b/AP-6): sobe o proprio leitor com sys.executable,
# argv literal em lista (`-I`, caminho do leitor, verbo fixo e o cwd), sem shell, com
# timeout. stdin NAO e fechado: herda o do host, e o leitor nao le stdin. O cwd vem do
# host, nunca de texto do modelo sem validacao no proprio leitor.
# Hook de prompt do autopilot (AP-6): o unico processo e o `ps` do darwin, sem /proc
# (argv literal em lista, sem shell, timeout 2 s, stdin fechado); o Linux le /proc. A
# identidade do claude vem do executavel (exe), nunca de argv forjavel.
_AUDITADOS["hooks/autopilot_cmd.py"] = (
    "hook de prompt do autopilot: ps do darwin com argv literal em lista, sem shell, "
    "timeout 2 s, stdin fechado; no Linux le /proc; identidade pelo executavel real")
_AUDITADOS["skills/autopilot/bin/estado.py"] = (
    "leitor de estado do autopilot: argv literal em lista (sys.executable -I leitor "
    "verbo cwd), sem shell, timeout; stdin herdado (nao fechado) e nao lido pelo leitor")
# Helper de teste do hook do autopilot: argv literal, sem shell, timeout 60 s, stdin
# recebe so o payload fixo do teste (nao e dado externo); o pty existe para dar um
# terminal de controle ao processo do hook (ORIGEM_NAO_HUMANA, sessao interativa) e e
# fechado no finally. Nao roda sobre o repo do usuario: so fixture temporaria.
_AUDITADOS["hooks/tests/autopilot_cmd_helpers.py"] = (
    "helper de teste: argv literal em lista (sys.executable -I hook), sem shell, Popen em "
    "sessao propria com prazo (60 s hook, 30 s git) e killpg no estouro; stdin so com payload "
    "fixo do teste; pty so para dar terminal de controle ao hook, fechado no finally; leitura "
    "de linha com prazo (select, 10 s); roda so em fixture temporaria")
for _nome in (
    "hooks/tests/test_autopilot_flag_vivo.py",
    "hooks/tests/test_autopilot_flag_sabotagem.py",
    # Testes da bandeira v2 com git de fixture ou CLI por argv fixo (sem shell).
    "hooks/tests/test_autopilot_flag_lacunas_r3.py",
    "hooks/tests/test_autopilot_flag_ramos.py",
    "hooks/tests/test_autopilot_flag_rev8.py",
    "hooks/tests/test_autopilot_flag_timeout.py",
):
    _AUDITADOS[_nome] = _T_AF_TESTE
# Testes de guarda do autopilot: rodam o hook por subprocess com argv fixo (sem shell).
_AUDITADOS["hooks/tests/test_autopilot_guarda.py"] = _T_HOOK
# Entrega do watchcode (TOK-2): sys.executable -I com o hook ou codigo constante, argv em lista, sem shell.
_AUDITADOS["hooks/tests/test_watchcode_entrega.py"] = _T_HOOK
# Contrato do watchcode (TOK-2): os comandos vem do hooks.json do repo; o bash -c roda funcoes da lib.sh com
# texto constante. Home e estado temporarios, systemctl falso no PATH, timeout de 60 s.
_AUDITADOS["hooks/tests/test_watchcode_contrato.py"] = (
    "teste: roda os hooks declarados no hooks.json do repo e funcoes da lib.sh por bash -c com texto "
    "constante, argv em lista, sobre fixture temporaria e com systemctl falso")
# Testes do autopilot na eficacia (AP-4e): escritor de fila e leitor de estado por argv fixo.
# Teste do fim de turno (eficacia): roda o script bin/fim_turno.py por subprocess com
# sys.executable -I e argv fixo (stop | declarar), sem shell; o stdin e o JSON fixo do
# teste e o estado vai para fixture temporaria (FIM_TURNO_TEST=1, XDG_*). Nao roda sobre o repo.
_AUDITADOS["skills/eficacia/tests/test_fim_turno_decisao.py"] = _T_FIX
for _nome in (
    "skills/eficacia/tests/test_ap4e_escreve_fila.py",
    "skills/eficacia/tests/test_ap4e_estado_gate.py",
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


def test_winapi_win_so_tem_os_tres_simbolos():
    """SEC-ES1 (F1.7): es_confinada_win.py usa de _winapi so CreateFile,
    GetFileType e CloseHandle, nunca CreateProcess. Conjunto exato, por AST."""
    caminho = os.path.join(PLUGIN, "skills", "tab_pendencias", "tools", "es_confinada_win.py")
    with open(caminho, encoding="utf-8") as fh:
        arvore = ast.parse(fh.read())
    usados = {no.attr for no in ast.walk(arvore)
              if isinstance(no, ast.Attribute)
              and isinstance(no.value, ast.Name) and no.value.id == "_winapi"}
    assert usados == {"CreateFile", "GetFileType", "CloseHandle"}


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

    # O index e o commondir sao do MESMO dono (a regra exige igualdade); o fake
    # so troca o uid visto por stat/lstat, entao o dono real do index vale aqui.
    uid_real = real_stat(os.path.join(raiz, ".git", "index")).st_uid
    import es_confinada as es
    monkeypatch.setattr(es, "_UID", uid_real)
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



# ---- SEC-CF1, opcao C ampliada (decisao CISO 02/12): loja e indice confinados

SEGREDO_LOJA = "SEGREDO-LOJA-vitima"
GATE = os.path.join(TOOLS, "hooks", "no_mdash_staged.py")


def _repo_segredo(caminho):
    """Repo da vitima A: commit e arquivo com conteudo sigiloso."""
    caminho.mkdir(parents=True, exist_ok=True)
    _git(caminho, "init", "-q")
    _git(caminho, "symbolic-ref", "HEAD", "refs/heads/main")
    (caminho / "s.txt").write_text(SEGREDO_LOJA + "\n", encoding="utf-8")
    _git(caminho, "add", "s.txt")
    _git(caminho, "commit", "-qm", SEGREDO_LOJA)
    return caminho


def _repo_b(caminho):
    """Repo do atacante B, com um commit proprio e sem nada de A."""
    caminho.mkdir(parents=True, exist_ok=True)
    _git(caminho, "init", "-q")
    _git(caminho, "symbolic-ref", "HEAD", "refs/heads/main")
    (caminho / "t.txt").write_text("b\n", encoding="utf-8")
    _git(caminho, "add", "t.txt")
    _git(caminho, "commit", "-qm", "feat: B")
    return caminho


def _alternates(b, *alvos):
    """Escreve objects/info/alternates com LF explicito (Windows grava CRLF)."""
    info = b / ".git" / "objects" / "info"
    info.mkdir(parents=True, exist_ok=True)
    (info / "alternates").write_bytes(
        "".join(str(a) + "\n" for a in alvos).encode("utf-8"))


_LINKS = []  # links e junctions criados pelos testes; desfeitos no teardown


@pytest.fixture(autouse=True)
def _desfaz_links_do_teste():
    """Remove link/junction ANTES do rmtree do pytest. Junction (Windows) sai
    com rmdir, que remove o ponto de montagem sem descer no alvo."""
    yield
    while _LINKS:
        p = str(_LINKS.pop())
        if not os.path.lexists(p):
            continue
        try:
            os.unlink(p)
        except OSError:
            try:
                os.rmdir(p)
            except OSError:
                pass


def _remove_arvore(caminho):
    """rmtree que tira o somente-leitura do git (no Windows os objetos sao 0444)."""
    def forca(func, alvo, _exc):
        os.chmod(alvo, stat.S_IWRITE)
        func(alvo)
    shutil.rmtree(str(caminho), onerror=forca)


def _symlink(alvo, link):
    try:
        os.symlink(str(alvo), str(link), target_is_directory=os.path.isdir(str(alvo)))
    except OSError as exc:
        pytest.skip(f"symlink indisponivel neste runner: {exc}")
    _LINKS.append(link)


def _recusa_loja(fn, *args, **kw):
    """Tem de recusar com 'nao verificavel' e sem vazar o conteudo de A."""
    with pytest.raises(git_cru.GitCruErro) as info:
        fn(*args, **kw)
    msg = str(info.value)
    assert "nao verificavel" in msg, msg
    assert SEGREDO_LOJA not in msg
    return msg


def test_alternates_nao_verificavel(tmp_path):
    """Inverte a antiga prova de concepto: B com alternates para A nao pode
    ler commit nem arquivo de A; o repo vira nao verificavel."""
    a = _repo_segredo(tmp_path / "a")
    sha_a = _git(a, "rev-parse", "HEAD").strip()
    b = _repo_b(tmp_path / "b")
    _alternates(b, a / ".git" / "objects")
    _recusa_loja(git_cru.mensagem_commit, str(b), rev=sha_a)
    _recusa_loja(git_cru.arquivos_do_commit, str(b), rev=sha_a)
    _recusa_loja(git_cru.entradas_indice, str(b))


@pytest.mark.parametrize("variante", ["relativo", "vazio", "http", "symlink"])
def test_alternates_variantes_nao_verificavel(tmp_path, variante):
    a = _repo_segredo(tmp_path / "a")
    sha_a = _git(a, "rev-parse", "HEAD").strip()
    b = _repo_b(tmp_path / "b")
    info = b / ".git" / "objects" / "info"
    info.mkdir(parents=True, exist_ok=True)
    abs_a = str(a / ".git" / "objects") + "\n"
    if variante == "relativo":
        (info / "alternates").write_bytes(b"../../../a/.git/objects\n")
    elif variante == "vazio":
        (info / "alternates").write_bytes(b"")
    elif variante == "http":
        (info / "http-alternates").write_bytes(abs_a.encode("utf-8"))
    else:
        alvo = tmp_path / "alvo.txt"
        alvo.write_bytes(abs_a.encode("utf-8"))
        _symlink(alvo, info / "alternates")
    _recusa_loja(git_cru.mensagem_commit, str(b), rev=sha_a)


@pytest.mark.skipif(os.name == "nt", reason="FIFO so existe em POSIX")
def test_alternates_fifo_recusa_sem_abrir(tmp_path):
    """Antes: cada chamada travava 15 s no open do FIFO. Agora recusa por lstat."""
    b = _repo_b(tmp_path / "b")
    info = b / ".git" / "objects" / "info"
    info.mkdir(parents=True, exist_ok=True)
    os.mkfifo(info / "alternates")
    inicio = time.monotonic()
    _recusa_loja(git_cru.mensagem_commit, str(b))
    assert time.monotonic() - inicio < 2.0


def _loja_hostil(tmp_path, caso):
    """B com um objeto de A plantado na loja de B. Devolve (b, sha_de_A)."""
    a = _repo_segredo(tmp_path / "a")
    sha = _git(a, "rev-parse", "HEAD").strip()
    b = _repo_b(tmp_path / "b")
    objs_a = a / ".git" / "objects"
    objs_b = b / ".git" / "objects"
    if caso == "objects_symlink":
        _remove_arvore(objs_b)
        _symlink(objs_a, objs_b)
    elif caso == "objeto_solto_symlink":
        pasta = objs_b / sha[:2]
        pasta.mkdir(exist_ok=True)
        _symlink(objs_a / sha[:2] / sha[2:], pasta / sha[2:])
    elif caso in ("pack_idx_symlink", "pack_idx_fifo", "pack_pack_symlink"):
        _git(a, "repack", "-a", "-d")
        idx = next((objs_a / "pack").glob("*.idx"))
        pck = next((objs_a / "pack").glob("*.pack"))
        pasta = objs_b / "pack"
        pasta.mkdir(exist_ok=True)
        if caso == "pack_idx_fifo":
            os.mkfifo(pasta / idx.name)
        else:
            _symlink(idx, pasta / idx.name)
            if caso == "pack_pack_symlink":
                _symlink(pck, pasta / pck.name)
    elif caso == "commit_graph_symlink":
        info = objs_b / "info"
        info.mkdir(exist_ok=True)
        alvo = tmp_path / "grafo.bin"
        alvo.write_bytes(SEGREDO_LOJA.encode("utf-8"))
        _symlink(alvo, info / "commit-graph")
    return b, sha


@pytest.mark.parametrize("caso", ["objects_symlink", "objeto_solto_symlink",
                                  "pack_idx_symlink", "pack_pack_symlink",
                                  "commit_graph_symlink"])
def test_loja_com_symlink_nao_verificavel(tmp_path, caso):
    b, sha = _loja_hostil(tmp_path, caso)
    _recusa_loja(git_cru.mensagem_commit, str(b), rev=sha)


@pytest.mark.skipif(os.name == "nt", reason="FIFO so existe em POSIX")
def test_loja_pack_fifo_recusa_sem_travar(tmp_path):
    b, sha = _loja_hostil(tmp_path, "pack_idx_fifo")
    inicio = time.monotonic()
    _recusa_loja(git_cru.mensagem_commit, str(b), rev=sha)
    assert time.monotonic() - inicio < 2.0


@pytest.mark.parametrize("com_alternates", [False, True])
def test_index_symlink_nao_vaza_entradas_nem_conteudo(tmp_path, com_alternates):
    """F5/F7: index de B e symlink para o index de A (com ou sem alternates).
    Antes: entradas_indice listava s.txt de A e cat-file lia o conteudo."""
    a = _repo_segredo(tmp_path / "a")
    b = _repo_b(tmp_path / "b")
    idx = b / ".git" / "index"
    idx.unlink()
    _symlink(a / ".git" / "index", idx)
    if com_alternates:
        _alternates(b, a / ".git" / "objects")
    with pytest.raises(git_cru.GitCruErro) as info:
        git_cru.entradas_indice(str(b))
    assert "nao verificavel" in str(info.value)
    assert "s.txt" not in str(info.value)
    assert SEGREDO_LOJA not in str(info.value)


def test_env_alternate_nao_alcanca_objetos_de_a(tmp_path, monkeypatch):
    a = _repo_segredo(tmp_path / "a")
    sha = _git(a, "rev-parse", "HEAD").strip()
    b = _repo_b(tmp_path / "b")
    monkeypatch.setenv("GIT_ALTERNATE_OBJECT_DIRECTORIES", str(a / ".git" / "objects"))
    with pytest.raises(git_cru.GitCruErro) as info:
        git_cru.mensagem_commit(str(b), rev=sha)
    assert SEGREDO_LOJA not in str(info.value)


def test_teto_de_entradas_em_objects_recusa(tmp_path, monkeypatch):
    b = _repo_b(tmp_path / "b")
    monkeypatch.setattr(git_cru, "_LIMITE_ENTRADAS_OBJETOS", 10)
    pasta = b / ".git" / "objects" / "ab"
    pasta.mkdir(exist_ok=True)
    for i in range(11):
        (pasta / f"f{i:02d}").write_bytes(b"x")
    _recusa_loja(git_cru.mensagem_commit, str(b))


def test_gate_com_alternates_recusa_com_motivo(tmp_path):
    """Gate de travessao em repo com alternates: bloqueia (rc 1) com o motivo
    'nao verificavel', nao so porque achou o travessao."""
    a = _repo_segredo(tmp_path / "a")
    b = _repo_b(tmp_path / "b")
    (b / "NOTA.md").write_text("texto \u2014 teste\n", encoding="utf-8")
    (b / ".no_mdash.json").write_text('{"publico": ["NOTA.md"]}', encoding="utf-8")
    _git(b, "add", "NOTA.md", ".no_mdash.json")
    _alternates(b, a / ".git" / "objects")
    res = subprocess.run([sys.executable, GATE], cwd=str(b), capture_output=True,
                         text=True, env=ENV_GIT_TESTE)
    saida = res.stdout + res.stderr
    assert res.returncode == 1, saida
    assert "nao verificavel" in saida, saida
    assert SEGREDO_LOJA not in saida


def test_repo_gc_commit_graph_e_clone_local_funcionam(tmp_path):
    """Regressao: packs, .rev, commit-graph, multi-pack-index e hardlinks
    (clone local) sao arquivos regulares e seguem verificaveis."""
    a = _repo_segredo(tmp_path / "a")
    sha = _git(a, "rev-parse", "HEAD").strip()
    _git(a, "gc", "-q")
    _git(a, "commit-graph", "write", "--reachable")
    _git(a, "multi-pack-index", "write")
    assert SEGREDO_LOJA in git_cru.mensagem_commit(str(a), rev=sha)
    c = tmp_path / "clone"
    subprocess.run(["git", "clone", "-q", str(a), str(c)], check=True, env=ENV_GIT_TESTE)
    assert SEGREDO_LOJA in git_cru.mensagem_commit(str(c))


@pytest.mark.skipif(os.name != "nt", reason="junction so existe no Windows")
def test_junction_em_objects_recusa(tmp_path):
    a = _repo_segredo(tmp_path / "a")
    sha = _git(a, "rev-parse", "HEAD").strip()
    b = _repo_b(tmp_path / "b")
    _remove_arvore(b / ".git" / "objects")
    junction = b / ".git" / "objects"
    try:
        subprocess.run(["cmd", "/c", "mklink", "/J", str(junction),
                        str(a / ".git" / "objects")], check=True, capture_output=True)
    except (OSError, subprocess.CalledProcessError) as exc:
        pytest.skip(f"mklink /J indisponivel neste runner: {exc}")
    _LINKS.append(junction)
    _recusa_loja(git_cru.mensagem_commit, str(b), rev=sha)


# ---- SEC-CF1 (correcao do coordenador): indice com hard link e copia validada

@pytest.mark.skipif(os.name == "nt", reason="hard link de indice: teste POSIX (nlink)")
def test_index_hardlink_para_outro_repo_nao_verificavel(tmp_path):
    """Hard link do index de A para B: o inode e de A. Um lstat de tipo passa;
    a validacao tem de exigir nlink == 1 no proprio descritor."""
    a = _repo_segredo(tmp_path / "a")
    b = _repo_b(tmp_path / "b")
    (b / ".git" / "index").unlink()
    try:
        os.link(a / ".git" / "index", b / ".git" / "index")
    except OSError as exc:
        pytest.skip(f"hard link indisponivel neste runner: {exc}")
    with pytest.raises(git_cru.GitCruErro) as info:
        git_cru.entradas_indice(str(b))
    assert "nao verificavel" in str(info.value)
    assert "s.txt" not in str(info.value)
    assert SEGREDO_LOJA not in str(info.value)


def test_git_recebe_copia_privada_do_indice(tmp_path, monkeypatch):
    """O git nao le o index do repo: GIT_INDEX_FILE aponta para uma copia dentro
    da pasta-sombra (fecha a janela entre validar o index e o git rodar)."""
    b = _repo_b(tmp_path / "b")
    gitdir = os.path.realpath(str(b / ".git"))
    capturado = []
    original = subprocess.Popen

    def espia(argv, *a, **kw):
        if argv and os.path.basename(argv[0]) in ("git", "git.exe"):
            capturado.append(kw.get("env", {}).get("GIT_INDEX_FILE", ""))
        return original(argv, *a, **kw)

    monkeypatch.setattr(git_cru.subprocess, "Popen", espia)
    git_cru.entradas_indice(str(b))
    assert capturado, "git nao foi chamado"
    for alvo in capturado:
        real = os.path.realpath(alvo)
        assert not real.startswith(gitdir), alvo
        assert os.path.basename(os.path.dirname(real)).startswith("es_sombra_"), alvo


@pytest.mark.skipif(os.name == "nt", reason="dono POSIX (st_uid)")
def test_index_de_outro_dono_recusa(tmp_path, monkeypatch):
    b = _repo_b(tmp_path / "b")
    import es_confinada as es
    monkeypatch.setattr(es, "_UID", os.getuid() + 1)
    with pytest.raises(git_cru.GitCruErro) as info:
        git_cru.entradas_indice(str(b))
    assert "nao verificavel" in str(info.value)


def test_index_acima_do_teto_recusa(tmp_path, monkeypatch):
    b = _repo_b(tmp_path / "b")
    monkeypatch.setattr(git_cru, "_LIMITE_INDICE", 8)
    with pytest.raises(git_cru.GitCruErro) as info:
        git_cru.entradas_indice(str(b))
    assert "nao verificavel" in str(info.value)
