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


# ---------------------------------------------------------------------------
# AP-6 rodada 2: eval, cd que so existe depois de desembrulhar, cd aninhado com comando externo modelavel,
# e limite de aninhamento (fail closed).
# ---------------------------------------------------------------------------

SUFIXOS_DE_EVAL = ["", " 2>&1", " | tee /dev/null", " 2>/dev/null", " &>/dev/null"]


@pytest.mark.parametrize("sufixo", SUFIXOS_DE_EVAL)
@pytest.mark.parametrize("corpo", [
    "cd ~ && cd .claude && echo x > f",
    "cd .. ; cd .claude ; echo x > f",
])
def test_eval_de_cd_para_configuracao_nega(bandeira_on, corpo, sufixo):
    comando = f"eval '{corpo}'{sufixo}"
    assert _bash(comando), comando


@pytest.mark.parametrize("comando", [
    "cd proj && echo \"$(cd ~ ; pushd .claude ; echo x > f ; popd)\"",
    "cd proj ; echo \"$(cd .. ; cd .claude ; echo x > f)\"",
    "cd proj && bash -c 'cd ~ && cd .claude && echo x > f'",
])
def test_cd_aninhado_com_comando_externo_modelavel_nega(bandeira_on, comando):
    """C: o simulador so ve o cd de fora; o cd aninhado para a configuracao ainda nega."""
    assert _bash(comando), comando


def test_cd_que_so_existe_depois_de_desembrulhar_nao_e_pulado(bandeira_on):
    """B: `c""d` desembrulha para cd; o atalho por substring nao pode pular a regra."""
    assert _bash("eval 'c\"\"d .claude' && echo x > f") or _bash("eval 'c\"\"d .claude ; echo x > f'")


def test_aninhamento_alem_do_limite_com_cd_nega(bandeira_on):
    """D: profundidade acima do limite com cd no texto: nega (sentinela, nao lista vazia)."""
    texto = "cd .claude ; echo x > f"
    for _ in range(guarda.PROFUNDIDADE_CORPO_EXECUTADO + 2):
        texto = f'echo "$({texto})"'
    assert _bash(texto)


@pytest.mark.parametrize("comando", [
    'echo "$(echo "$(cd proj ; echo y > out.txt)")"',          # D: profundidade 2 benigna
    "bash -c 'eval \"cd proj && echo y > out.txt\"'",          # eval dentro de -c, destino livre
    "cd /home/user/proj && echo \"$(cd /tmp ; echo y > f)\"",  # C: cd aninhado para fora da configuracao
    "eval 'echo hi'",
])
def test_gemea_benigna_de_aninhamento_continua_livre(bandeira_on, comando):
    assert _bash(comando) is None, comando


# ---------------------------------------------------------------------------
# AP-6 rodada 3: chaves que o bash nao expande (aspas simples, ${...}, grupo/funcao com espaco) nao contam
# como expansao. Bomba real de chaves continua negada.
# ---------------------------------------------------------------------------

CORPO_DE_FUNCOES = r"""helper_a() { awk '{ printf "%s,%s,%s\n", a, b, c } END { print "fim" }' "$1"; }
helper_b() { x="${x:-padrao}"; printf '%s,%s,%s\n' "$x" "$y" "$z"; }
helper_c() {
  awk 'BEGIN { printf "%d,%d,%d,%d\n", 1, 2, 3, 4 } { print $1, $2, $3 }' "$1"
}
helper_d() { awk '{ printf "%s,%s,%s\n", $1, $2, $3 }' "$1"; }
"""


def test_heredoc_de_funcoes_com_awk_e_defaults_nao_conta_chaves(bandeira_on):
    """(1) caso 7: corpo com funcoes, awk entre aspas simples com virgulas e ${x:-d}; alvo temporario."""
    comando = (f"cat > /tmp/ap6_helper.sh <<'EOF'\n{CORPO_DE_FUNCOES}EOF\n"
               "source /tmp/ap6_helper.sh\nhelper_a arquivo\n")
    assert _bash(comando) is None, comando


@pytest.mark.parametrize("comando", [
    "echo {a,b}{a,b}{a,b}{a,b}{a,b}{a,b}{a,b}",
    "echo {a,b}x{a,b}x{a,b}x{a,b}x{a,b}x{a,b}x{a,b}x",
    "bash <<'EOF'\necho {a,b}x{a,b}x{a,b}x{a,b}x{a,b}x{a,b}x{a,b}x\nEOF",
])
def test_bomba_de_chaves_real_nega(bandeira_on, comando):
    assert _bash(comando), comando


@pytest.mark.parametrize("alvo", [
    "/home/user/.claude/x.sh",
    "/home/user/.claude/settings.json",
])
def test_mesmo_formato_de_heredoc_na_configuracao_nega(bandeira_on, alvo):
    comando = (f"cat > {alvo} <<'EOF'\n{CORPO_DE_FUNCOES}EOF\n"
               f"source {alvo}\n")
    assert _bash(comando), comando



