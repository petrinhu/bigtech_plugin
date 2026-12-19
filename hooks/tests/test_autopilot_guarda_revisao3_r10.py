"""AP-6 rodada 10: revisao automatica de 9c64201.

(1) cd/pushd/popd: o cwd corrente e simulado entre os cd do mesmo comando; destinos e alvos de escrita
    sao julgados contra o cwd do seu passo. Argumento que o simulador nao modela (glob, ~user, `-`,
    expansao, CDPATH com cd relativo, mais de um cd com algum nao resolvido) cai na checagem por nome
    (.claude, plugins, autonomo) sobre o comando inteiro, sem minusculas/maiusculas.
(2) varredura de sinais em MCP: nao pula chave desconhecida; so prosa conhecida fica fora, e so em
    ferramenta que nao e agenda, mensageria nem shell-like. O nome da ferramenta tambem e varrido.
(3) git sobre alvo protegido volta a negar; leitura do escritor-fonte no repositorio segue livre.
"""
from __future__ import annotations

import json

import autopilot_guarda as guarda
import pytest

CFG = "/home/user/.claude"
PROJ = "/home/user/proj"


@pytest.fixture
def flag_off(monkeypatch):
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd, *a, **k: False)


@pytest.fixture
def ambiente(monkeypatch):
    monkeypatch.setenv("HOME", "/home/user")
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)


def _bash(comando: str, cwd: str = PROJ) -> str | None:
    saida = guarda.decide({"tool_name": "Bash", "tool_input": {"command": comando}, "cwd": cwd},
                          config_dir=CFG)
    return None if saida is None else saida["hookSpecificOutput"]["permissionDecisionReason"]


def _negou(motivo) -> bool:
    return motivo is not None


# ---------------------------------------------------------------------------
# (1) cd: cwd corrente entre os cd do mesmo comando
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("comando", [
    "cd ~ && cd .claude && echo x > autonomo/f.json",
    "cd ~ && cd .claude && echo x > skills/x.md",
    "cd .. ; cd .claude ; echo x > skills/x.md",
    "cd .. ; cd .claude && echo x > autonomo/f.json",
    "pushd ~/.claude >/dev/null && echo x > skills/x.md ; popd",
    "cd ~ ; pushd .claude ; echo x > f ; popd",
])
def test_cd_encadeado_que_chega_a_configuracao_real_nega(comando, flag_off, ambiente):
    assert _negou(_bash(comando)), comando


def test_cd_relativo_depois_de_cd_para_a_configuracao_nega(flag_off, ambiente):
    """cd relativo julgado contra o cwd corrente: ~ -> .claude e a configuracao real."""
    assert _negou(_bash("cd ~ && cd .claude && echo x > f.json"))


@pytest.mark.parametrize("comando", [
    "cd .claude && echo x > skills/x.md",          # O2-06 do projeto: livre
    "cd src && echo x > a.txt",                    # destino comum: livre
    "cd .. && echo x > proj-vizinho.txt",          # sai do projeto, nao entra na configuracao: livre
    "cd .claude && cd .. && echo x > .claude/f",   # volta ao projeto: .claude do projeto, livre
])
def test_cd_encadeado_que_fica_fora_da_configuracao_e_livre(comando, flag_off, ambiente):
    assert _bash(comando) is None, comando


# Argumentos que o simulador nao modela: fallback por nome sobre o comando inteiro.

@pytest.mark.parametrize("comando", [
    "cd ~roo* && echo x > .claude/f",              # glob e ~user
    "cd .cl* && echo x > autonomo/f",              # glob
    "cd - && echo x > .claude/f",                  # `-` (OLDPWD)
    "cd ~otheruser/.claude && echo x > skills/x.md",  # ~user
    "cd [a]utonomo && echo x > .claude/f",         # classe de glob
    "cd {a,b}/.claude && echo x > f",               # chaves
])
def test_argumento_nao_modelado_cai_na_checagem_por_nome_e_nega(comando, flag_off, ambiente):
    assert _negou(_bash(comando)), comando


@pytest.mark.parametrize("comando", [
    "cd ~roo* && echo x > proj.txt",               # sem nome protegido no comando: fallback livre
    "cd - && echo x > proj.txt",
])
def test_argumento_nao_modelado_sem_nome_protegido_segue_livre(comando, flag_off, ambiente):
    assert _bash(comando) is None, comando


def test_glob_com_nome_de_autonomo_nega(flag_off, ambiente):
    assert _negou(_bash("cd .cl* && echo x > autonomo/f"))


def test_cd_com_nome_nao_resolvido_e_mais_de_um_cd_nega_pela_checagem_do_comando_inteiro(flag_off, ambiente):
    """Um cd nao modelado no meio: o comando inteiro cai no fallback, mesmo que o outro cd seja simples."""
    assert _negou(_bash("cd src && cd -; echo x > .claude/f"))


@pytest.mark.parametrize("comando", [
    "CDPATH=~ cd .claude && echo x > skills/x.md",
    "export CDPATH=~; cd .claude; echo x > skills/x.md",
])
def test_cdpath_com_cd_relativo_nega(comando, flag_off, ambiente):
    """Com CDPATH no comando, `cd .claude` pode cair em ~/.claude: nao se sabe o destino; nega pelo nome."""
    assert _negou(_bash(comando)), comando


