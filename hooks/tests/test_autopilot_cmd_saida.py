"""P1 (coordenador AP-6): a nota do banner vai ao modelo (additionalContext) E ao lider (systemMessage).

Visibilidade na tela do lider e medida na prova viva; este teste fixa so o formato do JSON.
"""
from __future__ import annotations

import io
import json

import autopilot_cmd as cmd


def _saida_de_main(monkeypatch, capsys, nota: str) -> dict:
    monkeypatch.setattr(cmd, "_le_entrada", lambda: json.dumps({"prompt": "oi"}))
    monkeypatch.setattr(cmd, "processa", lambda payload: nota)
    assert cmd.main() == 0
    linhas = capsys.readouterr().out.strip().splitlines()
    assert len(linhas) == 1
    return json.loads(linhas[0])


def test_nota_vai_ao_modelo_e_ao_lider(monkeypatch, capsys):
    saida = _saida_de_main(monkeypatch, capsys, "Autopilot ligado")
    especifico = saida["hookSpecificOutput"]
    assert especifico["hookEventName"] == "UserPromptSubmit"
    assert especifico["additionalContext"] == "Autopilot ligado"
    assert saida["systemMessage"] == "Autopilot ligado"


def test_sem_nota_nao_imprime_nada(monkeypatch, capsys):
    monkeypatch.setattr(cmd, "_le_entrada", lambda: json.dumps({"prompt": "oi"}))
    monkeypatch.setattr(cmd, "processa", lambda payload: "")
    assert cmd.main() == 0
    assert capsys.readouterr().out == ""


def test_saida_e_ascii_mesmo_com_acento(monkeypatch, capsys):
    saida_bruta = io.StringIO()
    monkeypatch.setattr(cmd, "_le_entrada", lambda: json.dumps({"prompt": "oi"}))
    monkeypatch.setattr(cmd, "processa", lambda payload: "sessão ativa")
    assert cmd.main() == 0
    bruto = capsys.readouterr().out
    saida_bruta.write(bruto)
    assert bruto.isascii()
    assert json.loads(bruto)["systemMessage"] == "sessão ativa"
