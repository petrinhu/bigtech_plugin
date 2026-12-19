"""AP-6 rodada 12, segunda leva: correcoes da revisao automatica sobre C-1 e B-1, e limite de tamanho
do comando Bash com a bandeira desligada (pedido do coordenador).

B-1: o corpo de heredoc citado so sai da analise quando TODA a linha e consumidor de texto
     (cat, tee, git, mail, gh, grep, wc) e nao ha segundo operador << nem o arquivo alvo volta no comando.
C-1: find destrutivo tambem com caminho entre /usr/bin, command, env, \\, -L, --, -ok, exec de shell/wrapper,
     e $HOMEX (nao e HOME).
Limite: com a bandeira desligada, comando acima de 2 * JANELA_FOLHA so nega se houver sinal protegido.
"""
from __future__ import annotations

import time

import autopilot_guarda as guarda
import pytest

CFG = "/home/user/.claude"
PROJ = "/home/user/proj"


@pytest.fixture
def bandeira_ligada(monkeypatch):
    monkeypatch.setenv("HOME", "/home/user")
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd, *a, **k: True)


@pytest.fixture
def bandeira_desligada(monkeypatch):
    monkeypatch.setenv("HOME", "/home/user")
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd, *a, **k: False)


def _bash(comando: str, cwd: str = PROJ) -> str | None:
    saida = guarda.decide({"tool_name": "Bash", "tool_input": {"command": comando}, "cwd": cwd},
                          config_dir=CFG)
    return None if saida is None else saida["hookSpecificOutput"]["permissionDecisionReason"]


# ---------------------------------------------------------------------------
# B-1: heredoc citado so e texto quando a linha inteira e consumidor de texto
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("comando", [
    "cat <<<'X'\nfind ~ -delete\nX",                       # here-string: corpo e comando real
    'echo "<<\'X\'"\nfind ~ -delete\nX',                    # operador dentro de aspas
    "# <<'X'\nfind ~ -delete\nX",                          # operador em comentario
    "cat <<EOF <<'X'\n$(find ~ -delete)\nEOF\nX",          # dois operadores na linha
    "cat <<'EOF' | bash\nfind ~ -delete\nEOF",             # executor depois do operador
    "cat <<'EOF' | sh -s\nrm -rf ~\nEOF",
    "cat <<'EOF' | python3\nrm -rf ~\nEOF",
    "cat <<'EOF' | xargs sh\nrm -rf ~\nEOF",
    "tee x.sh <<'EOF'; bash x.sh\nrm -rf ~\nEOF",          # mesma linha executa o arquivo
    "cat <<'EOF' > run.sh && sh run.sh\nrm -rf ~\nEOF",    # arquivo executado na mesma linha
    "cat > run.sh <<'EOF'\nrm -rf ~\nEOF\nsh run.sh",      # arquivo volta depois no comando
    ". /dev/stdin <<'EOF'\nrm -rf ~\nEOF",
    "source /dev/stdin <<'EOF'\nfind ~ -delete\nEOF",
    "eval \"$(cat <<'EOF'\nrm -rf ~\nEOF\n)\"",
    "echo x <<'EOF'\nrm -rf ~\nEOF",                        # echo nao esta na lista de consumidores
])
def test_heredoc_citado_com_executor_ou_truque_de_linha_segue_analisado(comando, bandeira_ligada):
    assert _bash(comando) is not None, comando


@pytest.mark.parametrize("comando", [
    "cat > notes.md <<'EOF'\nIt's fine\nEOF",
    "git commit -F - <<'EOF'\nWe don't do Y\nEOF",
    'cat > notes.md <<"EOF"\nIt\'s fine\nEOF',
    "cat > notes.md <<-'EOF'\n\tIt's fine\n\tEOF",
    "cat > notes.md <<'EOF'\nrun `ls` and \"quote\"\nEOF",
    "cat > notes.md <<'EOF'\nrm -rf ~\nEOF",               # corpo e texto: nao executa
])
def test_heredoc_citado_em_consumidor_de_texto_e_livre(comando, bandeira_ligada):
    assert _bash(comando) is None, comando


def test_heredoc_citado_sem_fechamento_segue_analisado(bandeira_ligada):
    assert _bash("cat > n.md <<'EOF'\nIt's fine") is not None