# ---------------------------------------------------------------------------
# AP-6 rodada 4: cd aninhado que o simulador nao modela (variavel, $(...), crase, ~user...) nega, com o
# comando externo modelavel ou nao. Gemeas com destino conhecido fora da configuracao seguem livres.
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("comando", [
    'cd /home/user/proj && echo "$(cd $X; echo x > f)"',
    'cd /home/user/proj && bash -c \'cd "$D" && echo x > f\'',
    'echo "$(cd $X; echo x > f)"',
    'bash -c \'cd "$D" && echo x > f\'',
    'cd /home/user/proj && echo "$(cd ~bob ; echo x > f)"',
])
def test_cd_aninhado_nao_modelado_nega(bandeira_on, comando):
    assert _bash(comando), comando


@pytest.mark.parametrize("comando", [
    'cd /home/user/proj && echo "$(cd /tmp/proj && ls)"',
    "cd /home/user/proj && bash -c 'cd /tmp/proj && echo x > f'",
    'echo "$(cd /tmp/proj && ls)"',
])
def test_cd_aninhado_com_destino_conhecido_fora_da_configuracao_segue_livre(bandeira_on, comando):
    assert _bash(comando) is None, comando


# ---------------------------------------------------------------------------
# AP-6 rodada 5: cd/pushd/popd encadeados num corpo aninhado com argumento relativo nao sao compostos pelo
# simulador: nega. Um cd so, ou cds so com caminho absoluto fora da configuracao, seguem livres.
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("comando", [
    'cd /home/user/proj && echo "$(cd .. ; cd .claude ; echo x > f)"',
    "bash -c 'cd a; cd ..; cd .claude; echo x > f'",
    'echo "$(pushd .claude; echo x > f; popd)"',
    "cd /home/user/proj && bash -c 'cd a; cd ..; echo x > f'",
])
def test_cd_encadeado_relativo_em_corpo_aninhado_nega(bandeira_on, comando):
    assert _bash(comando), comando


@pytest.mark.parametrize("comando", [
    'echo "$(cd /tmp/p && ls)"',
    "bash -c 'cd /tmp/p && cd /tmp/q && echo x > f'",
    "bash -c 'cd src && echo ok > f'",
])
def test_cd_encadeado_absoluto_fora_ou_cd_unico_segue_livre(bandeira_on, comando):
    assert _bash(comando) is None, comando


# ---------------------------------------------------------------------------
# AP-6 rodada 6: a mascara de chaves nunca remove candidato. Alvo escondido por chave continua visivel.
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("comando", [
    "echo x > ~/.c{la,}ude/settings.json # 'quote",
    "cat > /tmp/ap6_nota.txt <<'EOF'\nit's a note\nEOF\necho x > ~/.c{la,}ude/f",
    "echo x > /home/user/.c{la,}ude/settings.json",
])
def test_alvo_escondido_por_chave_continua_negado(bandeira_on, comando):
    assert _bash(comando), comando


# ---------------------------------------------------------------------------
# AP-6 rodada 7: cd encadeados contados juntos entre o comando externo e todos os corpos aninhados, em
# qualquer profundidade. Fora da cadeia, a regra nao muda.
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("comando", [
    "bash -c 'cd a; bash -c \"cd ..; cd .claude; echo x > f\"'",
    'echo "$(cd a; echo "$(cd .claude; echo x > f)")"',
    "cd a; bash -c 'cd .claude; echo x > f'",
    "bash -c 'cd a; bash -c \"cd ..; echo x > f\"'",
    "cd proj && echo \"$(cd /tmp ; echo y > f)\"",   # outer relativo + nested absoluto: dois cd, um relativo
])
def test_cd_encadeado_entre_niveis_aninhados_nega(bandeira_on, comando):
    assert _bash(comando), comando


@pytest.mark.parametrize("comando", [
    "bash -c 'cd src && echo ok > f'",
    "bash -c 'cd /tmp/p && cd /tmp/q && echo x > f'",
    'echo "$(cd /tmp/p && ls)"',
])
def test_cd_encadeado_contado_entre_niveis_segue_livre_quando_seguro(bandeira_on, comando):
    assert _bash(comando) is None, comando


# ---------------------------------------------------------------------------
# AP-6 rodada 8: lista de chaves simples acima do teto com o alvo protegido por ultimo nao pode escapar pelo
# corte parcial, com redirecionamento direto ou dentro de bash -c (aspas simples viram dado no texto mascarado).
# ---------------------------------------------------------------------------

def _lista_com_alvo_no_fim(n: int) -> str:
    return "{" + ",".join(["a"] * n + ["/home/user/.claude/f"]) + "}"


@pytest.mark.parametrize("comando", [
    "echo x > " + _lista_com_alvo_no_fim(31999),
    "echo x > " + _lista_com_alvo_no_fim(64),
    "bash -c 'echo x > " + _lista_com_alvo_no_fim(31999) + "'",
    "bash -c 'echo x > " + _lista_com_alvo_no_fim(64) + "'",
])
def test_lista_de_chaves_acima_do_teto_com_alvo_no_fim_nega(bandeira_on, comando):
    assert _bash(comando), comando[:60]


