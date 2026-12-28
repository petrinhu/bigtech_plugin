"""Tests for the minimal CI template (skills/proj_software/templates/ci/).

Git is real (throwaway repository in tmp_path); the GitHub API is fake. What matters is the
unsafe side: every doubtful case has to answer "run everything".
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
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
    "tests/test_util.py": "from util import u\n",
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
        self.rodadas.insert(0, {"databaseId": numero, "headSha": sha, "conclusion": "success",
                                "event": evento})
        self.jobs[numero] = [
            {"name": n, "conclusion": c} for n, c in (jobs or VERDE).items()
        ]

    def gh(self, *args: str):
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
    ("only the ignored TODO.md", {"TODO.md": "b"}, "", ""),
    ("TODO.md of another folder is ordinary text", {"docs/TODO.md": "b"}, "tudo", GUIA),
    ("text nobody cites", {"notas/ideia.md": "b"}, "", ""),
    ("root text nobody cites", {"README.md": "b"}, "", ""),
    ("text cited by a test", {"docs/guia.md": "b"}, "tudo", GUIA),
    ("cited text deleted", {"docs/guia.md": None}, "tudo", GUIA),
    ("text read by product code", {"prompts/resumo.md": "b"}, "tudo", "tudo"),
    ("chapter cited by name, and by folder", {"livro/cap 01 ação.md": "b"}, "tudo",
     f"{CAP}\n{LIVRO}"),
    ("chapter read through the folder, leading hyphen", {"livro/-cap02.md": "b"}, "tudo", LIVRO),
    ("chapter renamed", {"livro/-cap02.md": None, "notas/cap02.md": "second chapter\n"}, "tudo", LIVRO),
    ("code cited by a test", {"src/util.py": "b"}, "tudo", UTIL),
    ("code nobody cites", {"src/solto.py": "b"}, "tudo", "tudo"),
    ("code cited by a helper", {"src/apoiado.py": "b"}, "tudo", "tudo"),
    ("text plus code", {"README.md": "b", "src/util.py": "b"}, "tudo", UTIL),
    ("test changed", {"tests/test_util.py": "b"}, "tudo", UTIL),
    ("test deleted", {"tests/test_util.py": None}, "tudo", "tudo"),
    ("test with a space and an accent", {"tests/test_é um.py": "b"}, "tudo", "./tests/test_é um.py"),
    ("test whose name is shell syntax", {"tests/test_$(id).py": "b"}, "tudo", "tudo"),
    ("dependency manifest", {"requirements.txt": "x==2"}, "tudo", "tudo"),
    ("manifest inside docs/", {"docs/requirements.txt": "b"}, "tudo", "tudo"),
    ("CMake", {"lib/CMakeLists.txt": "b"}, "tudo", "tudo"),
    ("workflow", {".github/workflows/ci.yml": "b"}, "tudo", "tudo"),
    ("text under .github/", {".github/leia.md": "b"}, "tudo", "tudo"),
]


@pytest.mark.parametrize("seleciona", [False, True], ids=["suite", "selection"])
@pytest.mark.parametrize("caso", MUDANCAS, ids=[m[0] for m in MUDANCAS])
def test_change_since_the_proven_commit(projeto, monkeypatch, caso, seleciona):
    monkeypatch.setattr(cm, "SELECIONA", seleciona)
    projeto.provar(projeto.base)
    projeto.commit(caso[1])
    saida = projeto.decidir()
    assert saida["testes"] == caso[3 if seleciona else 2], saida["motivo"]


@pytest.mark.parametrize("leitor, texto, muda", [
    ("tests/test_raiz.py", "RAIZ.glob('*.md')\n", "README.md"),
    ("tests/test_raiz.py", "open(f'{nome}.md')\n", "README.md"),
    ("tests/test_raiz.py", "readme = open('README.md')\n", "README.md"),
    ("config.yaml", "source: notas\n", "notas/ideia.md"),
    ("gera.sh", "cd notas\n", "notas/ideia.md"),
], ids=["pattern", "name built on the spot", "name", "folder in yaml", "folder in shell"])
def test_ways_of_citing_a_text(projeto, leitor, texto, muda):
    projeto.provar(projeto.commit({leitor: texto}))
    projeto.commit({muda: "b"})
    assert projeto.decidir()["testes"] == "tudo"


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
    {"testes": None},
    {"outro": "success"},
    {"testes (3.11)": "success", "testes (3.12)": "skipped"},
], ids=["skipped", "failed", "unfinished", "absent", "matrix with a skipped leg"])
def test_run_without_the_job_green_proves_nothing(projeto, jobs):
    projeto.provar(projeto.base, jobs)
    assert projeto.decidir()["testes"] == "tudo"


def test_skipped_run_does_not_hide_the_older_proof(projeto):
    projeto.provar(projeto.base)
    projeto.provar(projeto.commit({"README.md": "b"}), {"testes": "skipped"})
    projeto.commit({"README.md": "c"})
    assert projeto.decidir()["testes"] == ""


def _quebra(erro):
    def gh(*_):
        raise erro
    return gh


@pytest.mark.parametrize("gh", [
    _quebra(subprocess.CalledProcessError(1, "gh")),
    _quebra(subprocess.TimeoutExpired("gh", 60)),
    _quebra(FileNotFoundError("gh")),
    lambda *_: None,
    lambda *_: {"message": "x"},
    lambda *_: ["x"],
    lambda *_: [{"databaseId": 1}],
], ids=["error", "timeout", "no gh", "null", "object", "text item", "item without commit"])
def test_api_trouble_runs_everything(projeto, monkeypatch, gh):
    trocar_api(monkeypatch, gh)
    saida = projeto.main()
    assert (saida["testes"], saida["fechamento"]) == ("tudo", "true")


def test_malformed_jobs_run_everything(projeto):
    projeto.provar(projeto.base)
    projeto.jobs[1] = "x"
    assert projeto.decidir()["testes"] == "tudo"


def test_no_green_run_runs_everything(projeto):
    assert projeto.decidir()["testes"] == "tudo"


def test_run_not_concluded_in_success_proves_nothing(projeto):
    projeto.provar(projeto.base)
    projeto.rodadas[0]["conclusion"] = "failure"
    assert projeto.decidir()["testes"] == "tudo"


def test_proof_beyond_the_last_hundred_runs_is_not_seen(projeto):
    projeto.provar(projeto.base)
    for _ in range(100):
        projeto.provar("f" * 40)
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


# --- main, tag and manual run ------------------------------------------------------------------

@pytest.mark.parametrize("adiante, forma, esperado", [
    ({}, "merge", ""),
    ({"notas/ideia.md": "z"}, "merge", ""),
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
    (TAG, "", {"testes": "success", "fechamento (a)": "success"}, ("", "false")),
    (TAG, "", {"testes": "success", "fechamento (a)": "success", "fechamento (b)": "skipped"},
     ("", "true")),
    (TAG, "", VERDE, ("", "true")),
    (("pull_request", "refs/pull/1/merge"), "", VERDE, ("", "false")),
    (("push", "refs/heads/main"), "", VERDE, ("", "true")),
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
    (PR, {"README.md": "b"}, "false"),
    (PR, {"tests/conftest.py": "b"}, "false"),
    (PR, {"requirements.txt": "x==2"}, "true"),
    (PR, {"requirements.txt": None}, "true"),
    (PR, {"web/package-lock.json": "b"}, "true"),
    (PR, {"infra/Dockerfile": "b"}, "true"),
    (PR, {".github/workflows/ci.yml": "b"}, "true"),
    (MAIN, {"src/util.py": "b"}, "true"),
    (MAIN, {"README.md": "b", "TODO.md": "b"}, "false"),
    (MAIN, {"docs/requirements.txt": "b"}, "true"),
    (TAG, {"README.md": "b"}, "true"),
    (MANUAL, {"README.md": "b"}, "true"),
    (AGENDA, {}, "true"),
], ids=["pr code", "pr text", "pr test setup", "pr manifest", "pr manifest deleted", "pr lock",
        "pr image", "pr workflow", "main code", "main text", "main manifest in docs", "tag",
        "manual", "schedule"])
def test_when_the_cve_check_runs(projeto, evento, muda, esperado):
    projeto.commit({**muda, "notas/ideia.md": "b"})
    # A green run on this very commit never spares the CVE check.
    projeto.provar(projeto.git("rev-parse", "HEAD"), {"testes": "success", "cve": "success"})
    assert projeto.decidir(*evento)["cve"] == esperado


@pytest.mark.parametrize("evento", [MAIN, PR], ids=["main", "pr"])
@pytest.mark.parametrize("antes", ["", "0" * 40, "f" * 40], ids=["empty", "new branch", "unknown"])
def test_cve_check_runs_when_the_base_is_unreadable(projeto, evento, antes):
    projeto.commit({"README.md": "b"})
    assert projeto.decidir(*evento, antes=antes)["cve"] == "true"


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
    assert (saida["testes"], saida["fechamento"], saida["cve"]) == ("", "false", "true")
    projeto.provar(projeto.base, {"cve": "success", "protecao": "success", "testes": "skipped",
                                  "fechamento (${{ matrix.alvo }})": "skipped"}, "schedule")
    projeto.provar(projeto.base, {"testes": "success", "fechamento (a)": "success"}, "schedule")
    saida = projeto.main()
    assert (saida["testes"], saida["fechamento"]) == ("tudo", "true")


# --- final job ---------------------------------------------------------------------------------

def _needs(lista="", fecha="false", cve="false", /, **resultados):
    trabalhos = {"modo": "success", "protecao": "success", "testes": "skipped",
                 "fechamento": "skipped", "cve": "skipped", **resultados}
    needs = {n: {"result": r, "outputs": {}} for n, r in trabalhos.items() if r}
    # GitHub drops an empty job output instead of sending it as "".
    if "modo" in needs:
        needs["modo"]["outputs"] = {
            k: v for k, v in {"testes": lista, "fechamento": fecha, "cve": cve}.items() if v}
    return needs


@pytest.mark.parametrize("needs, aprova", [
    (_needs(), True),
    (_needs("tudo", testes="success"), True),
    (_needs("tudo", "true", testes="success", outro="x"), False),
    (_needs("tudo", "true", testes="success") | {"fechamento": {"result": "success"}}, True),
    (_needs("tudo"), False),
    (_needs("tudo", "true", testes="success"), False),
    (_needs("tudo", testes="failure"), False),
    (_needs("tudo", testes="cancelled"), False),
    (_needs(modo="failure"), False),
    (_needs(modo="skipped"), False),
    (_needs(protecao="failure"), False),
    (_needs(protecao="skipped"), False),
    (_needs(protecao=""), False),
    (_needs("tudo", testes=""), False),
    (_needs("", ""), False),
    (_needs(outro="failure"), False),
    (_needs("", "false", "true", cve="success"), True),
    (_needs("", "false", "true"), False),
    (_needs("", "false", "true", cve="failure"), False),
    (_needs("", "false", "true", cve=""), False),
    (_needs("", "false", ""), False),
    ({}, False),
], ids=["text path", "tests green", "unknown result", "both green", "tests expected, skipped",
        "closing expected, skipped", "tests failed", "tests cancelled", "decision failed",
        "decision skipped", "protection failed", "protection skipped", "protection absent",
        "tests expected, absent", "decision wrote no output", "extra job failed", "cve green", "cve expected, skipped",
        "cve failed", "cve expected, absent", "cve undecided", "empty"])
def test_final_check(monkeypatch, needs, aprova):
    monkeypatch.setenv("NEEDS", json.dumps(needs))
    assert cm.main(["conferir"]) == (0 if aprova else 1)


@pytest.mark.parametrize("fecha, codigo", [("false", 0), ("true", 1)])
def test_final_check_when_the_project_has_no_closing_job(monkeypatch, fecha, codigo):
    monkeypatch.setenv("NEEDS", json.dumps(_needs("", fecha, fechamento="")))
    assert cm.main(["conferir"]) == codigo


# --- ci.yml ------------------------------------------------------------------------------------

def _ci() -> str:
    return (MODELO / "ci.yml").read_text(encoding="utf-8")


def test_workflow_final_waits_for_every_job():
    trabalhos = re.findall(r"(?m)^  ([a-z]+):$", _ci().split("\njobs:\n")[1])
    espera = re.search(r"needs: \[(.+)\]", _ci().split("\n  final:\n")[1]).group(1).split(", ")
    assert sorted(espera) == sorted(set(trabalhos) - {"final"})
    assert _ci().count("timeout-minutes:") == len(trabalhos)


def test_workflow_never_expands_an_expression_inside_a_script():
    dentro = False
    for linha in _ci().splitlines():
        recuo = len(linha) - len(linha.lstrip())
        if "run:" in linha:
            dentro, nivel = True, recuo
        elif linha.strip() and dentro and recuo <= nivel:
            dentro = False
        assert not (dentro and "${{" in linha), linha


def test_workflow_uses_the_actions_pinned_by_the_plugin():
    fixas = re.compile(r"uses: (\S+)")
    plugin = (RAIZ / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    usadas = set(fixas.findall(_ci()))
    assert usadas and usadas <= set(fixas.findall(plugin))
    assert all(re.search(r"@[0-9a-f]{40}$", u) for u in usadas)


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="the job runs on ubuntu")
@pytest.mark.parametrize("lista, argumentos", [
    ("tudo", []),
    ("./tests/test_a b.py\n./tests/$(touch furo);é.py",
     ["./tests/test_a b.py", "./tests/$(touch furo);é.py"]),
])
def test_workflow_passes_the_list_as_plain_arguments(tmp_path, lista, argumentos):
    bloco = re.search(r"TESTES: .+\n        run: \|\n((?:          .*\n)+)", _ci()).group(1)
    falso = tmp_path / "python"
    falso.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n', encoding="utf-8")
    falso.chmod(0o755)
    saida = subprocess.run(
        ["bash", "-e", "-c", re.sub(r"(?m)^ {10}", "", bloco)], cwd=tmp_path, check=True,
        capture_output=True, encoding="utf-8",
        env={"PATH": f"{tmp_path}:/usr/bin:/bin", "TESTES": lista},
    ).stdout.splitlines()
    assert saida == ["-m", "pytest", "-q", *argumentos]
    assert not (tmp_path / "furo").exists()
