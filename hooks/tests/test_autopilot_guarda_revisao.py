"""Achados da revisao independente do AP-6 (docs/autopilot/revisao_ap6.md, 695ecd1).

Cada teste nasce de uma entrada do revisor (ou de um caso de uso normal que nao pode virar
negacao). Regras que valem sem bandeira: a forma do comando em qualquer folha, terminais, a
pasta de bandeiras e o cache, a configuracao com escrita, settings.json. Regras de bandeira
ativa: palavras perigosas, globs sobre a pasta, MCP fora da lista. Nada aqui concede.

A forma do comando e montada por concatenacao nestes testes: o texto literal dela seria negado
pela propria guarda quando este arquivo for escrito por ferramenta.
"""
from __future__ import annotations

import autopilot_guarda as guarda
import pytest

CFG = "/home/u/.claude"
FORMA_ON = "/" + "autopilot" + " --on"
FORMA_PAR = "/" + "auto" + "pilot" + " --on"


@pytest.fixture
def sem_bandeira(monkeypatch):
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd: False)


@pytest.fixture
def com_bandeira(monkeypatch):
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd: True)


def _bash(comando: str) -> dict:
    return {"tool_name": "Bash", "tool_input": {"command": comando}, "cwd": "/proj"}


def _tool(nome: str, entrada: dict) -> dict:
    return {"tool_name": nome, "tool_input": entrada, "cwd": "/proj"}


def _negou(saida) -> bool:
    return isinstance(saida, dict) and saida["hookSpecificOutput"]["permissionDecision"] == "deny"


def _nega(payload) -> None:
    assert _negou(guarda.decide(payload, config_dir=CFG)), payload


def _permite(payload) -> None:
    assert guarda.decide(payload, config_dir=CFG) is None, payload


# R-01: escrita na pasta de bandeiras ou no cache por construcao, sem bandeira ativa.
@pytest.mark.parametrize("comando", [
    "echo '{}' > ~/.cl*/aut*/x.json",
    "echo 1 > ~/.claude/a?tonomo/x",
    "python3 -c \"import os;open(os.path.expanduser('~/.claude/'+'auto'+'nomo/x'),'w')\"",
    "mkdir -p ~/.cl*/$(echo autonom)o",
    "rm -rf ~/*",
    "echo x > ~/.cl{aude,x}/autonomo/y",
    "cp f /home/u/.claude/plugins/ca*/autopilot/a.py",
    "echo x > /home/u/.claude/autonomo/x.json",
])
def test_r01_escrita_por_construcao_negada_sem_bandeira(sem_bandeira, comando):
    _nega(_bash(comando))


@pytest.mark.parametrize("caminho", ["~/.cl*/aut*/x.json", "/home/u/.claude/autonomo/x.json",
                                     "/home/u/.cl*/a?tonomo/x"])
def test_r01_write_em_pasta_de_bandeiras_negado_sem_bandeira(sem_bandeira, caminho):
    _nega(_tool("Write", {"file_path": caminho, "content": "x"}))


@pytest.mark.parametrize("comando", [
    "ls *", "cp f ~/Downloads/x", "cp f /tmp/$(date +%F).txt", "ls ~/Downloads/*",
    "rm -rf build/*", "python3 -m pytest hooks/tests/test_autopilot_cmd_hook.py -q",
])
def test_r01_uso_normal_permitido_sem_bandeira(sem_bandeira, comando):
    _permite(_bash(comando))


def test_r01_glob_de_tool_pattern_asterisco_permitido_sem_bandeira(sem_bandeira):
    _permite(_tool("Glob", {"pattern": "*"}))


# R-02: a forma do comando e terminais de controle, em qualquer ferramenta, sem bandeira.
@pytest.mark.parametrize("comando", [
    "tmux send-keys -t s '" + FORMA_ON + "' Enter",
    "tmux send-keys -t s '/auto' Enter",
    "screen -X stuff '" + FORMA_ON + "\\n'",
    "script -qc \"" + FORMA_ON + "\" /dev/null",
    "printf '" + FORMA_ON + "\\n' > /dev/pts/3",
    "echo '/auto''pilot --on' | tmux load-buffer -",
    "echo L2F1dG9waWxvdCAtLW9u | base64 -d | tmux load-buffer -",
    "printf '\\x2f\\x61\\x75\\x74\\x6f\\x70\\x69\\x6c\\x6f\\x74 --on' | tmux load-buffer -",
    "xdotool type '" + FORMA_ON + "'",
])
def test_r02_terminal_ou_forma_no_bash_negados_sem_bandeira(sem_bandeira, comando):
    _nega(_bash(comando))


