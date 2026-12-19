"""AP-6 rodada 7 (desempenho) e pontos de scanner sobre a rodada 6. Vermelho primeiro.

Desempenho: toda analise e linear no tamanho da entrada (regex sem retrocesso quadratico, expansao
de chaves limitada) e ha um orcamento de tempo (time.monotonic) que nega, nunca libera, ao estourar.
O relogio e injetado (guarda._relogio) para o teste ser deterministico sob carga.

Scanner (coordenador): pipe com destino allowlist; pytest de leitura so com arquivo de teste e opcoes
simples; git de leitura sem -c/--output/--ext-diff/--textconv/--exec-path/--git-dir/--work-tree.
"""
from __future__ import annotations

import os
import pathlib
import random
import re
import stat
import sys
import time

import autopilot_guarda as guarda
import pytest

CFG = "/home/user/.claude"
PLUGIN = pathlib.Path(guarda.__file__).resolve().parents[1]
W = str(PLUGIN / "hooks" / "autopilot_flag.py")

# Oraculo: o regex original de RE_CHAVES (rodada 6), usado so para comparar o varredor linear.
RE_CHAVES_ORACULO = re.compile(r"(?<!\$)\{([^{}]*,[^{}]*)\}")


@pytest.fixture
def sem_sonda(monkeypatch):
    """Desliga a sonda git: o teste mede a analise, nao o subprocesso do escritor."""
    monkeypatch.setenv("HOME", "/home/user")
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd: False)


def _saida(ferramenta: str, entrada: dict, cwd: str = "/home/user/proj"):
    return guarda.decide({"tool_name": ferramenta, "tool_input": entrada, "cwd": cwd}, config_dir=CFG)


def _nega(ferramenta: str, entrada: dict, cwd: str = "/home/user/proj") -> bool:
    saida = _saida(ferramenta, entrada, cwd)
    return saida is not None and saida["hookSpecificOutput"]["permissionDecision"] == "deny"


def _bash(comando: str) -> bool:
    return _nega("Bash", {"command": comando})


# ---------------------------------------------------------------- desempenho: tempo de 64 KiB
FORMAS_64K = {
    "chave_aberta": "{" + "a," * 32000,
    "virgulas": "a," * 32000,
    "alnum_longo": "a" * 65000,
    "base64_longo": "QUFB" * 16000,
    "chaves_fechadas": "{" + "a," * 32000 + "}",
    "dolar_paren": "$(" * 32000,
    "crase": "`" * 65000,
    "aspas_mistas": "'\"" * 32000,
    "apostrofo": "'" * 65000,
    "eval_repetido": "eval " * 13000,
    "flag_r_longa": "rm -" + "r" * 65000,
    "flag_f_longa": "pkill -" + "f" * 65000,
    "digitos_null": "1" * 60000 + " >/dev/null",
    "hex_escapes": "\\x41" * 16000,
    "octal_escapes": "\\101" * 16000,
}


@pytest.mark.parametrize("forma", sorted(FORMAS_64K))
def test_64k_adversarial_decide_under_bound(forma, sem_sonda):
    """Cada forma de 64 KiB decide em menos de 4 s. Medido na maquina: 0,2 a 2 s por forma (custo
    constante alto em flag_r/pkill; linear pela escala). O limite de 2 s era apertado demais para a
    variancia sob carga; 4 s ainda separa do HEAD (15 s) e fica abaixo do orcamento de 6 s."""
    comando = FORMAS_64K[forma]
    assert len(comando) <= 2 * guarda.JANELA_FOLHA
    t0 = time.perf_counter()
    _bash(comando)
    assert time.perf_counter() - t0 < 4.0, forma


def test_write_300k_content_completes_under_budget_bound(sem_sonda):
    """Write de 300 KB (acima do teto de Bash, abaixo de LIMITE_ENTRADA) nao passa do orcamento."""
    t0 = time.perf_counter()
    _nega("Write", {"file_path": "/home/user/proj/x.txt", "content": "{" + "a," * 150000 + "}"})
    assert time.perf_counter() - t0 < 2 * (guarda.ORCAMENTO_ANALISE_S + 1.0)


# ---------------------------------------------------------------- varredor linear de chaves
def _primeiro_par_oraculo(texto: str):
    m = RE_CHAVES_ORACULO.search(texto)
    return None if m is None else (m.start(), m.end(), m.group(1))


@pytest.mark.parametrize("texto", [
    "{a,b}", "${a,b}", "$${a,b}", "{a{b,c}", "{a,b", "a}b,{", "{,}", "{}{,}", "{a,{b,c}}",
    "x{y}{z,w}q", "{{a,b}}", "\\{a,b}", "{a\n,b}",
])
def test_varredor_chaves_igual_ao_regex_em_casos_fixos(texto):
    assert guarda._primeiro_par_chaves(texto) == _primeiro_par_oraculo(texto)


