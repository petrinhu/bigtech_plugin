"""AP-6 rodada 13b: lacunas de teste achadas pela mutacao independente de r13 (mutacao_r13.md, G-01 a G-18).

Cada teste passa no codigo atual e falha no mutante indicado no comentario. Nenhum teste aqui altera regra:
todos foram verificados contra a guarda da rodada 14 (git por subcomando, PATH, <>, $", allowlist do find).
"""
from __future__ import annotations

import autopilot_guarda as guarda
import pytest

CFG = "/home/user/.claude"
PROJ = "/home/user/proj"
CORPO_PERIGOSO = "rm -rf /home/user\n"
JANELA = 2 * guarda.JANELA_FOLHA  # 65536: teto do comando longo
JUNK = "a" * (JANELA + 5000)  # acima do teto


@pytest.fixture
def ligada(monkeypatch):
    monkeypatch.setenv("HOME", "/home/user")
    # Windows: expanduser("~") le USERPROFILE, nao HOME (mesmo padrao de test_tab_pendencias_estado_privado)
    monkeypatch.setenv("USERPROFILE", "/home/user")
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd, *a, **k: True)


@pytest.fixture
def desligada(monkeypatch):
    monkeypatch.setenv("HOME", "/home/user")
    # Windows: expanduser("~") le USERPROFILE, nao HOME (mesmo padrao de test_tab_pendencias_estado_privado)
    monkeypatch.setenv("USERPROFILE", "/home/user")
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd, *a, **k: False)


def _bash(comando: str) -> str | None:
    saida = guarda.decide({"tool_name": "Bash", "tool_input": {"command": comando}, "cwd": PROJ},
                          config_dir=CFG)
    return None if saida is None else saida["hookSpecificOutput"]["permissionDecisionReason"]


# ---- G-01: -fprint0 e -fprintf escrevem arquivo com inicio protegido (M03) -------------------------

@pytest.mark.parametrize("comando", ["find /home/user -fprint0 x.txt", "find /home/user -fprintf x.txt %p"])
def test_g01_find_protegido_com_fprint_variantes_nega(comando, ligada):
    # Mata M03: -fprint so exato (sem -fprint0 e -fprintf) deixava escrever arquivo com inicio protegido.
    assert _bash(comando) is not None, comando


# ---- G-02: -okdir executa com confirmacao sem regra (M05) -----------------------------------------

def test_g02_find_protegido_com_okdir_nega(ligada):
    # Mata M05: -okdir fora de FIND_EXEC na varredura.
    assert _bash("find /home/user -okdir rm {} \\;") is not None


# ---- G-03: chave expande para raiz no inicio do find (M26) ----------------------------------------

def test_g03_find_com_chave_que_expande_para_raiz_nega(ligada):
    # Mata M26: a chave { saiu da lista de glob do inicio protegido.
    assert _bash("find {/,x} -delete") is not None


# ---- G-04: append >> conta como alvo de escrita (M30) ---------------------------------------------

def test_g04_heredoc_com_append_para_programa_analisa_o_corpo(ligada):
    # Mata M30: >> nao contava como alvo, o corpo saia da analise.
    assert _bash("cat >> x.sh <<'EOF'\n" + CORPO_PERIGOSO + "EOF") is not None


# ---- G-05: alvo de --output depois do operador e antes do fim da lista (M35) ---------------------

def test_g05_sort_com_output_depois_do_operador_analisa_o_corpo(ligada):
    # Mata M35: alvo de --output no fim da lista era ignorado.
    assert _bash("sort <<'EOF' --output x.sh\n" + CORPO_PERIGOSO + "EOF") is not None


# ---- G-06: nome settings sem extensao de dado, e settings.local (M44, M50, M51) ------------------

@pytest.mark.parametrize("comando", [
    "cat > settings.md <<'EOF'\n" + CORPO_PERIGOSO + "EOF",          # M50: nome settings* sem checagem
    "cat > settings.local.md <<'EOF'\n" + CORPO_PERIGOSO + "EOF",    # M51: prefixo settings.json so
    "cat > settings.md <<'EOF'\n" + CORPO_PERIGOSO + "EOF\nsh settings.md",
])
def test_g06_alvo_settings_com_extensao_de_dado_nao_sai_da_analise(comando, ligada):
    # Mata M44 (checagem de alvo protegido removida), M50 e M51 (regra de nome settings).
    assert _bash(comando) is not None, comando


# ---- G-07: -exec sem programa conta como acao (M07) ----------------------------------------------

def test_g07_find_protegido_com_exec_sem_programa_nega(ligada):
    # Mata M07: -exec sem programa passava a ser livre.
    assert _bash("find /home/user -exec") is not None


# ---- G-08 (controle): teto e > e nao >= (M74) ----------------------------------------------------

def test_g08_comando_exatamente_no_teto_segue_livre_sem_bandeira(desligada):
    # Mata M74: fronteira trocada por >=. Com 65536 caracteres o comando nao e longo.
    comando = "bash -c 'echo ok'"
    assert _bash(comando + " " * (JANELA - len(comando))) is None


