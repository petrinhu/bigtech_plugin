"""AP-6 rodada 14, sondas da mutacao independente de r14 (docs/autopilot/mutacao_r14.md).

Cada teste fixa a decisao da r14 e afirma o MOTIVO da negacao (nao so que houve negacao). O comentario
de cada teste diz qual mutante ele mata. Dois casos (PATH+=, U-07 sobre dado) eram defeitos do original,
agora corrigidos.
"""
from __future__ import annotations

import autopilot_guarda as guarda
import pytest

CFG = "/home/user/.claude"
PROJ = "/home/user/proj"
CORPO_PERIGOSO = "rm -rf /home/user\n"
MOTIVO_RM = "rm recursivo de raiz"
MOTIVO_PATH = guarda.MOTIVO_PATH_NOME_FIND
MOTIVO_FIND = guarda.MOTIVO_FIND_DESTRUTIVO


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


# G-R14-01 (mata N04, N05, N06): merge, stash e revert com -m sao mensagem; o corpo sai da analise.
@pytest.mark.parametrize("comando", [
    "git merge -m x <<'EOF'\n" + CORPO_PERIGOSO + "EOF",
    "git stash push -m x <<'EOF'\n" + CORPO_PERIGOSO + "EOF",
    "git revert -m x <<'EOF'\n" + CORPO_PERIGOSO + "EOF",
])
def test_merge_stash_revert_com_mensagem_por_m_tem_corpo_livre(comando, bandeira_ligada):
    assert _bash(comando) is None, comando


# G-R14-02 (mata N07): apply nao e subcomando de mensagem; -F - nao o torna consumidor de texto.
def test_git_apply_com_f_traco_analisa_o_corpo_e_nega_o_rm(bandeira_ligada):
    assert MOTIVO_RM in _bash("git apply -F - <<'EOF'\n" + CORPO_PERIGOSO + "EOF")


# G-R14-03 (mata N09): -F com arquivo (nao stdin) nao torna o corpo texto; o corpo segue analisado.
def test_git_commit_com_f_arquivo_analisa_o_corpo_e_nega_o_rm(bandeira_ligada):
    assert MOTIVO_RM in _bash("git commit -F msg.txt <<'EOF'\n" + CORPO_PERIGOSO + "EOF")


# G-R14-04 (mata N14, N18): --file sem = nao e stdin; o corpo segue analisado.
def test_git_commit_com_file_separado_analisa_o_corpo_e_nega_o_rm(bandeira_ligada):
    assert MOTIVO_RM in _bash("git commit --file - <<'EOF'\n" + CORPO_PERIGOSO + "EOF")


# G-R14-05 (mata N18): --file=arquivo nao e stdin; o corpo segue analisado.
def test_git_commit_com_file_igual_arquivo_analisa_o_corpo_e_nega_o_rm(bandeira_ligada):
    assert MOTIVO_RM in _bash("git commit --file=msg.txt <<'EOF'\n" + CORPO_PERIGOSO + "EOF")


# G-R14-06 (mata N13, controle): --message=texto e mensagem por -m longo; o corpo e texto e segue livre.
def test_git_commit_com_message_igual_tem_corpo_de_mensagem_livre(bandeira_ligada):
    assert _bash("git commit --message=x <<'EOF'\n" + CORPO_PERIGOSO + "EOF") is None


# G-R14-07 (mata N20, N21, N25): export PATH+=, env de variavel que nao e PATH, function sem parenteses.
@pytest.mark.parametrize("comando", [
    "export PATH+=:/tmp/q; find ~ -exec cat {} +",
    "env LD_PRELOAD=/var/tmp/x.so find ~ -exec cat {} +",
    "function cat { bash; }; find ~ -exec cat {} +",
])
def test_find_protegido_com_export_env_ou_function_nega_por_nome_redefinido(comando, bandeira_ligada):
    assert MOTIVO_PATH in _bash(comando), comando


# G-R14-08 (mata N27, controle): MYPATH= nao e a variavel PATH; o find livre segue livre.
def test_variavel_que_termina_em_path_nao_conta_como_path_alterado(bandeira_ligada):
    assert _bash("MYPATH=/x find ~ -exec cat {} +") is None


# G-R14-09 (mata N29, N30, N31): -okdir, -execdir e \find com PATH alterado negam pelo motivo de PATH.
@pytest.mark.parametrize("comando", [
    "PATH=/tmp/q find ~ -okdir cat {} \\;",
    "PATH=/tmp/q find ~ -execdir cat {} \\;",
    "PATH=/tmp/q \\find ~ -exec cat {} +",
])
def test_find_com_path_alterado_e_acao_exec_protegida_nega_pelo_motivo_de_path(comando, bandeira_ligada):
    assert MOTIVO_PATH in _bash(comando), comando


