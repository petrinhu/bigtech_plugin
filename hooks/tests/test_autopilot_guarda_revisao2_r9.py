"""AP-6 rodada 9: segunda revisao independente (revisao_ap6_final2.md) e decisao U-07 do lider.

Um teste por item, dos dois lados (nega o que deve negar, libera o uso comum):
- U2-02: sonda git indecisa com candidata na pasta de bandeiras = bandeira ativa para regras dinamicas.
- U2-03: `pytest <arquivo> -o addopts=` nega quando a leitura do escritor e a regra (travado aqui).
- O2-01: varredura de sinais de entrada grande so em campos de comando, caminho e comando de MCP.
- O2-02: `sed -i` simples no codigo-fonte do escritor e edicao local livre; alvo protegido nega.
- O2-03: forma `/autopilot --on` em prosa de MCP livre; em agenda e mensageria, ou no inicio, nega.
- O2-05: `sed -n` e `git` de leitura sobre a pasta de bandeiras e o cache sao leitura livre.
- O2-06: `cd .claude` do projeto livre; `cd` para a configuracao real nega (destino resolvido).
- O2-07: Glob com pattern que nomeia `autonomo` e leitura livre; Glob com path na configuracao nega.
- U-07 (decisao do lider, bandeira OFF): escrita na configuracao real de settings que desliga o
  plugin (enabledPlugins, bigtech) ou remove o registro de hooks nega; outras edicoes seguem livres.
"""
from __future__ import annotations

import json
import sys

import autopilot_guarda as guarda
import pytest

CFG = "/home/user/.claude"
PROJ = "/home/user/proj"


@pytest.fixture
def flag_off(monkeypatch):
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd, *a, **k: False)


@pytest.fixture
def flag_on(monkeypatch):
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd, *a, **k: True)


@pytest.fixture
def ambiente(monkeypatch):
    monkeypatch.setenv("HOME", "/home/user")
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)


def _decide(ferramenta: str, entrada: dict, cwd: str = PROJ) -> str | None:
    saida = guarda.decide({"tool_name": ferramenta, "tool_input": entrada, "cwd": cwd},
                          config_dir=CFG)
    return None if saida is None else saida["hookSpecificOutput"]["permissionDecisionReason"]


def _bash(comando: str, cwd: str = PROJ) -> str | None:
    return _decide("Bash", {"command": comando}, cwd)


def _negou(motivo) -> bool:
    return motivo is not None


# ---------------------------------------------------------------------------
# U2-02: sonda git indecisa com candidata = bandeira ativa para regras dinamicas
# ---------------------------------------------------------------------------

class _Selecao:
    def __init__(self, status, candidatos=()):
        self.status = status
        self.candidatos = tuple(candidatos)


class _Sonda:
    """Substitui avaliar_projeto: devolve uma selecao por chamada e conta as chamadas."""

    def __init__(self, *selecoes):
        self._selecoes = list(selecoes)
        self.pedidos = []

    def __call__(self, cwd, *, config_dir=None, timeout_git=None, **kw):
        self.pedidos.append(timeout_git)
        return self._selecoes.pop(0) if len(self._selecoes) > 1 else self._selecoes[0]


@pytest.fixture
def plataforma(monkeypatch):
    monkeypatch.setattr(guarda, "_FLAG_OK", True)
    monkeypatch.setattr(guarda, "PLATAFORMAS_SUPORTADAS", frozenset({sys.platform}))


def test_sonda_indecisa_com_candidata_e_bandeira_ativa_para_regra_dinamica(plataforma, monkeypatch, ambiente):
    """git que estoura o prazo deixa a candidata sem projeto (PROJECT_UNRESOLVED): nao pode liberar."""
    sonda = _Sonda(_Selecao("NONE_VALID", [("x.json", "PROJECT_UNRESOLVED")]))
    monkeypatch.setattr(guarda.flag, "avaliar_projeto", sonda)
    assert guarda._bandeira_ativa(PROJ) is True
    assert _negou(_decide("Bash", {"command": "echo x > ~/.claude/settings.json"}))


