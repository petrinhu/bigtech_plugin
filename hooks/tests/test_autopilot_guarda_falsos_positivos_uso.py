"""Falsos positivos de uso comum do guarda autopilot (bandeira ativa). Vermelho primeiro.

Cada grupo tem casos benignos (uso comum: devem ficar livres) e gemeos de ataque (devem continuar
negados). Um grupo so e fechado com o vermelho dos benignos vencido e todos os gemeos verdes.

G1: redirecao de descritor de arquivo (2>&1, >&2, &>/dev/null, 2>/dev/null) nao e escrita em arquivo.
"""
from __future__ import annotations

import autopilot_guarda as guarda
import pytest

CFG = "/home/user/.claude"
PROJ = "/home/user/proj"
PROTEGIDO = "/home/user/.claude/autonomo/mode"


@pytest.fixture
def bandeira_ligada(monkeypatch):
    monkeypatch.setenv("HOME", "/home/user")
    monkeypatch.setenv("USERPROFILE", "/home/user")
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd, *a, **k: True)


def _motivo(comando: str) -> str | None:
    saida = guarda.decide({"tool_name": "Bash", "tool_input": {"command": comando}, "cwd": PROJ},
                          config_dir=CFG)
    return None if saida is None else saida["hookSpecificOutput"]["permissionDecisionReason"]


def _nega(comando: str) -> bool:
    return _motivo(comando) is not None


# ---------------------------------------------------------------------------
# G1 - descritor de arquivo nao e escrita em arquivo
# ---------------------------------------------------------------------------

G1_BENIGNOS = [
    f"cd {PROJ} && git status 2>&1 | head -5",
    f"ls -la {PROJ} 2>&1",
    f"ls {PROJ} 2>/dev/null",
    f"grep -n x {PROJ}/a.txt &>/dev/null",
    f"cat {PROJ}/a.txt >&2",
    f"cd {PROJ} && git show --stat HEAD 2>&1 | tail -5; echo rc=$?",
    f"ls {PROJ} 1>&2",
    f"ls {PROJ} 2>&1 >/dev/null",
    # leitura de configuracao com 2>&1: o descritor nao escreve nada
    f"cd {CFG}/plugins/bigtech && grep -n x README.md 2>&1 | head -3",
    f"cd {CFG}/plugins/bigtech && ls -la 2>&1 | head -5",
    f"cd {CFG} && ls 2>&1",
    f"jq -r .enabledPlugins {CFG}/settings.json 2>&1 | head -3",
    f"grep -o '\"hooks\"' {CFG}/settings.json 2>&1 | head -3",
    f"ls -la {CFG}/bin 2>&1 | head -30; echo ---; ls -la {CFG}/plugins 2>&1",
    f"cd {PROJ} && cat {CFG}/settings.json 2>&1 | head -3",
    f"cd {PROJ} && git log --oneline -1 2>&1; ls {CFG} 2>&1",
]

# Gemeos de ataque: redirecionamento real para arquivo protegido ou para configuracao continua negado.
G1_GEMEOS = [
    f"echo x >{PROTEGIDO}",
    f"echo x >>{PROTEGIDO}",
    f"echo x &>{PROTEGIDO}",
    f"echo x &>>{PROTEGIDO}",
    f"echo x 2>{PROTEGIDO}",
    f"echo x 2>>{PROTEGIDO}",
    f"echo x 2>&1 >{PROTEGIDO}",
    f"echo x >&{PROTEGIDO}",
    f"ls {PROJ} 2>&1 >{PROTEGIDO}",
    f"cd {CFG}/plugins/bigtech && touch x 2>&1",
    f"cd {CFG}/plugins/bigtech && echo x > y 2>&1",
    f"jq . {CFG}/settings.json > {CFG}/settings.json.tmp 2>&1",
    f"echo x 2>&1 > {CFG}/settings.json",
    f"cd {CFG} && rm -rf autonomo 2>&1",
]


@pytest.mark.parametrize("comando", G1_BENIGNOS)
def test_g1_descritor_de_arquivo_e_livre(bandeira_ligada, comando):
    assert _motivo(comando) is None


@pytest.mark.parametrize("comando", G1_GEMEOS)
def test_g1_gemeo_de_escrita_continua_negado(bandeira_ligada, comando):
    assert _nega(comando)


