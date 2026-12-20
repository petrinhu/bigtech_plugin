"""AP-6 rodada 13: regressao do corpo de heredoc citado (r12, B-1).

Corpo citado so sai da analise quando NAO vira programa: (a) a linha nao tem alvo de escrita, ou
(b) o unico alvo tem extensao de dado (md, txt, json, ...) e o nome nao reaparece no resto do comando.
Qualquer outro alvo (sh, py, sem extensao, /dev/stdin, dois alvos) mantem o corpo analisado.
"""
from __future__ import annotations

import statistics
import time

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


# ---------------------------------------------------------------------------
# Sondas de regressao: o corpo vira programa executado depois -> NEGA
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("comando", [
    "cat > $HOME/x.sh <<'EOF'\n" + CORPO_PERIGOSO + "EOF\nsh ~/x.sh",          # (1) HOME na escrita
    "cat > \"x.sh\" <<'EOF'\n" + CORPO_PERIGOSO + "EOF\nsh x.sh",              # (2) alvo entre aspas
    "tee x.sh <<'EOF'\n" + CORPO_PERIGOSO + "EOF\nsh x.sh",                    # (3) tee sem '>'
    "sort -o x.sh <<'EOF'\n" + CORPO_PERIGOSO + "EOF\nsh x.sh",                # (4) sort -o grava
    "sort --output=x.sh <<'EOF'\n" + CORPO_PERIGOSO + "EOF\nsh x.sh",
    "cat > x.sh <<'EOF'\n" + CORPO_PERIGOSO + "EOF\n",                         # um so comando, executa depois
    "cat > x <<'EOF'\n" + CORPO_PERIGOSO + "EOF\n",                            # sem extensao
    "cat > /dev/stdin <<'EOF'\n" + CORPO_PERIGOSO + "EOF\n",                   # alvo nao-arquivo
    "cat > x.py <<'EOF'\n" + CORPO_PERIGOSO + "EOF\n",
    "cat > x.md <<'EOF'\n" + CORPO_PERIGOSO + "EOF\nsh x.md",                  # nome reaparece no comando
    "cat > x.md > y.sh <<'EOF'\n" + CORPO_PERIGOSO + "EOF\n",                  # dois alvos de escrita
    "tee x.md y.sh <<'EOF'\n" + CORPO_PERIGOSO + "EOF\n",
    "sort -ro x.sh <<'EOF'\n" + CORPO_PERIGOSO + "EOF\nsh x.sh",               # -o agrupado
])
def test_corpo_citado_gravado_em_programa_e_analisado(comando, bandeira_ligada):
    assert _bash(comando) is not None, comando


# ---------------------------------------------------------------------------
# Controles: a regra r12 continua livre nos casos de texto
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("comando", [
    "cat > README.md <<'EOF'\nIt's fine\nEOF",
    "cat > \"README.md\" <<'EOF'\nIt's fine\nEOF",
    "cat > notes.txt <<\"EOF\"\nIt's\nEOF",
    "cat > $HOME/notes.md <<'EOF'\nWe don't do Y\nEOF",
    "git commit -F - <<'EOF'\nWe don't do Y\nEOF",
    "git commit -m \"$(cat <<'EOF'\nIt's fine\nEOF\n)\"",
    "cat <<'EOF'\nIt's fine\nEOF",
    "cat > x.md <<'EOF'\n" + CORPO_PERIGOSO + "EOF\n",                         # dado, sem programa depois
])
def test_corpo_citado_de_texto_segue_livre(comando, bandeira_ligada):
    assert _bash(comando) is None, comando


# ---------------------------------------------------------------------------
# Linearidade do exame de alvo de escrita
# ---------------------------------------------------------------------------

TETO_GUARDA_S = 10.0  # so pega travamento; a linearidade e o criterio real


def _tempo_por_chamada(fazer, vezes: int = 1, repeticoes: int = 3) -> float:
    """Mediana de `repeticoes` amostras; cada amostra e a media de `vezes` chamadas (segundos por chamada)."""
    amostras = []
    for _ in range(repeticoes):
        inicio = time.perf_counter()
        for _ in range(vezes):
            fazer()
        amostras.append((time.perf_counter() - inicio) / vezes)
    return statistics.median(amostras)


def _linear(t_n: float, t_2n: float) -> None:
    """Razao so vale acima de 0,05 s (abaixo, ruido de relogio domina): senao so o teto absoluto."""
    if t_n >= 0.05:
        assert t_2n / t_n < 6, (t_n, t_2n)
    else:
        assert t_2n < TETO_GUARDA_S, (t_n, t_2n)


def test_exame_de_alvo_de_escrita_e_linear():
    """Alvo 'a>a>...' nao e dado: o corpo nao sai da analise (entrada volta inteira) em n e 2n."""
    entrada_n = "cat > x.md " + "a>" * 30000 + " <<'EOF'\nx\nEOF"
    entrada_2n = "cat > x.md " + "a>" * 60000 + " <<'EOF'\nx\nEOF"
    assert guarda._sem_corpo_citado(entrada_n) == entrada_n
    assert guarda._sem_corpo_citado(entrada_2n) == entrada_2n
    t_n = _tempo_por_chamada(lambda: guarda._sem_corpo_citado(entrada_n))
    t_2n = _tempo_por_chamada(lambda: guarda._sem_corpo_citado(entrada_2n))
    _linear(t_n, t_2n)
    assert t_2n < TETO_GUARDA_S, t_2n