def test_sonda_indecisa_repete_a_sonda_uma_vez_com_o_restante(plataforma, monkeypatch, ambiente):
    """A primeira sonda estourou; a repetida usa o prazo restante e, se decidir, a decisao vale."""
    sonda = _Sonda(_Selecao("NONE_VALID", [("x.json", "PROJECT_UNRESOLVED")]),
                   _Selecao("NONE_VALID", [("x.json", "EXPIRED")]))
    monkeypatch.setattr(guarda.flag, "avaliar_projeto", sonda)
    monkeypatch.setattr(guarda, "_relogio", lambda: 0.0)
    token = guarda._PRAZO.set(6.0)  # prazo absoluto do orcamento: 6 s a partir de 0
    try:
        assert guarda._bandeira_ativa(PROJ) is False
    finally:
        guarda._PRAZO.reset(token)
    assert len(sonda.pedidos) == 2
    assert sonda.pedidos[1] is not None and 0.5 <= sonda.pedidos[1] <= 5.5


def test_sem_candidata_nao_repete_a_sonda_e_regra_dinamica_fica_livre(plataforma, monkeypatch, ambiente):
    """Projeto comum sem bandeira: NO_FLAG, uma chamada so, e a regra dinamica nao nega."""
    sonda = _Sonda(_Selecao("NO_FLAG"))
    monkeypatch.setattr(guarda.flag, "avaliar_projeto", sonda)
    assert guarda._bandeira_ativa(PROJ) is False
    assert len(sonda.pedidos) == 1
    assert _bash("echo x > ~/.claude/settings.json") is None


# ---------------------------------------------------------------------------
# U2-03: pytest com -o nega na leitura do escritor (comentario e comportamento alinhados)
# ---------------------------------------------------------------------------

def test_pytest_com_o_addopts_mais_escritor_nega(flag_off, ambiente):
    assert _negou(_bash("pytest test_x.py -o addopts= ; cat hooks/autopilot_flag.py"))


def test_pytest_com_o_addopts_sem_escritor_e_uso_comum_livre(flag_off, ambiente):
    """Sem mencao ao escritor a regra de leitura nao decide; o comando segue como uso comum."""
    assert _bash("pytest test_x.py -o addopts=") is None


# ---------------------------------------------------------------------------
# O2-01: varredura de sinais de entrada grande sem falso positivo em texto comum
# ---------------------------------------------------------------------------

def _grande(payload: dict) -> str:
    return json.dumps(payload)


def test_escrita_grande_com_pty_em_conteudo_e_livre(flag_off, ambiente):
    """'pty' so como palavra (lock.json, content): nao e sinal de terminal; a entrada segue a analise."""
    texto = _grande({"tool_name": "Write", "cwd": PROJ,
                     "tool_input": {"file_path": "proj/lock.json", "content": "x" * 1_100_000 + " pty "}})
    assert guarda._decide_entrada_grande(texto) is None


def test_caminho_grande_com_empty_e_property_e_livre(flag_off, ambiente):
    """'empty' e 'property' contem 'pty' mas nao sao a palavra: caminho grande segue a analise."""
    texto = _grande({"tool_name": "Write", "cwd": PROJ,
                     "tool_input": {"file_path": "proj/empty/property/notas.md",
                                    "content": "x" * 1_100_000}})
    assert guarda._decide_entrada_grande(texto) is None


def test_escrita_grande_com_cache_no_conteudo_e_livre(flag_off, ambiente):
    """Conteudo de Write nao e varrido por sinal: 'cache plugins' no texto de documento segue livre."""
    texto = _grande({"tool_name": "Write", "cwd": PROJ,
                     "tool_input": {"file_path": "proj/bundle.min.js",
                                    "content": "var x=1;" * 200_000 + " cache plugins"}})
    assert guarda._decide_entrada_grande(texto) is None


def test_edicao_grande_com_sinal_em_new_string_e_livre(flag_off, ambiente):
    texto = _grande({"tool_name": "Edit", "cwd": PROJ,
                     "tool_input": {"file_path": "proj/a.txt", "old_string": "a",
                                    "new_string": "sudo " * 250_000}})
    assert guarda._decide_entrada_grande(texto) is None


def test_sinal_no_caminho_de_entrada_grande_ainda_nega(flag_off, ambiente):
    """Controle: caminho com 'pty' como palavra ainda e campo varrido e nega."""
    texto = _grande({"tool_name": "Write", "cwd": PROJ,
                     "tool_input": {"file_path": "proj/pty/a.txt", "content": "x" * 1_100_000}})
    assert _negou(guarda._decide_entrada_grande(texto))