# ---- G-09: $'...' no executor, acima do teto, sem bandeira (M76) ---------------------------------

def test_g09_executor_com_cifrao_simples_longo_sem_bandeira_nega(desligada):
    # Mata M76: normalizacao sem remover $'.
    assert _bash("$'bash' -c 'x' " + JUNK) is not None


# ---- G-10: source fora da lista de executores (M84) ----------------------------------------------

def test_g10_source_longo_sem_bandeira_nega(desligada):
    # Mata M84: source removido da lista de executores.
    assert _bash("source /home/user/x.sh " + JUNK) is not None


# ---- G-11: token bigtech isolado no caminho (M86) ------------------------------------------------

def test_g11_caminho_do_plugin_bigtech_longo_sem_bandeira_nega(desligada):
    # Mata M86: sinal sem o token bigtech isolado.
    assert _bash("cat /home/user/.claude/plugins/bigtech/x " + JUNK) is not None


# ---- G-12: token settings.local.json (M87) -------------------------------------------------------

def test_g12_settings_local_json_longo_sem_bandeira_nega(desligada):
    # Mata M87: sinal sem settings.local.json.
    assert _bash("cat /home/user/.claude/settings.local.json " + JUNK) is not None


# ---- G-13: token /autopilot (M88) ----------------------------------------------------------------

def test_g13_caminho_autopilot_longo_sem_bandeira_nega(desligada):
    # Mata M88: sinal sem /autopilot.
    assert _bash("cat /home/user/autopilot " + JUNK) is not None


# ---- G-14: barra de escape dentro do sinal protegido (M75) ---------------------------------------

def test_g14_sinal_com_barra_de_escape_longo_sem_bandeira_nega(desligada):
    # Mata M75: normalizacao sem remover a barra de escape.
    assert _bash("cat /home/user/a\\utonomo/x " + JUNK) is not None


# ---- G-15: corpo citado com linha de executor, comando longo, sem bandeira (M70, M72) ------------
# ADAPTADO A R12/R14: o corpo de consumidor simples (cat sem alvo) e texto e sai antes do teto. Por isso o
# relatorio, escrito sobre o r13 de origem, nao se sustenta sem cauda longa. A versao adaptada: com cauda
# longa o comando fica acima do teto depois do corte, e a varredura sem bandeira tem de olhar o texto
# ORIGINAL (onde esta a linha `sh`) para negar.

def test_g15_corpo_citado_com_executor_e_cauda_longa_sem_bandeira_nega(desligada):
    # Mata M72 (varredura sobre o texto sem corpo citado): sem o corpo, a cauda nao tem executor.
    comando = "cat <<'EOF'\nsh\n" + "linha de texto comum\n" * 5000 + "EOF\necho " + JUNK
    assert _bash(comando) is not None


def test_g15_corpo_citado_com_executor_sem_cauda_longa_segue_texto(desligada):
    # Controle: sem cauda longa, o corpo de consumidor simples e texto e segue livre sem bandeira.
    assert _bash("cat <<'EOF'\nsh\n" + "linha de texto comum\n" * 5000 + "EOF\n") is None


# ---- G-16 (controle): membros da lista de leitura do find (M12, M16, M17, M18) -------------------

@pytest.mark.parametrize("comando", [
    "find /home/user -exec cat {} \\;",
    "find /home/user -exec echo {} \\;",
    "find /home/user -exec readlink {} \\;",
    "find /home/user -exec true {} \\;",
])
def test_g16_find_protegido_com_leitura_da_lista_segue_livre(comando, ligada):
    # Mata M12, M16, M17 e M18: cada programa da lista de leitura, retirado, passa a negar.
    assert _bash(comando) is None, comando


# ---- G-17 (controle): -o no fim, aspas no alvo, extensao maiuscula (M38, M40, M41) --------------

@pytest.mark.parametrize("comando", [
    "sort -o notes.md <<'EOF'\nIt's fine\nEOF",                # M38: -o no fim da lista
    "cat > 'README.md' <<'EOF'\nIt's fine\nEOF",              # M40: aspas simples no alvo
    "cat > NOTES.MD <<'EOF'\nIt's fine\nEOF",                 # M41: extensao sem casefold
])
def test_g17_alvo_de_dado_com_forma_variada_segue_livre(comando, ligada):
    assert _bash(comando) is None, comando


# ---- G-18 (controle): vizinho de configuracao e # no meio da palavra (M54, M61) -------------------

@pytest.mark.parametrize("comando", [
    "cat > /home/user/.claude-x/notas.md <<'EOF'\nIt's fine\nEOF",  # M54: prefixo sem separador
    "cat > x#y.md <<'EOF'\nIt's fine\nEOF",                         # M61: # no meio nao e comentario
])
def test_g18_vizinho_de_configuracao_e_hash_no_meio_seguem_livres(comando, ligada):
    assert _bash(comando) is None, comando
