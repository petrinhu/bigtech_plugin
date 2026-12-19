"""Rodada 4 do hook de comando: ordem sem ancora (R3-10) e configuracao ilegivel (R3-12).

- R3-10: prompt em que a forma nao abre a mensagem (`explica o /autopilot --on pra mim`) e silencio:
  sem recusa, sem nota e sem eco do prompt no contexto.
- R3-12: `--on`/`--off` com settings.json ilegivel tem recusa visivel (nada gravado); plugin
  desabilitado continua em silencio.
"""
from __future__ import annotations

import json
import pathlib

import autopilot_cmd as cmd
import autopilot_origem as og
import pytest


@pytest.mark.parametrize("bruto", [
    "explica o /autopilot --on pra mim",
    " /autopilot --on",
    "leia skills/autopilot/references/flag-v2.md",
    "veja o /autopilot quando puder",
])
def test_ordem_sem_ancora_e_silencio_sem_nota_nem_eco(bruto):
    assert og.interpreta(bruto) is None


@pytest.mark.parametrize("bruto", [
    "explica o /autopilot --on pra mim",
    "leia skills/autopilot/references/flag-v2.md",
])
def test_processa_sem_ancora_nao_ecoa_o_prompt(tmp_path, bruto):
    cfg = tmp_path / "cfg"
    cfg.mkdir()
    (cfg / "settings.json").write_text(json.dumps({"enabledPlugins": {"bigtech@x": True}}))
    saida = cmd.processa({"prompt": bruto, "cwd": str(tmp_path)}, config_dir=str(cfg),
                         plugin_root=str(tmp_path), plataforma="linux", agora=1)
    assert saida is None or bruto not in saida
    assert saida is None or "ANCORAGEM" not in saida


def test_on_com_settings_ilegivel_tem_recusa_visivel(tmp_path):
    cfg = tmp_path / "cfg"
    cfg.mkdir()
    (cfg / "settings.json").write_text("{ isto nao fecha")
    saida = cmd.processa({"prompt": "/autopilot --on", "cwd": str(tmp_path)}, config_dir=str(cfg),
                         plugin_root=str(tmp_path), plataforma="linux", agora=1)
    assert saida is not None
    assert "Recusada" in saida and "nada foi gravado" in saida


def test_off_com_settings_ilegivel_tem_recusa_visivel(tmp_path):
    cfg = tmp_path / "cfg"
    cfg.mkdir()
    (cfg / "settings.json").write_text("[1,")
    saida = cmd.processa({"prompt": "/autopilot --off", "cwd": str(tmp_path)}, config_dir=str(cfg),
                         plugin_root=str(tmp_path), plataforma="linux", agora=1)
    assert saida is not None and "nada foi gravado" in saida


def test_plugin_desabilitado_continua_em_silencio(tmp_path):
    cfg = tmp_path / "cfg"
    cfg.mkdir()
    (cfg / "settings.json").write_text(json.dumps({"enabledPlugins": {"bigtech@x": False}}))
    saida = cmd.processa({"prompt": "/autopilot --on", "cwd": str(tmp_path)}, config_dir=str(cfg),
                         plugin_root=str(tmp_path), plataforma="linux", agora=1)
    assert saida is None
    assert pathlib.Path(cfg / "settings.json").exists()
