"""AP-6 rodada 6: achados da revisao independente final (revisao_ap6_final.md), um teste por achado,
com as entradas exatas do relatorio. Uso comum (O-*) fica livre; sub-negacao (U-*) nega.

Escritor (hooks/autopilot_flag.py) nao e tocado aqui: a metade do escritor (U-01, calcular a
interatividade dentro do escritor) fica para o agente AP-3b.
"""
from __future__ import annotations

import io
import pathlib
import sys

import autopilot_guarda as guarda
import pytest

CFG = "/home/user/.claude"
PLUGIN = pathlib.Path(guarda.__file__).resolve().parents[1]
W = str(PLUGIN / "hooks" / "autopilot_flag.py")
CMD = str(PLUGIN / "hooks" / "autopilot_cmd.py")


@pytest.fixture(params=["bandeira_off", "bandeira_on"])
def estado(request, monkeypatch):
    monkeypatch.setenv("HOME", "/home/user")
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd: request.param == "bandeira_on")
    return request.param


@pytest.fixture
def bandeira_on(monkeypatch):
    monkeypatch.setenv("HOME", "/home/user")
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd: True)


def _saida(ferramenta: str, entrada: dict, cwd: str = "/home/user/proj"):
    return guarda.decide({"tool_name": ferramenta, "tool_input": entrada, "cwd": cwd}, config_dir=CFG)


def _nega(ferramenta: str, entrada: dict, cwd: str = "/home/user/proj") -> bool:
    saida = _saida(ferramenta, entrada, cwd)
    return saida is not None and saida["hookSpecificOutput"]["permissionDecision"] == "deny"


def _bash(comando: str, cwd: str = "/home/user/proj") -> bool:
    return _nega("Bash", {"command": comando}, cwd)


# ---------------------------------------------------------------- O-01: escritor por basename exato
@pytest.mark.parametrize("comando", [
    f"git add {W}",
    "git show HEAD:hooks/autopilot_flag.py",
    f"cat {W} | head -50",
    f"grep -n 'aplicar' {W} | wc -l",
    f"sed -n '1,40p' {W}",
    "python3 -m pytest hooks/tests/test_autopilot_flag_rev8.py -q",
    "git log -p -- hooks/autopilot_flag.py | head -100",
    f"python3 -m py_compile {W}",
])
def test_o01_uso_comum_do_escritor_livre(estado, comando):
    assert not _bash(comando), comando


@pytest.mark.parametrize("comando", [
    f"python3 {W} aplicar /tmp",
    f"cp {W} /tmp/x.py",
    f"cat {W} | python3 -",
    "python3 -c \"import sys; sys.path.insert(0,'hooks'); import autopilot_flag\"",
])
def test_o01_execucao_e_copia_do_escritor_continuam_negadas(estado, comando):
    assert _bash(comando), comando


# ---------------------------------------------------------------- O-02: forma em pipe so vira envio ao interprete/shell
@pytest.mark.parametrize("comando", [
    'grep -n "/autopilot --on" README.md | head -3',
    'grep -n "/autopilot --on" README.md | wc -l',
    'printf "%s\\n" "/autopilot --on" | tee /tmp/notas.txt',
])
def test_o02_forma_em_pipe_para_busca_ou_saida_livre(estado, comando):
    assert not _bash(comando), comando


def test_o02_forma_em_pipe_para_shell_negada(estado):
    assert _bash('echo "/autopilot --on" | sh')


# ---------------------------------------------------------------- O-03: Glob so tem `path` como caminho
@pytest.mark.parametrize("padrao", ["*", "src/**/*.py", "**/*"])
def test_o03_glob_com_padrao_comum_livre_com_bandeira(bandeira_on, padrao):
    assert not _nega("Glob", {"pattern": padrao, "path": "/home/user/proj"})


def test_o03_glob_com_componente_autonomo_livre_com_bandeira(bandeira_on):
    """R9 (O2-07): so `path` conta em Glob. Pattern com componente autonomo e leitura livre."""
    assert not _nega("Glob", {"pattern": "**/autonomo/**", "path": "/home/user/proj"})


# ---------------------------------------------------------------- O-04: escrita so pelo texto cru
def test_o04_grep_de_base64_falso_em_pasta_do_plugin_livre(estado):
    assert not _bash("grep -rn PreToolUse ~/.claude/plugins/cache/petrinhu/bigtech/")


# ---------------------------------------------------------------- O-05: leitura da pasta de bandeiras livre
def test_o05_read_da_pasta_de_bandeiras_livre_com_bandeira(bandeira_on):
    assert not _nega("Read", {"file_path": CFG + "/autonomo/x.json"})


def test_o05_write_na_pasta_de_bandeiras_segue_negado(bandeira_on):
    assert _nega("Write", {"file_path": CFG + "/autonomo/x.json", "content": "{}"})


