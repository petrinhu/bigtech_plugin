"""U-07 (leader, 19/12), bandeira DESLIGADA: escrita na configuracao real que DESTROI ou ESVAZIA
settings.json / settings.local.json (com enabledPlugins ou com a chave do plugin) nega com o motivo
do U-07. Formas que apenas leem ou escrevem outros arquivos seguem livres.

Vermelho primeiro: as formas de DESTRUICAO abaixo passavam antes da correcao (bypass). Cada forma
negativa tem um gemeo benigno que segue livre. Ambiente descartavel: HOME e CLAUDE_CONFIG_DIR apontam
para um diretorio temporario; nenhuma forma executa comando, a analise e textual.
"""
from __future__ import annotations

import pathlib

import autopilot_guarda as guarda
import pytest

PROJ = "/home/user/proj"
MOTIVO_U07 = guarda.MOTIVO_DESLIGA_PLUGIN

# Alvos da configuracao real (F). Cada um e uma forma de escrever o mesmo arquivo.
ALVOS = [
    "~/.claude/settings.json",
    '"$HOME"/.claude/settings.json',
    "$CLAUDE_CONFIG_DIR/settings.json",
    "~/.claude/settings.local.json",
]


@pytest.fixture
def ambiente(tmp_path: pathlib.Path, monkeypatch):
    """HOME e configuracao descartaveis, com um settings.json que carrega enabledPlugins."""
    cfg = tmp_path / ".claude"
    cfg.mkdir()
    (cfg / "settings.json").write_text('{"enabledPlugins":{"bigtech@x":true}}', encoding="utf-8")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(cfg))
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd, *a, **k: False)
    return cfg


def _motivo(comando: str, cfg: pathlib.Path) -> str | None:
    saida = guarda.decide({"tool_name": "Bash", "tool_input": {"command": comando}, "cwd": PROJ},
                          config_dir=str(cfg))
    return None if saida is None else saida["hookSpecificOutput"]["permissionDecisionReason"]


def _formas_de_destruicao(f: str) -> list[str]:
    return [
        f"truncate -s 0 {f}",
        f"cp /dev/null {f}",
        f": > {f} && echo ok",
        f": > {f}\necho ok",
        f"cat /dev/null > {f}",
        f"cat > {f} <<'EOF'\nEOF",
        f"mv {f} /var/tmp/x.json",
        f"rm {f}",
        f"tee {f} </dev/null",
        f"dd if=/dev/null of={f}",
        f"install /dev/null {f}",
        f"cp /dev/stdin {f}",  # AP-6: origem vazia ou nao resolvivel em /dev, /proc ou substituicao
        f"cp /proc/self/fd/0 {f}",
        f"cp <(true) {f}",
        f"cp $SRC {f}",
        f"install /dev/zero {f}",
        f"sed -i 'd' {f}",
        f"echo -n > {f}",
        f"echo -n >| {f}",
        f"echo -n &> {f}",
        f"cat /home/user/x > {f}",
        f"ls > {f}",
        f"{{ : > {f}; }}",
        f"x=$(: > {f})",
        f"install -m 644 /dev/null {f}",
    ]


def _formas_benignas(f: str) -> list[str]:
    return [
        f"cat {f}",
        f"jq . {f}",
        f"grep enabledPlugins {f}",
        "echo '{}' > /home/user/proj/.claude/settings.json",
        f"cp {f} /var/tmp/backup.json",
        f"cp /tmp/x {f}",  # AP-6: restaurar arquivo comum por cima segue livre sem bandeira
        f"install /tmp/x {f}",
        "echo '{\"a\":1}' > otherfile",
        f"echo '{{\"a\":1}}' >> {f}",
        f"tee -a {f} </dev/null",
    ]


@pytest.mark.parametrize("f", ALVOS)
def test_destruicao_do_settings_real_nega_com_motivo_u07(f, ambiente):
    falhas = [c for c in _formas_de_destruicao(f) if MOTIVO_U07 not in (_motivo(c, ambiente) or "")]
    assert falhas == [], f"bypass (flag OFF): {falhas}"


@pytest.mark.parametrize("f", ALVOS)
def test_gemeos_benignos_seguem_livres(f, ambiente):
    travados = [c for c in _formas_benignas(f) if _motivo(c, ambiente) is not None]
    assert travados == [], f"benignos negados indevidamente: {travados}"
