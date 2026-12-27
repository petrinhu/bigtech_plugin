"""Testes da conferencia do job final: job pulado so e aceito quando a camada foi reusada."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import ci_final

BASE = {"mudanca": "success", "privacidade": "success", "secrets-scan": "success"}


def _needs(**resultados):
    needs = {job: {"result": "success"} for job in BASE}
    needs.update({job: {"result": r} for job, r in resultados.items()})
    return needs


MAIN = "refs/heads/main"
TAG = "refs/tags/v1.0.0"


@pytest.mark.parametrize(
    "nome, evento, ref, resultados, reusados, aprovado",
    [
        ("PR pula test reusado", "pull_request", "refs/pull/7/merge",
         {"test": "skipped"}, {"test"}, True),
        ("PR pula test sem reuso", "pull_request", "refs/pull/7/merge",
         {"test": "skipped"}, set(), False),
        ("main pula test reusado e roda sabotagem", "push", MAIN,
         {"test": "skipped", "sabotagem": "success"}, {"test"}, True),
        ("main pula sabotagem sem reuso", "push", MAIN,
         {"test": "success", "sabotagem": "skipped"}, set(), False),
        ("main pula sabotagem reusada", "push", MAIN,
         {"test": "success", "sabotagem": "skipped"}, {"sabotagem"}, True),
        ("tag pula distros reusado", "push", TAG,
         {"test": "skipped", "sabotagem": "skipped", "test-distros": "skipped"},
         {"test", "sabotagem", "distros"}, True),
        ("camada reusada mas o job falhou", "push", MAIN,
         {"test": "success", "sabotagem": "failure"}, {"sabotagem"}, False),
    ],
)
def test_pulo_so_com_reuso(nome, evento, ref, resultados, reusados, aprovado):
    motivos = ci_final.conferir(_needs(**resultados), "completo", evento, ref, reusados)
    assert (motivos == []) is aprovado, motivos
