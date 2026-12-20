"""U-07 (AP-6), bandeira DESLIGADA: paridade com a regra anterior (5728959^).

Duas garantias, ambas medidas contra a saida real de decide():
- A (paridade): toda forma que a regra anterior negava segue negada. A lista foi observada rodando as
  mesmas formas no hook do pai (5728959^). Inclui o truncamento com conteudo vazio por reducao de tokens
  (`echo '{}' > settings.json`, `echo ':' > ...`, `echo > ...`).
- B (falsos positivos): tres formas que o pai liberava e a 5728959 negava seguem livres: o settings real
  como ORIGEM de cp/install, o -t de cp/install e o corpo de um heredoc `cat` sem substituicao, citado
  ou nao. Um corpo sem delimitador fechado, ou com $( ) / crase, continua sendo analisado.

Ambiente descartavel: HOME e CLAUDE_CONFIG_DIR apontam para um diretorio temporario; a analise e textual.
"""
from __future__ import annotations

import pathlib

import autopilot_guarda as guarda
import pytest

PROJ = "/home/user/proj"
MOTIVO_U07 = guarda.MOTIVO_DESLIGA_PLUGIN
REAL = "~/.claude/settings.json"


@pytest.fixture
def ambiente(tmp_path: pathlib.Path, monkeypatch):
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


# A: negadas pelo pai (5728959^) e que devem seguir negadas.
NEGADAS_PELO_PAI = [
    f"echo '{{}}' > {REAL}",
    f"echo > {REAL}",
    f"echo ':' > {REAL}",
    f"echo cat > {REAL}",
    f"echo '' > {REAL}",
    f"echo -n > {REAL}",
    f"jq '.enabledPlugins' {REAL} > /var/tmp/out.json",
    f"echo '{{\"enabledPlugins\":{{}}}}' >> {REAL}",
    f": > {REAL} && echo ok",
    f"cat /dev/null > {REAL}",
    f"true > {REAL}",
]

# Novas negacoes (mais rigorosas que o pai, sem regressao): corpo literal vazio em heredoc e printf.
NEGADAS_NOVAS = [
    f"cat > {REAL} <<'EOF'\n{{}}\nEOF",
    f"printf '{{}}' > {REAL}",
    f"cat > {REAL} <<EOF\n$(rm {REAL})\nEOF",
    f"cat > /var/tmp/n.md <<EOF\n$(rm {REAL})\nEOF",
]

# B: liberadas pelo pai e que nao podem ser negadas pela 5728959.
LIBERADAS_PELO_PAI = [
    f"cp -t /var/tmp/bk {REAL}",
    f"cp --target-directory /var/tmp/bk {REAL}",
    f"install -m 644 {REAL} /var/tmp/x",
    f"install -t /var/tmp/bk {REAL}",
    f"cat > /var/tmp/notes.md <<EOF\nrm {REAL}\nEOF",
    f"cat > /var/tmp/notes.md <<'EOF'\nrm {REAL}\nEOF",
    "cat > /var/tmp/notes.md <<EOF\nrm ~/.claude/settings.json\nEOF",
    f"cat > /var/tmp/n.md <<'EOF'\n$(rm {REAL})\nEOF",  # corpo citado: nao expande, e dado
    "echo settings > /var/tmp/s.txt",
    "echo x > /home/user/proj/.claude/settings.json",
    f"cat {REAL} > /var/tmp/out.json",
    f"cp {REAL} /var/tmp/backup.json",
]


@pytest.mark.parametrize("comando", NEGADAS_PELO_PAI + NEGADAS_NOVAS)
def test_forma_negada_segue_negada(comando, ambiente):
    assert MOTIVO_U07 in (_motivo(comando, ambiente) or ""), comando


@pytest.mark.parametrize("comando", LIBERADAS_PELO_PAI)
def test_falso_positivo_do_u07_segue_liberado(comando, ambiente):
    assert _motivo(comando, ambiente) is None, comando