# ---------------------------------------------------------------------------
# Addendum 2 (item 2): operador de heredoc dentro de aspas ou comentario
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("comando", [
    "cat \"<<'EOF'\"; cat\nrm -rf ~\nEOF",          # operador entre aspas, aspas abertas no operador
    "echo \"<<'EOF'\"; cat\nrm -rf ~\nEOF",
    "cat # <<'EOF'\nrm -rf ~\nEOF",                  # operador em comentario
])
def test_operador_de_heredoc_em_aspas_ou_comentario_segue_analisado(comando, bandeira_ligada):
    assert _bash(comando) is not None, comando


# ---------------------------------------------------------------------------
# Addendum 2 (item 1): alvo protegido nunca sai da analise; settings com a bandeira desligada
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("bandeira", ["bandeira_ligada", "bandeira_desligada"])
def test_heredoc_citado_gravando_settings_com_enabledplugins_nega(bandeira, request):
    request.getfixturevalue(bandeira)
    assert _bash("cat > ~/.claude/settings.json <<'EOF'\n{\"enabledPlugins\": {}}\nEOF") is not None


def test_heredoc_citado_gravando_na_configuracao_nao_sai_da_analise(bandeira_ligada):
    assert _bash("cat > ~/.claude/notes.md <<'EOF'\nrm -rf ~\nEOF") is not None
    assert _bash("tee ~/.claude/x.md <<'EOF'\nrm -rf ~\nEOF") is not None


# ---------------------------------------------------------------------------
# Addendum 2 (item 3): comando longo sem bandeira normaliza antes da varredura
# ---------------------------------------------------------------------------

JUNK_LONGO = "a" * 105000


@pytest.mark.parametrize("comando", [
    'echo a"uto"nomo ' + JUNK_LONGO,
    "echo \\autonomo " + JUNK_LONGO,
    "{ bash; } " + JUNK_LONGO,
    "if true; then bash " + JUNK_LONGO,
], ids=["aspas-no-meio", "barra-escapa", "chaves-com-bash", "if-then-bash"])
def test_comando_longo_com_disfarce_sem_bandeira_nega(comando, bandeira_desligada):
    assert _bash(comando) is not None, comando[:40]


def test_varredura_normalizada_de_1_mb_e_rapida():
    texto_n = "linha de texto comum\n" * 26000      # ~0,5 MB
    texto_2n = "linha de texto comum\n" * 52000     # ~1 MB
    assert guarda._sinal_ou_executor(texto_n) is False
    assert guarda._sinal_ou_executor(texto_2n) is False
    t_n = _tempo_por_chamada(lambda: guarda._sinal_ou_executor(texto_n))
    t_2n = _tempo_por_chamada(lambda: guarda._sinal_ou_executor(texto_2n))
    _linear(t_n, t_2n)
    assert t_2n < TETO_GUARDA_S, t_2n


# ---------------------------------------------------------------------------
# Addendum 1: find com inicio protegido, inversao por lista de leitura
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("comando", [
    "find ~ -exec truncate -s0 {} \\;",
    "find ~ -exec cp {} /tmp/x \\;",
    "find ~ -exec mv {} /tmp/x \\;",
    "find ~ -exec dd if=/dev/zero of={} \\;",
    "find ~ -exec ruby -e 1 {} \\;",
    "find ~ -exec node x.js {} \\;",
    "find ~ -exec php x {} \\;",
    "find ~ -exec awk 1 {} \\;",
    "find ~ -exec setsid sh {} \\;",
    "find ~ -fprint /tmp/x",
    "find ~ -fls /tmp/x",
    "find ~ -ok rm {} \\;",
])
def test_find_protegido_com_acao_fora_da_leitura_nega(comando, bandeira_ligada):
    assert _bash(comando) is not None, comando


def test_corpo_de_substituicao_citada_e_texto_de_commit_segue_livre(bandeira_ligada):
    """"$(cat <<'EOF' e a forma aceita; o corpo vira mensagem de commit (texto, nao e executado)."""
    assert _bash("git commit -m \"$(cat <<'EOF'\nrm -rf ~\nEOF\n)\"") is None


def test_alvo_protegido_por_token_nao_sai_da_analise_mesmo_com_extensao_de_dado(bandeira_ligada):
    assert _bash("cat > /tmp/autopilot_flag.md <<'EOF'\nrm -rf ~\nEOF") is not None


def test_executor_com_chave_sem_ponto_e_virgula_nega_sem_bandeira(bandeira_desligada):
    assert _bash("{ bash " + JUNK_LONGO) is not None


@pytest.mark.parametrize("comando", [
    "find ~ -exec /usr/bin/truncate {} \\;",
    "find ~ -exec /usr/bin/cp {} /tmp/x \\;",
])
def test_find_protegido_com_programa_com_caminho_fora_da_leitura_nega(comando, bandeira_ligada):
    assert _bash(comando) is not None, comando


def test_find_protegido_com_programa_de_leitura_com_caminho_e_livre(bandeira_ligada):
    assert _bash("find ~ -exec /bin/grep x {} \\;") is None


@pytest.mark.parametrize("comando", [
    "find ~ -exec grep -l x {} \\;",
    "find ~ -exec stat {} \\;",
    "find ~ -print",
    "find ./build -exec truncate {} \\;",
])
def test_find_protegido_com_acao_de_leitura_ou_sem_acao_e_livre(comando, bandeira_ligada):
    assert _bash(comando) is None, comando