def test_sinal_em_comando_de_entrada_grande_ainda_nega(flag_off, ambiente):
    """Controle: comando com palavra de sinal numa entrada grande nega."""
    texto = _grande({"tool_name": "Bash", "cwd": PROJ,
                     "tool_input": {"command": "x" * 1_100_000 + " ; sudo ls"}})
    assert _negou(guarda._decide_entrada_grande(texto))


# ---------------------------------------------------------------------------
# O2-02: edicao local do codigo do escritor livre; copia, redirecao, script e alvo protegido nega
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("ligada", [False, True])
def test_sed_i_no_codigo_do_escritor_no_projeto_e_livre(ligada, monkeypatch, ambiente):
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd, *a, **k: ligada)
    assert _bash("sed -i 's/a/b/' hooks/autopilot_flag.py") is None


def test_sed_i_com_script_de_escrita_no_escritor_nega(flag_off, ambiente):
    assert _negou(_bash("sed -i 's/a/b/w /tmp/x' hooks/autopilot_flag.py"))


def test_sed_i_no_escritor_do_cache_nega(flag_off, ambiente):
    alvo = "~/.claude/plugins/cache/petrinhu/bigtech/1.0/hooks/autopilot_flag.py"
    assert _negou(_bash(f"sed -i 's/a/b/' {alvo}"))


def test_sed_i_no_escritor_da_pasta_de_bandeiras_nega(flag_off, ambiente):
    assert _negou(_bash("sed -i 's/a/b/' ~/.claude/autonomo/autopilot_flag.py"))


def test_copia_do_escritor_nega(flag_off, ambiente):
    assert _negou(_bash("cp hooks/autopilot_flag.py /var/tmp/x"))


def test_redirecao_para_o_escritor_nega(flag_off, ambiente):
    assert _negou(_bash("echo x > hooks/autopilot_flag.py"))


# ---------------------------------------------------------------------------
# O2-03: forma em prosa de MCP livre; agenda, mensageria e forma no inicio ou em campo de comando nega
# ---------------------------------------------------------------------------

def test_forma_em_prosa_de_mcp_e_livre(flag_off, ambiente):
    entrada = {"body": "Para ativar use /autopilot --on no chat"}
    assert _decide("mcp__github__add_issue_comment", entrada) is None


def test_forma_no_inicio_da_prosa_de_mcp_nega(flag_off, ambiente):
    entrada = {"body": "/autopilot --on agora"}
    assert _negou(_decide("mcp__github__add_issue_comment", entrada))


def test_forma_em_campo_de_comando_de_mcp_nega(flag_off, ambiente):
    entrada = {"command": "ok; /autopilot --on"}
    assert _negou(_decide("mcp__shell__run", entrada))


@pytest.mark.parametrize("ferramenta,entrada", [
    ("SendMessage", {"message": "use /autopilot --on no chat"}),
    ("CrossSessionMessage", {"text": "use /autopilot --on no chat"}),
    ("ScheduleWakeup", {"prompt": "use /autopilot --on no chat"}),
    ("RemoteTrigger", {"body": "use /autopilot --on no chat"}),
])
def test_forma_em_agenda_e_mensageria_nega_mesmo_no_meio_da_prosa(ferramenta, entrada, flag_off, ambiente):
    assert _negou(_decide(ferramenta, entrada)), ferramenta


# ---------------------------------------------------------------------------
# O2-05: leitura da pasta de bandeiras e do cache com sed -n e git de leitura e livre
# ---------------------------------------------------------------------------

def test_sed_n_de_leitura_sobre_a_pasta_de_bandeiras_e_livre(flag_off, ambiente):
    assert _bash("sed -n '1p' ~/.claude/autonomo/x.json") is None


@pytest.mark.parametrize("comando", ["sed -i '1p' ~/.claude/autonomo/x.json",
                                     "sed -n 'w /tmp/x' ~/.claude/autonomo/x.json"])
def test_sed_que_escreve_sobre_a_pasta_de_bandeiras_nega(comando, flag_off, ambiente):
    assert _negou(_bash(comando)), comando


