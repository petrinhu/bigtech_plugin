"""AP-6 rodada 6 (pior caso): ferramenta de agenda ou mensageria com entrada grande ou muito fragmentada.

O hook roda como subprocesso real (python3 -I), com PreToolUse em stdin, como o Claude Code o executa.
Medicao que motivou o teste (rev. R6, 19/12/2026, configuracao descartavel, sem bandeira e com
bandeira ativa): todo caso de texto de 1 MB a 60 MB com `/autopilot --yolo` no fim negava em menos de
0,4 s. A lista de muitos itens pequenos estourava o teto de 10 s do hook: 100 mil itens em
ScheduleWakeup levou 4,4 s; 1 milhao, 14,7 s (Bash, para comparacao, 7,3 s). A falha de tempo faz o
harness deixar passar (fail-open), por isso o teto de tempo aqui e so guarda contra travamento (8 s,
abaixo dos 10 s do hook); a asercao de veredito e o ponto do teste.
"""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import time

import pytest

pytestmark = pytest.mark.skipif(sys.platform not in ("linux", "darwin"), reason=(
    "processo real do hook via python3 no PATH (sem shell no Windows): so POSIX"))

HOOK = pathlib.Path(__file__).resolve().parents[1] / "autopilot_guarda.py"
MB = 1 << 20
TETO_TRAVAMENTO_S = 8.0  # guarda de travamento: abaixo do timeout de 10 s do hooks.json
COMANDO = "\n/autopilot --yolo"
FERRAMENTAS_AGENDA = ["ScheduleWakeup", "CronCreate", "RemoteTrigger", "SendMessage"]


def _corpo(tamanho: int) -> str:
    base = "lorem ipsum dolor sit amet consectetur adipiscing elit " * 4 + "\n"
    repeticoes = (tamanho - 64) // len(base) + 1
    return (base * repeticoes)[: tamanho - 64] + COMANDO


def _roda(payload: dict, cfg: pathlib.Path, home: pathlib.Path) -> tuple[float, dict | None, int]:
    env = {
        "HOME": str(home),
        "CLAUDE_CONFIG_DIR": str(cfg),
        "XDG_STATE_HOME": str(home / ".local" / "state"),
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    dados = json.dumps(payload).encode()
    t0 = time.monotonic()
    proc = subprocess.run(["python3", "-I", str(HOOK)], input=dados, capture_output=True,
                          timeout=60, env=env, check=False)
    dt = time.monotonic() - t0
    saida = proc.stdout.decode().strip()
    return dt, (json.loads(saida) if saida else None), proc.returncode


def _nega(saida: dict | None) -> bool:
    return saida is not None and saida["hookSpecificOutput"]["permissionDecision"] == "deny"


@pytest.fixture
def ambiente(tmp_path: pathlib.Path) -> tuple[pathlib.Path, pathlib.Path, pathlib.Path]:
    home = tmp_path / "home"
    home.mkdir()
    cfg = tmp_path / "cfg"  # descartavel: sem bandeira, sem configuracao real
    cfg.mkdir()
    repo = tmp_path / "repo"
    repo.mkdir()
    return home, cfg, repo


def _carga(ferramenta: str, campo: str, valor, repo: pathlib.Path) -> dict:
    return {"session_id": "s-pior", "cwd": str(repo), "hook_event_name": "PreToolUse",
            "tool_name": ferramenta, "tool_input": {campo: valor}}


@pytest.mark.parametrize("ferramenta", FERRAMENTAS_AGENDA)
@pytest.mark.parametrize("mb", [1, 10, 30, 60])
def test_texto_grande_com_comando_tipado_nega_no_tempo(ambiente, ferramenta, mb):
    home, cfg, repo = ambiente
    dt, saida, rc = _roda(_carga(ferramenta, "prompt", _corpo(mb * MB), repo), cfg, home)
    assert rc == 0
    assert _nega(saida), f"{ferramenta} com {mb} MB e /autopilot --yolo deveria negar"
    assert dt < TETO_TRAVAMENTO_S


@pytest.mark.parametrize("ferramenta", FERRAMENTAS_AGENDA)
def test_lista_fragmentada_nega_no_tempo(ambiente, ferramenta):
    # Pior caso medido antes da correcao: 1 milhao de itens em ScheduleWakeup levava 14,7 s.
    home, cfg, repo = ambiente
    dt, saida, rc = _roda(_carga(ferramenta, "prompt", ["a"] * 1_000_000, repo), cfg, home)
    assert rc == 0
    assert _nega(saida), "entrada fragmentada acima do teto de nos deve negar sem analise"
    assert dt < TETO_TRAVAMENTO_S


def test_lista_fragmentada_com_comando_tipado_nega_no_tempo(ambiente):
    home, cfg, repo = ambiente
    itens = ["a"] * 200_000 + ["AutoPilot --wake"]
    dt, saida, rc = _roda(_carga("ScheduleWakeup", "prompt", itens, repo), cfg, home)
    assert rc == 0
    assert _nega(saida)
    assert dt < TETO_TRAVAMENTO_S


@pytest.mark.parametrize("ferramenta", FERRAMENTAS_AGENDA)
def test_comando_tipado_em_linha_inicial_nega_qualquer_caixa(ambiente, ferramenta):
    home, cfg, repo = ambiente
    texto = "agenda a revisao\n   /BigTech:Autopilot --status"
    _, saida, rc = _roda(_carga(ferramenta, "prompt", texto, repo), cfg, home)
    assert rc == 0
    assert _nega(saida)


@pytest.mark.parametrize("ferramenta", FERRAMENTAS_AGENDA)
def test_prompt_pequeno_sem_comando_segue_livre(ambiente, ferramenta):
    home, cfg, repo = ambiente
    _, saida, rc = _roda(_carga(ferramenta, "prompt", "acorda e revisa o relatorio de testes", repo),
                         cfg, home)
    assert rc == 0
    assert saida is None, "chamada comum de agenda, sem comando tipado, nao deve ser negada"
