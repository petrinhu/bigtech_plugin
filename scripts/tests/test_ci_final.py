"""Testes da conferencia do job final: job pulado so e aceito por decisao escrita ou por reuso."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import ci_final

MAIN = "refs/heads/main"
TAG = "refs/tags/v1.0.0"
PR = "refs/pull/7/merge"
PEQUENA = {"modo": "completo", "fechamento": "false", "sabotagem": "false", "cve": "false"}
CHEIA = {"modo": "completo", "fechamento": "true", "sabotagem": "true", "cve": "true"}
DIARIA = {**PEQUENA, "modo": "cve", "cve": "true"}


def _needs(saidas, **resultados):
    todos = {"mudanca": "success", "privacidade": "success", "secrets-scan": "success", **resultados}
    needs = {job.replace("_", "-"): {"result": r, "outputs": {}} for job, r in todos.items()}
    needs["mudanca"]["outputs"] = saidas
    return needs


@pytest.mark.parametrize("evento, ref, saidas, resultados, aprovado", [
    ("pull_request", PR, {**PEQUENA, "reuso_test": "true"}, {"test": "skipped"}, True),
    ("pull_request", PR, PEQUENA, {"test": "skipped"}, False),
    ("push", MAIN, {**CHEIA, "reuso_test": "true"},
     {"test": "skipped", "sabotagem": "success", "cve": "success"}, True),
    ("push", MAIN, CHEIA, {"test": "success", "sabotagem": "skipped", "cve": "success"}, False),
    ("push", MAIN, {**CHEIA, "reuso_sabotagem": "true"},
     {"test": "success", "sabotagem": "skipped", "cve": "success"}, True),
    ("push", MAIN, {**CHEIA, "sabotagem": "false"},
     {"test": "success", "sabotagem": "skipped", "cve": "success"}, True),
    ("push", MAIN, {**CHEIA, "reuso_sabotagem": "true"},
     {"test": "success", "sabotagem": "failure", "cve": "success"}, False),
    ("push", TAG, {**CHEIA, "reuso_test": "true", "reuso_distros": "true"},
     {"test": "skipped", "sabotagem": "success", "test_distros": "skipped", "cve": "success"}, True),
    ("push", TAG, {**CHEIA, "reuso_sabotagem": "true"},
     {"test": "success", "sabotagem": "skipped", "test_distros": "success", "cve": "success"}, False),
    ("push", TAG, {**CHEIA, "sabotagem": "false"},
     {"test": "success", "sabotagem": "skipped", "test_distros": "success", "cve": "success"}, False),
    ("push", MAIN, {**CHEIA, "reuso_cve": "true"},
     {"test": "success", "sabotagem": "success", "cve": "skipped"}, False),
    ("push", MAIN, {**CHEIA, "fechamento": "false"},
     {"test": "success", "sabotagem": "success", "cve": "success"}, False),
    ("schedule", MAIN, DIARIA, {"test": "skipped", "cve": "success"}, True),
    ("schedule", MAIN, DIARIA, {"test": "skipped", "cve": "skipped"}, False),
    ("push", MAIN, {**DIARIA, "fechamento": "true"}, {"test": "skipped", "cve": "success"}, False),
], ids=[
    "PR reuses test", "PR skips test without reuse", "main reuses test, runs sabotage",
    "main skips sabotage without reuse", "main reuses sabotage", "main, guard untouched",
    "reused layer whose job failed", "tag reuses test and distros", "tag never reuses sabotage",
    "tag always expects sabotage", "cve is never reused", "main has to close", "daily run",
    "daily run without the cve check", "only the daily run may skip the tests"])
def test_a_skipped_job_needs_a_written_reason(evento, ref, saidas, resultados, aprovado):
    motivos = ci_final.conferir(_needs(saidas, **resultados), evento, ref)
    assert (motivos == []) is aprovado, motivos


@pytest.mark.parametrize("perdida", ["modo", "fechamento", "sabotagem", "cve"])
def test_a_lost_decision_never_passes(perdida):
    """Every job is green: what fails is only the decision that nobody wrote."""
    saidas = {n: v for n, v in CHEIA.items() if n != perdida}
    needs = _needs(saidas, test="success", md="success", sabotagem="success", cve="success")
    assert ci_final.conferir(needs, "pull_request", PR) != []
