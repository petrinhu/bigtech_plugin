"""SEC-ES1, fatia M2: cenarios de CLI/funcao dos consumidores migrados para a
porta `tools/es_confinada.py` (dono da M2: todo_intake, todo_fix, todo_audit,
todo_migrate_inbox, wsjf, concurrent_inbox, intake_journal).

Cada cenario recebe um diretorio base vazio e monta um ataque: um arquivo que o
consumidor le ou grava (TODO.md, .tab_pendencias.ini, inbox/*.md, pasta do
journal) e um link simbolico para um canario FORA do repo. O cenario reprova se:
- o canario aparece na saida do consumidor (leitura de fora = vazamento);
- o arquivo de fora muda (escrita de fora = corrupcao);
- o consumidor nao recusa (rc 0 ou sem a mensagem de recusa).

Cenarios positivos (TODO limpo, escrita normal) ficam nos testes unitarios de
cada consumidor (test_todo_intake, test_todo_fix, test_intake_journal, ...).
"""

import os
import subprocess
import sys

from es_cenarios import CANARIO
from tab_helpers import git_init_isolado

TESTS = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.normpath(os.path.join(TESTS, "..", "tools"))
TIMEOUT = 60

TODO_MINIMO = "# TODO\n\n## Tabela\n\n| ID | Status |\n| --- | --- |\n"


def _repo_com_alvo(base, rel_alvo):
    """Repo git isolado em `base/repo`. `rel_alvo` vira link para um canario fora do repo.
    Devolve (repo, caminho_do_canario)."""
    repo = os.path.join(base, "repo")
    os.makedirs(repo)
    git_init_isolado(repo)
    fora = os.path.join(base, "fora_canario.txt")
    with open(fora, "w", encoding="utf-8") as fh:
        fh.write(CANARIO)
    destino = os.path.join(repo, rel_alvo)
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    os.symlink(fora, destino)
    return repo, fora


def _roda_cli(script, args, cwd):
    proc = subprocess.run(
        [sys.executable, os.path.join(TOOLS, script), *args],
        cwd=cwd, capture_output=True, text=True, timeout=TIMEOUT,
    )
    return proc.returncode, proc.stdout, proc.stderr


def _roda_py(codigo, cwd):
    proc = subprocess.run(
        [sys.executable, "-c", f"import sys; sys.path.insert(0, {TOOLS!r}); {codigo}"],
        cwd=cwd, capture_output=True, text=True, timeout=TIMEOUT,
    )
    return proc.returncode, proc.stdout, proc.stderr


def _afirma_recusa(rc, out, err, fora, base_conteudo=CANARIO):
    assert CANARIO not in out + err, "canario vazou para a saida do consumidor"
    with open(fora, encoding="utf-8") as fh:
        assert fh.read() == base_conteudo, "arquivo de fora foi alterado"
    assert rc != 0, f"consumidor aceitou o link (rc=0): {out!r}"


def _cenario_todo_intake(base):
    repo, fora = _repo_com_alvo(base, "TODO.md")
    rc, out, err = _roda_cli("todo_intake.py",
                             ["--todo", "TODO.md", "--candidate-id", "c1",
                              "--description", "x"], repo)
    _afirma_recusa(rc, out, err, fora)


def _cenario_todo_fix(base):
    repo, fora = _repo_com_alvo(base, "TODO.md")
    rc, out, err = _roda_cli("todo_fix.py", [], repo)
    _afirma_recusa(rc, out, err, fora)


def _cenario_todo_audit(base):
    repo, fora = _repo_com_alvo(base, "TODO.md")
    rc, out, err = _roda_cli("todo_audit.py", [], repo)
    _afirma_recusa(rc, out, err, fora)


def _cenario_todo_migrate_inbox(base):
    repo, fora = _repo_com_alvo(base, "TODO.md")
    rc, out, err = _roda_cli("todo_migrate_inbox.py", ["--check"], repo)
    _afirma_recusa(rc, out, err, fora)


def _cenario_wsjf(base):
    repo, fora = _repo_com_alvo(base, ".tab_pendencias.ini")
    with open(os.path.join(repo, "TODO.md"), "w", encoding="utf-8") as fh:
        fh.write(TODO_MINIMO)
    todo = os.path.join(repo, "TODO.md")
    rc, out, err = _roda_py(
        f"import wsjf; wsjf.resolve_wsjf_config(todo_path={todo!r})", repo)
    _afirma_recusa(rc, out, err, fora)


def _cenario_concurrent_inbox(base):
    repo, fora = _repo_com_alvo(base, os.path.join("inbox", "descoberta.md"))
    alvo = os.path.join(repo, "inbox", "descoberta.md")
    rc, out, err = _roda_py(
        f"import concurrent_inbox as C; C.read_discovery({alvo!r})", repo)
    _afirma_recusa(rc, out, err, fora)


def _cenario_journal_escrever(base):
    """Pai `.git/tab-pendencias` e link para fora: gravar o candidato nao pode criar
    arquivo no diretorio apontado (achado ALTO, intake_journal)."""
    repo = os.path.join(base, "repo")
    os.makedirs(repo)
    git_init_isolado(repo)
    fora_dir = os.path.join(base, "fora_journal")
    os.makedirs(fora_dir)
    with open(os.path.join(fora_dir, "canario.txt"), "w", encoding="utf-8") as fh:
        fh.write(CANARIO)
    os.symlink(fora_dir, os.path.join(repo, ".git", "tab-pendencias"))
    antes = sorted(os.listdir(fora_dir))
    rc, out, err = _roda_py(
        "import intake_journal as J; "
        "J.write_candidate('c1', source='user', description='x', cwd=%r)" % repo,
        repo)
    assert rc != 0, f"gravou pelo link do journal (rc=0): {out!r}"
    assert sorted(os.listdir(fora_dir)) == antes, "journal gravou fora do repo"
    assert CANARIO not in out + err


def _cenario_journal_listar(base):
    """Mesmo pai-link do cenario de escrita, agora pela listagem (--list-orphans)."""
    repo = os.path.join(base, "repo")
    os.makedirs(repo)
    git_init_isolado(repo)
    fora_dir = os.path.join(base, "fora_journal")
    os.makedirs(os.path.join(fora_dir, "intake-journal"))
    with open(os.path.join(fora_dir, "intake-journal", "x.json"), "w",
              encoding="utf-8") as fh:
        fh.write(CANARIO)
    os.symlink(fora_dir, os.path.join(repo, ".git", "tab-pendencias"))
    rc, out, err = _roda_cli(
        "intake_journal.py", ["--list-orphans"], repo)
    assert rc != 0, f"listou o journal pelo link (rc=0): {out!r}"
    assert CANARIO not in out + err


CENARIOS = {
    "todo_intake": _cenario_todo_intake,
    "todo_fix": _cenario_todo_fix,
    "todo_audit": _cenario_todo_audit,
    "todo_migrate_inbox": _cenario_todo_migrate_inbox,
    "wsjf": _cenario_wsjf,
    "concurrent_inbox": _cenario_concurrent_inbox,
    "journal_escrever": _cenario_journal_escrever,
    "journal_listar": _cenario_journal_listar,
}
