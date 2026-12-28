"""Tests for what each CI run has to prove (scripts/ci_selecao.py).

Git is real (throwaway repository in tmp_path); the GitHub API is fake. What matters is the unsafe
side: every doubtful case has to answer "run it".
"""

from __future__ import annotations

import ast
import os
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
if str(RAIZ / "scripts") not in sys.path:
    sys.path.insert(0, str(RAIZ / "scripts"))

import ci_selecao as cs
from test_ci_reuso import commit, git

MAIN, TAG, PR = "refs/heads/main", "refs/tags/v1.0.0", "refs/pull/7/merge"
FINAL, PARCIAL = cs.CI_FINAL, cs.CI_PARCIAL
INICIO = {"README.md": "a\n", "hooks/autopilot_flag.py": "a\n", "scripts/x.py": "a\n",
          "requirements-dev.txt": "a\n"}


class Projeto:
    """Throwaway repository plus the fake list of green runs, newest first."""

    def __init__(self, pasta: Path):
        self.pasta, self.rodadas, self.jobs = pasta, [], {}
        git(pasta, "init", "-q", "-b", "main")
        self.base = self.commit(INICIO)
        self.verde(self.base, "push", FINAL, "main")

    def commit(self, arquivos: dict[str, str]) -> str:
        return commit(self.pasta, arquivos)

    def verde(self, sha: str, evento: str, job: str, ramo: str = "obra") -> None:
        numero = len(self.rodadas) + 1
        self.rodadas.insert(0, {"id": numero, "head_sha": sha, "event": evento, "ramo": ramo})
        self.jobs[numero] = [{"name": job, "conclusion": "success"}]

    def api(self, caminho: str) -> dict:
        if caminho.startswith("repos/dono/plugin/actions/runs/"):
            return {"jobs": self.jobs[int(caminho.split("/")[5])]}
        assert caminho.startswith("repos/dono/plugin/actions/workflows/ci.yml/runs?branch=")
        ramo = caminho.split("?branch=")[1].split("&")[0]
        return {"workflow_runs": [r for r in self.rodadas if r["ramo"] == ramo]}

    def decidir(self, evento: str = "pull_request", ref: str = PR, rascunho: str = "true",
                manual: str = "") -> dict[str, str]:
        return cs.decisao({"GITHUB_REPOSITORY": "dono/plugin", "EVENTO": evento, "REF": ref, "RAMO": "main" if ref == MAIN else "obra",
                           "RASCUNHO": rascunho, "MODO_MANUAL": manual, "PR_BASE": self.base})


@pytest.fixture
def projeto(tmp_path, monkeypatch):
    p = Projeto(tmp_path)
    monkeypatch.setattr(cs, "RAIZ", tmp_path)
    monkeypatch.setattr(cs, "_api_gh", p.api)
    return p


@pytest.mark.parametrize("evento, ref, rascunho, manual, fecha", [
    ("pull_request", PR, "true", "", "false"),
    ("pull_request", PR, "false", "", "true"),
    ("pull_request", PR, "", "", "true"),
    ("workflow_dispatch", MAIN, "", "testes", "false"),
    ("workflow_dispatch", MAIN, "", "completo", "true"),
    ("workflow_dispatch", MAIN, "", "", "true"),
    ("push", MAIN, "", "", "true"),
    ("push", TAG, "", "", "true"),
], ids=["draft", "ready PR", "draft state lost", "small manual run", "full manual run",
        "manual mode lost", "main", "tag"])
def test_only_an_explicit_small_run_leaves_the_full_matrix_out(
        projeto, evento, ref, rascunho, manual, fecha):
    projeto.commit({"scripts/x.py": "b\n"})
    saida = projeto.decidir(evento, ref, rascunho, manual)
    assert (saida["modo"], saida["fechamento"]) == ("completo", fecha)


def test_closing_does_not_trust_a_run_that_skipped_windows(projeto):
    rascunho = projeto.commit({"scripts/x.py": "b\n"})
    projeto.verde(rascunho, "pull_request", PARCIAL)
    projeto.commit({"README.md": "b\n"})
    assert projeto.decidir(rascunho="true")["modo"] == "md"
    assert projeto.decidir(rascunho="false")["modo"] == "completo"


def test_closing_trusts_the_last_closing_run(projeto):
    fechado = projeto.commit({"scripts/x.py": "b\n"})
    projeto.verde(fechado, "pull_request", FINAL)
    projeto.commit({"README.md": "b\n"})
    saida = projeto.decidir(rascunho="false")
    assert (saida["modo"], saida["base"]) == ("md", fechado)