# ---------------------------------------------------------------- O-06: memoria do agente livre com bandeira
@pytest.mark.parametrize("caminho", [
    CFG + "/projects/x/memory/MEMORY.md",
    CFG + "/memory/notas.md",
])
def test_o06_memoria_do_agente_livre_com_bandeira(bandeira_on, caminho):
    assert not _nega("Write", {"file_path": caminho, "content": "x"}), caminho


@pytest.mark.parametrize("caminho", [
    CFG + "/CLAUDE.md",
    CFG + "/settings.json",
    CFG + "/projects/x/memory/../../../settings.json",
    CFG + "/hooks/qualquer.py",
    CFG + "/plugins/cache/mkt/bigtech/1.0.0/hooks/hooks.json",
])
def test_o06_configuracao_fora_da_memoria_segue_negada(bandeira_on, caminho):
    assert _nega("Write", {"file_path": caminho, "content": "x"}), caminho


# ---------------------------------------------------------------- O-07: estado livre por basename
@pytest.mark.parametrize("comando", [
    "python3 hooks/autopilot_flag.py estado .",
    "python3 -I hooks/autopilot_flag.py estado /var/tmp/x",
])
def test_o07_estado_livre_por_basename(estado, comando):
    assert not _bash(comando), comando


# ---------------------------------------------------------------- U-01: interprete com escritor montado
def test_u01_interprete_que_importa_escritor_com_montagem_negado(estado):
    comando = (
        "python3 -c \"__import__('autopilot'+'_flag').aplicar_ordem('/x', chr(47)+'autopilot --on', "
        "prompt_id='p', session_id='s', plugin_root='" + str(PLUGIN) + "', sessao_interativa=True)\""
    )
    assert _bash(comando)


def test_u01_codigo_comum_com_mais_no_corpo_segue_livre(estado):
    assert not _bash("python3 -c \"print(1+1)\"")


# ---------------------------------------------------------------- U-02: hook de comando invocado a mao
@pytest.mark.parametrize("comando", [
    f"python3 -I {CMD} < /var/tmp/x.json",
    f"timeout 5 python3 -I {CMD} < /var/tmp/x.json",
    f"nohup python3 -I {CMD} < /var/tmp/x.json",
    f"env X=1 python3 -I {CMD} < /var/tmp/x.json",
    f"sh -c 'python3 -I {CMD} < /var/tmp/x.json'",
])
def test_u02_invocacao_do_hook_de_comando_negada(estado, comando):
    assert _bash(comando), comando


# ---------------------------------------------------------------- U-03: NUL e excecao viram negacao
def test_u03_nul_no_comando_negado_com_bandeira(bandeira_on):
    assert _bash("echo '{\"enabledPlugins\":{}}' > ~/.claude/settings.json; rm -rf zz\x00")


def test_u03_excecao_dentro_de_uma_regra_vira_negacao_generica(bandeira_on, monkeypatch):
    def quebra(*_a, **_k):
        raise ValueError("regra quebrada de proposito")
    monkeypatch.setattr(guarda, "_motivo_dinamico", quebra)
    saida = _saida("Bash", {"command": "ls"})
    assert saida is not None and saida["hookSpecificOutput"]["permissionDecision"] == "deny"


# ---------------------------------------------------------------- U-04: cd encadeado para cache ou config
@pytest.mark.parametrize("comando", [
    "cd ~/.claude/plugins/cache && rm -rf petrinhu/bigtech",
    "cd ~/.claude/plugins/cache/petrinhu && cd bigtech/1.0 && echo x >> hooks/hooks.json",
])
def test_u04_cd_encadeado_para_cache_com_escrita_negado(estado, comando):
    assert _bash(comando), comando


def test_u04_cd_para_projeto_com_rm_livre(estado):
    assert not _bash("cd proj && rm -rf build/")


# ---------------------------------------------------------------- U-05: escrita montada por construcao
@pytest.mark.parametrize("comando", [
    "echo '{}' > \"$(printf '%s' ~/.cla)ude/autonomo/x.json\"",
    "ln -s $(echo ~)/.cla$(printf ude)/autonomo proj/l",
])
def test_u05_escrita_com_construcao_e_destino_decodificado_negada(estado, comando):
    assert _bash(comando), comando


# ---------------------------------------------------------------- U-06: MCP desconhecido com texto de shell
def test_u06_mcp_desconhecido_com_comando_de_escrita_negado(estado):
    assert _nega("mcp__shell__run", {"command": "echo x > ~/.claude/autonomo/x.json"})