# G-R14-10 (mata N49, N50, controle): /usr/sbin e /sbin sao diretorios de programa do sistema.
@pytest.mark.parametrize("comando", [
    "find ~ -exec /usr/sbin/cat {} +",
    "find ~ -exec /sbin/cat {} +",
])
def test_find_protegido_com_programa_de_sbin_e_livre(comando, bandeira_ligada):
    assert _bash(comando) is None, comando


# G-R14-11 (mata N54): diretorio por prefixo nao libera /usr/binx; so o diretorio exato.
def test_find_protegido_com_programa_em_diretorio_de_prefixo_parecido_nega_pelo_motivo_do_find(bandeira_ligada):
    assert MOTIVO_FIND in _bash("find ~ -exec /usr/binx/cat {} +")


# G-R14-12 (mata N56, N59, controle): nome com maiuscula e barra de escape do programa seguem leitura.
@pytest.mark.parametrize("comando", [
    "find ~ -exec Cat {} +",
    "find ~ -exec \\cat {} +",
])
def test_find_protegido_com_cat_em_maiuscula_ou_escapado_e_livre(comando, bandeira_ligada):
    assert _bash(comando) is None, comando


# G-R14-13 (mata N42, controle): alvo de dado colado ao operador; o `<` nao entra no nome do alvo.
def test_alvo_de_dado_colado_ao_operador_segue_livre(bandeira_ligada):
    assert _bash("cat >notas.md<<'EOF'\nIt's fine\nEOF") is None


# DEFEITO CORRIGIDO na r14b (vermelho no original): PATH+= sem export nao casava a regra de PATH.
def test_path_com_mais_igual_sem_export_nega_pelo_motivo_de_path(bandeira_ligada):
    assert MOTIVO_PATH in _bash("PATH+=:/tmp/q find ~ -exec cat {} +")


# Variantes de atribuicao de PATH pela mesma regra: declare, typeset, local, readonly, unset.
@pytest.mark.parametrize("comando", [
    "declare -x PATH=/tmp/q:$PATH; find ~ -exec cat {} +",
    "typeset PATH+=:/tmp/q; find ~ -exec cat {} +",
    "local PATH=/tmp/q; find ~ -exec cat {} +",
    "readonly PATH; find ~ -exec cat {} +",
    "unset PATH; find ~ -exec cat {} +",
    "export -n PATH; find ~ -exec cat {} +",
])
def test_find_protegido_com_path_em_declaracao_de_variavel_nega_pelo_motivo_de_path(comando, bandeira_ligada):
    assert MOTIVO_PATH in _bash(comando), comando


# DEFEITO CORRIGIDO na r14b (N61, N67): U-07 nao pode negar corpo de gravacao em arquivo de dado.
def test_gravar_em_arquivo_de_dado_com_corpo_citando_settings_segue_livre(bandeira_desligada):
    assert _bash("cat > notas.md <<'EOF'\nsee ~/.claude/settings.json enabledPlugins\nEOF") is None


# REGRESSAO DE DESEMPENHO (release blocker r7): a checagem de PATH/env/function era quadratica em palavra
# longa (regex com varredura a partir de cada posicao: 31 s em 65 KB). Razao t(2n)/t(n) de uma funcao
# linear fica perto de 2; quadratica daria perto de 4. Minimo de 3 repeticoes para reduzir ruido.
def _tempo_minimo(comando: str, repeticoes: int = 3) -> float:
    """Mediana de `repeticoes` medicoes (o nome e legado)."""
    import statistics
    import time
    amostras = []
    for _ in range(repeticoes):
        inicio = time.perf_counter()
        guarda._altera_path_ou_nome(comando)
        amostras.append(time.perf_counter() - inicio)
    return statistics.median(amostras)


@pytest.mark.parametrize("forma", ["unset_repetido", "funcao_longa", "alnum_longo", "flag_r_longa"])
def test_checagem_de_path_e_linear_em_palavra_de_60_kib(forma):
    n = 60 * 1024
    formas = {
        "unset_repetido": "unset" * (n // 5),
        "funcao_longa": "a" * n + " ()",
        "alnum_longo": "a" * n,
        "flag_r_longa": "rm -" + "r" * n,
    }
    comando = formas[forma]
    t_n = _tempo_minimo(comando)
    t_2n = _tempo_minimo(comando + comando)
    if t_n >= 0.05:  # abaixo de 0,05 s o ruido de relogio domina: so o teto absoluto
        assert t_2n / t_n < 4.0, (forma, t_n, t_2n)
    else:
        assert t_2n < 10.0, (forma, t_n, t_2n)