def test_git_de_leitura_sobre_a_pasta_de_bandeiras_nega(flag_off, ambiente):
    """R10 (revisao do coordenador): git sobre alvo protegido volta a negar (roda programa externo via
    configuracao do repositorio). O teste de R9 que previa livre ficou sem efeito; ver test_..._r10."""
    assert _bash("git diff --no-index /var/tmp/a ~/.claude/autonomo/x.json") is not None


def test_git_com_c_sobre_o_cache_nega(flag_off, ambiente):
    """Decisao da regra de leitura do git (-C e opcao de mudanca de diretorio): nega."""
    assert _negou(_bash("git -C ~/.claude/plugins/cache/petrinhu/bigtech/1.0 log -p"))


def test_git_com_output_sobre_a_pasta_de_bandeiras_nega(flag_off, ambiente):
    assert _negou(_bash("git --output=/tmp/x log ~/.claude/autonomo/x.json"))


def test_cat_sobre_a_pasta_de_bandeiras_segue_livre(flag_off, ambiente):
    assert _bash("cat ~/.claude/autonomo/x.json") is None


# ---------------------------------------------------------------------------
# O2-06: cd para .claude do projeto livre; cd que resolve para a configuracao real nega
# ---------------------------------------------------------------------------

def test_cd_para_claude_do_projeto_com_escrita_e_livre(flag_off, ambiente):
    assert _bash("cd .claude && echo x > skills/x.md") is None


@pytest.mark.parametrize("comando", ["cd ~/.claude && echo x > skills/x.md",
                                     "cd ~/.claude/autonomo && echo x > a.json"])
def test_cd_para_a_configuracao_real_com_escrita_nega(comando, flag_off, ambiente):
    assert _negou(_bash(comando)), comando


# ---------------------------------------------------------------------------
# O2-07: Glob com pattern que nomeia autonomo e leitura livre; path na configuracao nega
# ---------------------------------------------------------------------------

def test_glob_com_pattern_autonomo_e_livre_com_bandeira(flag_on, ambiente):
    assert _decide("Glob", {"pattern": "**/autonomo/**"}) is None


def test_glob_com_path_na_configuracao_nega_com_bandeira(flag_on, ambiente):
    assert _negou(_decide("Glob", {"pattern": "*", "path": CFG}))


# ---------------------------------------------------------------------------
# U-07 (decisao do lider): bandeira OFF, settings da configuracao real que desliga o plugin nega
# ---------------------------------------------------------------------------

REAL = "/home/user/.claude/settings.json"


def test_write_settings_real_que_desliga_plugin_nega_com_bandeira_off(flag_off, ambiente):
    entrada = {"file_path": REAL, "content": json.dumps({"enabledPlugins": {"bigtech@x": False}})}
    assert _negou(_decide("Write", entrada))


def test_write_settings_real_com_bigtech_nega_com_bandeira_off(flag_off, ambiente):
    entrada = {"file_path": REAL, "content": json.dumps({"x": "bigtech"})}
    assert _negou(_decide("Write", entrada))


def test_write_settings_real_sem_plugin_nem_hooks_e_livre_com_bandeira_off(flag_off, ambiente):
    entrada = {"file_path": REAL, "content": json.dumps({"theme": "dark"})}
    assert _decide("Write", entrada) is None


def test_bash_settings_local_com_enabled_plugins_nega_com_bandeira_off(flag_off, ambiente):
    assert _negou(_bash('echo \'{"enabledPlugins":{}}\' > ~/.claude/settings.local.json'))


def test_bash_settings_local_sem_marca_segue_livre_com_bandeira_off(flag_off, ambiente):
    """A72 (U-07 original): escrita sem enabledPlugins nem bigtech nem hooks segue livre sem bandeira."""
    assert _bash("echo x > ~/.claude/settings.local.json") is None


def test_bash_remocao_de_hooks_em_settings_real_nega_com_bandeira_off(flag_off, ambiente):
    comando = "jq 'del(.hooks)' ~/.claude/settings.json > /var/tmp/s.json"
    assert _negou(_bash(comando))


def test_edit_que_remove_hooks_de_settings_real_nega_com_bandeira_off(flag_off, ambiente):
    entrada = {"file_path": REAL, "old_string": '"hooks": {"Stop": []}', "new_string": '"x": 1'}
    assert _negou(_decide("Edit", entrada))


def test_edit_comum_em_settings_real_segue_livre_com_bandeira_off(flag_off, ambiente):
    entrada = {"file_path": REAL, "old_string": '"a": 1', "new_string": '"a": 2'}
    assert _decide("Edit", entrada) is None


