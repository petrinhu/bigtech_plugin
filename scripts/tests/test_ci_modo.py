"""Tests for the minimal CI template (skills/proj_software/templates/ci/).

Git is real (throwaway repository in tmp_path); the GitHub API is fake. What matters is the
unsafe side: every doubtful case has to answer "run everything".
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
MODELO = RAIZ / "skills" / "proj_software" / "templates" / "ci"
sys.path.insert(0, str(MODELO))

import ci_modo as cm

BASE = {
    ".github/workflows/ci.yml": "name: CI\n",
    ".github/ci_modo.py": "# docs/ README.md *.md\n",
    ".gitattributes": "*.md text\n",
    "TODO.md": "a\n",
    "README.md": "a\n",
    "notas/ideia.md": "a\n",
    "docs/guia.md": "a\n",
    "prompts/resumo.md": "a\n",
    "requirements.txt": "x==1\n",
    "src/app.py": "ARQ = 'prompts/resumo.md'\n",
    "src/util.py": "def u(): pass\n",
    "src/solto.py": "pass\n",
    "tests/auxiliar.py": "import apoiado\n",
    "src/apoiado.py": "pass\n",
    "tests/test_util.py": "from util import u\nclass F:\n    def __init__(self): u()\n",
    "tests/test_guia.py": "open('docs/guia.md')\n",
    "livro/cap 01 ação.md": "a\n",
    "livro/-cap02.md": "second chapter\n",
    "tests/test_cap.py": "NOME = 'cap 01 ação.md'\n",
    "tests/test_livro.py": "PASTA = RAIZ / 'livro'\n",
}
UTIL, GUIA, CAP, LIVRO = (f"./tests/test_{n}.py" for n in ("util", "guia", "cap", "livro"))
VERDE = {"testes": "success"}
RODAR = cm.rodar


class Projeto:
    """Throwaway repository plus the fake list of green runs."""

    def __init__(self, pasta: Path):
        self.pasta = pasta
        self.rodadas: list[dict] = []
        self.jobs: dict[int, list[dict]] = {}
        self.agenda: list[dict] = []  # the last daily run
        self.git("init", "-q", "-b", "main")
        self.base = self.commit(BASE)

    def git(self, *args: str) -> str:
        return subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
            cwd=self.pasta, check=True, capture_output=True, encoding="utf-8",
        ).stdout.strip()

    def commit(self, arquivos: dict[str, str | None]) -> str:
        for nome, texto in arquivos.items():
            alvo = self.pasta / nome
            if texto is None:
                alvo.unlink()
                continue
            alvo.parent.mkdir(parents=True, exist_ok=True)
            alvo.write_text(texto, encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-qm", "c")
        return self.git("rev-parse", "HEAD")

    def provar(self, sha: str, jobs: dict[str, str] | None = None, evento="push") -> None:
        numero = len(self.rodadas) + 1
        self.rodadas.insert(0, {"databaseId": numero, "headSha": sha,
                                "event": evento})
        self.jobs[numero] = [
            {"name": n, "conclusion": c} for n, c in (jobs or VERDE).items()
        ]

    def gh(self, *args: str):
        if "schedule" in args:
            return self.agenda
        if args[:2] == ("run", "list"):
            return self.rodadas[: int(args[args.index("--limit") + 1])]
        return {"jobs": self.jobs[int(args[2])]}

    def decidir(self, evento="pull_request", ref="refs/pull/1/merge", modo="", antes=None):
        return cm.decidir({"GITHUB_EVENT_NAME": evento, "GITHUB_REF": ref, "MODO": modo,
                           "BASE": self.base if antes is None else antes})

    def main(self) -> dict[str, str]:
        return self.decidir("push", "refs/heads/main")


def trocar_api(monkeypatch, gh) -> None:
    """Real git, fake `gh`."""
    def rodar(programa, *args):
        return json.dumps(gh(*args)) if programa == "gh" else RODAR(programa, *args)
    monkeypatch.setattr(cm, "rodar", rodar)


@pytest.fixture(autouse=True)
def sem_git_de_quem_chama(monkeypatch):
    """Inside a git hook, GIT_DIR and the like would point the commits here at the real repository."""
    for nome in [n for n in os.environ if n.startswith("GIT_")]:
        monkeypatch.delenv(nome)


@pytest.fixture
def projeto(tmp_path, monkeypatch):
    # Hermetic git: no signing, hooks or line-ending rules from the machine running the test.
    vazio = tmp_path / "gitconfig"
    vazio.write_text("", encoding="utf-8")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(vazio))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    pasta = tmp_path / "repo"
    pasta.mkdir()
    monkeypatch.chdir(pasta)
    p = Projeto(pasta)
    trocar_api(monkeypatch, p.gh)
    return p


# (case, files changed after the proven commit, answer without selection, answer with selection)
MUDANCAS = [
    ("only the ignored TODO.md", {"TODO.md": "b"}, "false", "false"),
    ("TODO.md of another folder is ordinary text", {"livro/TODO.md": "b"}, "tudo", LIVRO),
    ("text nobody cites", {"notas/ideia.md": "b"}, "false", "false"),
    ("text cited by a test", {"docs/guia.md": "b"}, "tudo", GUIA),
    ("text read by product code", {"prompts/resumo.md": "b"}, "tudo", "tudo"),
    ("chapter cited by name, and by folder", {"livro/cap 01 ação.md": "b"}, "tudo",
     f"{CAP}\n{LIVRO}"),
    ("chapter read through the folder, leading hyphen", {"livro/-cap02.md": "b"}, "tudo", LIVRO),
    ("chapter renamed", {"livro/-cap02.md": None, "notas/cap02.md": "second chapter\n"}, "tudo", LIVRO),
    ("code cited by a test", {"src/util.py": "b"}, "tudo", UTIL),
    ("code nobody cites", {"src/solto.py": "b"}, "tudo", "tudo"),
    ("code cited by a helper", {"src/apoiado.py": "b"}, "tudo", "tudo"),
    ("test changed", {"tests/test_util.py": "b"}, "tudo", UTIL),
    ("test deleted", {"tests/test_util.py": None}, "tudo", "tudo"),
    ("test with a space and an accent", {"tests/test_é um.py": "b"}, "tudo", "./tests/test_é um.py"),
    ("test whose name is shell syntax", {"tests/test_$(id).py": "b"}, "tudo", "tudo"),
    ("dependency manifest", {"requirements.txt": "x==2"}, "tudo", "tudo"),
    ("manifest inside docs/", {"docs/requirements.txt": "b"}, "tudo", "tudo"),
    ("package file", {"src/__init__.py": "b"}, "tudo", "tudo"),
    ("workflow", {".github/workflows/ci.yml": "b"}, "tudo", "tudo"),
]


@pytest.mark.parametrize("seleciona", [False, True], ids=["suite", "selection"])
@pytest.mark.parametrize("caso", MUDANCAS, ids=[m[0] for m in MUDANCAS])
def test_change_since_the_proven_commit(projeto, monkeypatch, caso, seleciona):
    monkeypatch.setattr(cm, "SELECIONA", seleciona)
    projeto.provar(projeto.base)
    projeto.commit(caso[1])
    saida = projeto.decidir()
    assert saida["testes"] == caso[3 if seleciona else 2], saida["motivo"]


T, CODIGO = "tests/test_raiz.py", "src/carrega.py"


@pytest.mark.parametrize("leitor, texto, muda, esperado", [
    (T, "RAIZ.glob('*.md')\n", "README.md", "tudo"),
    (T, "open(f'{nome}.md')\n", "README.md", "tudo"),
    (T, "readme = open('README.md')\n", "README.md", "tudo"),
    (T, 'x = [p for p in RAIZ.rglob("*") if p.suffix == ".md"]\n', "README.md", "tudo"),
    (T, "sh(r\"git ls-files | grep '\\.md$'\")\n", "README.md", "tudo"),
    ("tests/apoio/ler.py", "EXTENSOES = {'.md'}\n", "README.md", "tudo"),
    (CODIGO, "EXTENSOES = {'.md'}\n", "README.md", "false"),
    (CODIGO, "PASTA.glob('*.md')\n", "README.md", "false"),
    (CODIGO, "AJUDA = 'README.md'\n", "README.md", "tudo"),
    (CODIGO, "PASTA = 'notas'\n", "notas/ideia.md", "tudo"),
    ("config.yaml", "source: notas\n", "notas/ideia.md", "tudo"),
    ("gera.sh", "cd notas\n", "notas/ideia.md", "tudo"),
    (T, "from docs.gerar import f\n", "docs/gerar.py", "tudo"),
    (T, "PASTA = RAIZ / 'docs/content'\n", "docs/outro.md", "false"),
    (T, "PASTA = RAIZ / 'docs/content'\n", "docs/content/a/b.md", "tudo"),
    (T, "(RAIZ / 'docs').rglob('*')\n", "docs/content/a/b.md", "tudo"),
    (T, "open('docs/cap' + n)\n", "docs/cap01.md", "tudo"),
], ids=["pattern", "name built on the spot", "name", "suffix in quotes", "suffix in a regex",
        "suffix in a helper", "suffix in the product", "pattern in the product",
        "name in the product", "folder in the product", "folder in yaml", "folder in shell",
        "code inside docs/", "sibling of the folder", "below the folder", "folder above",
        "beginning of a name"])
def test_ways_of_citing_a_file(projeto, leitor, texto, muda, esperado):
    projeto.provar(projeto.commit({"tests/test_guia.py": None, leitor: texto}))
    projeto.commit({muda: "b"})
    saida = projeto.decidir()
    assert saida["testes"] == esperado, saida["motivo"]


@pytest.mark.parametrize("muda, publica", [
    ({"src/util.py": "b"}, True),
    ({"README.md": "b"}, True),
    ({"src/util.py": "b", "requirements.txt": "x==2"}, False),
    ({"src/util.py": "b", ".github/workflows/ci.yml": "b"}, False),
    ({"src/util.py": "b", "docs/guia.md": "b"}, False),
], ids=["code", "text", "manifest", "workflow", "text read by a test"])
def test_proven_commit_is_published_only_when_nothing_forces_everything(projeto, muda, publica):
    """Whoever selects by import graph (`vitest --changed`) sees only code, not what it reads."""
    assert projeto.decidir()["base"] == ""
    projeto.provar(projeto.base)
    projeto.commit(muda)
    assert projeto.decidir()["base"] == (projeto.base if publica else "")


@pytest.mark.skipif(sys.platform == "win32", reason="file name not allowed on Windows")
def test_line_break_in_a_name_does_not_forge_an_output(projeto, tmp_path, monkeypatch):
    monkeypatch.setattr(cm, "SELECIONA", True)
    projeto.provar(projeto.base)
    projeto.commit({"tests/test_a\ntestes=.py": "b", "src/x\nfechamento=false\n.py": "b"})
    destino = tmp_path / "saida"
    monkeypatch.setenv("GITHUB_OUTPUT", str(destino))
    monkeypatch.setenv("GITHUB_EVENT_NAME", "pull_request")
    assert cm.main(["decidir"]) == 0
    linhas = destino.read_text(encoding="utf-8").splitlines()
    assert len([x for x in linhas if x.startswith(("testes", "fechamento"))]) == 2
    assert "tudo" in linhas


def test_file_name_does_not_give_orders_to_the_runner(projeto, tmp_path, monkeypatch, capsys):
    """GitHub obeys `##[command]` anywhere in a printed line. Masking `tudo` would erase the output
    `testes`, and `final` would approve a run without tests."""
    projeto.provar(projeto.base)
    projeto.commit({"requirements###[add-mask]tudo%0A.txt": "b"})
    destino = tmp_path / "saida"
    monkeypatch.setenv("GITHUB_OUTPUT", str(destino))
    monkeypatch.setenv("GITHUB_EVENT_NAME", "pull_request")
    assert cm.main(["decidir"]) == 0
    impresso = capsys.readouterr().out
    assert "testes: tudo\n" in impresso and "add-mask" in impresso
    assert "##[" not in impresso + destino.read_text(encoding="utf-8")


@pytest.mark.skipif(sys.platform == "win32", reason="symlink needs privilege on Windows")
def test_text_read_through_a_symlink_runs_everything(projeto):
    (projeto.pasta / "tests" / "copia").symlink_to("../notas/ideia.md")
    projeto.provar(projeto.commit({}))
    projeto.commit({"notas/ideia.md": "b"})
    assert projeto.decidir()["testes"] == "tudo"


# --- proof -------------------------------------------------------------------------------------

@pytest.mark.parametrize("jobs", [
    {"testes": "skipped"},
    {"testes": "failure"},
    {"outro": "success"},
    {"testes (3.11)": "success", "testes (3.12)": "skipped"},
], ids=["skipped", "failed", "absent", "matrix with a skipped leg"])
def test_run_without_the_job_green_proves_nothing(projeto, jobs):
    projeto.provar(projeto.base, jobs)
    assert projeto.decidir()["testes"] == "tudo"


def test_skipped_run_does_not_hide_the_older_proof(projeto):
    projeto.provar(projeto.base)
    projeto.provar(projeto.commit({"README.md": "b"}), {"testes": "skipped"})
    projeto.commit({"README.md": "c"})
    assert projeto.decidir()["testes"] == "false"


def _quebra(erro):
    def gh(*_):
        raise erro
    return gh


@pytest.mark.parametrize("gh", [
    _quebra(subprocess.CalledProcessError(1, "gh")),
    lambda *_: None,
    lambda *_: [{"databaseId": 1}],
], ids=["error", "null", "item without commit"])
def test_api_trouble_runs_everything(projeto, monkeypatch, gh):
    trocar_api(monkeypatch, gh)
    saida = projeto.main()
    assert (saida["testes"], saida["fechamento"]) == ("tudo", "true")


def test_runs_opened_in_the_api_have_a_ceiling(projeto):
    projeto.provar(projeto.base)
    for _ in range(20):
        projeto.provar(projeto.base, {"testes": "skipped"})
    assert projeto.decidir()["testes"] == "tudo"


def test_shallow_clone_runs_everything(projeto, tmp_path, monkeypatch):
    projeto.provar(projeto.commit({"README.md": "b"}))
    raso = tmp_path / "raso"
    projeto.git("clone", "-q", "--depth", "1", projeto.pasta.as_uri(), str(raso))
    monkeypatch.chdir(raso)
    assert projeto.decidir()["testes"] == "tudo"


@pytest.mark.parametrize("desfaz", [False, True], ids=["kept", "reverted"])
def test_proof_obtained_with_another_workflow_is_void(projeto, desfaz):
    """The run that weakened its own workflow passed for nothing; undoing it must not reuse it."""
    ruim = projeto.commit({".github/workflows/ci.yml": "weak\n", "src/util.py": "broken\n"})
    projeto.provar(ruim)
    projeto.commit({".github/workflows/ci.yml": "name: CI\n" if desfaz else "other\n"})
    assert projeto.decidir()["testes"] == "tudo"


def test_workflow_changed_and_reverted_on_main_voids_the_pr_proof(projeto):
    """A PR runs the merged workflow: a weak one on main taints the PR proof, even once undone."""
    projeto.git("checkout", "-qb", "pr")
    projeto.provar(projeto.commit({"src/util.py": "b"}))
    projeto.git("checkout", "-q", "main")
    projeto.commit({".github/workflows/ci.yml": "weak\n"})
    projeto.commit({".github/workflows/ci.yml": BASE[".github/workflows/ci.yml"]})
    projeto.git("checkout", "-q", "pr")
    projeto.git("merge", "-q", "--no-ff", "-m", "m", "main")
    assert projeto.decidir()["testes"] == "tudo"


@pytest.mark.parametrize("muda, base", [
    ({"src/util.py": "z"}, True),
    ({"src/util.py": "z", ".github/workflows/ci.yml": "weak\n"}, False),
], ids=["code", "workflow"])
def test_pr_after_a_merge_that_reused_the_proof_starts_from_the_commit_tested(
        projeto, monkeypatch, muda, base):
    """The run of the merge skipped the tests; the PR commit is the tree that was really tested."""
    monkeypatch.setattr(cm, "SELECIONA", True)
    projeto.git("checkout", "-qb", "pr")
    testado = projeto.commit({"src/util.py": "b"})
    projeto.provar(testado)
    projeto.git("checkout", "-q", "main")
    projeto.git("merge", "-q", "--no-ff", "-m", "m", "pr")
    projeto.provar(projeto.git("rev-parse", "HEAD"), {"testes": "skipped"})
    projeto.commit(muda)
    saida = projeto.decidir()
    assert (saida["testes"], saida["base"]) == ((UTIL, testado) if base else ("tudo", ""))


# --- main, tag and manual run ------------------------------------------------------------------

@pytest.mark.parametrize("adiante, forma, esperado", [
    ({}, "merge", "false"),
    ({"notas/ideia.md": "z"}, "merge", "false"),
    ({"src/solto.py": "z"}, "merge", "tudo"),
    ({}, "squash", "tudo"),
], ids=["main still", "main ahead with text", "main ahead with code", "squash"])
def test_push_to_main_after_a_proven_pr(projeto, adiante, forma, esperado):
    projeto.provar(projeto.base)
    projeto.git("checkout", "-qb", "pr")
    projeto.provar(projeto.commit({"src/util.py": "b"}))
    projeto.git("checkout", "-q", "main")
    if adiante:
        projeto.commit(adiante)
    if forma == "merge":
        projeto.git("merge", "-q", "--no-ff", "-m", "m", "pr")
    else:
        projeto.git("merge", "-q", "--squash", "pr")
        projeto.git("commit", "-qm", "s")
    assert projeto.main()["testes"] == esperado


TAG = ("push", "refs/tags/v1")
MANUAL = ("workflow_dispatch", "refs/heads/main")


@pytest.mark.parametrize("evento, modo, jobs, esperado", [
    (TAG, "", {"testes": "success", "fechamento (a)": "success"}, ("false", "false")),
    (TAG, "", {"testes": "success", "fechamento (a)": "success", "fechamento (b)": "skipped"},
     ("false", "true")),
    (TAG, "", VERDE, ("false", "true")),
    (("pull_request", "refs/pull/1/merge"), "", VERDE, ("false", "false")),
    (("push", "refs/heads/main"), "", VERDE, ("false", "true")),
    (MANUAL, "testes", {"testes": "success", "fechamento (a)": "success"}, ("tudo", "false")),
    (MANUAL, "completo", {"testes": "success", "fechamento (a)": "success"}, ("tudo", "true")),
], ids=["tag proven", "tag half proven", "tag without closing", "pr", "main", "manual", "full"])
def test_closing_job(projeto, monkeypatch, evento, modo, jobs, esperado):
    projeto.provar(projeto.base, jobs)
    saida = projeto.decidir(*evento, modo)
    assert (saida["testes"], saida["fechamento"]) == esperado
    monkeypatch.setattr(cm, "TEM_FECHAMENTO", False)
    assert projeto.decidir(*evento, modo)["fechamento"] == "false"


# --- dependency CVE ----------------------------------------------------------------------------

MAIN, PR = ("push", "refs/heads/main"), ("pull_request", "refs/pull/1/merge")
AGENDA = ("schedule", "refs/heads/main")


@pytest.mark.parametrize("evento, muda, esperado", [
    (PR, {"src/util.py": "b"}, "false"),
    (PR, {"requirements.txt": "x==2"}, "true"),
    (PR, {"requirements/base.txt": "b"}, "true"),
    (PR, {".gitmodules": "b"}, "true"),
    (PR, {"web/package-lock.json": "b"}, "true"),
    (PR, {"infra/Dockerfile": "b"}, "true"),
    (PR, {"web/osv-scanner.toml": "b"}, "true"),
    (PR, {".github/workflows/ci.yml": "b"}, "true"),
    (MAIN, {"src/util.py": "b"}, "true"),
    (MAIN, {"README.md": "b", "TODO.md": "b"}, "false"),
    (MAIN, {"docs/gerar.py": "b"}, "true"),
    (MAIN, {"docs/requirements.txt": "b"}, "true"),
    (TAG, {"README.md": "b"}, "true"),
], ids=["pr code", "pr manifest", "pr folder of manifests", "pr submodule", "pr lock", "pr image",
        "pr exceptions", "pr workflow", "main code", "main text", "main code in docs", "main manifest in docs", "tag"])
def test_when_the_cve_check_runs(projeto, evento, muda, esperado):
    projeto.provar(projeto.base)
    projeto.commit({**muda, "notas/ideia.md": "b"})
    # A green run on this very commit never spares the CVE check.
    projeto.provar(projeto.git("rev-parse", "HEAD"), {"testes": "success", "cve": "success"})
    assert projeto.decidir(*evento)["cve"] == esperado


@pytest.mark.parametrize("evento, antes", [(MAIN, ""), (PR, ""), (PR, "f" * 40)],
                         ids=["main without a green run", "pr empty", "pr unknown"])
def test_cve_check_runs_without_a_readable_base(projeto, evento, antes):
    projeto.commit({"README.md": "b"})
    assert projeto.decidir(*evento, antes=antes)["cve"] == "true"


@pytest.mark.parametrize("vermelho", ["push", "pull_request"])
def test_text_pushed_after_a_red_run_on_main_does_not_skip_the_cve_check(projeto, vermelho):
    """The push of the manifest failed; only its PR, where the flaw was still unknown, was green."""
    projeto.provar(projeto.base)
    ruim = projeto.commit({"requirements.txt": "x==2"})
    if vermelho == "pull_request":
        projeto.provar(ruim, evento="pull_request")
    projeto.commit({"README.md": "b"})
    assert projeto.decidir(*MAIN, antes=ruim)["cve"] == "true"


@pytest.mark.parametrize("agenda, esperado", [
    ([{"conclusion": "failure"}], "true"),
    ([{"conclusion": ""}], "true"),
    (None, "true"),
    ([{"conclusion": "success"}], "false"),
], ids=["red", "unfinished", "unreadable", "green"])
def test_text_pushed_to_main_after_a_red_daily_run_does_not_skip_the_cve_check(
        projeto, agenda, esperado):
    """A flaw published after the last green push shows up first in the daily run."""
    projeto.provar(projeto.base)
    projeto.commit({"README.md": "b"})
    projeto.agenda = agenda
    assert projeto.decidir(*MAIN)["cve"] == esperado


def test_cve_check_of_a_pr_sees_the_whole_pr_and_not_what_main_gained(projeto):
    projeto.git("checkout", "-qb", "pr")
    projeto.commit({"requirements.txt": "x==2"})
    projeto.commit({"README.md": "b"})
    assert projeto.decidir()["cve"] == "true"
    projeto.git("checkout", "-q", "main")
    projeto.git("checkout", "-qb", "outro")
    projeto.commit({"README.md": "b"})
    projeto.git("checkout", "-q", "main")
    ponta = projeto.commit({"requirements.txt": "x==3"})
    projeto.git("checkout", "-q", "outro")
    assert projeto.decidir(antes=ponta)["cve"] == "false"


def test_scheduled_run_tests_nothing_and_proves_nothing(projeto):
    saida = projeto.decidir(*AGENDA)
    assert (saida["testes"], saida["fechamento"], saida["cve"]) == ("false", "false", "true")
    projeto.provar(projeto.base, {"cve": "success", "testes": "skipped",
                                  "fechamento (${{ matrix.alvo }})": "skipped"}, "schedule")
    projeto.provar(projeto.base, {"testes": "success", "fechamento (a)": "success"}, "schedule")
    saida = projeto.main()
    assert (saida["testes"], saida["fechamento"]) == ("tudo", "true")


# --- final job ---------------------------------------------------------------------------------

def _needs(lista="false", fecha="false", cve="false", /, **resultados):
    trabalhos = {"modo": "success", "testes": "skipped",
                 "fechamento": "skipped", "cve": "skipped", **resultados}
    needs = {n: {"result": r, "outputs": {}} for n, r in trabalhos.items() if r}
    # GitHub drops an empty job output, or one it takes for a secret, instead of sending it as "".
    if "modo" in needs:
        needs["modo"]["outputs"] = {
            k: v for k, v in {"testes": lista, "fechamento": fecha, "cve": cve}.items() if v}
    return needs


@pytest.mark.parametrize("needs, aprova", [
    (_needs(), True),
    (_needs("tudo", "true", testes="success", outro="x"), False),
    (_needs("tudo", "true", testes="success") | {"fechamento": {"result": "success"}}, True),
    (_needs("tudo"), False),
    (_needs("tudo", "true", testes="success"), False),
    (_needs("tudo", testes="failure"), False),
    (_needs(modo="failure"), False),
    (_needs("tudo", testes=""), False),
    (_needs("", ""), False),
    (_needs(""), False),
    (_needs("", testes="success"), False),
    (_needs("false", ""), False),
    (_needs("false", "false", "true"), False),
    (_needs("false", "false", ""), False),
], ids=["text path", "unknown result", "both green", "tests expected, skipped",
        "closing expected, skipped", "tests failed", "decision failed",
        "tests expected, absent", "decision wrote no output",
        "tests undecided, skipped", "tests undecided, green", "closing undecided",
        "cve expected, skipped", "cve undecided"])
def test_final_check(monkeypatch, needs, aprova):
    monkeypatch.setenv("NEEDS", json.dumps(needs))
    assert cm.main(["conferir"]) == (0 if aprova else 1)


@pytest.mark.parametrize("tem, resultado, codigo", [
    (False, "", 0), (True, "", 1), (False, "skipped", 1),
], ids=["deleted in both", "deleted only in ci.yml", "only the constant changed"])
def test_final_check_when_the_project_deletes_the_closing_job(
        monkeypatch, capsys, tem, resultado, codigo):
    monkeypatch.setattr(cm, "TEM_FECHAMENTO", tem)
    monkeypatch.setenv("NEEDS", json.dumps(_needs(fechamento=resultado)))
    assert cm.main(["conferir"]) == codigo
    assert ("TEM_FECHAMENTO" in capsys.readouterr().out) is bool(codigo)


# --- ci.yml ------------------------------------------------------------------------------------

def _ci(arquivo: str = "ci.yml") -> str:
    return (MODELO / arquivo).read_text(encoding="utf-8")


def test_secret_scan_runs_once_on_every_push_and_on_a_pr_only_from_a_fork():
    """A filter, or a condition that a push does not meet, leaves commits that nobody scans."""
    fluxo = _ci("secrets.yml")
    assert "\non:\n  push:\n  pull_request:\n\n" in fluxo and "\nconcurrency:" not in fluxo
    # On a push there is no pull request: empty differs from the repository name, and the job runs.
    de_fora = "github.event.pull_request.head.repo.full_name != github.repository"
    assert re.findall(r"(?m)^    if: (.+)$", fluxo) == [de_fora]
    # GitHub counts a skipped job as passed: skipped, it cannot have the name of the required check.
    assert re.findall(r"(?m)^    name: (.+)$", fluxo) == [
        f"${{{{ {de_fora} && 'protecao' || 'protecao (done on push)' }}}}"]


def test_workflow_final_waits_for_every_job():
    trabalhos = re.findall(r"(?m)^  ([a-z]+):$", _ci().split("\njobs:\n")[1])
    espera = re.search(r"needs: \[(.+)\]", _ci().split("\n  final:\n")[1]).group(1).split(", ")
    assert sorted(espera) == sorted(set(trabalhos) - {"final"})
    assert _ci().count("timeout-minutes:") == len(trabalhos)
    do_ramo = "ref: \"${{ github.event.pull_request.head.sha || github.sha }}\""
    assert ("\n    if: always()\n" in _ci().split("\n  final:\n")[1]
            and _ci().count(do_ramo) == _ci().count("uses: actions/checkout@"))


def test_workflow_skips_the_tests_only_on_an_explicit_false():
    """A lost output reads as empty, and empty must never mean "nothing to test"."""
    trabalho = _ci().split("\n  testes:\n")[1]
    assert re.search(r"(?m)^    if: ([^#\n]+)", trabalho).group(1).strip() == (
        "needs.modo.outputs.testes != 'false'")


@pytest.mark.parametrize("arquivo", ["ci.yml", "secrets.yml"])
def test_workflow_never_expands_an_expression_inside_a_script(arquivo):
    dentro = False
    for linha in _ci(arquivo).splitlines():
        recuo = len(linha) - len(linha.lstrip())
        if "run:" in linha:
            dentro, nivel = True, recuo
        elif linha.strip() and dentro and recuo <= nivel:
            dentro = False
        assert not (dentro and "${{" in linha), linha


@pytest.mark.parametrize("arquivo", ["ci.yml", "secrets.yml"])
def test_workflow_uses_the_actions_pinned_by_the_plugin(arquivo):
    fixas = re.compile(r"uses: (\S+)")
    plugin = (RAIZ / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    usadas = set(fixas.findall(_ci(arquivo)))
    assert usadas and usadas <= set(fixas.findall(plugin))
    assert all(re.search(r"@[0-9a-f]{40}$", u) for u in usadas)


def _passo(nome: str, pasta: Path, falsos: dict[str, str], **ambiente) -> subprocess.CompletedProcess:
    """Runs the script of a step as GitHub does, with fake programs first in the PATH."""
    script = re.search(rf"- name: {nome}\n(?:        .*\n)*?        run: \|\n((?: {{10}}.*\n)+)",
                       _ci() + _ci("secrets.yml"))
    bin_ = pasta / "bin"
    bin_.mkdir()
    for programa, corpo in falsos.items():
        (bin_ / programa).write_text(f"#!/bin/bash\n{corpo}\n", encoding="utf-8")
        (bin_ / programa).chmod(0o755)
    return subprocess.run(
        ["bash", "-eo", "pipefail", "-c", re.sub(r"(?m)^ {10}", "", script.group(1))],
        cwd=pasta, capture_output=True, encoding="utf-8",
        env={"PATH": f"{bin_}:/usr/bin:/bin", "RUNNER_TEMP": str(bin_), **ambiente})


so_linux = pytest.mark.skipif(not sys.platform.startswith("linux"), reason="the job runs on ubuntu")


@so_linux
@pytest.mark.parametrize("lista, argumentos", [
    ("tudo", []),
    ("", []),  # output lost on the way
    ("./tests/test_a b.py\n./tests/$(touch furo);é.py",
     ["./tests/test_a b.py", "./tests/$(touch furo);é.py"]),
])
def test_workflow_passes_the_list_as_plain_arguments(tmp_path, lista, argumentos):
    fim = _passo("Tests", tmp_path, {"python": 'printf "%s\\n" "$@"'}, TESTES=lista)
    assert (fim.returncode, fim.stdout.splitlines()) == (0, ["-m", "pytest", "-q", "-rs", *argumentos])
    assert not (tmp_path / "furo").exists()


@so_linux
@pytest.mark.parametrize("gitleaks, sha_certo, passa", [
    ("echo '12 commits scanned.' >&2", True, True),
    ("echo '0 commits scanned.' >&2", True, False),
    ("echo 'No commits to scan' >&2", True, False),
    ("echo '12 commits scanned.' >&2; exit 1", True, False),
    ("echo 'ERR error=\"stderr is not empty\"' >&2; echo '3 commits scanned.' >&2", True, False),
    ("echo 'WRN warning: exhaustive rename detection was skipped' >&2; echo '3 commits scanned.' >&2",
     True, True),
    # The same warning in another language: gitleaks knows only the English text.
    (("[ \"$LC_ALL\" = C ] || echo 'ERR error=\"stderr is not empty\"' >&2\n"
      "echo '3 commits scanned.' >&2"), True, True),
    ("echo '12 commits scanned.' >&2", False, False),
], ids=["clean", "zero commits", "no count", "secret found", "git failed halfway", "harmless warning",
        "git in another language", "wrong checksum"])
def test_secret_step_fails_when_it_scanned_nothing(tmp_path, gitleaks, sha_certo, passa):
    fim = _segredos(tmp_path, gitleaks, sha_certo)
    assert (fim.returncode == 0) is passa, fim.stderr


# What gitleaks does: it reads `git log -p` with the options received, or with its default ones.
LE_O_GIT = """for a in "$@"; do case "$a" in --log-opts=*) opcoes=${a#*=};; esac; done
if git log -p -U0 ${opcoes:---full-history --all} | grep '^+.*SEGREDO'; then exit 1; fi
echo '3 commits scanned.'"""


@so_linux
@pytest.mark.parametrize("no_merge, passa", [
    ({"README.md": "SEGREDO\n"}, False), ({"novo.txt": "SEGREDO\n"}, False), ({}, True),
], ids=["conflict resolution", "file added in the merge", "clean merge"])
def test_secret_step_sees_what_only_the_merge_commit_has(projeto, no_merge, passa):
    projeto.git("checkout", "-qb", "pr")
    projeto.commit({"README.md": "pr\n"})
    projeto.git("checkout", "-q", "main")
    projeto.commit({"README.md" if "README.md" in no_merge else "TODO.md": "main\n"})
    projeto.git("merge", "-q", "--no-commit", "--no-ff", "-s", "ours", "pr")
    projeto.git("checkout", "pr", "--", "README.md")
    projeto.commit(no_merge)
    assert len(projeto.git("rev-list", "--merges", "HEAD").split()) == 1
    fim = _segredos(projeto.pasta, LE_O_GIT)
    assert (fim.returncode == 0) is passa, fim.stdout + fim.stderr


def _segredos(tmp_path: Path, gitleaks: str, sha_certo=True) -> subprocess.CompletedProcess:
    pacote = tmp_path / "pacote.tgz"
    with tarfile.open(pacote, "w:gz") as tar:
        corpo = f"#!/bin/bash\n{gitleaks}\n".encode()
        item = tarfile.TarInfo("gitleaks")
        item.size, item.mode = len(corpo), 0o755
        tar.addfile(item, io.BytesIO(corpo))
    sha = hashlib.sha256(pacote.read_bytes()).hexdigest() if sha_certo else "0" * 64
    curl = f'while [ "$1" != -o ]; do shift; done; cp "{pacote}" "$2"'
    return _passo("Secrets in the whole history", tmp_path, {"curl": curl}, VERSAO="1", SHA256=sha)


EXPORTA = ("export -q --frozen --project {} --all-packages --all-extras --all-groups "
           "--no-emit-workspace --no-emit-local -o TMP")


@so_linux
@pytest.mark.parametrize("arquivos, auditados, passa", [
    ({"README.md": ""}, [], True),
    ({"pyproject.toml": "[tool.ruff]\n"}, [], True),
    ({"requirements.txt": ""}, ["-r ./requirements.txt"], True),
    ({"a b/requirements.txt": ""}, ["-r ./a b/requirements.txt"], True),
    ({"requirements/base.txt": ""}, ["-r ./requirements/base.txt"], True),
    ({"app/pyproject.toml": "[project]\n"}, ["./app"], True),
    ({"pyproject.toml": "[tool.poetry]\n"}, [], False),
    ({"pyproject.toml": "[project]\n", "uv.lock": "", "pacote/pyproject.toml": "[project]\n"},
     [EXPORTA.format("."), "--disable-pip -r TMP"], True),
    ({"a b/pyproject.toml": "[project]\n", "a b/uv.lock": ""},
     [EXPORTA.format("./a b"), "--disable-pip -r TMP"], True),
    ({"setup.py": "", "poetry.lock": ""}, [], False),
    ({"web/package.json": ""}, [], False),
], ids=["no manifest", "tool settings", "root", "folder with a space", "folder of requirements",
        "project in a folder", "poetry", "uv workspace", "uv in a folder", "setup and lock", "another language"])
def test_cve_step_fails_when_it_audited_nothing(tmp_path, arquivos, auditados, passa):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    for nome, texto in arquivos.items():
        (tmp_path / nome).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / nome).write_text(texto, encoding="utf-8")
    subprocess.run(["git", "-C", str(tmp_path), "add", "-A"], check=True)
    fim = _passo("Known vulnerabilities", tmp_path, {"pipx": 'echo "AUDIT ${*:3}"'})
    trava = str(tmp_path / "bin" / "travado.txt")
    feitos = [x[6:].replace(trava, "TMP") for x in fim.stdout.splitlines() if x.startswith("AUDIT ")]
    assert (feitos, fim.returncode == 0) == (auditados, passa), fim.stderr


@so_linux
def test_cve_step_fails_when_the_audit_finds_something(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / "requirements.txt").write_text("", encoding="utf-8")
    subprocess.run(["git", "-C", str(tmp_path), "add", "-A"], check=True)
    assert _passo("Known vulnerabilities", tmp_path, {"pipx": "exit 1"}).returncode != 0