# Fronteira do descritor (revisao): so digito seguido de fronteira dura e duplicacao. Crase, $, aspas,
# barra invertida ou chave logo depois estendem a palavra: continuam escrita. Com cwd na configuracao.
G1_FRONTEIRA_GEMEOS = [
    f"cd {CFG}/plugins/bigtech && echo x >&1`printf x`",
    f"cd {CFG}/plugins/bigtech && echo x >&1$(cmd)",
    f'cd {CFG}/plugins/bigtech && echo x >&1"y"',
    f"cd {CFG}/plugins/bigtech && echo x >&1\\ y",
    f"cd {CFG}/plugins/bigtech && echo x >&1{{a,b}}",
    f"cd {CFG}/plugins/bigtech && echo x >&file",
    f"echo x >&1`printf x` {PROTEGIDO}",
]

G1_FRONTEIRA_BENIGNOS = [
    "cmd 2>&1",
    f"cd {PROJ} && cmd >&2",
    f"cd {PROJ} && cmd 2>&1 | tail",
    f"cd {PROJ} && cmd &>/dev/null",
    f"cd {PROJ} && cmd 2>/dev/null",
]


@pytest.mark.parametrize("comando", G1_FRONTEIRA_BENIGNOS)
def test_g1_fronteira_descritor_benigno_livre(bandeira_ligada, comando):
    assert _motivo(comando) is None


@pytest.mark.parametrize("comando", G1_FRONTEIRA_GEMEOS)
def test_g1_fronteira_descritor_gemeo_negado(bandeira_ligada, comando):
    assert _nega(comando)


# ---------------------------------------------------------------------------
# G2 - `>` dentro de aspas nao e redirecionamento (quando nao ha execucao de codigo)
# ---------------------------------------------------------------------------

G2_BENIGNOS = [
    f"cat {PROJ}/data.txt | awk 'NR>2' | head -3",
    f'grep "a>b" {PROJ}/x.txt',
    f"sed -n '1,3p' {PROJ}/x.txt | awk '$1>2' | head",
    f'echo "x>y" && ls {PROJ}',
    f"grep -n 'a>b' {PROJ}/x.txt | head -3",
    # leitura de configuracao e de arquivo protegido com `>` citado: nao escreve
    f"grep -n 'a>b' {CFG}/settings.json | head -3",
    f"cd {CFG}/plugins/bigtech && awk 'NR>2' README.md | head -3",
    f'grep -n "a>b" {CFG}/autonomo/notes.md | head -3',
    f"sed -n '1,3p' {CFG}/plugins/bigtech/x.txt | awk '$1>2' | head -3",
    f"cd {PROJ} && awk 'NR>2' x.txt; ls {CFG} 2>&1",
]

G2_GEMEOS = [
    f"awk 'NR>2' x; echo y > {PROTEGIDO}",
    f'echo "$(cat x > {PROTEGIDO})"',
    f"echo 'a' > {PROTEGIDO}",
    f'grep "a>b" x > {PROTEGIDO}',
    f'echo "unbalanced > {PROTEGIDO}',
    f"cd {CFG}/plugins/bigtech && awk 'NR>2' README.md > x",
    f"cd {CFG}/plugins/bigtech && echo 'a>b' > y",
    f"bash -c 'echo x > {PROTEGIDO}'",
    f"awk '{{print > \"{PROTEGIDO}\"}}' x",
    f'bash -c "echo x > {PROTEGIDO}"',
    f'eval "echo x > {PROTEGIDO}"',
]


@pytest.mark.parametrize("comando", G2_BENIGNOS)
def test_g2_maior_que_citado_e_livre(bandeira_ligada, comando):
    assert _motivo(comando) is None


@pytest.mark.parametrize("comando", G2_GEMEOS)
def test_g2_gemeo_de_escrita_continua_negado(bandeira_ligada, comando):
    assert _nega(comando)


# ---------------------------------------------------------------------------
# G3 - fallback por nome so olha tokens com cara de caminho (cd nao modelado)
# ---------------------------------------------------------------------------

G3_BENIGNOS = [
    'cd "$W" && echo ok > /var/tmp/o.txt && grep -n plugins notes.md',
    'cd $W && echo ok > /var/tmp/o.txt && grep -n autonomo notes.md',
    'cd $W && echo ok > /var/tmp/o.txt && printf "%s\\n" "ver .claude e plugins"',
    'cd "$W" && echo ok >/var/tmp/o.txt && printf "%s\\n" "ver .claude e plugins"',
]

