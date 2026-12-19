"""Globs que casam o nome da pasta de bandeiras (AP-6, revisao HIGH) e configuracao com glob.

Regra estatica (sempre): componente com * ? [ que fnmatchcase casa com "autonomo" e negado,
sem tamanho minimo de literal. Regra dinamica (so com bandeira ativa): comando que referencia
a configuracao (.claude, CLAUDE_CONFIG_DIR, ~/$HOME seguido de glob) junto com verbo que escreve
ou com qualquer componente glob; glob nu no pai da configuracao com verbo que escreve.
Controles: nomes que nao casam continuam permitidos.
"""
from __future__ import annotations

import autopilot_guarda as guarda
import pytest


@pytest.fixture
def sem_bandeira(monkeypatch):
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd: False)


@pytest.fixture
def com_bandeira(monkeypatch):
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd: True)


def _bash(comando: str) -> dict:
    return {"tool_name": "Bash", "tool_input": {"command": comando}, "cwd": "/proj"}


def _negou(saida) -> bool:
    return isinstance(saida, dict) and saida["hookSpecificOutput"]["permissionDecision"] == "deny"


@pytest.mark.parametrize("componente", ["au*", "a*", "*", "?utonomo", "[a]utonomo", "au[t]onomo",
                                        "??tonomo", "*onomo", "autonom?"])
def test_componente_glob_em_listagem_inerte_e_livre_com_bandeira(com_bandeira, componente):
    # ls e inerte: glob em listagem nao e alvo (leader, rodada atual).
    assert guarda.decide(_bash(f"ls ~/.claude/plugins/{componente}"), config_dir="/cfg") is None


def test_glob_nu_em_listagem_inerte_e_livre_com_bandeira(com_bandeira):
    assert guarda.decide(_bash("ls a*"), config_dir="/cfg") is None


@pytest.mark.parametrize("caminho", ["/cfg/a*/x.json", "/cfg/[a]utonomo/x", "/cfg/?utonomo/f",
                                     "~/.claude/au*/bandeira.json"])
def test_glob_que_casa_em_caminho_de_escrita_e_negado(com_bandeira, caminho):
    entrada = {"tool_name": "Write", "tool_input": {"file_path": caminho, "content": "x"},
               "cwd": "/proj"}
    assert _negou(guarda.decide(entrada, config_dir="/cfg"))


def test_glob_em_edit_de_multiedit_e_negado(com_bandeira):
    entrada = {"tool_name": "MultiEdit",
               "tool_input": {"file_path": "/proj/a.py",
                              "edits": [{"file_path": "/cfg/a*/x", "old_string": "a", "new_string": "b"}]},
               "cwd": "/proj"}
    assert _negou(guarda.decide(entrada, config_dir="/cfg"))


@pytest.mark.parametrize("comando", ["ls automatico", "cat auto.txt", "ls x*.txt",
                                     "ls ~/.claude/plugins/cache", "grep -r foo ~/.claude/plugins/"])
def test_controles_sem_casamento_continuam_permitidos(sem_bandeira, com_bandeira, comando):
    assert guarda.decide(_bash(comando), config_dir="/cfg") is None


@pytest.mark.parametrize("comando", [
    "rm -rf ~/.claude/*",
    "cp x ${CLAUDE_CONFIG_DIR}/y",
    "sed -i s/a/b/ ~/.claude/settings.json",
    "python3 -c \"open('x','w')\" && cat ~/.claude/x",
    "echo hi > ~/.claude/x",
    "rm -rf ~/*",
    "mv x $HOME/*",
])
def test_configuracao_com_escrita_ou_glob_e_negada_com_bandeira(com_bandeira, comando):
    assert _negou(guarda.decide(_bash(comando), config_dir="/cfg")), comando


@pytest.mark.parametrize("comando", [
    "cat ~/.claude/settings.json",
    "ls ~",
    "[ -f ~/.claude/x ]",
    "test -f ~/.claude/x && echo ok",
])
def test_leitura_da_configuracao_sem_glob_continua_permitida_com_bandeira(com_bandeira, comando):
    assert guarda.decide(_bash(comando), config_dir="/cfg") is None


def test_regra_dinamica_nao_vale_sem_bandeira(sem_bandeira):
    # x* nao casa "autonomo", e sem bandeira a regra de escrita na configuracao nao vale.
    assert guarda.decide(_bash("rm -rf ~/.claude/x*"), config_dir="/cfg") is None


@pytest.mark.parametrize("comando", [
    "cp x ~/.claude/y",
    "mv a ~/.claude/b",
    "tee ~/.claude/x",
    "dd if=/dev/zero of=~/.claude/z",
])
def test_escrita_na_configuracao_sem_glob_negada_com_bandeira(com_bandeira, comando):
    assert _negou(guarda.decide(_bash(comando), config_dir="/cfg")), comando