# ---------------------------------------------------------------------------
# C-1: lacunas do find
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("comando,cwd", [
    ("/usr/bin/find $(echo ~) -delete", PROJ),
    ("/usr/bin/find ~ -delete", PROJ),
    ("env find ~ -delete", PROJ),
    ("\\find ~ -delete", PROJ),
    ("find -L ~ -delete", PROJ),
    ("find -- ~ -delete", PROJ),
    ("find ~ -ok rm {} \\;", PROJ),
    ("find ~ -exec sh -c 'rm -rf \"$0\"' {} \\;", PROJ),
    ("find -exec sh -c 'rm -rf \"$0\"' {} \\;", "/home/user"),
    ("find ~ -exec env rm -rf {} +", PROJ),
    ("find ~ -exec xargs rm -rf {} +", PROJ),
    ("HOMEX=/; find $HOMEX -delete", PROJ),
])
def test_find_destrutivo_com_lacuna_de_forma_nega(comando, cwd, bandeira_ligada):
    assert _bash(comando, cwd=cwd) is not None, comando


@pytest.mark.parametrize("comando", [
    "find . -exec sh -c 'rm $0' {} \\;",
    "find ./build -name x -ok rm {} \\;",
    "find ~/proj/build -delete",
])
def test_find_com_exec_fora_de_home_e_livre(comando, bandeira_ligada):
    assert _bash(comando) is None, comando


# ---------------------------------------------------------------------------
# Limite de tamanho com a bandeira desligada (pedido do coordenador)
# ---------------------------------------------------------------------------

CORPO_BENIGNO = "linha de texto comum\n" * 5000  # ~105 KB, acima do teto de 64 KiB da analise


def test_comando_longo_benigno_com_bandeira_desligada_e_livre(bandeira_desligada):
    assert _bash("cat > /tmp/x.md <<'EOF'\n" + CORPO_BENIGNO + "EOF\n") is None


def test_comando_longo_nomeando_pasta_da_bandeira_com_bandeira_desligada_nega(bandeira_desligada):
    """Corpo SEM aspas expande: nao sai da analise, e o sinal protegido no texto restante nega."""
    assert _bash("cat > /tmp/x.md <<EOF\n" + CORPO_BENIGNO + "autonomo\nEOF\n") is not None


def test_comando_longo_benigno_com_bandeira_ligada_e_livre_pelo_corpo_citado(bandeira_ligada):
    assert _bash("cat > /tmp/x.md <<'EOF'\n" + CORPO_BENIGNO + "EOF\n") is None


def test_comando_longo_sem_heredoc_com_bandeira_ligada_nega(bandeira_ligada):
    assert _bash("echo " + "a" * 105000) is not None


def test_comando_longo_sem_heredoc_com_bandeira_desligada_e_livre(bandeira_desligada):
    assert _bash("echo " + "a" * 105000) is None


@pytest.mark.parametrize("bandeira", ["bandeira_ligada", "bandeira_desligada"])
def test_heredoc_citado_de_105_kb_piped_to_bash_nega_com_e_sem_bandeira(bandeira, request):
    request.getfixturevalue(bandeira)
    assert _bash("cat <<'EOF' | bash\n" + CORPO_BENIGNO + "EOF\n") is not None


@pytest.mark.parametrize("bandeira", ["bandeira_ligada", "bandeira_desligada"])
def test_heredoc_citado_de_105_kb_a_cat_e_livre_com_e_sem_bandeira(bandeira, request):
    request.getfixturevalue(bandeira)
    assert _bash("cat > /tmp/x.md <<'EOF'\n" + CORPO_BENIGNO + "EOF\n") is None


def test_comando_longo_com_executor_sem_bandeira_nega(bandeira_desligada):
    assert _bash("eval \"$x\" " + "a" * 105000) is not None


def test_comando_longo_sem_heredoc_nem_sinal_com_bandeira_desligada_nao_tem_executor_e_livre(bandeira_desligada):
    assert _bash("echo " + "linha de texto comum " * 5000 + " ; echo fim") is None


def _tempo_por_chamada(fazer, vezes: int = 1, repeticoes: int = 3) -> float:
    """Menor de `repeticoes` amostras; cada amostra e a media de `vezes` chamadas (segundos por chamada)."""
    melhor = float("inf")
    for _ in range(repeticoes):
        inicio = time.perf_counter()
        for _ in range(vezes):
            fazer()
        melhor = min(melhor, (time.perf_counter() - inicio) / vezes)
    return melhor


def test_sinal_protegido_varredura_de_1_mb_e_rapida():
    texto_n = "linha de texto comum\n" * 52000        # ~1 MB
    texto_2n = "linha de texto comum\n" * 104000       # ~2 MB
    assert guarda._sinal_protegido(texto_n) is False
    assert guarda._sinal_protegido(texto_n + "autopilot_flag") is True
    t_n = _tempo_por_chamada(lambda: guarda._sinal_protegido(texto_n))
    t_2n = _tempo_por_chamada(lambda: guarda._sinal_protegido(texto_2n))
    assert t_2n / t_n < 6, (t_n, t_2n)
    assert t_n < 1.0, t_n  # 2x o limite original de 0,5 s (duas chamadas de ~1 MB)