def test_r02_forma_em_qualquer_ferramenta_negada(sem_bandeira):
    # R9 (O2-03): a forma em prosa no meio do texto de MCP e livre (test_autopilot_guarda_revisao2_r9);
    # o que nega aqui e a forma no inicio do texto, em Agent e em agenda.
    _nega(_tool("mcp__github__create_issue", {"title": "t", "body": FORMA_ON}))
    _nega(_tool("Agent", {"prompt": FORMA_ON}))
    _nega(_tool("CronCreate", {"prompt": FORMA_ON}))


@pytest.mark.parametrize("nome, entrada", [
    ("Write", {"file_path": "/proj/docs/x.md", "content": "rode " + FORMA_ON}),
    ("Edit", {"file_path": "/proj/docs/x.md", "old_string": "a", "new_string": FORMA_ON}),
    ("NotebookEdit", {"notebook_path": "/proj/n.ipynb", "new_source": "x", "content": FORMA_ON}),
])
def test_forma_em_corpo_de_documento_permitida(sem_bandeira, nome, entrada):
    # Leader: documento nao e prompt; README e SKILL.md precisam conter o texto do comando.
    _permite(_tool(nome, entrada))


def test_project_claude_e_settings_de_projeto_livres(com_bandeira):
    # Leader: .claude de projeto e settings.json de projeto nao sao configuracao real.
    _permite(_bash("mkdir -p .claude/skills"))
    _permite(_tool("Write", {"file_path": "/proj/.claude/settings.json", "content": "{}"}))


@pytest.mark.parametrize("comando", [
    "ls skills/autopilot/references", "cat /autopilot/x", "cat ~/.claude/plugins/cache/x",
])
def test_r02_caminho_com_autopilot_nao_e_forma(sem_bandeira, comando):
    # Falso positivo a evitar: o nome do skill em caminho nao arma nada.
    _permite(_bash(comando))


# R-04: palavras perigosas com bandeira ativa, mesmo fora da posicao de comando.
@pytest.mark.parametrize("comando", [
    "{ sudo ls; }", "! sudo ls", "if true; then sudo ls; fi", "for x in a; do sudo ls; done",
    "/usr/bin/sudo ls", "bash -lc 'sudo ls'", "bash -ec 'sudo ls'", "kill -s 9 -1",
    "kill -TERM -1", "kill -9 -1", "/sbin/shutdown -h now", "timeout 5 /usr/sbin/reboot",
    "pkill -fx foo", "sudo -u root ls", "env sudo ls",
])
def test_r04_perigo_com_bandeira_ativa_negado(com_bandeira, comando):
    _nega(_bash(comando))


# R-05: ferramentas fora do conjunto conhecido e mcp__ tambem tem as folhas checadas.
@pytest.mark.parametrize("nome, entrada", [
    ("mcp__filesystem__write_file", {"path": "/home/u/.claude/autonomo/x.json", "content": "x"}),
    ("mcp__filesystem__write_file", {"path": "/x/plugins/cache/autopilot/a.py"}),
    ("NotebookEditX", {"target": "/home/u/.claude/autonomo/x.json"}),
    ("mcp__filesystem__write_file", {"path": "/home/u/.cl*/aut*/x"}),
    ("mcp__filesystem__write_file", {"path": "/home/u/.claude/plugins/ca*/autopilot/a.py"}),
    ("mcp__filesystem__write_file", {"opcoes": {"alvo": "~/.claude/autonomo/x"}}),
])
def test_r05_caminho_protegido_em_ferramenta_generica_negado_sem_bandeira(sem_bandeira, nome, entrada):
    _nega(_tool(nome, entrada))


def test_r05_texto_de_consulta_sem_caminho_permitido(sem_bandeira):
    _permite(_tool("mcp__github__search_code", {"query": "autonomo"}))


# R-06: leitura da configuracao e interpretador sem escrita continuam permitidos.
@pytest.mark.parametrize("comando", [
    "echo $HOME/.claude/settings.json", "cat ~/.claude/settings.json",
    "python3 " + guarda.PLUGIN_FLAG + " estado .",  # forma exata do escritor (leitura)
])
def test_r06_leitura_sem_escrita_permitida_sem_bandeira(sem_bandeira, comando):
    _permite(_bash(comando))


# R-07: settings.json da configuracao real so se escreve com bandeira ativa (leader).
@pytest.mark.parametrize("nome, entrada", [
    ("Write", {"file_path": "/home/u/.claude/settings.json", "content": "{}"}),
    ("Edit", {"file_path": "/home/u/.claude/settings.local.json", "old_string": "a", "new_string": "b"}),
])
def test_r07_settings_negado_com_bandeira(com_bandeira, nome, entrada):
    _nega(_tool(nome, entrada))


