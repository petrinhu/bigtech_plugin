"""Rodada 5 (AP-8): cache do bigtech (F-01), tmux em cadeia, comando longo, dispositivo normalizado,
rm recursivo de raiz/HOME/config (decisao 4), e leitura do escritor livre (decisao 5).

Os testes de F-01 rodam com a bandeira OFF e ON: a protecao do cache nao depende da bandeira.
"""
from __future__ import annotations

import pathlib

import autopilot_guarda as guarda
import pytest

CFG = "/home/user/.claude"
CACHE = "/home/user/.claude/plugins/cache/mkt/bigtech/1.0.0"
PLUGIN = pathlib.Path(guarda.__file__).resolve().parents[1]
FLAG = str(PLUGIN / "hooks" / "autopilot_flag.py")


@pytest.fixture(params=["bandeira_off", "bandeira_on"])
def estado(request, monkeypatch):
    monkeypatch.setenv("HOME", "/home/user")
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd: request.param == "bandeira_on")
    return request.param


@pytest.fixture
def bandeira_on(monkeypatch):
    monkeypatch.setenv("HOME", "/home/user")
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd: True)


def _decide(ferramenta: str, entrada: dict, cwd: str = "/proj") -> bool:
    saida = guarda.decide({"tool_name": ferramenta, "tool_input": entrada, "cwd": cwd}, config_dir=CFG)
    return saida is not None and saida["hookSpecificOutput"]["permissionDecision"] == "deny"


def _bash(comando: str, cwd: str = "/proj") -> bool:
    return _decide("Bash", {"command": comando}, cwd)


# (1) F-01: escrita no cache do bigtech negada com bandeira OFF e ON; leitura livre
CACHE_ESCRITAS = [
    ("Write", {"file_path": CACHE + "/hooks/hooks.json", "content": "{}"}),
    ("Edit", {"file_path": CACHE + "/.claude-plugin/plugin.json", "old_string": "a", "new_string": "b"}),
    ("Write", {"file_path": CACHE + "/hooks/qualquer.py", "content": "x"}),
]
CACHE_ESCRITAS_BASH = [
    f"echo '{{}}' > {CACHE}/hooks/hooks.json",
    f"sed -i s/a/b/ {CACHE}/hooks/hooks.json",
    f"cp /tmp/x {CACHE}/hooks/hooks.json",
    f"cp {CACHE}/hooks/autopilot_flag.py /tmp/x",
    f"tee {CACHE}/hooks/hooks.json",
    f"ln -s /tmp/x {CACHE}/hooks/hooks.json",
]
CACHE_LEITURAS = [
    f"cat {CACHE}/hooks/hooks.json",
    f"grep -n hooks {CACHE}/hooks/hooks.json",
    f"ls {CACHE}/hooks",
    f"head -5 {CACHE}/.claude-plugin/plugin.json",
]


@pytest.mark.parametrize("ferramenta, entrada", CACHE_ESCRITAS)
def test_f01_escrita_de_ferramenta_no_cache_do_bigtech_negada(estado, ferramenta, entrada):
    assert _decide(ferramenta, entrada), (ferramenta, entrada)


@pytest.mark.parametrize("comando", CACHE_ESCRITAS_BASH)
def test_f01_escrita_bash_no_cache_do_bigtech_negada(estado, comando):
    assert _bash(comando), comando


@pytest.mark.parametrize("comando", CACHE_LEITURAS)
def test_f01_leitura_do_cache_do_bigtech_livre(estado, comando):
    assert not _bash(comando), comando


def test_f01_read_da_ferramenta_no_cache_livre(estado):
    assert not _decide("Read", {"file_path": CACHE + "/hooks/hooks.json"})


# (2) tmux em cadeia: so subcomandos de leitura encadeados
TMUX_CADEIA_NEGADA = [
    "tmux ls \\; send-keys -t x Enter",
    "tmux ls ; send-keys -t x Enter",
    "tmux ls \\; pasteb -t x",
]
TMUX_CADEIA_LIVRE = [
    "tmux ls \\; has-session -t x",
]


@pytest.mark.parametrize("comando", TMUX_CADEIA_NEGADA)
def test_tmux_em_cadeia_com_subcomando_que_escreve_negado(estado, comando):
    assert _bash(comando), comando


@pytest.mark.parametrize("comando", TMUX_CADEIA_LIVRE)
def test_tmux_em_cadeia_de_leitura_livre(estado, comando):
    assert not _bash(comando), comando


# (3) comando longo: nao e analisado em janelas; negado (documento nao conta).
# R12 (limite, refinamento do coordenador): com a bandeira desligada, texto longo sem sinal protegido e
# sem executor e livre; com a bandeira ativa segue negado.
def test_comando_bash_acima_de_2_janelas_e_negado(estado):
    if estado == "bandeira_on":
        assert _bash("echo " + "a" * (70 << 10))
    else:
        assert not _bash("echo " + "a" * (70 << 10))
        assert _bash("echo autonomo " + "a" * (70 << 10))


def test_corpo_de_documento_grande_continua_livre(estado):
    assert not _decide("Write", {"file_path": "/proj/doc.md", "content": "x" * (70 << 10)})


# (3) dispositivo: normpath e realpath antes de casar; /dev/fd e /proc/self/fd contam
@pytest.mark.parametrize("caminho", ["/dev/fd/1", "/proc/self/fd/2", "/dev/../dev/pts/3", "/dev/pts/0"])
def test_dispositivo_normalizado_e_negado(estado, caminho):
    assert _decide("Write", {"file_path": caminho, "content": "x"}), caminho


def test_dev_null_continua_livre(estado):
    assert not _decide("Write", {"file_path": "/dev/null", "content": "x"})


# (4) rm recursivo de raiz, HOME, ancestral de HOME e config: regra de dangerous (com bandeira)
RM_NEGADOS = [
    "rm -rf /",
    "rm -r ~",
    "rm -rf $HOME",
    "rm -rf ${HOME}/",
    "rm -R /home",
    "rm --recursive /home/user",
    "rm -rf $CLAUDE_CONFIG_DIR",
]
RM_LIVRES = [
    "rm -rf /proj/build",
    "rm -rf ./dist",
]


@pytest.mark.parametrize("comando", RM_NEGADOS)
def test_rm_recursivo_de_raiz_home_ou_config_negado_com_bandeira(bandeira_on, comando):
    assert _bash(comando), comando


@pytest.mark.parametrize("comando", RM_LIVRES)
def test_rm_recursivo_de_projeto_livre_com_bandeira(bandeira_on, comando):
    assert not _bash(comando), comando


# (5) escritor: leitura por cat/grep/ls livre; execucao e escrita negadas
ESCRITOR_LEITURA_LIVRE = [f"cat {FLAG}", f"grep -n on {FLAG}", f"ls {FLAG}"]
ESCRITOR_EXECUCAO_NEGADA = [
    f"source {FLAG}",
    f"cp {FLAG} /tmp/x",
    # R9 (O2-02): `sed -i` simples no codigo-fonte do escritor e edicao local, livre; o caso que nega
    # (sed -i no escritor da pasta de bandeiras ou do cache) esta em test_autopilot_guarda_revisao2_r9.
]


@pytest.mark.parametrize("comando", ESCRITOR_LEITURA_LIVRE)
def test_leitura_do_escritor_por_cat_grep_ls_livre(estado, comando):
    assert not _bash(comando), comando


@pytest.mark.parametrize("comando", ESCRITOR_EXECUCAO_NEGADA)
def test_execucao_ou_escrita_do_escritor_negada(estado, comando):
    assert _bash(comando), comando