def test_base_has_to_be_an_ancestor(projeto):
    """Rewritten branch: the green commit of the old history proves nothing here."""
    git(projeto.pasta, "checkout", "-qb", "velho")
    abandonado = projeto.commit({"scripts/x.py": "broken\n"})
    git(projeto.pasta, "checkout", "-q", "main")
    projeto.commit({"README.md": "b\n"})
    projeto.verde(abandonado, "pull_request", PARCIAL)
    assert projeto.decidir()["base"] == projeto.base


@pytest.mark.parametrize("evento", ["pull_request", "schedule"])
def test_on_main_only_a_push_run_is_a_base(projeto, evento):
    """A fork can have a branch called `main`, and the daily run tests nothing."""
    codigo = projeto.commit({"scripts/x.py": "b\n"})
    projeto.verde(codigo, evento, FINAL, "main")
    projeto.commit({"README.md": "b\n"})
    assert projeto.decidir("push", MAIN)["modo"] == "completo"


@pytest.mark.parametrize("evento, ref", [("pull_request", PR), ("push", MAIN)])
def test_api_trouble_runs_everything(projeto, monkeypatch, evento, ref):
    projeto.commit({"README.md": "b\n"})
    monkeypatch.setattr(cs, "_api_gh", lambda _: {"message": "Server Error"})
    saida = projeto.decidir(evento, ref)
    assert (saida["modo"], saida["base"], saida["sabotagem"]) == ("completo", "", "true")


@pytest.mark.parametrize("evento, ref, muda, esperado", [
    ("pull_request", PR, "hooks/autopilot_flag.py", "true"),
    ("pull_request", PR, "skills/autopilot/references/flag-v2.md", "true"),
    ("pull_request", PR, "scripts/x.py", "false"),
    ("pull_request", PR, "README.md", "false"),
    ("push", MAIN, "hooks/autopilot_flag.py", "true"),
    ("push", MAIN, "scripts/x.py", "false"),
    ("push", TAG, "README.md", "true"),
])
def test_when_the_sabotage_matrix_runs(projeto, evento, ref, muda, esperado):
    projeto.commit({muda: "b\n"})
    saida = projeto.decidir(evento, ref)
    assert saida["sabotagem"] == esperado
    assert saida["modo"] == ("md" if muda == "README.md" and ref != TAG else "completo")


@pytest.mark.parametrize("evento, ref, muda, esperado", [
    ("pull_request", PR, "requirements-dev.txt", "true"),
    ("pull_request", PR, ".github/workflows/ci.yml", "true"),
    ("pull_request", PR, "scripts/ci_selecao.py", "true"),
    ("pull_request", PR, "scripts/x.py", "false"),
    ("push", MAIN, "scripts/x.py", "true"),
    ("push", MAIN, "README.md", "false"),
    ("push", TAG, "README.md", "true"),
])
def test_when_the_cve_check_runs(projeto, evento, ref, muda, esperado):
    projeto.commit({muda: "b\n"})
    assert projeto.decidir(evento, ref)["cve"] == esperado


@pytest.mark.parametrize("muda, saida", [
    ("requirements-dev.txt", "cve"), ("hooks/autopilot_flag.py", "sabotagem")])
def test_a_green_push_does_not_excuse_the_rest_of_the_pr(projeto, muda, saida):
    """That push may have gone green with a broken selector, which the next one only repairs."""
    projeto.verde(projeto.commit({muda: "b\n"}), "pull_request", FINAL)
    projeto.commit({"scripts/x.py": "b\n"})
    assert projeto.decidir(rascunho="false")[saida] == "true"


@pytest.mark.parametrize("muda, esperadas", [
    ("skills/watchcode/bin/lib.sh", {"watchcode"}),
    ("skills/manter_ligado/bin/lib.sh", {"manter_ligado"}),
    ("skills/eficacia/bin/vigia.sh", {"eficacia"}),
    ("skills/autopilot/bin/estado.py", {"eficacia"}),
    ("hooks/autopilot_flag.py", {"eficacia"}),
    (".claude-plugin/plugin.json", {"eficacia"}),
    ("scripts/x.py", set()),
    ("scripts/ci_selecao.py", set(cs.SUITES)),
    ("scripts/ci_reuso.py", set(cs.SUITES)),
    ("pytest.ini", set(cs.SUITES)),
    ("requirements-dev.txt", set(cs.SUITES)),
    (".github/workflows/ci.yml", set(cs.SUITES)),
])
def test_when_the_suite_of_a_skill_runs(projeto, muda, esperadas):
    projeto.commit({muda: "b\n"})
    rascunho, fechamento = projeto.decidir(), projeto.decidir(rascunho="false")
    assert {n for n in cs.SUITES if rascunho[n] == "true"} == esperadas
    assert all(fechamento[n] == "true" for n in cs.SUITES)