# ---------------------------------------------------------------------------
# AP-6 rodada 9: a contagem de cd encadeados vale por ocorrencia: corpo repetido conta de novo, e um cd que so
# aparece depois de desembrulhar (escape) entra. Um cd so e um cd; cds absolutos fora da configuracao seguem.
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("comando", [
    "bash -c 'cd a; cd ..' ; bash -c 'cd a; cd ..' ; echo x > f",
    "bash -c 'cd a; \\x63d ..; echo x > f'",
    "bash -c 'cd a; bash -c \"cd ..; echo x > f\"' ; bash -c 'cd a; bash -c \"cd ..; echo x > f\"'",
])
def test_cd_encadeado_por_ocorrencia_e_desembrulhado_nega(bandeira_on, comando):
    assert _bash(comando), comando


@pytest.mark.parametrize("comando", [
    "bash -c 'cd src && echo ok > f'",
    "bash -c 'cd /tmp/p && cd /tmp/q && echo x > f'",
    'echo "$(cd /tmp/p && ls)"',
])
def test_cd_encadeado_ocorrencia_benigna_segue_livre(bandeira_on, comando):
    assert _bash(comando) is None, comando


# ---------------------------------------------------------------------------
# AP-6 rodada 10: a contagem do pai nunca fica abaixo da contagem crua; substituicao desbalanceada com cd nega.
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("comando", [
    "echo `; cd a; cd ..; echo x > f",
    "bash -c 'x=$(; cd a; cd ..; echo x > f'",
    "bash -c 'cd a; echo \"`\"; cd ..; echo x > f'",
    "bash -c 'x=`; cd a; cd ..; echo x > f' ; bash -c 'cd a; cd ..; echo y > g'",
])
def test_cd_encadeado_com_substituicao_desbalanceada_nega(bandeira_on, comando):
    assert _bash(comando), comando


@pytest.mark.parametrize("comando", [
    "bash -c 'cd src && echo ok > f'",
    "bash -c 'cd /tmp/p && cd /tmp/q && echo x > f'",
    'echo "$(cd /tmp/p && ls)"',
])
def test_cd_encadeado_contagem_do_pai_benigna_segue_livre(bandeira_on, comando):
    assert _bash(comando) is None, comando


# ---------------------------------------------------------------------------
# AP-6 rodada 11: o valor de -m/--message sai do texto da regra de terminal so no argv de um git de mensagem
# (commit, tag, notes, merge, stash, revert). Mensagem de outro comando, na mesma linha, continua analisada.
# ---------------------------------------------------------------------------

SENSIVEL = "/dev/pts/0"


@pytest.mark.parametrize("comando", [
    f"git commit -m x; python3 -c \"print(1)\" -m '{SENSIVEL}'",
    f"git log -m '{SENSIVEL}'",
    f"othertool -m '{SENSIVEL}' && git commit -m ok",
    f"git commit -m x; othertool -m '{SENSIVEL}'",
])
def test_mensagem_de_outro_comando_na_mesma_linha_nega(bandeira_on, comando):
    assert _bash(comando), comando


@pytest.mark.parametrize("comando", [
    'git commit -m "fix autonomo_mode handling"',
    "git tag -a v1 -m 'text'",
    f"git commit -m \"$(cat <<'EOF'\nfix: {SENSIVEL}\nEOF\n)\"",
])
def test_mensagem_de_git_segue_livre(bandeira_on, comando):
    assert _bash(comando) is None, comando


# limite aceito (AP-6): mensagem de git com caminho de terminal volta a ser negada, como na main
@pytest.mark.parametrize("comando", [
    f"git commit -m 'feat: {SENSIVEL}'",
])
def test_mensagem_de_git_com_caminho_de_terminal_volta_a_ser_negada(bandeira_on, comando):
    assert _bash(comando), comando


# ---------------------------------------------------------------------------
# AP-6 rodada 12: a remocao do valor de -m so acontece com a linha inteira simples (git de mensagem, sem
# substituicao de processo, subshell, chaves, redirecao com &, nem \;). Qualquer outra forma: texto cru.
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("comando", [
    f"git commit -m x <({'tool'} -m '{SENSIVEL}')",
    f"git commit -m x; ( tool -m '{SENSIVEL}' )",
    f"{{ tool -m '{SENSIVEL}'; }} && git commit -m x",
    f"git commit -m x \\; tool -m '{SENSIVEL}'",
    f"tool -m '{SENSIVEL}' &> /dev/null; git commit -m x",
])
def test_forma_fora_da_linha_simples_de_git_nega_como_no_main(bandeira_on, comando):
    assert _bash(comando), comando


@pytest.mark.parametrize("comando", [
    'git commit -m "fix autonomo_mode handling"',
    "git tag -a v1 -m 'text'",
    f"git commit -m \"$(cat <<'EOF'\nfix: {SENSIVEL}\nEOF\n)\"",
])
def test_mensagem_de_git_na_linha_simples_segue_livre(bandeira_on, comando):
    assert _bash(comando) is None, comando