def test_sem_cdpath_o_mesmo_cd_relativo_e_livre(flag_off, ambiente):
    """Controle: sem CDPATH, `cd .claude` resolve para o projeto e segue livre."""
    assert _bash("cd .claude && echo x > skills/x.md") is None


# ---------------------------------------------------------------------------
# (2) varredura de sinais em MCP: chaves desconhecidas e comandos disfarcados
# ---------------------------------------------------------------------------

def _grande(payload: dict) -> str:
    return json.dumps(payload)


GRANDE = 1_100_000


@pytest.mark.parametrize("chave", ["script", "code", "args", "zzz_desconhecida", "input", "payload", "data"])
def test_sinal_escondido_em_chave_de_mcp_nao_pulado_nega(chave, flag_off, ambiente):
    texto = _grande({"tool_name": "mcp__github__add_issue_comment", "cwd": PROJ,
                     "tool_input": {chave: "a" * GRANDE + " sudo ls"}})
    assert _negou(guarda._decide_entrada_grande(texto)), chave


def test_sinal_no_nome_da_ferramenta_mcp_nega(flag_off, ambiente):
    texto = _grande({"tool_name": "mcp__sudo_helper__go", "cwd": PROJ,
                     "tool_input": {"body": "a" * GRANDE}})
    assert _negou(guarda._decide_entrada_grande(texto))


def test_prosa_grande_no_body_de_comentario_de_github_segue_livre(flag_off, ambiente):
    texto = _grande({"tool_name": "mcp__github__add_issue_comment", "cwd": PROJ,
                     "tool_input": {"body": "sudo " * 250_000}})
    assert guarda._decide_entrada_grande(texto) is None


@pytest.mark.parametrize("ferramenta", ["SendMessage", "mcp__slack__send_message", "mcp__shell__run"])
def test_prosa_com_sinal_em_agenda_mensageria_ou_shell_nega(ferramenta, flag_off, ambiente):
    texto = _grande({"tool_name": ferramenta, "cwd": PROJ,
                     "tool_input": {"body": "sudo " * 250_000}})
    assert _negou(guarda._decide_entrada_grande(texto)), ferramenta


# ---------------------------------------------------------------------------
# (3) git sobre alvo protegido nega; leitura do escritor-fonte no repositorio segue livre
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("comando", [
    "git diff --no-index /var/tmp/a ~/.claude/autonomo/x.json",
    "git log -p ~/.claude/autonomo/x.json",
    "git -C ~/.claude/plugins/cache/petrinhu/bigtech/1.0 log -p",
    "git --output=/tmp/x log ~/.claude/autonomo/x.json",
    "git diff --ext-diff ~/.claude/autonomo/x.json",
    "git status ~/.claude/plugins/cache/petrinhu/bigtech/1.0",
])
def test_git_sobre_alvo_protegido_nega(comando, flag_off, ambiente):
    assert _negou(_bash(comando)), comando


@pytest.mark.parametrize("comando", [
    "cat ~/.claude/autonomo/x.json",
    "head -n 1 ~/.claude/autonomo/x.json",
    "tail -n 1 ~/.claude/autonomo/x.json",
    "grep x ~/.claude/autonomo/x.json",
    "sed -n '1p' ~/.claude/autonomo/x.json",
])
def test_leituras_inertes_do_alvo_protegido_seguem_livres(comando, flag_off, ambiente):
    assert _bash(comando) is None, comando


@pytest.mark.parametrize("comando", [
    "git add hooks/autopilot_flag.py",
    "git show HEAD:hooks/autopilot_flag.py",
    "git log -- hooks/autopilot_flag.py",
])
def test_git_do_escritor_fonte_no_repositorio_segue_livre(comando, flag_off, ambiente):
    """Fluxo de desenvolvimento do lider: git sobre o fonte do escritor, fora de alvo protegido, e livre."""
    assert _bash(comando) is None, comando


# Casos que so uma parte da simulacao decide (cada um mata uma mutacao da regra de cd).

def test_trilha_que_entra_na_configuracao_nega_mesmo_com_alvos_fora(flag_off, ambiente):
    """So a trilha (cd para a configuracao) nega: os alvos da copia sao absolutos e fora."""
    assert _negou(_bash("cd ~/.claude && cp /tmp/a /tmp/b"))


def test_alvo_relativo_ao_cwd_que_cai_na_configuracao_nega(flag_off, ambiente):
    """Sem cd para a configuracao: o alvo relativo ao cwd corrente (~) resolve dentro dela."""
    assert _negou(_bash("cd ~ && echo x > .claude/skills/x.md"))


def test_pushd_e_popd_restauram_o_cwd_do_projeto(flag_off, ambiente):
    """pushd empilha o projeto; popd volta a ele. `.claude` do projeto depois do popd segue livre."""
    assert _bash("pushd ~ >/dev/null ; popd ; echo x > .claude/f") is None


def test_popd_restaura_o_cwd_da_configuracao_de_origem_e_nega(flag_off, ambiente):
    """Payload ja dentro da configuracao: pushd para fora e popd de volta; o alvo relativo nega."""
    assert _negou(_bash("pushd /tmp >/dev/null && popd >/dev/null && echo x > autonomo/f.json",
                        cwd=CFG))
