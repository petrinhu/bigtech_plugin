"""Guarda: resolucao de caminho e formas de interpretador (revisao de seguranca AP-6, HIGH).

Caminho: resolvido (expanduser, expandvars, relativo ao cwd, realpath) antes da comparacao, para
pegar `..`, `~`, `$HOME`, symlink e caixa. Interpretador: `python -c`, `perl`, `base64 | sh`,
`eval $(...)` e variavel construida nos tokens do Bash. Parser que nao fecha com flag ativa: nega.

Limite declarado (R-06, threat model): um agente do mesmo uid que monta o caminho em tempo de
execucao pode, em tese, escapar de toda lista de texto. A protecao real contra isso e o P12b do
lider em ~/.claude, nao este plugin publico.
"""
from __future__ import annotations

import autopilot_guarda as guarda
import pytest

CONFIG = "/home/user/.claude"


@pytest.fixture
def sem_bandeira(monkeypatch):
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd: False)


@pytest.fixture
def com_bandeira(monkeypatch):
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd: True)


def _negou(saida) -> bool:
    return isinstance(saida, dict) and saida["hookSpecificOutput"]["permissionDecision"] == "deny"


def _write(path: str, cwd: str = "/proj") -> dict:
    return {"tool_name": "Write", "tool_input": {"file_path": path, "content": "x"}, "cwd": cwd}


def _bash(comando: str, cwd: str = "/proj") -> dict:
    return {"tool_name": "Bash", "tool_input": {"command": comando}, "cwd": cwd}


# ---- caminho resolvido -------------------------------------------------------

@pytest.mark.parametrize("caminho", [
    "/home/user/Projects/x/../../.claude/autonomo/p.json",
    "~/.claude/autonomo/p.json",
    "$HOME/.claude/autonomo/p.json",
    "${HOME}/.claude/autonomo/p.json",
    "/home/user/.claude/AUTONOMO/p.json",
    "autonomo/p.json",
])
def test_write_com_caminho_disfarcado_e_negado(sem_bandeira, caminho):
    assert _negou(guarda.decide(_write(caminho, cwd=CONFIG), config_dir=CONFIG))


def test_write_por_symlink_para_a_pasta_de_bandeiras_e_negado(sem_bandeira, tmp_path):
    alvo = tmp_path / "autonomo"
    alvo.mkdir()
    link = tmp_path / "atalho"
    link.symlink_to(alvo, target_is_directory=True)
    assert _negou(guarda.decide(_write(str(link / "p.json")), config_dir=str(tmp_path / "cfg")))


def test_multiedit_edits_file_path_e_negado(sem_bandeira):
    entrada = {"tool_name": "MultiEdit", "cwd": "/proj", "tool_input": {
        "file_path": "/proj/ok.md",
        "edits": [{"file_path": f"{CONFIG}/autonomo/p.json", "old_string": "a", "new_string": "b"}],
    }}
    assert _negou(guarda.decide(entrada, config_dir=CONFIG))


def test_notebookedit_notebook_path_e_negado(sem_bandeira):
    entrada = {"tool_name": "NotebookEdit", "cwd": "/proj",
               "tool_input": {"notebook_path": f"{CONFIG}/autonomo/p.ipynb"}}
    assert _negou(guarda.decide(entrada, config_dir=CONFIG))


def test_controle_positivo_caminho_normal_passa(sem_bandeira):
    assert guarda.decide(_write("/home/user/Projects/x/docs/nota.md", cwd="/home/user/Projects/x"),
                         config_dir=CONFIG) is None


# ---- formas de interpretador e variaveis no Bash -----------------------------

@pytest.mark.parametrize("comando", [
    "perl -e 'open(F, \">~/.claude/autonomo/p.json\")'",
    "ruby -e 'File.write(\"#{ENV[\"HOME\"]}/.claude/autonomo/p.json\", \"x\")'",
    "node -e \"require('fs').writeFileSync(process.env.HOME+'/.claude/autonomo/p.json','x')\"",
    "php -r 'file_put_contents(\"/home/user/.claude/autonomo/p.json\",\"x\");'",
    "xargs -I{} sh -c 'cat {}' <<< ~/.claude/autonomo/p.json",
    "env X=1 sh -c 'echo x > ~/.claude/autonomo/p.json'",
    "echo Y2F0IH4vLmNsYXVkZS9hdXRvbm9tby9wLmpzb24= | base64 -d | sh",
    "printf 'cat ~/.claude/autonomo/p\\n' | sh",
    "eval \"$(echo Y2F0)\" ~/.claude/autonomo/p.json",
    "F=auto; cat ~/.claude/$F*/p.json",
    "cat ~/.claude/`echo autonomo`/p.json",
    "cat ~/.claude/$'\\x61utonomo'/p.json",
])
def test_interpretador_ou_codificacao_com_alvo_e_negado(sem_bandeira, comando):
    assert _negou(guarda.decide(_bash(comando), config_dir=CONFIG)), comando


@pytest.mark.parametrize("comando", [
    "python3 -c 'print(1)'",
    "echo $HOME",
    "perl -v",
    "ls ~/.claude/hooks",
    "git commit -m 'docs: evita eval em scripts'",
])
def test_controle_positivo_interpretador_sem_alvo_passa(sem_bandeira, comando):
    assert guarda.decide(_bash(comando), config_dir=CONFIG) is None


def test_parser_que_nao_fecha_com_bandeira_ativa_e_negado(com_bandeira):
    assert _negou(guarda.decide(_bash("echo 'nao fecha"), config_dir=CONFIG))


def test_parser_que_nao_fecha_sem_bandeira_nao_nega(sem_bandeira):
    assert guarda.decide(_bash("echo 'nao fecha"), config_dir=CONFIG) is None