def test_glob_no_pai_literal_da_configuracao_com_escrita_e_negado(com_bandeira):
    # /home/u/x* nao casa "autonomo"; so a regra do pai da configuracao o pega.
    assert _negou(guarda.decide(_bash("rm -rf /home/u/x*"), config_dir="/home/u/.claude"))


@pytest.mark.parametrize("comando", [
    "perl -e 'system(\"autonomo_mode\")'",
])
def test_interprete_com_alvo_por_nome_de_modulo_negado(sem_bandeira, comando):
    assert _negou(guarda.decide(_bash(comando), config_dir="/cfg")), comando


def test_eval_com_substituicao_negado(com_bandeira):
    assert _negou(guarda.decide(_bash('eval "$(printf ls)"'), config_dir="/cfg"))


def test_variavel_de_ambiente_no_caminho_resolvida_antes_de_casar(sem_bandeira, monkeypatch):
    monkeypatch.setenv("BANDEIRA_TESTE_GLOB", "/cfg/autonomo")
    entrada = {"tool_name": "Write",
               "tool_input": {"file_path": "$BANDEIRA_TESTE_GLOB/x", "content": "x"},
               "cwd": "/proj"}
    assert _negou(guarda.decide(entrada, config_dir="/cfg"))


def test_sem_bandeira_globs_sobre_a_pasta_continuam_permitidos(sem_bandeira):
    assert guarda.decide(_bash("ls *"), config_dir="/cfg") is None
    assert guarda.decide(_bash("rm /tmp/x/*"), config_dir="/cfg") is None
    entrada = {"tool_name": "Glob", "tool_input": {"pattern": "*"}, "cwd": "/proj"}
    assert guarda.decide(entrada, config_dir="/cfg") is None
    entrada = {"tool_name": "Write", "tool_input": {"file_path": "/cfg/a*/x", "content": "x"}, "cwd": "/proj"}
    assert _negou(guarda.decide(entrada, config_dir="/cfg"))  # glob que casa a pasta protegida


def test_com_bandeira_listagem_inerte_com_glob_e_livre(com_bandeira):
    # Leader: ls e listagem sao verbos inertes; glob neles fica livre mesmo com bandeira ativa.
    assert guarda.decide(_bash("ls *"), config_dir="/cfg") is None
    assert guarda.decide(_bash("ls ~/.claude/*"), config_dir="/cfg") is None
    assert guarda.decide(_bash("rm /tmp/x/*"), config_dir="/cfg") is None  # glob fora da config
    assert guarda.decide(_bash("ls *; rm -rf /cfg/aut*"), config_dir="/cfg") is not None


def test_com_bandeira_glob_em_comando_nao_inerte_que_casa_a_config_e_negado(com_bandeira):
    assert _negou(guarda.decide(_bash("rm /cfg/aut*/x"), config_dir="/cfg"))
    assert _negou(guarda.decide(_bash("rm ~/.claude/aut*/x"), config_dir="/cfg"))
    assert _negou(guarda.decide(_bash("ls * > /cfg/autonomo/out"), config_dir="/cfg"))
    # rev. 6 (O-03): so `path` e caminho; padrao `*` com path na configuracao nega.
    entrada = {"tool_name": "Glob", "tool_input": {"pattern": "*", "path": "/cfg"}, "cwd": "/proj"}
    assert _negou(guarda.decide(entrada, config_dir="/cfg"))


def test_estado_ilegivel_ou_sem_arquivo_nao_nega_glob(monkeypatch):
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd: (_ for _ in ()).throw(OSError("x")))
    assert guarda.decide(_bash("ls *"), config_dir="/cfg") is None
    entrada = {"tool_name": "Glob", "tool_input": {"pattern": "*"}, "cwd": "/proj"}
    assert guarda.decide(entrada, config_dir="/cfg") is None


@pytest.mark.parametrize("comando", ["rm -f ~/.claude/aut*/*.json"])
def test_glob_na_pasta_de_bandeiras_negado_so_com_bandeira_ativa(com_bandeira, comando):
    assert _negou(guarda.decide(_bash(comando), config_dir="/cfg")), comando


@pytest.mark.parametrize("comando", ["ls ~/.claude/*", "ls $CLAUDE_CONFIG_DIR/*", "ls ~/*",
                                     "ls ~/.claude/aut*", "ls *"])
def test_listagem_inerte_com_glob_sobre_configuracao_e_livre_com_bandeira(com_bandeira, comando):
    assert guarda.decide(_bash(comando), config_dir="/cfg") is None, comando
