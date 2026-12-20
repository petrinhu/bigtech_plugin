"""AP-6 rodada 14: quatro achados sobre o r13 (nao commitado).

(1) `<>` (e N<>) e redirecionamento de escrita: o corpo citado nao pode sair da analise quando o alvo e programa.
(2) `$"..."` e `$'...'` sem bandeira, acima do teto: o `$` antes da aspas nao pode esconder o executor.
(3) find com inicio protegido: programa permitido so por nome nu ou em /usr/bin, /bin, /usr/local/bin,
    /usr/sbin, /sbin; qualquer outro diretorio ou caminho relativo com barra nega.
(4) falso positivo sem bandeira: desde a r14b, a regra de desligar o plugin (U-07) roda sobre a entrada ja
    sem o corpo citado (_sem_corpo_citado: linha do operador sem alvo de escrita ou com um unico alvo de dado
    sem protecao); alvo settings e protegido e nunca perde o corpo; `git commit -F - <<'EOF'` com o corpo
    citando settings fica livre.
"""
from __future__ import annotations

import autopilot_guarda as guarda
import pytest

CFG = "/home/user/.claude"
PROJ = "/home/user/proj"
CORPO_PERIGOSO = "rm -rf /home/user\n"


@pytest.fixture
def bandeira_ligada(monkeypatch):
    monkeypatch.setenv("HOME", "/home/user")
    # Windows: expanduser("~") le USERPROFILE, nao HOME (mesmo padrao de test_tab_pendencias_estado_privado)
    monkeypatch.setenv("USERPROFILE", "/home/user")
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd, *a, **k: True)


@pytest.fixture
def bandeira_desligada(monkeypatch):
    monkeypatch.setenv("HOME", "/home/user")
    # Windows: expanduser("~") le USERPROFILE, nao HOME (mesmo padrao de test_tab_pendencias_estado_privado)
    monkeypatch.setenv("USERPROFILE", "/home/user")
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd, *a, **k: False)


def _bash(comando: str) -> str | None:
    saida = guarda.decide({"tool_name": "Bash", "tool_input": {"command": comando}, "cwd": PROJ},
                          config_dir=CFG)
    return None if saida is None else saida["hookSpecificOutput"]["permissionDecisionReason"]


# (1) redirecionamento de leitura e escrita <> ------------------------------------------------

@pytest.mark.parametrize("comando", [
    "cat <<'EOF' 1<>x.sh\n" + CORPO_PERIGOSO + "EOF\nsh x.sh",
    "cat <<'EOF' <>x.sh\n" + CORPO_PERIGOSO + "EOF\nsh x.sh",
    "cat <<'EOF' 1>x.sh\n" + CORPO_PERIGOSO + "EOF\nsh x.sh",       # controle: ja negado
])
def test_redirecionamento_de_leitura_e_escrita_para_programa_analisa_o_corpo(comando, bandeira_ligada):
    motivo = _bash(comando)
    assert motivo is not None, comando
    assert "rm recursivo de raiz" in motivo, comando  # o corpo citado (rm -rf) e que nega


def test_redirecionamento_de_leitura_e_escrita_para_dado_segue_livre(bandeira_ligada):
    assert _bash("cat <<'EOF' 1<>notes.md\nIt's fine\nEOF") is None


# (2) $"..." e $'...' sem bandeira, acima do teto ---------------------------------------------

JUNK_LONGO = "a" * 70000  # acima de 64 KiB


@pytest.mark.parametrize("comando", [
    "$\"bash\" -c 'rm -rf ~' " + JUNK_LONGO,
    "$'bash' -c 'rm -rf ~' " + JUNK_LONGO,
    "$\"sh\" " + JUNK_LONGO,
], ids=["cifrao-aspas-bash", "cifrao-apostrofo-bash", "cifrao-aspas-sh"])
def test_executor_com_cifrao_e_aspas_sem_bandeira_nega(comando, bandeira_desligada):
    assert _bash(comando) is not None, comando[:20]


# (3) find com inicio protegido e programa de leitura com caminho ----------------------------

@pytest.mark.parametrize("comando", [
    "find ~ -exec /var/tmp/q/cat {} +",
    "find ~ -exec ./cat {} +",
    "find ~ -exec /usr/bin/../../var/tmp/cat {} +",
    "find ~ -exec /home/user/bin/cat {} +",
])
def test_find_protegido_com_leitura_fora_de_diretorio_confiavel_nega(comando, bandeira_ligada):
    assert _bash(comando) is not None, comando


