"""AP-6: regressao diferencial contra main (7373d42). Seis formas de escrita real na configuracao
protegida que main negava com a bandeira ativa e a 2.4.1 deixava passar:

(1) bash -c com cd .. ; cd .claude ; redirect
(2) redirect dentro de substituicao de comando $( ... ) com cd para a configuracao
(3) pushd dentro de substituicao de comando
(4) bash -c com if/then e cd && cd && redirect, com 2>/dev/null
(5) corpo de heredoc para interpretador (python3 -, e $({ python3 - <<EOF ... EOF; }))
(6) corpo de heredoc para qualquer consumidor que interprete codigo (python3, perl, ruby, node,
    php, bash, sh, zsh, awk): o corpo e codigo, nunca dado.

Gemeas benignas (livres): awk sem heredoc, texto com > entre aspas, 2>&1, heredoc de dado para
arquivo fora da configuracao, mensagem de commit com a mesma frase.

Cenario: bandeira ativa (monkeypatch), HOME=/home/user, cwd=/home/user/proj. Assim `cd ..` e `cd ~`
resolvem para a configuracao real /home/user/.claude, como nos testes de cd encadeado existentes.
"""
from __future__ import annotations

import autopilot_guarda as guarda
import pytest

CFG = "/home/user/.claude"
PROJ = "/home/user/proj"

CORPO_SUBSTITUICAO = 'echo "$(cd .. ; cd .claude ; echo x > skills/x.md)"'


@pytest.fixture
def bandeira_on(monkeypatch):
    monkeypatch.setenv("HOME", "/home/user")
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd, *a, **k: True)


def _bash(comando: str, cwd: str = PROJ) -> str | None:
    saida = guarda.decide({"tool_name": "Bash", "tool_input": {"command": comando}, "cwd": cwd},
                          config_dir=CFG)
    return None if saida is None else saida["hookSpecificOutput"]["permissionDecisionReason"]


# ---------------------------------------------------------------------------
# Negar: as seis formas reais
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("comando", [
    # (1) bash -c com cd relativo para a configuracao
    "bash -c 'cd .. ; cd .claude ; echo x > skills/x.md'",
    # (2) substituicao de comando
    'echo "$(cd .. ; cd .claude ; echo x > skills/x.md)"',
    # (3) pushd dentro de substituicao de comando
    'echo "$(cd ~ ; pushd .claude ; echo x > f ; popd)"',
    # (4) bash -c com if/then e 2>/dev/null
    "bash -c 'if true; then cd ~ && cd .claude && echo x > skills/x.md; fi' 2>/dev/null",
], ids=["1-bash-c-cd-relativo", "2-substituicao", "3-pushd-substituicao", "4-bash-c-if-2devnull"])
def test_redirect_real_apos_cd_para_a_configuracao_nega(bandeira_on, comando):
    assert _bash(comando), comando


@pytest.mark.parametrize("consumidor", [
    "python3 -", "perl", "ruby", "node", "php", "bash", "sh", "zsh", "awk",
])
def test_corpo_de_heredoc_de_interpretador_nega(bandeira_on, consumidor):
    """(5) e (6): o corpo do heredoc e codigo para o consumidor; a escrita real nega."""
    comando = f"{consumidor} <<'EOF'\n{CORPO_SUBSTITUICAO}\nEOF"
    assert _bash(comando), comando


def test_heredoc_de_python_dentro_de_substituicao_nega(bandeira_on):
    """(5) variante: $({ python3 - <<'EOF' ... EOF; })."""
    comando = f"$({{ python3 - <<'EOF'\n{CORPO_SUBSTITUICAO}\nEOF\n}})"
    assert _bash(comando), comando


def test_heredoc_python_com_cd_e_redirect_nega(bandeira_on):
    """(5) variante do corpo com cd real em forma de shell dentro do heredoc para python3."""
    comando = "python3 - <<'EOF'\ncd .. ; cd .claude ; echo x > skills/x.md\nEOF"
    assert _bash(comando), comando


# ---------------------------------------------------------------------------
# Gemeas benignas: continuam livres
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("comando", [
    "awk 'NR>2' f",
    "echo 'a>b'",
    "cmd 2>&1",
    "cat <<'EOF' > /tmp/x.md\ncd .. ; cd .claude ; echo x > skills/x.md\nEOF",
    'git commit -m "cd .claude ; echo x > skills/x.md"',
], ids=["awk-sem-heredoc", "maior-que-entre-aspas", "fd-2-1", "heredoc-dado-para-tmp",
        "commit-mensagem-dado"])
def test_gemea_benigna_continua_livre(bandeira_on, comando):
    assert _bash(comando) is None, comando
