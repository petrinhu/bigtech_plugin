"""Testes do reuso da rodada verde (scripts/ci_reuso.py).

A API de artefatos e falsa: cada caso fabrica a resposta. O filtro por nome e feito no servidor,
entao os casos de nome entregam a marca errada de proposito e provam que o script confere sozinho.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import ci_reuso as cr

REPO = "dono/plugin"
REPO_ID = 100
RUN_ATUAL = 500
CHAVE = "a" * 64
OUTRA_CHAVE = "b" * 64
ARQ_CI = ".github/workflows/ci.yml"
REF_PR = "refs/pull/7/merge"
REF_MAIN = "refs/heads/main"
REF_TAG = "refs/tags/v1.0.0"
SHA = "1" * 40
SHA_OUTRA_ARVORE = "2" * 40
SHA_FORA_DO_CLONE = "3" * 40


def _rodada(**sobre):
    base = {"id": 400, "path": ARQ_CI, "conclusion": "success", "event": "pull_request",
            "head_sha": SHA}
    base.update(sobre)
    return base


def _chave_de(commit):
    """Same key for "HEAD" on purpose: only the format check refuses a symbolic head_sha."""
    chaves = {SHA: CHAVE, "HEAD": CHAVE, SHA_OUTRA_ARVORE: OUTRA_CHAVE}
    if commit not in chaves:
        raise subprocess.CalledProcessError(128, ["git", "ls-tree"])
    return chaves[commit]


def _marca(camada="test", chave=CHAVE, expirada=False, origem=REPO_ID, cabeca=REPO_ID,
           run=400, nome=None):
    return {
        "name": nome if nome is not None else f"verde-{camada}-{chave}",
        "expired": expirada,
        "workflow_run": {"id": run, "repository_id": origem, "head_repository_id": cabeca},
    }


def _api(artefatos=None, rodada=None, falha_artefatos=False, falha_rodada=False):
    def api(caminho):
        if "/actions/artifacts" in caminho:
            if falha_artefatos:
                raise cr.ErroApi("HTTP 500")
            return artefatos
        if falha_rodada:
            raise cr.ErroApi("HTTP 404")
        return rodada

    return api


def _com_marca(**sobre):
    return {"artifacts": [_marca(**sobre)]}


# (nome do caso, evento, camada, kwargs da API falsa, acerto, trecho do motivo ou do run)
CASOS_DECIDIR = [
    ("acerto", "pull_request", "test",
     {"artefatos": _com_marca(), "rodada": _rodada()}, True, "run 400"),
    ("sem marca", "pull_request", "test",
     {"artefatos": {"artifacts": []}, "rodada": _rodada()}, False, "sem marca"),
    ("marca de outro repositorio", "pull_request", "test",
     {"artefatos": _com_marca(origem=999, cabeca=999), "rodada": _rodada()}, False, "repositorio"),
    ("marca de fork", "pull_request", "test",
     {"artefatos": _com_marca(cabeca=999), "rodada": _rodada()}, False, "repositorio"),
    ("marca expirada", "pull_request", "test",
     {"artefatos": _com_marca(expirada=True), "rodada": _rodada()}, False, "expirada"),
    ("rodada de origem nao terminou em success", "pull_request", "test",
     {"artefatos": _com_marca(), "rodada": _rodada(conclusion="failure")}, False, "success"),
    ("rodada de origem ainda em andamento", "pull_request", "test",
     {"artefatos": _com_marca(), "rodada": _rodada(conclusion=None)}, False, "success"),
    ("rodada de outro workflow", "pull_request", "test",
     {"artefatos": _com_marca(), "rodada": _rodada(path=".github/workflows/outro.yml")},
     False, "outro workflow"),
    ("a propria rodada atual", "pull_request", "test",
     {"artefatos": _com_marca(run=RUN_ATUAL), "rodada": _rodada(id=RUN_ATUAL)}, False,
     "rodada atual"),
    ("erro da API ao listar marcas", "pull_request", "test",
     {"falha_artefatos": True}, False, "erro da API"),
    ("erro da API ao ler a rodada de origem", "pull_request", "test",
     {"artefatos": _com_marca(), "falha_rodada": True}, False, "erro da API"),
    ("resposta da API nula", "pull_request", "test",
     {"artefatos": None, "rodada": _rodada()}, False, "malformada"),
    ("lista de marcas malformada", "pull_request", "test",
     {"artefatos": {"artifacts": "x"}, "rodada": _rodada()}, False, "malformada"),
    ("marca sem workflow_run", "pull_request", "test",
     {"artefatos": {"artifacts": [{"name": f"verde-test-{CHAVE}", "expired": False}]},
          "rodada": _rodada()}, False, "malformada"),
    ("arvore diferente (a API devolveu outra chave)", "pull_request", "test",
     {"artefatos": {"artifacts": [_marca(chave=OUTRA_CHAVE)]}, "rodada": _rodada()}, False,
     "nome diferente"),
    ("camada diferente (pediu test, veio sabotagem)", "pull_request", "test",
     {"artefatos": {"artifacts": [_marca(camada="sabotagem")]}, "rodada": _rodada()}, False,
     "nome diferente"),
    ("workflow_dispatch nunca reusa, mesmo com marca valida", "workflow_dispatch", "test",
     {"artefatos": _com_marca(), "rodada": _rodada()}, False, "workflow_dispatch"),
    ("layer that this event never reuses", "pull_request", "distros",
     {"artefatos": _com_marca(camada="distros"), "rodada": _rodada()}, False,
     "nao e reusada neste evento"),
    ("origin commit has another tree", "pull_request", "test",
     {"artefatos": _com_marca(), "rodada": _rodada(head_sha=SHA_OUTRA_ARVORE)}, False,
     "another tree"),
    ("origin commit is not in the clone", "pull_request", "test",
     {"artefatos": _com_marca(), "rodada": _rodada(head_sha=SHA_FORA_DO_CLONE)}, False,
     "CalledProcessError"),
    ("origin run without head_sha", "pull_request", "test",
     {"artefatos": _com_marca(), "rodada": _rodada(head_sha=None)}, False, "head_sha"),
    ("origin run with malformed head_sha", "pull_request", "test",
     {"artefatos": _com_marca(), "rodada": _rodada(head_sha="HEAD")}, False, "head_sha"),
    ("origin run from another event", "pull_request", "test",
     {"artefatos": _com_marca(), "rodada": _rodada(event="workflow_dispatch")}, False, "came from event"),
    ("origin run with another id", "pull_request", "test",
     {"artefatos": _com_marca(), "rodada": _rodada(id=401)}, False, "another run id"),
    ("reuse from a push run", "push", "test",
     {"artefatos": _com_marca(), "rodada": _rodada(event="push")}, True, "run 400"),
    ("sabotagem mark from a pull request run", "push", "sabotagem",
     {"artefatos": _com_marca(camada="sabotagem"), "rodada": _rodada()}, True, "run 400"),
    ("distros mark from a pull request run", "push", "distros",
     {"artefatos": _com_marca(camada="distros"), "rodada": _rodada()}, False, "came from event"),
    ("distros reuse from a push run", "push", "distros",
     {"artefatos": _com_marca(camada="distros"), "rodada": _rodada(event="push")}, True, "run 400"),
]


@pytest.mark.parametrize(
    "nome, evento, camada, api_kw, acerto, trecho",
    CASOS_DECIDIR,
    ids=[c[0] for c in CASOS_DECIDIR],
)
def test_decidir_camada(nome, evento, camada, api_kw, acerto, trecho):
    ok, texto = cr.decidir_camada(
        camada, CHAVE, evento,
        REF_PR if evento != "push" else REF_TAG if camada == "distros" else REF_MAIN,
        _api(**api_kw), REPO, REPO_ID, RUN_ATUAL,
        chave_de=_chave_de,
    )
    assert ok is acerto, texto
    assert trecho in texto


@pytest.mark.parametrize(
    "evento, ref, esperado",
    [
        ("pull_request", REF_PR, ("test", "sabotagem")),
        ("push", REF_MAIN, ("test", "sabotagem")),
        ("push", REF_TAG, ("test", "distros")),  # a published version always runs the sabotage
        ("schedule", REF_MAIN, ()),
    ],
)
def test_layers_that_an_event_may_reuse(evento, ref, esperado):
    assert cr.camadas_reusaveis(evento, ref) == esperado


def _repo(tmp_path: Path, arquivos: dict[str, str]) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    _commit(repo, arquivos)
    return repo


def _commit(repo: Path, arquivos: dict[str, str]) -> None:
    for caminho, texto in arquivos.items():
        alvo = repo / caminho
        alvo.parent.mkdir(parents=True, exist_ok=True)
        alvo.write_text(texto, encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True)
    subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t",
         "commit", "-qm", "c"],
        check=True,
    )


@pytest.mark.parametrize(
    "arquivo, muda_a_chave",
    [("TODO.md", False), ("docs/TODO.md", True), ("README.md", True)],
)
def test_chave_ignora_so_todo_da_raiz(tmp_path, arquivo, muda_a_chave):
    repo = _repo(tmp_path, {"TODO.md": "a\n", "docs/TODO.md": "a\n", "README.md": "a\n"})
    antes = cr.chave("HEAD", cwd=repo)
    _commit(repo, {arquivo: "b\n"})
    depois = cr.chave("HEAD", cwd=repo)
    assert (antes != depois) is muda_a_chave


@pytest.mark.parametrize("arquivo, reusa", [("TODO.md", True), ("README.md", False)])
def test_reuse_compares_the_real_tree_of_the_origin_commit(tmp_path, arquivo, reusa):
    repo = _repo(tmp_path, {"TODO.md": "a\n", "README.md": "a\n"})
    origem = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, check=True, text=True,
    ).stdout.strip()
    _commit(repo, {arquivo: "b\n"})
    atual = cr.chave("HEAD", cwd=repo)
    api = _api(artefatos=_com_marca(chave=atual), rodada=_rodada(head_sha=origem))
    ok, texto = cr.decidir_camada(
        "test", atual, "pull_request", REF_PR, api, REPO, REPO_ID, RUN_ATUAL,
        chave_de=lambda commit: cr.chave(commit, cwd=repo),
    )
    assert ok is reusa, texto


@pytest.mark.parametrize(
    "fechamento, resultados, esperado",
    [
        (
            "true",
            {"test": "success", "sabotagem": "skipped", "test-distros": "skipped"},
            {"test": True, "sabotagem": False, "distros": False},
        ),
        (
            "false",  # only Linux ran: this is not the full matrix
            {"test": "success", "sabotagem": "success", "test-distros": "skipped"},
            {"test": False, "sabotagem": True, "distros": False},
        ),
        (
            "true",
            {"test": "failure", "sabotagem": "success", "test-distros": "cancelled"},
            {"test": False, "sabotagem": True, "distros": False},
        ),
    ],
)
def test_marcar_so_camada_que_passou_nesta_rodada(fechamento, resultados, esperado):
    needs = {job: {"result": r} for job, r in resultados.items()}
    needs["mudanca"] = {"result": "success", "outputs": {"fechamento": fechamento}}
    assert cr.marcar(needs) == esperado