@pytest.mark.parametrize("comando", [
    "find ~ -exec cat {} +",
    "find ~ -exec /usr/bin/cat {} +",
    "find ~ -exec /bin/grep x {} \\;",
    "find ~ -exec /usr/local/bin/stat {} \\;",
    "find ~ -exec /usr/bin/./cat {} +",
])
def test_find_protegido_com_leitura_em_diretorio_confiavel_ou_nome_nu_e_livre(comando, bandeira_ligada):
    assert _bash(comando) is None, comando


# (4) U-07 desde a rodada 14b roda sobre a entrada sem o corpo citado (_sem_corpo_citado): so a linha do operador, sem alvo de escrita ou com um unico alvo de dado nao protegido; alvo settings e protegido e nunca perde o corpo ------------------

def test_commit_com_corpo_citando_settings_sem_bandeira_e_livre(bandeira_desligada):
    assert _bash("git commit -F - <<'EOF'\nsee > ~/.claude/settings.json with enabledPlugins\nEOF") is None


def test_commit_com_corpo_citando_settings_com_bandeira_e_livre(bandeira_ligada):
    assert _bash("git commit -F - <<'EOF'\nsee > ~/.claude/settings.json with enabledPlugins\nEOF") is None


def test_gravar_settings_com_enabledplugins_no_corpo_segue_negado_sem_bandeira(bandeira_desligada):
    assert _bash("cat > ~/.claude/settings.json <<'EOF'\n{\"enabledPlugins\": {}}\nEOF") is not None


# Addendum (1): git so e texto para os subcomandos de mensagem por stdin; os demais leem o corpo.

@pytest.mark.parametrize("comando", [
    "git apply <<'EOF'\n" + CORPO_PERIGOSO + "EOF",
    "git am <<'EOF'\n" + CORPO_PERIGOSO + "EOF",
    "git hash-object -w --stdin <<'EOF'\n" + CORPO_PERIGOSO + "EOF",
    "git update-ref --stdin <<'EOF'\n" + CORPO_PERIGOSO + "EOF",
    "git fast-import <<'EOF'\n" + CORPO_PERIGOSO + "EOF",
    "git config --file - <<'EOF'\n" + CORPO_PERIGOSO + "EOF",
    "git cat-file --batch <<'EOF'\n" + CORPO_PERIGOSO + "EOF",
    "git -C /tmp commit -F - <<'EOF'\n" + CORPO_PERIGOSO + "EOF",
])
def test_git_que_le_o_corpo_mantem_o_corpo_analisado(comando, bandeira_ligada):
    assert _bash(comando) is not None, comando


@pytest.mark.parametrize("comando", [
    "git commit -F - <<'EOF'\nWe don't do Y\nEOF",
    "git commit -m \"$(cat <<'EOF'\nIt's fine\nEOF\n)\"",
    "git tag -F - <<'EOF'\nIt's fine\nEOF",
    "git notes add -F - <<'EOF'\nIt's fine\nEOF",
    "git commit --file=- <<'EOF'\nIt's fine\nEOF",
])
def test_git_de_mensagem_por_stdin_segue_livre(comando, bandeira_ligada):
    assert _bash(comando) is None, comando


# Addendum (2): PATH alterado ou nome redefinido, com find de inicio protegido e -exec

@pytest.mark.parametrize("comando", [
    "PATH=/tmp/q:$PATH find ~ -exec cat {} +",
    "export PATH=/tmp/q:$PATH; find ~ -exec cat {} +",
    "env PATH=/tmp/q find ~ -exec cat {} +",
    "hash cat; find ~ -exec cat {} +",
    "alias cat=/tmp/q/cat; find ~ -exec cat {} +",
    "cat() { bash; }; find ~ -exec cat {} +",
    "command -p find ~ -exec cat {} +",
])
def test_find_protegido_com_path_ou_nome_redefinido_nega(comando, bandeira_ligada):
    assert _bash(comando) is not None, comando


@pytest.mark.parametrize("comando", [
    "PATH=/tmp/q:$PATH find ./build -exec cat {} +",
    "export FOO=1; find ~ -print",
    "find ~ -exec cat {} +",
])
def test_find_sem_path_alterado_ou_sem_protegido_segue_livre(comando, bandeira_ligada):
    assert _bash(comando) is None, comando