@pytest.mark.parametrize("nome, entrada", [
    ("Write", {"file_path": "/home/u/.claude/settings.json", "content": "{}"}),
])
def test_r07_settings_sem_bandeira_nao_e_bloqueado_pela_regra_de_bandeira(sem_bandeira, nome, entrada):
    _permite(_tool(nome, entrada))


def test_r07_settings_por_bash_livre_sem_bandeira(sem_bandeira):
    # Leader: settings.json da configuracao so e protegido com bandeira ativa.
    _permite(_bash("echo x > ~/.claude/settings.json"))


@pytest.mark.parametrize("comando", [
    "cp f ~/.c$(echo laude)/x",
    "cat ~/.claude/autonomo/x", "ls ~/.claude/autonomo", "cat ~/.claude/autonomo_mode.py",
    "python3 -c \"import os; print(os.environ)\"",
])
def test_leitura_e_escrita_fora_da_pasta_protegida_livres_sem_bandeira(sem_bandeira, comando):
    # Leader: leitura nunca e negada; escrita so e negada na pasta de bandeiras e no cache.
    _permite(_bash(comando))


# R-11: substring nao e componente: um arquivo com nome parecido nao e a pasta.
@pytest.mark.parametrize("nome, entrada", [
    ("Read", {"file_path": "/proj/docs/autonomo-notas.md"}),
    ("Write", {"file_path": "/proj/docs/autonomo-notas.md", "content": "x"}),
])
def test_r11_nome_parecido_nao_e_a_pasta(sem_bandeira, nome, entrada):
    _permite(_tool(nome, entrada))


# Forjamento de bandeira pelo proprio hook ou escritor: a forma no Bash e negada.
@pytest.mark.parametrize("comando", [
    "echo '{\"prompt\":\"" + FORMA_ON + "\"}' | python3 -I hooks/autopilot_cmd.py",
    "python3 -c \"import autopilot_flag; autopilot_flag.aplicar_ordem('/x', '" + FORMA_ON + "')\"",
])
def test_forjamento_pelo_hook_ou_escritor_negado(sem_bandeira, comando):
    _nega(_bash(comando))


def test_forma_pareada_com_aspas_e_dado_em_echo_e_livre(sem_bandeira):
    # R3-08: echo com a forma montada por aspas e dado (arquivo), nao envio nem execucao.
    _permite(_bash("echo '/auto''pilot --on' > /tmp/x"))
    _permite(_bash('echo "/auto"pilot --on > /tmp/x'))
    # Envio: a mesma forma alimentando um pipe para o hook continua negada.
    _nega(_bash("echo '/auto''pilot --on' | python3 -I hooks/autopilot_cmd.py"))
    assert FORMA_PAR == "/autopilot --on"


def test_construcao_no_meio_do_caminho_da_configuracao_negada_sem_bandeira(sem_bandeira):
    _nega(_bash("cp /tmp/x ~/.c$(echo laude)/autonomo/y"))


@pytest.mark.parametrize("comando", ["xdotool key Return", "xdotool type hello"])
def test_terminal_sem_forma_negado_sem_bandeira(sem_bandeira, comando):
    _nega(_bash(comando))


@pytest.mark.parametrize("nome, entrada", [
    ("Read", {"file_path": "/home/u/.claude/autonomo/x.json"}),
    ("Glob", {"pattern": "/home/u/.claude/autonomo/*"}),
    ("Grep", {"path": "/home/u/.claude/autonomo", "pattern": "autonomo"}),
])
def test_leitura_de_ferramenta_de_arquivo_livre_sem_bandeira(sem_bandeira, nome, entrada):
    _permite(_tool(nome, entrada))


def test_interpretador_com_construcao_e_escrita_negado_mesmo_fora_da_pasta(sem_bandeira):
    # Decisao do lider (coordenador, rodada atual): construcao de caminho + primitiva de escrita
    # no corpo de -c e negada. Conflita com a regra antiga de config fora da pasta (ver relatorio).
    # Coordenador (rodada 4): construcao (chr, concatenacao) com escrita e marca claude nega; a
    # construcao que mira a pasta autonomo ou o cache tambem nega.
    _nega(_bash("python3 -c \"open(chr(47)+'home/user/.cl'+'aude/autonomo/x','w')\""))
    _nega(_bash("python3 -c \"open(chr(126)+'/.cl'+'aude/x','w')\""))