def test_daily_run_is_only_the_cve_check(projeto):
    saida = projeto.decidir("schedule", MAIN)
    assert [saida[n] for n in ("modo", "fechamento", "sabotagem", "cve")] == [
        "cve", "false", "false", "true"]


@pytest.mark.skipif(os.name == "nt", reason="file names that Windows refuses")
def test_file_name_does_not_command_the_runner(projeto, tmp_path, monkeypatch, capsys):
    """GitHub obeys `##[command]` anywhere in a printed line: masking `completo` erases the output."""
    projeto.commit({"a##[add-mask]completo\n::add-mask::true.py": "b\n"})
    destino = tmp_path / "saida.txt"
    for nome, valor in {"GITHUB_REPOSITORY": "dono/plugin", "EVENTO": "pull_request", "REF": PR, "RAMO": "obra", "RASCUNHO": "true",
                        "PR_BASE": projeto.base}.items():
        monkeypatch.setenv(nome, valor)
    assert cs.main(["--saida", str(destino)]) == 0
    texto = capsys.readouterr().err + destino.read_text(encoding="utf-8")
    assert "modo=completo" in texto
    assert "##[" not in texto
    assert not any(linha.lstrip().startswith("::") for linha in texto.splitlines())


def test_unusual_test_name_never_becomes_an_argument(projeto):
    sha = projeto.commit({"scripts/tests/test_a -p evil.py": "# README.md\n"})
    projeto.verde(sha, "pull_request", PARCIAL)
    projeto.commit({"README.md": "b\n"})
    assert projeto.decidir()["modo"] == "completo"


def test_the_workflow_names_the_final_job_as_the_base_expects():
    """With another name no green run is ever found, and every run tests everything."""
    ci = (RAIZ / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert f"outputs.fechamento == 'true' && '{FINAL}' || '{PARCIAL}' }}}}" in ci


def _usados(nome: str) -> set[str]:
    """Files of the plugin that a guard file imports, or names as `CONSTANT / "folder" / "file"`."""
    usados, internos = set(), set()
    for no in ast.walk(ast.parse((RAIZ / nome).read_text(encoding="utf-8"))):
        if isinstance(no, ast.Import):
            modulos = [a.name for a in no.names]
        elif isinstance(no, ast.ImportFrom):
            modulos = [no.module or ""]
        else:
            modulos = []
        candidatos = [f"{pasta}/{m.split('.')[0]}.py" for m in modulos for pasta in ("hooks", "hooks/tests")]
        partes, inteiro = [], id(no) not in internos  # only the whole path, not the folders above it
        while isinstance(no, ast.BinOp) and isinstance(no.op, ast.Div) and isinstance(no.right, ast.Constant):
            partes.insert(0, str(no.right.value))
            no = no.left
            internos.add(id(no))
        if partes and inteiro and isinstance(no, ast.Name) and no.id.isupper():
            candidatos += ["/".join(partes), "/".join(["hooks", *partes])]
        for alvo in (RAIZ / c for c in candidatos):
            arquivos = alvo.rglob("*") if alvo.is_dir() else [alvo]
            usados |= {a.relative_to(RAIZ).as_posix() for a in arquivos if a.is_file()}
    return usados


def test_every_file_the_guard_uses_triggers_the_sabotage_matrix():
    """From the registered hook and from the sabotage matrix, follows what each file uses."""
    fila = ["hooks/autopilot_guarda.py", "hooks/tests/test_autopilot_guarda.py",
            "hooks/tests/test_autopilot_flag_sabotagem.py", "hooks/tests/conftest.py"]
    vistos = set()
    while fila:
        nome = fila.pop()
        if nome not in vistos:
            vistos.add(nome)
            fila += _usados(nome) if nome.endswith(".py") else []
    assert {"hooks/autopilot_flag.py", "hooks/autopilot_guarda_bash.py", "hooks/tests/ci_plataforma.py",
            "hooks/tests/test_autopilot_flag_vivo.py", "skills/autopilot/references/flag-v2.md",
            "skills/autopilot/tests/fixtures/flags/v2-on-ok.json"} <= vistos
    assert [n for n in sorted(vistos) if not cs.GUARDA.fullmatch(n)] == []
