"""Recusa do gate git (git_cru) nunca vira 'nada a fazer' em silencio.

Fixa tres pendencias das revisoes do SEC-CF1 em todo_sync e todo_health:

1. A mensagem de repo que existe e nao se verifica diz
   "nao pode ser verificado com seguranca: <motivo>" (mesmo texto do git_cru),
   nunca "Nao e um repositorio git.".
2. _resolves e _commits_since nao tratam mais a recusa do git_cru como lista
   vazia: o sync para com aviso e codigo de saida diferente de zero, sem gravar
   o TODO.md nem a ref de sync.
3. todo_health, dentro de repo nao verificavel, usa a mesma mensagem.
"""
import os
import subprocess

import git_cru
import todo_health as H
import todo_sync as S

MSG_CRU = "nao pode ser verificado com seguranca"


def _git(cwd, *args):
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
    return subprocess.run(["git", *args], cwd=cwd, env=env,
                          capture_output=True, text=True, check=True)


def _tabela(status="⏳ Pendente"):
    return (
        "| ID | Onda | Grupo | Descrição | Prioridade | Pré-requisito | "
        "Dificuldade | Status | Estado Auditado |\n"
        "| :- | :- | :- | :- | :- | :- | :- | :- | :- |\n"
        f"| V-12 | W2 | Auth | Login | Alta | - | Média | {status} | - |\n"
    )


def _repo_com_base(tmp):
    """Repo saudavel com tabela e um commit-base; devolve (raiz, sha_base)."""
    tmp.mkdir(parents=True, exist_ok=True)
    _git(tmp, "init", "-q")
    (tmp / "TODO.md").write_text(_tabela(), encoding="utf-8")
    _git(tmp, "add", "TODO.md")
    _git(tmp, "commit", "-qm", "tabela")
    base = _git(tmp, "rev-parse", "HEAD").stdout.strip()
    return tmp, base


def _torna_nao_verificavel(root):
    """Reftable fabricado: o gate recusa o repo (existe, mas nao se verifica)."""
    _git(root, "config", "core.repositoryformatversion", "1")
    _git(root, "config", "extensions.refstorage", "reftable")
    (root / ".git" / "reftable").mkdir()


def _sync_ref_gravada(root):
    return os.path.exists(os.path.join(root, ".git", "todo_sync_ref")) or (
        "todo" in " ".join(os.listdir(os.path.join(root, ".git"))).lower()
        and any("sync" in n.lower() for n in os.listdir(os.path.join(root, ".git"))))


# --- 1 e 2: recusa do gate em todo_sync ------------------------------------

def test_sync_recusa_repo_nao_verificavel_com_aviso_e_rc_nao_zero(tmp_path, capsys):
    root, base = _repo_com_base(tmp_path / "r")
    antes = (root / "TODO.md").read_bytes()
    _torna_nao_verificavel(root)

    rc, flip, applied = S.run(["--apply", "--since", base], root=str(root))

    saida = capsys.readouterr()
    texto = saida.out + saida.err
    assert rc != 0, "recusa do gate tem de sair com codigo diferente de zero"
    assert MSG_CRU in texto
    assert "Nao e um repositorio git" not in texto
    assert (root / "TODO.md").read_bytes() == antes
    assert not _sync_ref_gravada(root)


def test_sync_rev_list_recusado_nao_avanca_em_silencio(tmp_path, monkeypatch, capsys):
    """Repo verificavel, mas o git_cru recusa a leitura da lista de commits:
    antes isso virava [] e o sync gravava a ref como se nada tivesse mudado."""
    root, base = _repo_com_base(tmp_path / "r")
    (root / "auth.py").write_text("x", encoding="utf-8")
    _git(root, "add", "auth.py")
    _git(root, "commit", "-qm", "feat: termina login V-12")
    antes = (root / "TODO.md").read_bytes()

    real = git_cru.git_cru_texto

    def recusa_rev_list(args, cwd=None, timeout=15):
        if args and args[0] == "rev-list":
            raise git_cru.GitCruErro("nao verificavel: teste de recusa")
        return real(args, cwd=cwd, timeout=timeout)

    monkeypatch.setattr(git_cru, "git_cru_texto", recusa_rev_list)

    rc, flip, applied = S.run(["--apply", "--since", base], root=str(root))

    saida = capsys.readouterr()
    assert rc != 0
    assert MSG_CRU in saida.out + saida.err
    assert (root / "TODO.md").read_bytes() == antes
    assert not _sync_ref_gravada(root)


def test_sync_cli_recusa_sai_com_codigo_nao_zero(tmp_path, monkeypatch, capsys):
    root, base = _repo_com_base(tmp_path / "r")
    _torna_nao_verificavel(root)
    monkeypatch.chdir(root)
    rc = S.main(["--apply", "--since", base])
    assert rc != 0
    assert MSG_CRU in capsys.readouterr().err


# --- 3: mensagem de todo_health dentro de repo nao verificavel --------------

def test_health_cli_repo_nao_verificavel_usa_mensagem_do_git_cru(tmp_path, monkeypatch, capsys):
    root, _ = _repo_com_base(tmp_path / "r")
    _torna_nao_verificavel(root)
    monkeypatch.chdir(root)
    rc = H.main([])
    saida = capsys.readouterr()
    assert rc == 1
    assert MSG_CRU in saida.out + saida.err
    assert "Nao e um repositorio git" not in saida.out + saida.err
