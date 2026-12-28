"""Tests for what each CI run has to prove (scripts/ci_selecao.py).

Git is real (throwaway repository in tmp_path); the GitHub API is fake. What matters is the unsafe
side: every doubtful case has to answer "run it".
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
if str(RAIZ / "scripts") not in sys.path:
    sys.path.insert(0, str(RAIZ / "scripts"))

import ci_selecao as cs

MAIN, TAG, PR = "refs/heads/main", "refs/tags/v1.0.0", "refs/pull/7/merge"
FINAL, PARCIAL = cs.CI_FINAL, cs.CI_PARCIAL
INICIO = {"README.md": "a\n", "hooks/autopilot_flag.py": "a\n", "scripts/x.py": "a\n",
          "requirements-dev.txt": "a\n"}


class Projeto:
    """Throwaway repository plus the fake list of green runs, newest first."""

    def __init__(self, pasta: Path):
        self.pasta, self.rodadas, self.jobs = pasta, [], {}
        self.git("init", "-q", "-b", "main")
        self.base = self.commit(INICIO)
        self.verde(self.base, "push", FINAL, "main")

    def git(self, *args: str) -> str:
        return subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
            cwd=self.pasta, check=True, capture_output=True, encoding="utf-8",
        ).stdout.strip()

    def commit(self, arquivos: dict[str, str]) -> str:
        for nome, texto in arquivos.items():
            alvo = self.pasta / nome
            alvo.parent.mkdir(parents=True, exist_ok=True)
            alvo.write_text(texto, encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-qm", "c")
        return self.git("rev-parse", "HEAD")

    def verde(self, sha: str, evento: str, job: str, ramo: str = "obra") -> None:
        numero = len(self.rodadas) + 1
        self.rodadas.insert(0, {"databaseId": numero, "headSha": sha, "event": evento, "ramo": ramo})
        self.jobs[numero] = [{"name": job, "conclusion": "success"}]

    def gh(self, *args: str) -> str:
        if args[:2] == ("run", "view"):
            return json.dumps({"jobs": self.jobs[int(args[2])]})
        ramo = next(a for a in args if a.startswith("--branch=")).removeprefix("--branch=")
        return json.dumps([r for r in self.rodadas if r["ramo"] == ramo])

    def decidir(self, evento: str = "pull_request", ref: str = PR, rascunho: str = "true",
                manual: str = "") -> dict[str, str]:
        return cs.decisao({"EVENTO": evento, "REF": ref, "RAMO": "main" if ref == MAIN else "obra",
                           "RASCUNHO": rascunho, "MODO_MANUAL": manual, "PR_BASE": self.base})


@pytest.fixture
def projeto(tmp_path, monkeypatch):
    p = Projeto(tmp_path)
    monkeypatch.setattr(cs, "RAIZ", tmp_path)
    monkeypatch.setattr(cs, "_gh", p.gh)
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
    projeto.git("checkout", "-qb", "velho")
    abandonado = projeto.commit({"scripts/x.py": "broken\n"})
    projeto.git("checkout", "-q", "main")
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
    monkeypatch.setattr(cs, "_gh", lambda *_: "not json")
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


def test_cve_check_of_a_pr_does_not_stop_after_the_first_green_push(projeto):
    projeto.verde(projeto.commit({"requirements-dev.txt": "b\n"}), "pull_request", PARCIAL)
    projeto.commit({"scripts/x.py": "b\n"})
    assert projeto.decidir()["cve"] == "true"


def test_daily_run_is_only_the_cve_check(projeto):
    saida = projeto.decidir("schedule", MAIN)
    assert [saida[n] for n in ("modo", "fechamento", "sabotagem", "cve")] == [
        "cve", "false", "false", "true"]


@pytest.mark.skipif(os.name == "nt", reason="file names that Windows refuses")
def test_file_name_does_not_command_the_runner(projeto, tmp_path, monkeypatch, capsys):
    """GitHub obeys `##[command]` anywhere in a printed line: masking `completo` erases the output."""
    projeto.commit({"a##[add-mask]completo\n::add-mask::true.py": "b\n"})
    destino = tmp_path / "saida.txt"
    for nome, valor in {"EVENTO": "pull_request", "REF": PR, "RAMO": "obra", "RASCUNHO": "true",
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


# Runs the tests of the sabotage matrix and collects every other guard test, recording each file
# of the repository that gets opened. The empty bytecode folder makes every import open its source;
# --basetemp avoids the cleanup of old folders, which opens names relative to another directory.
OBSERVADOR = """
import glob, os, pathlib, sys
raiz, abertos = pathlib.Path.cwd().resolve(), set()
sys.addaudithook(lambda ev, a: ev == "open" and isinstance(a[0], str) and abertos.add(os.path.abspath(a[0])))
sys.path.insert(0, "hooks/tests")
import pytest
import test_autopilot_flag_sabotagem as matriz
opcoes = ["-q", "-p", "no:cacheprovider", "--basetemp", sys.argv[1]]
guarda = glob.glob("hooks/tests/*autopilot*.py")
codigos = [pytest.main([*opcoes, "--collect-only", *guarda]), pytest.main([*opcoes, *matriz._arquivos()])]
for nome in sorted(abertos):
    if nome.startswith(f"{raiz}{os.sep}") and os.path.isfile(nome) and f"{os.sep}.git{os.sep}" not in nome:
        print("OPENED", pathlib.Path(nome).relative_to(raiz).as_posix())
sys.exit(any(codigos))
"""


@pytest.mark.skipif(sys.platform not in ("linux", "darwin"), reason="the sabotage matrix is POSIX only")
def test_every_file_the_guard_uses_triggers_the_sabotage_matrix(tmp_path):
    ambiente = {k: v for k, v in os.environ.items() if k != "PYTEST_ADDOPTS"}
    fim = subprocess.run(
        [sys.executable, "-c", OBSERVADOR, str(tmp_path / "base")], cwd=RAIZ, capture_output=True, text=True, timeout=100,
        env={**ambiente, "PYTHONPYCACHEPREFIX": str(tmp_path / "vazio"), "PYTHONDONTWRITEBYTECODE": "1"},
    )
    assert fim.returncode == 0, fim.stdout[-2000:] + fim.stderr[-2000:]
    abertos = {n.removeprefix("OPENED ") for n in fim.stdout.splitlines() if n.startswith("OPENED ")}
    assert {"hooks/autopilot_flag.py", "hooks/autopilot_guarda_bash.py",
            "skills/autopilot/references/flag-v2.md"} <= abertos
    assert [n for n in sorted(abertos) if not cs.GUARDA.fullmatch(n)] == []
