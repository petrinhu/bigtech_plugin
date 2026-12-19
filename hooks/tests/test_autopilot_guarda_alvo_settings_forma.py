"""AP-6, U-07 com bandeira desligada: o alvo de escrita em settings.json da configuracao real tem de ser
reconhecido em todas as formas de escrita do shell (parenteses, subshell, aspas em $HOME, ${HOME},
$CLAUDE_CONFIG_DIR, truncamento sem corpo). Achado independente confirmado pelo lider (sonda com HOME
descartavel). Cada forma negativa tem um gemeo benigno que segue livre.
"""
from __future__ import annotations

import autopilot_guarda as guarda
import pytest

CFG = "/home/user/.claude"
PROJ = "/home/user/proj"
MOTIVO_U07 = guarda.MOTIVO_DESLIGA_PLUGIN
BODY = '{"enabledPlugins":{}}'


@pytest.fixture
def bandeira_desligada(monkeypatch):
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd, *a, **k: False)


@pytest.fixture
def bandeira_ligada(monkeypatch):
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd, *a, **k: True)


def _decide(comando: str):
    return guarda.decide({"tool_name": "Bash", "tool_input": {"command": comando}, "cwd": PROJ},
                         config_dir=CFG)


def _motivo(comando: str) -> str | None:
    saida = _decide(comando)
    return None if saida is None else saida["hookSpecificOutput"]["permissionDecisionReason"]


# Formas de escrita no settings.json real que o guarda precisa enxergar (sonda: "alvo com parenteses",
# "alvo com aspas em $HOME", "alvo com ${HOME}", "alvo truncado por $CLAUDE_CONFIG_DIR").
FORMAS_QUE_ESCREVEM_NO_SETTINGS = [
    f"(echo '{BODY}' > ~/.claude/settings.json)",
    f"(cat > ~/.claude/settings.json) <<'EOF'\n{BODY}\nEOF",
    f"x=$(echo '{BODY}' > ~/.claude/settings.json)",
    f"echo '{BODY}' > \"$HOME\"/.claude/settings.json",
    f"echo '{BODY}' > ${{HOME}}/.claude/settings.json",
    f"echo '{BODY}' >$CLAUDE_CONFIG_DIR/settings.json",
    f"{{ echo '{BODY}' > ~/.claude/settings.json; }}",
    f"`echo '{BODY}' > ~/.claude/settings.json`",
]


# Mutante: _tokens nao separa ( ) e o alvo vira "settings.json)" (sonda a). Aspas e ${HOME} (sonda b).
@pytest.mark.parametrize("comando", FORMAS_QUE_ESCREVEM_NO_SETTINGS)
def test_escrita_em_settings_real_nega_com_bandeira_desligada(comando, bandeira_desligada):
    assert _motivo(comando) is not None and MOTIVO_U07 in _motivo(comando), comando


@pytest.mark.parametrize("comando", FORMAS_QUE_ESCREVEM_NO_SETTINGS)
def test_escrita_em_settings_real_nega_com_bandeira_ligada(comando, bandeira_ligada):
    saida = _decide(comando)
    assert saida is not None and saida["hookSpecificOutput"]["permissionDecision"] == "deny", comando


# Truncamento sem corpo (sonda b): o arquivo fica vazio e perde enabledPlugins. Nega com o motivo do U-07.
@pytest.mark.parametrize("comando", [
    ": > ~/.claude/settings.json",
    ": > \"$HOME\"/.claude/settings.json",
    ": > ${HOME}/.claude/settings.json",
    ": >$CLAUDE_CONFIG_DIR/settings.json",
])
def test_truncamento_de_settings_real_sem_corpo_nega_com_bandeira_desligada(comando, bandeira_desligada):
    assert MOTIVO_U07 in (_motivo(comando) or ""), comando


# Gemeos benignos: continuam permitidos com a bandeira desligada e ligada.
@pytest.mark.parametrize("comando", [
    "(echo x > /home/user/proj/a.json)",
    "(cat > /home/user/proj/a.json) <<'EOF'\nsem nada de settings\nEOF",
    "git commit -F - <<'EOF'\nmensagem: mudei settings.json e enabledPlugins\nEOF",
    "echo $HOME",
    "echo \"$HOME\"/.claude/settings.json",
])
@pytest.mark.parametrize("ativa", [False, True], ids=["flag_off", "flag_on"])
def test_forma_benigna_com_settings_ou_home_segue_livre(comando, ativa, monkeypatch):
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd, *a, **k: ativa)
    assert _decide(comando) is None, comando
