"""Prazo da sonda git do leitor (contrato 2.2, passo 1), com `timeout_git` opcional.

Regras (AP-6, orcamento do hook):
- sem argumento o prazo e 5 s, como antes (comportamento identico);
- com argumento, o prazo e min(5, timeout_git), nunca abaixo de 0,5 s;
- valor <= 0, NaN, bool, texto ou outro nao numero: a sonda nao roda e o resultado e o mesmo de um
  git que estourou o prazo (`unknown`), que e o caminho de falha ja definido pelo contrato.
"""

from __future__ import annotations

import os
import subprocess
import sys

import autopilot_flag as af
import pytest

pytestmark = pytest.mark.skipif(sys.platform not in ("linux", "darwin"), reason=(
    "leitura POSIX: so Linux e macOS (secao 16)"))


@pytest.fixture
def chamadas(monkeypatch):
    """Grava o `timeout` de cada subprocess.run da sonda; devolve uma saida vazia com returncode 1."""
    registro = []

    def falso_run(args, **kwargs):
        registro.append(kwargs.get("timeout"))
        return subprocess.CompletedProcess(args, 1, stdout=b"", stderr=b"")

    monkeypatch.setattr(af.subprocess, "run", falso_run)
    return registro


def test_sem_argumento_o_prazo_e_cinco_segundos(tmp_path, chamadas):
    af.sonda_git(str(tmp_path))
    assert chamadas == [5]


@pytest.mark.parametrize(("pedido", "esperado"), [
    (2, 2.0),
    (2.5, 2.5),
    (5, 5.0),
    (7, 5.0),
    (10**400, 5.0),
    (float("inf"), 5.0),
    (0.5, 0.5),
    (0.2, 0.5),
    (0.0001, 0.5),
])
def test_prazo_e_o_menor_entre_cinco_e_o_pedido_com_piso_de_meio_segundo(
        tmp_path, chamadas, pedido, esperado):
    af.sonda_git(str(tmp_path), timeout_git=pedido)
    assert chamadas == [esperado]


@pytest.mark.parametrize("pedido", [0, 0.0, -1, -0.5, float("nan"), True, False, "2", [2], {"t": 2}])
def test_valor_sem_prazo_valido_nao_roda_a_sonda(tmp_path, chamadas, pedido):
    assert af.sonda_git(str(tmp_path), timeout_git=pedido) == ("unknown", None)
    assert chamadas == []


def test_avaliar_projeto_repassa_o_prazo_a_sonda(tmp_path, chamadas, monkeypatch):
    cfg = tmp_path / "cfg"
    cfg.mkdir()
    af.avaliar_projeto(str(tmp_path), config_dir=str(cfg), timeout_git=2)
    assert chamadas == [2.0]


def test_avaliar_projeto_sem_argumento_mantem_cinco_segundos(tmp_path, chamadas):
    cfg = tmp_path / "cfg"
    cfg.mkdir()
    af.avaliar_projeto(str(tmp_path), config_dir=str(cfg))
    assert chamadas == [5]


def _selecao(sel):
    return (sel.status, sel.candidatos)


def test_veredito_com_prazo_zero_igual_ao_de_git_estourado(tmp_path, monkeypatch):
    cfg = tmp_path / "cfg"
    pasta = cfg / "autonomo"
    pasta.mkdir(parents=True)
    os.chmod(pasta, 0o700)
    (pasta / "x-abcdef12.json").write_text("{}", encoding="utf-8")
    os.chmod(pasta / "x-abcdef12.json", 0o600)

    def estourou(args, **kwargs):
        raise subprocess.TimeoutExpired(args, kwargs.get("timeout"))

    monkeypatch.setattr(af.subprocess, "run", estourou)
    estourado = af.avaliar_projeto(str(tmp_path), config_dir=str(cfg), agora=1797000000)

    monkeypatch.undo()
    sem_sonda = af.avaliar_projeto(str(tmp_path), config_dir=str(cfg), agora=1797000000,
                                   timeout_git=0)
    assert _selecao(sem_sonda) == _selecao(estourado)
    assert sem_sonda.status == "NONE_VALID"


def test_veredito_de_prazo_zero_igual_ao_de_falha_do_git_com_entrada_git(tmp_path, monkeypatch):
    # Caminho de falha existente: o git sai com erro e ha uma entrada .git acima do cwd => unknown.
    (tmp_path / ".git").mkdir()
    cfg = tmp_path / "cfg"
    pasta = cfg / "autonomo"
    pasta.mkdir(parents=True)
    os.chmod(pasta, 0o700)
    (pasta / "x-abcdef12.json").write_text("{}", encoding="utf-8")
    os.chmod(pasta / "x-abcdef12.json", 0o600)

    def falhou(args, **kwargs):
        return subprocess.CompletedProcess(args, 128, stdout=b"", stderr=b"")

    monkeypatch.setattr(af.subprocess, "run", falhou)
    falha = af.avaliar_projeto(str(tmp_path), config_dir=str(cfg), agora=1797000000)
    monkeypatch.undo()
    sem_sonda = af.avaliar_projeto(str(tmp_path), config_dir=str(cfg), agora=1797000000,
                                   timeout_git=-3)
    assert af.sonda_git(str(tmp_path)) == ("unknown", None)
    assert _selecao(sem_sonda) == _selecao(falha)