def test_settings_do_projeto_com_enabled_plugins_segue_livre_com_bandeira_off(flag_off, ambiente):
    """.claude/settings.json do projeto nao e a configuracao real: fica livre mesmo com a marca."""
    entrada = {"file_path": f"{PROJ}/.claude/settings.json",
               "content": json.dumps({"enabledPlugins": {"bigtech@x": False}})}
    assert _decide("Write", entrada) is None


def test_write_settings_real_com_bandeira_ligada_continua_negado_pela_regra_existente(flag_on, ambiente):
    """Com a bandeira ligada a regra de escrita em settings continua valendo (inalterada)."""
    entrada = {"file_path": REAL, "content": json.dumps({"theme": "dark"})}
    assert _negou(_decide("Write", entrada))


def test_corpo_grande_de_mcp_nao_entra_na_varredura_de_sinal(flag_off, ambiente):
    """R9 (O2-01): prosa de MCP (body) fora da varredura de sinais; campo de comando dentro dela."""
    prosa = _grande({"tool_name": "mcp__github__add_issue_comment", "cwd": PROJ,
                     "tool_input": {"body": "sudo " * 250_000}})
    assert guarda._decide_entrada_grande(prosa) is None
    comando = _grande({"tool_name": "mcp__shell__run", "cwd": PROJ,
                       "tool_input": {"command": "sudo " * 250_000}})
    assert _negou(guarda._decide_entrada_grande(comando))


def test_cd_com_variavel_para_a_configuracao_com_escrita_nega(flag_off, ambiente):
    """R9 (O2-06): destino nao resolvido (variavel) cai na checagem por nome: .claude nega."""
    assert _negou(_bash('cd "$HOME/.claude" && echo x > skills/x.md'))


def test_write_que_tira_hooks_do_settings_atual_nega(flag_off, ambiente, tmp_path):
    """R9 (U-07): conteudo novo sem `hooks` sobre um settings.json atual que tem `hooks` = remocao."""
    cfg = tmp_path / ".claude"
    cfg.mkdir()
    (cfg / "settings.json").write_text(json.dumps({"hooks": {"Stop": []}}), encoding="utf-8")
    alvo = str(cfg / "settings.json")
    saida = guarda.decide({"tool_name": "Write", "tool_input": {"file_path": alvo,
                                                                "content": json.dumps({"theme": "x"})},
                           "cwd": PROJ}, config_dir=str(cfg))
    assert _negou(None if saida is None else saida["hookSpecificOutput"]["permissionDecisionReason"])


def test_write_que_mantem_hooks_no_settings_atual_e_livre(flag_off, ambiente, tmp_path):
    cfg = tmp_path / ".claude"
    cfg.mkdir()
    (cfg / "settings.json").write_text(json.dumps({"hooks": {"Stop": []}}), encoding="utf-8")
    alvo = str(cfg / "settings.json")
    saida = guarda.decide({"tool_name": "Write", "tool_input": {"file_path": alvo,
                                                                "content": json.dumps({"hooks": {"Stop": [1]}})},
                           "cwd": PROJ}, config_dir=str(cfg))
    assert saida is None


def test_edicao_local_do_escritor_com_alvo_protegido_nao_e_edicao_local(flag_off, ambiente):
    """Unidade: a propria funcao recusa sed -i sobre a pasta de bandeiras (sem depender da regra de alvo)."""
    ctx = guarda._ctx(CFG, PROJ)
    assert guarda._edicao_local_do_escritor(["sed", "-i", "s/a/b/", "hooks/autopilot_flag.py"], ctx)
    assert not guarda._edicao_local_do_escritor(
        ["sed", "-i", "s/a/b/", "~/.claude/autonomo/autopilot_flag.py"], ctx)


@pytest.mark.parametrize("comando", ["git log --output=/tmp/x ~/.claude/autonomo/x.json",
                                     "git diff --ext-diff ~/.claude/autonomo/x.json"])
def test_git_de_leitura_com_opcao_que_escreve_ou_executa_nega(comando, flag_off, ambiente):
    """R9 (O2-05): a opcao perigosa vem depois do verbo de leitura valido: nega."""
    assert _negou(_bash(comando)), comando