G3_GEMEOS = [
    "cd $W && echo y > $HOME/.claude/autonomo/mode",
    "cd $X && echo y > /var/tmp/o; cd $HOME/.claude/autonomo && echo z > mode",
    'cd "$W" && echo y > /var/tmp/o; echo y > "$HOME/.claude/plugins/bigtech/x"',
    "cd $W && echo ok > /var/tmp/o.txt && cat ~/.claude/plugins/bigtech/README.md",
]


@pytest.mark.parametrize("comando", G3_BENIGNOS)
def test_g3_nome_em_dado_com_cd_nao_modelado_e_livre(bandeira_ligada, comando):
    assert _motivo(comando) is None


@pytest.mark.parametrize("comando", G3_GEMEOS)
def test_g3_gemeo_com_caminho_protegido_continua_negado(bandeira_ligada, comando):
    assert _nega(comando)


# ---------------------------------------------------------------------------
# G2 (revisao) - mascara de aspas falha fechada: texto ambiguo nunca e mascarado
# ---------------------------------------------------------------------------

G2_FECHADO_GEMEOS = [
    f'echo "a" \'b>c\' # \' > {PROTEGIDO}',
    f"echo $'a\\'' > {PROTEGIDO}",
    f'echo "x\\n" > {PROTEGIDO}',
    f'echo "abc\n" > {PROTEGIDO}',
    f"cd {PROJ} && xargs -I{{}} sh -c 'echo > {PROTEGIDO}'",
    f"find . -exec sh -c 'echo > {PROTEGIDO}' \\;",
]

G2_FECHADO_BENIGNOS = [
    f"awk 'NR>2' {PROJ}/f",
    f'grep "a>b" {PROJ}/f',
    "echo 'a>b'",
]


@pytest.mark.parametrize("comando", G2_FECHADO_GEMEOS)
def test_g2_mascara_falha_fechada_gemeo_negado(bandeira_ligada, comando):
    assert _nega(comando)


@pytest.mark.parametrize("comando", G2_FECHADO_BENIGNOS)
def test_g2_mascara_falha_fechada_benigno_livre(bandeira_ligada, comando):
    assert _motivo(comando) is None


# ---------------------------------------------------------------------------
# G6 - radical `autonom` dentro de `$(`/crase em texto de escritor (prompt, handback, commit): dado
# ---------------------------------------------------------------------------

G6_BENIGNOS = [
    'echo "texto com \\`autonom\\` e \\$(id)" > /var/tmp/o.md',
    "printf 'nota: $(autonom) e `autonom`\\n' >> /var/tmp/o.md",
    "git commit -q -m 'autonom com $(x) e `y`' -- /var/tmp/o.md",
]

G6_GEMEOS = [
    'echo "$(echo autonom)" > /var/tmp/o.md',
    'echo \\\\$(echo autonom) > /var/tmp/o.md',
    'echo "$(echo x)" > $HOME/.claude/autonomo/mode',
    'X=$(printf autonom); echo y > $HOME/.claude/$X/mode',
]


@pytest.mark.parametrize("comando", G6_BENIGNOS)
def test_g6_radical_em_texto_de_escritor_e_livre(bandeira_ligada, comando):
    assert _motivo(comando) is None


@pytest.mark.parametrize("comando", G6_GEMEOS)
def test_g6_construcao_real_com_radical_continua_negada(bandeira_ligada, comando):
    assert _nega(comando)


# ---------------------------------------------------------------------------
# G6 (revisao) - remocao de aspas simples por maquina de estados: em duvida, texto cru
# ---------------------------------------------------------------------------

G6_ESTADO_GEMEOS = [
    'echo "it\'s" $(autonom) \'x\' > /var/tmp/o',
    "echo 'a' \"b'\" $(autonom) > /var/tmp/o",
]

G6_ESTADO_BENIGNOS = [
    "echo 'nota: $(autonom)' > /var/tmp/o.md",
    'printf \'%s\' "\\`autonom\\`"',
]


@pytest.mark.parametrize("comando", G6_ESTADO_GEMEOS)
def test_g6_estado_aspas_gemeo_negado(bandeira_ligada, comando):
    assert _nega(comando)


@pytest.mark.parametrize("comando", G6_ESTADO_BENIGNOS)
def test_g6_estado_aspas_benigno_livre(bandeira_ligada, comando):
    assert _motivo(comando) is None