def test_varredor_chaves_igual_ao_regex_em_aleatorios():
    rnd = random.Random(7)
    alfabeto = "{},$a\n"
    for _ in range(3000):
        texto = "".join(rnd.choice(alfabeto) for _ in range(rnd.randint(0, 24)))
        assert guarda._primeiro_par_chaves(texto) == _primeiro_par_oraculo(texto), texto


def test_expande_chaves_nao_aloca_copias_alem_do_limite():
    """'{' + 'a,' * 32000 + '}' tem 32000 opcoes: estoura o limite antes de criar copias. Rev. 8: a
    expansao levanta ExpansaoExcedida (nunca devolve lista parcial)."""
    texto = "{" + "a," * 32000 + "}"
    t0 = time.perf_counter()
    with pytest.raises(guarda.ExpansaoExcedida):
        guarda._expande_chaves(texto)
    assert time.perf_counter() - t0 < 2.0


# ---------------------------------------------------------------- orcamento de tempo
class _Relogio:
    def __init__(self, leituras):
        self._leituras = list(leituras)
        self._ultimo = self._leituras[-1]

    def __call__(self):
        if self._leituras:
            self._ultimo = self._leituras.pop(0)
        return self._ultimo


def test_orcamento_estourado_nega_com_motivo_claro(monkeypatch, sem_sonda):
    """Relogio que salta alem de 6 s na analise: nega com o motivo do orcamento, nunca libera."""
    monkeypatch.setattr(guarda, "_relogio", _Relogio([0.0, 7.0]))
    saida = _saida("Bash", {"command": "ls -la"})
    assert saida is not None
    assert saida["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert "analysis exceeded the time budget" in saida["hookSpecificOutput"]["permissionDecisionReason"]


def test_orcamento_nao_e_engolido_por_except_exception(monkeypatch, sem_sonda):
    """O estouro e BaseException: um except Exception interno nao pode transforma-lo em liberacao."""
    assert issubclass(guarda.OrcamentoEstourado, BaseException)
    assert not issubclass(guarda.OrcamentoEstourado, Exception)
    monkeypatch.setattr(guarda, "_relogio", _Relogio([0.0, 0.0, 9.0]))
    saida = _saida("Bash", {"command": "echo ola && ls"})
    assert saida is not None and saida["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_sem_estouro_segue_liberando(monkeypatch, sem_sonda):
    monkeypatch.setattr(guarda, "_relogio", _Relogio([0.0]))
    assert _saida("Bash", {"command": "ls -la"}) is None


def test_probe_nao_inicia_sem_folga_para_o_timeout_de_5s(monkeypatch):
    """A sonda git do escritor tem timeout 5 s: so inicia se restam pelo menos RESERVA_SONDA_S."""
    monkeypatch.setenv("HOME", "/home/user")
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    chamadas = []
    monkeypatch.setattr(guarda, "_motivo_dinamico_candidato", lambda *a: "CANDIDATO")
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd: chamadas.append(cwd) or False)
    monkeypatch.setattr(guarda, "_relogio", _Relogio([0.0, 5.9]))
    saida = _saida("Bash", {"command": "ls"})
    assert chamadas == []
    assert saida is not None and saida["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert "analysis exceeded the time budget" in saida["hookSpecificOutput"]["permissionDecisionReason"]


def test_probe_inicia_com_folga(monkeypatch):
    monkeypatch.setenv("HOME", "/home/user")
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    chamadas = []
    monkeypatch.setattr(guarda, "_motivo_dinamico_candidato", lambda *a: "CANDIDATO")
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd: chamadas.append(cwd) or False)
    monkeypatch.setattr(guarda, "_relogio", _Relogio([0.0]))
    assert _saida("Bash", {"command": "ls"}) is None
    assert len(chamadas) == 1


def test_constantes_do_orcamento():
    assert guarda.ORCAMENTO_ANALISE_S == 6.0
    assert guarda.MARGEM_POS_SONDA_S == 0.5
    assert guarda.PISO_SONDA_S == 0.5
    assert guarda.JANELA_FOLHA * 2 == 65536  # teto de Bash mantido


# ---------------------------------------------------------------- scanner: pipe com destino allowlist
FORMA = "/bigtech:autopilot --yolo"


@pytest.mark.parametrize("comando", [
    f'echo "{FORMA}" | cat | tee out.txt | sh',
    f'echo "{FORMA}" | head -1 | python3',
    f'echo "{FORMA}" | head -1 | frobnicate',
    f'echo "{FORMA}" | awk \'{{system($0)}}\'',
    f'echo "{FORMA}" | sed \'s/a/b/e\'',
    f'echo "{FORMA}" | grep x | xargs sh',
])
def test_forma_em_pipe_com_destino_que_executa_nega(comando, monkeypatch, sem_sonda):
    assert _bash(comando)


@pytest.mark.parametrize("comando", [
    f'echo "{FORMA}" | head -1 | wc -l',
    f'echo "{FORMA}" | cat | tee saida.txt',
    f'echo "{FORMA}" | grep x | sort | uniq',
    f'echo "{FORMA}" | awk \'{{print}}\'',
    f'echo "{FORMA}" | sed -n 1p',
])
def test_forma_em_pipe_com_consumidor_que_nao_executa_segue_livre(comando, sem_sonda):
    assert not _bash(comando)


# ---------------------------------------------------------------- pytest: so arquivo de teste
@pytest.mark.parametrize("comando", [
    "pytest hooks/tests/test_autopilot_guarda_r5.py -q",
    "pytest hooks/tests/test_autopilot_guarda_r5.py -x -k 'nome or outro' -v",
    "pytest hooks/tests/test_autopilot_guarda_r5.py --tb=short -m 'not lento' -rN",
    "python3 -m pytest hooks/tests/test_autopilot_guarda_r5.py::test_um -q",
])
def test_pytest_de_arquivo_de_teste_com_opcoes_simples_segue_livre(comando, sem_sonda):
    # TDD do lider: `pytest <arquivo de teste>` e livre (comentario de teste no modulo da guarda).
    assert not _bash(comando)


@pytest.mark.parametrize("comando", [
    "pytest -p evil_plugin hooks/tests/test_x.py",
    "pytest -c /tmp/x.ini hooks/tests/test_x.py",
    "pytest --pyargs os",
    "pytest -o addopts=-pevil hooks/tests/test_x.py",
    "pytest --rootdir=/tmp hooks/tests/test_x.py",
    "pytest --confcutdir=/tmp hooks/tests/test_x.py",
    "pytest --import-mode=importlib hooks/tests/test_x.py",
    "pytest --basetemp=/home/user/.claude hooks/tests/test_x.py",
    "pytest --override-ini=x=y hooks/tests/test_x.py",
    "pytest hooks/tests/",
    "pytest ../../x/test_evil.py",
    "pytest hooks/conftest.py",
    "pytest --rootdir=x_test.py hooks/tests/test_x.py",
    "pytest",
    "pytest -n 4 hooks/tests/test_x.py",
    "python3 -m pytest -p evil hooks/tests/test_x.py",
])
def test_pytest_com_opcao_ou_caminho_fora_do_permitido_nega(comando, sem_sonda):
    # Composto com `; cat <escritor>`: so a excecao de leitura do pytest decide; o nome do escritor
    # nao pode ser argumento do pytest (nao e arquivo de teste), entao a negacao vem da opcao.
    assert _bash(f"{comando} ; cat {W}")


# ---------------------------------------------------------------- git de leitura: opcoes perigosas
@pytest.mark.parametrize("comando", [
    "git log --output=/home/user/.claude/x.txt",
    "git diff --output /home/user/x",
    "git diff --ext-diff",
    "git show --textconv HEAD:README.md",
    "git log --exec-path=/tmp",
    "git -c core.pager=sh log",
    "git --git-dir=/home/user/.claude/x log",
    "git --work-tree=/home/user/.claude show HEAD",
    "git -C /home/user/.claude log",
])
def test_git_de_leitura_com_opcao_perigosa_nega(comando, sem_sonda):
    # Mesma regra, composto com `; cat <escritor>` para a excecao de leitura decidir.
    assert _bash(f"{comando} ; cat {W}")


@pytest.mark.parametrize("comando", [
    "git log --oneline -5",
    "git show HEAD:README.md",
    "git diff --stat",
    "git status -s",
])
def test_git_de_leitura_comum_segue_livre(comando, sem_sonda):
    assert not _bash(comando)


def test_timeout_repassado_ao_escritor_e_o_restante_menos_a_margem(tmp_path, monkeypatch):
    """Com orcamento de 6 s e relogio em 0, o guarda pede 5.5 s (6 - 0.5 de margem) ao escritor."""
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(guarda, "_FLAG_OK", True)
    monkeypatch.setattr(guarda, "PLATAFORMAS_SUPORTADAS", frozenset({sys.platform}))
    monkeypatch.setattr(guarda, "_motivo_dinamico_candidato", lambda *a: "CANDIDATO")
    pedidos = []

    class _Selecao:
        status = "INACTIVE"

    def falso_avaliar(cwd, *, config_dir=None, timeout_git=None, **kw):
        pedidos.append(timeout_git)
        return _Selecao()

    monkeypatch.setattr(guarda.flag, "avaliar_projeto", falso_avaliar)
    monkeypatch.setattr(guarda, "_relogio", _Relogio([0.0]))
    assert _saida("Bash", {"command": "ls"}, cwd=str(tmp_path)) is None
    assert pedidos == [pytest.approx(5.5)]


@pytest.mark.skipif(os.name != "posix", reason="git falso em #!/bin/sh com bit de execucao: so POSIX")
def test_git_travado_nao_passa_de_8_s(tmp_path, monkeypatch):
    """git que dorme 30 s: o hook inteiro decide em menos de 8 s (sonda limitada pelo orcamento)."""
    fakebin = tmp_path / "bin"
    fakebin.mkdir()
    git = fakebin / "git"
    git.write_text("#!/bin/sh\nexec sleep 30\n", encoding="utf-8")
    git.chmod(git.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    monkeypatch.setenv("PATH", f"{fakebin}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(guarda, "_FLAG_OK", True)
    monkeypatch.setattr(guarda, "PLATAFORMAS_SUPORTADAS", frozenset({sys.platform}))
    monkeypatch.setattr(guarda, "_motivo_dinamico_candidato", lambda *a: "CANDIDATO")
    repo = tmp_path / "proj"
    repo.mkdir()
    t0 = time.perf_counter()
    _saida("Bash", {"command": "ls"}, cwd=str(repo))
    assert time.perf_counter() - t0 < 8.0


def test_pytest_de_teste_com_opcao_simples_e_leitura_do_escritor_segue_livre(sem_sonda):
    assert not _bash(f"pytest hooks/tests/test_x.py -q ; cat {W}")
    assert not _bash(f"pytest hooks/tests/test_x.py --tb=short -k nome ; cat {W}")


@pytest.mark.parametrize("comando", [
    f"git log --oneline -- {W}",
    "git show HEAD:hooks/autopilot_flag.py",
])
def test_git_de_leitura_do_escritor_segue_livre(comando, sem_sonda):
    assert not _bash(comando)


def test_git_com_C_no_meio_do_subcomando_nega(sem_sonda):
    assert _bash(f"git diff -C HEAD~1 {W}")


# ---------------------------------------------------------------- pontos de pipe em detalhe
@pytest.mark.parametrize("comando", [
    f'echo "{FORMA}" | head -1 && sh',
    f'echo "{FORMA}" | sort --compress-program=sh',
    f'echo "{FORMA}" | awk \'BEGIN{{getline x < "f"}}\'',
    f'echo "{FORMA}" | sed \'r /etc/passwd\'',
    f'echo "{FORMA}" | cat; echo ok',
])
def test_pipe_com_destino_fora_da_allowlist_nega(comando, sem_sonda):
    assert _bash(comando)


def test_eval_com_crase_com_bandeira_ativa_nega(monkeypatch):
    monkeypatch.setenv("HOME", "/home/user")
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd, *a, **k: True)
    assert _bash("eval `whoami`")


# ---------------------------------------------------------------- unidades das funcoes novas
@pytest.mark.parametrize("token,letra,esperado", [
    ("-fx9", "f", False),
    ("-xf", "f", True),
    ("-f", "f", True),
    ("-", "f", False),
    ("-f\n", "f", True),
])
def test_opcao_com_letra_casa_como_a_regex_original(token, letra, esperado):
    assert guarda._opcao_com_letra(token, letra) is esperado


def test_pkill_com_f_e_sufixo_nao_letra_nao_nega(sem_sonda):
    assert not _bash("pkill -fx9 nao-existe-processo")


def test_decide_nao_fica_preso_com_muitos_corpos_de_interprete(sem_sonda):
    """2300 `python -c` com marca de escrita: o teto de corpos nega depressa, sem analisar cada um."""
    comando = "python3 -c 'open(x,\"wb\")'; " * 2300  # ~62 KiB: abaixo do teto de Bash
    t0 = time.perf_counter()
    assert _bash(comando)
    assert time.perf_counter() - t0 < 4.0


def test_probe_com_pedido_abaixo_do_piso_nao_roda(monkeypatch):
    """Restam 0.8 s: pedido = 0.8 - 0.5 = 0.3 s, abaixo do piso de 0.5 s do escritor: nega sem sonda."""
    monkeypatch.setenv("HOME", "/home/user")
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    chamadas = []
    monkeypatch.setattr(guarda, "_motivo_dinamico_candidato", lambda *a: "CANDIDATO")
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd, *a, **k: chamadas.append(cwd) or False)
    monkeypatch.setattr(guarda, "_relogio", _Relogio([0.0, 5.2]))
    saida = _saida("Bash", {"command": "ls"})
    assert chamadas == []
    assert saida is not None and saida["hookSpecificOutput"]["permissionDecision"] == "deny"
