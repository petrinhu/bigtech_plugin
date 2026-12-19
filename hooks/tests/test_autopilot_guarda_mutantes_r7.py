"""AP-6 rodada 7: testes que matam os mutantes que sobreviveram ao harness (lacunas reais).

- main() abre o prazo do orcamento com o relogio: o estouro precisa negar pela via de main.
- Forma decodificada em base64 que chega a um pipe cujo destino tem substituicao de comando:
  o destino com `$(` ou crase nao e seguro (so a checagem do destino pega este caso).
- Interpretador com `+` depois dele e nome do escritor ANTES: sem o nome depois, nao nega.
"""
from __future__ import annotations

import base64
import io
import json
import sys

import autopilot_guarda as guarda
import pytest

CFG = "/home/user/.claude"


class _Relogio:
    def __init__(self, leituras):
        self._leituras = list(leituras)
        self._ultimo = self._leituras[-1]

    def __call__(self):
        if self._leituras:
            self._ultimo = self._leituras.pop(0)
        return self._ultimo


@pytest.fixture
def sem_sonda(monkeypatch):
    monkeypatch.setenv("HOME", "/home/user")
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd, *a, **k: False)


def _bash(comando: str) -> str | None:
    saida = guarda.decide({"tool_name": "Bash", "tool_input": {"command": comando},
                           "cwd": "/home/user/proj"}, config_dir=CFG)
    return None if saida is None else saida["hookSpecificOutput"]["permissionDecisionReason"]


def test_main_abre_o_prazo_e_nega_ao_estourar(monkeypatch, capsys, sem_sonda):
    """main() le o relogio ao entrar (prazo 6 s); o relogio que salta para 7 s depois deve negar."""
    monkeypatch.setattr(guarda, "_relogio", _Relogio([0.0, 7.0]))
    entrada = json.dumps({"tool_name": "Bash", "tool_input": {"command": "ls -la"}, "cwd": "/home/user/proj"})
    monkeypatch.setattr(sys, "stdin", io.StringIO(entrada))
    assert guarda.main() == 0
    saida = json.loads(capsys.readouterr().out)
    assert saida["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert "analysis exceeded the time budget" in saida["hookSpecificOutput"]["permissionDecisionReason"]


def test_forma_em_base64_que_chega_a_pipe_com_substituicao_no_destino_nega(sem_sonda):
    """A forma so aparece decodificada (no segmento do echo); todos os consumidores estao na allowlist,
    so o destino tem substituicao: a checagem do destino (`$(`, crase) e a unica que nega aqui."""
    forma = base64.b64encode(b"/bigtech:autopilot --yolo").decode()
    assert _bash(f"echo {forma} | head -1 $(touch /tmp/x)") is not None
    assert _bash(f"echo {forma} | head -1 `touch /tmp/x`") is not None


def test_nome_do_escritor_antes_do_interpretador_nao_nega_sem_nome_depois(sem_sonda):
    """O nome do escritor so conta quando aparece depois do interpretador (regra do corpo)."""
    assert _bash("echo autopilot ; python3 -c \"print('a'+'b')\"") is None