def test_comando_de_1_mb_com_bandeira_desligada_decide_no_orcamento(bandeira_desligada):
    corpo_n = "linha de texto comum\n" * 26000       # ~0,5 MB
    corpo_2n = "linha de texto comum\n" * 52000      # ~1 MB
    comando_n = "cat > /tmp/x.md <<'EOF'\n" + corpo_n + "EOF\n"
    comando_2n = "cat > /tmp/x.md <<'EOF'\n" + corpo_2n + "EOF\n"
    assert _bash(comando_n) is None
    assert _bash(comando_2n) is None
    t_n = _tempo_por_chamada(lambda: _bash(comando_n))
    t_2n = _tempo_por_chamada(lambda: _bash(comando_2n))
    assert t_2n / t_n < 6, (t_n, t_2n)
    assert t_2n < 10.0, t_2n  # 2x o limite original de 5 s (~1 MB)


# ---------------------------------------------------------------------------
# Tempo linear: entradas no limite da analise de segmentos e do corpo de heredoc
# ---------------------------------------------------------------------------

FORMAS_FIND = {
    "ponto_e_virgula": lambda n: ";" + "x=;" * n + " ",
    "quebra_de_linha": lambda n: "\nx= " * n,
    "find_com_atribuicoes": lambda n: "find " + "x=; " * n,
}


@pytest.mark.parametrize("forma", sorted(FORMAS_FIND))
def test_busca_de_find_com_substituicao_e_linear(forma):
    """Sem substituicao de comando na entrada: o veredito e False em n e 2n; o tempo cresce linear."""
    construtor = FORMAS_FIND[forma]
    entrada_n, entrada_2n = construtor(12000), construtor(24000)
    assert guarda._find_com_substituicao(entrada_n) is False
    assert guarda._find_com_substituicao(entrada_2n) is False
    t_n = _tempo_por_chamada(lambda: guarda._find_com_substituicao(entrada_n), vezes=10)
    t_2n = _tempo_por_chamada(lambda: guarda._find_com_substituicao(entrada_2n), vezes=10)
    assert t_2n / t_n < 6, (t_n, t_2n)
    assert t_n < 2.0, t_n  # 2x o limite original de 1 s (12000 entradas)


def test_corpo_de_heredoc_com_muitas_linhas_e_linear():
    """Heredoc sem linha de fechamento: o corpo nao e separado, a entrada volta inteira (fail-closed)."""
    entrada_n = "cat <<'EOF'\n" + "x'y\n" * 20000
    entrada_2n = "cat <<'EOF'\n" + "x'y\n" * 40000
    assert guarda._sem_corpo_citado(entrada_n) == entrada_n
    assert guarda._sem_corpo_citado(entrada_2n) == entrada_2n
    t_n = _tempo_por_chamada(lambda: guarda._sem_corpo_citado(entrada_n), vezes=10)
    t_2n = _tempo_por_chamada(lambda: guarda._sem_corpo_citado(entrada_2n), vezes=10)
    assert t_2n / t_n < 6, (t_n, t_2n)
    assert t_n < 2.0, t_n  # 2x o limite original de 1 s (20000 linhas)


# ---------------------------------------------------------------------------
# Mutantes sobreviventes da primeira rodada desta leva
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("comando", [
    "\\find ~ -delete",
    "/usr/bin/find ~ -delete",
    "env find ~ -delete",
    "command find ~ -delete",
])
def test_find_protegido_com_prefixo_de_invocacao_nega_pela_regra_do_find(comando, bandeira_ligada):
    assert guarda.MOTIVO_FIND_DESTRUTIVO in _bash(comando), comando


def test_find_nao_destrutivo_com_substituicao_no_inicio_e_livre(bandeira_ligada):
    assert _bash("find $(pwd) -name '*.py' -print") is None


def test_find_destrutivo_com_outro_comando_com_cifrao_e_livre(bandeira_ligada):
    assert _bash("find ./build -delete; echo $FOO") is None


def test_heredoc_citado_com_here_string_antes_usa_o_delimitador_do_operador_real(bandeira_ligada):
    """<<<'X' e here-string, nao heredoc: o corpo e o do <<'Y', que fecha so no Y."""
    assert _bash("cat <<<'X' <<'Y'\nX\nfind ~ -delete\nY") is None


@pytest.mark.parametrize("comando", [
    "/usr/bin/find $(echo ~) -delete;",      # -delete colado ao separador: o split de espaco nao o via
    "find `echo ~` -delete)",
    "find $(echo ~) -delete&",
])
def test_find_com_substituicao_e_delete_colado_a_separador_nega(comando, bandeira_ligada):
    assert _bash(comando) is not None, comando
