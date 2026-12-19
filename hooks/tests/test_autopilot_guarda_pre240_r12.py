"""Revisao pre-release 2.4.0, rodada 12 (itens C-1 e B-1 de revisao_pre_release_2_4_0.md).

C-1 (alta): `find` com -delete ou com exec de rm, sobre HOME, raiz, ancestral de HOME ou a configuracao,
    com a bandeira ligada, nega. Caminho dentro de HOME (sem ser HOME) segue livre.
B-1 (media): corpo de heredoc citado (<<'EOF', <<"EOF", <<-'EOF') e texto, nao shell. Apostrofo, aspas
    e crase no corpo nao fazem o comando "nao fechar". Heredoc para shell/interpretador (que executa o
    corpo) e heredoc sem aspas (o corpo expande) seguem analisados como antes.
"""
from __future__ import annotations

import autopilot_guarda as guarda
import pytest

CFG = "/home/user/.claude"
PROJ = "/home/user/proj"


@pytest.fixture
def bandeira_ligada(monkeypatch):
    monkeypatch.setenv("HOME", "/home/user")
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd, *a, **k: True)


def _bash(comando: str, cwd: str = PROJ) -> str | None:
    saida = guarda.decide({"tool_name": "Bash", "tool_input": {"command": comando}, "cwd": cwd},
                          config_dir=CFG)
    return None if saida is None else saida["hookSpecificOutput"]["permissionDecisionReason"]


def _negou(motivo) -> bool:
    return motivo is not None


# ---------------------------------------------------------------------------
# C-1: find destrutivo sobre HOME, raiz, ancestral de HOME ou configuracao
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("comando", [
    "find ~ -delete",
    'find "$HOME" -delete',
    "find ${HOME} -delete",
    "find $HOME -name x -delete",
    "find / -name x -delete",
    "find /home -delete",
    "find /home/user/.claude -delete",
    "find ~ -exec rm -r {} +",
    "find ~ -exec rm -rf {} \\;",
    "find / -execdir rm {} +",
    "find ~ -exec /bin/rm -rf {} +",
    "find -delete",
])
def test_find_destrutivo_sobre_raiz_home_ancestral_ou_configuracao_nega(comando, bandeira_ligada):
    cwd = "/home/user" if comando == "find -delete" else PROJ
    assert _negou(_bash(comando, cwd=cwd)), comando


def test_find_delete_com_ponto_no_home_nega(bandeira_ligada):
    """`find . -delete` com o cwd sendo HOME: o inicio `.` e HOME."""
    assert _negou(_bash("find . -name x -delete", cwd="/home/user"))


@pytest.mark.parametrize("comando", [
    "find ./build -name '*.pyc' -delete",
    "find . -name x -delete",
    "find ~/proj/build -delete",
    "find $HOME/proj/build -delete",
    "find ~/proj -name '*.log' -print",
])
def test_find_destrutivo_dentro_de_home_mas_nao_home_e_livre(comando, bandeira_ligada):
    assert _bash(comando) is None, comando


@pytest.mark.parametrize("comando", [
    'find "$HOME" -delete "',                 # nao fecha (aspas)
    "find $(echo ~) -delete",                 # inicio com substituicao: nao resolve, fail-closed
    "find `echo /` -name x -delete",          # inicio com crase: nao resolve
    "find /h* -delete",                       # inicio com glob: pode ser /home
])
def test_find_destrutivo_com_inicio_nao_resolvivel_nega(comando, bandeira_ligada):
    assert _negou(_bash(comando)), comando


# ---------------------------------------------------------------------------
# B-1: corpo de heredoc citado e texto; shell e interpretador (que executa) seguem analisados
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("comando", [
    "cat > notes.md <<'EOF'\nIt's fine\nEOF",
    "git commit -F - <<'EOF'\nWe don't do Y\nEOF",
    'cat > notes.md <<"EOF"\nIt\'s fine\nEOF',
    "cat > notes.md <<-'EOF'\n\tIt's fine\n\tEOF",
    'cat > notes.md <<\'EOF\'\nsay "hi" to them\nEOF',
    "cat > notes.md <<'EOF'\nrun `ls` now\nEOF",
    "git commit -F - <<'EOF'\nfix: it's done\n\nWe don't do Y\nEOF",
])
def test_corpo_de_heredoc_citado_com_apostrofo_aspas_ou_crase_e_livre(comando, bandeira_ligada):
    assert _bash(comando) is None, comando


@pytest.mark.parametrize("comando", [
    "bash <<'EOF'\necho it's\nEOF",
    "sh <<'EOF'\necho it's\nEOF",
    "zsh <<'EOF'\necho it's\nEOF",
    "python3 - <<'EOF'\nit's\nEOF",
    "cat x | bash <<'EOF'\nit's\nEOF",
])
def test_heredoc_citado_para_shell_ou_interpretador_segue_analisado(comando, bandeira_ligada):
    assert _negou(_bash(comando)), comando


@pytest.mark.parametrize("comando", [
    "ssh host <<'EOF'\nit's\nEOF",
    "xargs sh <<'EOF'\nit's\nEOF",
    "sudo tee x <<'EOF'\nit's\nEOF",
])
def test_heredoc_citado_para_programa_que_executa_segue_analisado(comando, bandeira_ligada):
    """Adversarial: ssh, xargs e sudo executam o que recebem; o corpo nao vira texto."""
    assert _negou(_bash(comando)), comando


@pytest.mark.parametrize("comando", [
    "bash <<'EOF'\necho hola\nEOF",
    "sh <<'EOF'\necho hola\nEOF",
    "zsh <<'EOF'\necho hola\nEOF",
    "python3 - <<'EOF'\nprint('oi')\nEOF",
    "cat x | bash <<'EOF'\nls\nEOF",
])
def test_heredoc_citado_para_shell_ou_interpretador_com_corpo_benigno_e_livre(comando, bandeira_ligada):
    """Gemeo benigno: o mesmo formato com corpo inofensivo nao nega."""
    assert _bash(comando) is None, comando


@pytest.mark.parametrize("comando", [
    "ssh host <<'EOF'\nls\nEOF",
    "xargs sh <<'EOF'\necho hola\nEOF",
])
def test_heredoc_citado_para_programa_que_executa_com_corpo_benigno_e_livre(comando, bandeira_ligada):
    assert _bash(comando) is None, comando


def test_heredoc_sem_aspas_com_apostrofo_segue_negado_como_antes(bandeira_ligada):
    """Controle: heredoc sem aspas expande o corpo; o apostrofo solto continua fazendo o comando nao fechar."""
    assert _negou(_bash("cat > n.md <<EOF\nIt's\nEOF"))


def test_heredoc_citado_sem_fechamento_segue_analisado(bandeira_ligada):
    """Corpo sem linha de fechamento: nao e separado do comando; a analise inteira segue (fail-closed)."""
    assert _negou(_bash("cat > n.md <<'EOF'\nIt's fine"))