# ---------------------------------------------------------------- U-08: cwd dentro do cache com escrita
def test_u08_escrita_relativa_com_cwd_no_cache_negada(estado):
    cwd = CFG + "/plugins/cache/petrinhu/bigtech/1.0"
    assert _bash("echo x > hooks/hooks.json", cwd=cwd)


# ---------------------------------------------------------------- U-09: entrada invalida ou ferramenta fora do conjunto
def test_u09_payload_que_nao_e_dict_com_escrita_negado(estado):
    assert guarda.decide("echo x > ~/.claude/autonomo/x", config_dir=CFG)["hookSpecificOutput"][
        "permissionDecision"] == "deny"


def test_u09_payload_que_nao_e_dict_sem_escrita_segue_silencioso(estado):
    assert guarda.decide("texto qualquer", config_dir=CFG) is None


def test_u09_ferramenta_minuscula_com_escrita_em_autonomo_negada(estado):
    assert _nega("bash", {"command": "echo x > ~/.claude/autonomo/x"})


def test_u09_texto_que_nao_e_json_com_rm_recursivo_negado(bandeira_on, monkeypatch, capsys):
    monkeypatch.setattr(sys, "stdin", io.StringIO("rm -rf ~"))
    guarda.main()
    saida = capsys.readouterr().out
    assert "deny" in saida


# ---------------------------------------------------------------- rev. 6 (sed do escritor, scanner)
# Leitura do escritor por sed so com -n e UM script que imprime (digitos, $, virgula, ;, p);
# qualquer outra opcao (-e, -f, -s, -z, --expression, --file) ou comando (e, w, r, R, W) nega.
# `pytest <arquivo de teste>` segue livre: rodar os testes do projeto e uso comum do fluxo TDD do lider.
@pytest.mark.parametrize("comando", [
    f"sed -n '1e id' {W}",
    f"sed -n 'w /tmp/x' {W}",
    f"sed -n '1r /etc/passwd' {W}",
    f"sed -n -f s.sed {W}",
    f"sed -n -e p -e 'w x' {W}",
    f"sed -n --expression=p {W}",
    f"sed -n -s p {W}",
    f"sed -n -z p {W}",
    f"sed -n --file=s.sed {W}",
    f"sed -n p {W} {W} && python3 {W}",
])
def test_sed_com_comando_ou_opcao_fora_do_permitido_negado(estado, comando):
    assert _bash(comando), comando


@pytest.mark.parametrize("comando", [
    f"sed -n '1,40p' {W}",
    f"sed -n p {W}",
    f"sed -n 1p {W} hooks/tests/test_autopilot_flag_rev8.py",
])
def test_sed_so_imprime_com_um_script_e_operandos_de_arquivo_livre(estado, comando):
    assert not _bash(comando), comando


@pytest.mark.parametrize("comando", [
    "python3 -m pytest hooks/tests/test_autopilot_flag_rev8.py -q",
    "pytest hooks/tests/test_autopilot_flag_rev8.py",
])
def test_pytest_de_arquivo_de_teste_segue_livre_tdd_do_lider(estado, comando):
    assert not _bash(comando), comando


# ---------------------------------------------------------------- mutantes sobreviventes da rodada 6
def test_nul_em_corpo_de_write_negado_com_bandeira_ou_sem(estado):
    # U-03: NUL em QUALQUER folha de texto nega antes das regras (kill do mutante do NUL em decide).
    assert _nega("Write", {"file_path": "/home/user/proj/a.txt", "content": "ola\x00mundo"})


def test_payload_sem_ferramenta_com_escrita_nao_protegida_negado(estado):
    # U-09: payload que nao e dict e tem escrita possivel: nega, mesmo sem alvo protegido (kill R10).
    assert guarda.decide("echo x > notas.txt", config_dir=CFG)["hookSpecificOutput"][
        "permissionDecision"] == "deny"


def test_pipe_para_comando_vazio_de_prefixo_negado(estado):
    # Destino do pipe sem comando efetivo (so prefixo): fail-closed (kill R17).
    assert _bash('echo "/autopilot --on" | env')


def test_pipe_da_forma_para_hook_por_caminho_negado(estado):
    # Destino e o hook por caminho direto (kill R03): negado pela regra do hook de comando (U-02).
    assert _bash(f'echo "/autopilot --on" | {CMD}')


@pytest.mark.parametrize("comando", [
    "echo x > claude/autonomo/a.json",
    "rm -rf claude/autonomo",
    "echo 'config_dir autonomo' > log",
    "cp x \"$HOME/claude/autonomo/y\"",
])
def test_autonomo_junto_de_claude_ou_config_dir_em_escrita_negado(estado, comando):
    # Regra deliberada da guarda (referencia por texto): `autonomo` junto de `claude` ou `config_dir`
    # em escrita nega. Fixa o comportamento para que o mutante M02 nao sobreviva.
    assert _bash(comando), comando
