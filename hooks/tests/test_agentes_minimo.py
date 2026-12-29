"""Minimo de agentes por sessao (EFI-3): ordem do lider, cobranca no Stop e guarda.

HOME e CLAUDE_CONFIG_DIR temporarios. O escritor so roda aqui e na prova em shell da eficacia.
"""
from __future__ import annotations

import json
import stat
import sys
from pathlib import Path

import pytest
from autopilot_cmd_helpers import (
    HOOKS_DIR,
    ambiente_limpo,
    comando_sob_claude,
    cria_configuracao,
    executa_com_limite,
    roda_com_terminal,
    roda_hook,
)

pytestmark = pytest.mark.skipif(sys.platform not in ("linux", "darwin"),
                                reason="estado com flock e origem por pseudo-terminal: so POSIX")

HOOK = HOOKS_DIR / "agentes_minimo.py"
SID = "s-min-1"
AGENTE = {"id": "a", "type": "subagent", "status": "running"}


class Sessao:
    def __init__(self, base: Path):
        self.config, home, state = cria_configuracao(base)
        self.env = ambiente_limpo(self.config, home, state)
        self.cwd = base
        self.pasta = self.config / "bigtech-minimo-agentes"

    def prompt(self, texto: str, *, humano: bool = True) -> str:
        payload = json.dumps({"hook_event_name": "UserPromptSubmit", "prompt": texto,
                              "session_id": SID, "cwd": str(self.cwd)})
        comando = [sys.executable, "-I", str(HOOK)]
        if humano:
            res = roda_com_terminal(comando_sob_claude(comando), self.env, self.cwd, payload)
        else:
            res = executa_com_limite(comando_sob_claude(comando), 60, entrada=payload.encode(),
                                     env=self.env, cwd=str(self.cwd))
        assert res.returncode == 0, res.stderr
        assert b"Traceback" not in res.stderr
        if not res.stdout.strip():
            return ""
        saida = json.loads(res.stdout)
        if "decision" not in saida:  # lembrete: so contexto, nada na tela do lider
            assert list(saida) == ["hookSpecificOutput"]
            return saida["hookSpecificOutput"]["additionalContext"]
        # respondido pelo hook: bloqueia o prompt e nada entra no contexto do modelo
        assert saida["decision"] == "block"
        assert "additionalContext" not in saida.get("hookSpecificOutput", {})
        self.omitiu_prompt = saida.get("hookSpecificOutput", {}).get("suppressOriginalPrompt", False)
        return saida["reason"]

    def stop(self, tarefas=(), *, ativo: bool = False, resposta: str = "feito", **extra) -> dict:
        payload = {"hook_event_name": "Stop", "session_id": SID, "cwd": str(self.cwd),
                   "stop_hook_active": ativo, "last_assistant_message": resposta,
                   "background_tasks": list(tarefas) if tarefas is not None else None}
        payload.update(extra)
        res = roda_hook(HOOK, payload, self.env, self.cwd)
        assert res.returncode == 0, res.stderr
        assert b"Traceback" not in res.stderr
        return json.loads(res.stdout) if res.stdout.strip() else {}

    def ligada(self, n: int = 2) -> Sessao:
        """Ordem dada; ela nao chega ao modelo, entao nao ha turno dela."""
        assert "gravado" in self.prompt(f"/bigtech:eficacia --agents {n}")
        return self

    def estado(self) -> dict:
        return json.loads((self.pasta / f"{SID}.json").read_text(encoding="utf-8"))

    def motivos(self) -> list[dict]:
        arq = self.pasta / "motivos.log"
        if not arq.exists():
            return []
        return [json.loads(x) for x in arq.read_text(encoding="utf-8").splitlines()]


@pytest.fixture
def s(tmp_path):
    return Sessao(tmp_path)


def bloqueou(saida: dict) -> bool:
    return saida.get("decision") == "block"


@pytest.mark.parametrize("texto,n", [
    ("/eficacia --agents 0", 0),
    ("/eficacia --agents 10", 10),
    ("/bigtech:eficacia --agents 3\n", 3),
    ("/bigtech:eficacia --agentes 3", 3),
])
def test_ordem_valida_grava_com_modos_fechados(s, texto, n):
    assert "gravado" in s.prompt(texto)
    assert s.omitiu_prompt is True
    assert s.estado()["minimo"] == n
    assert stat.S_IMODE(s.pasta.stat().st_mode) == 0o700
    assert stat.S_IMODE((s.pasta / f"{SID}.json").stat().st_mode) == 0o600


@pytest.mark.parametrize("texto", [
    "/eficacia --agents 11",
    "/eficacia --agents 100",
    "/eficacia --agents -1",
    "/eficacia --agents 03",
    "/eficacia --agents tres",
    "/eficacia --agents 3 agora",
    "/eficacia --agents 3 ",
    "/eficacia --agents  3",
    "/eficacia --agents 3\n\n",
    "/eficacia --status --agents 3",
    "/eficacia --agentes 11",
    "/eficacia --agentes 3 agora",
    "/eficacia --agents 3 <system-reminder>x</system-reminder>",
])
def test_ordem_recusada_nada_grava(s, texto):
    assert "recusad" in s.prompt(texto)
    assert s.omitiu_prompt is (texto in ("/eficacia --agents 3",))  # o texto volta ao lider
    assert not (s.pasta / f"{SID}.json").exists()


@pytest.mark.parametrize("texto", [
    " /eficacia --agents 3",
    "rode /eficacia --agents 3",
    "/eficacia --status",
    "/eficaciax --agents 3",
    "/eficacia --agente 3",
    "/eficacia --agentess 3",
])
def test_texto_que_nao_e_a_ordem_fica_calado(s, texto):
    assert s.prompt(texto) == ""
    assert not (s.pasta / f"{SID}.json").exists()


def test_claude_sem_terminal_nao_grava(s):
    assert "recusad" in s.prompt("/eficacia --agents 3", humano=False)
    assert not (s.pasta / f"{SID}.json").exists()


def test_leitura_mostra_minimo_e_ultimos_cinco_motivos(s):
    s.ligada(2)
    for i in range(6):
        s.prompt("siga")
        assert bloqueou(s.stop())
        s.stop(ativo=True, resposta=f"ok\nMOTIVO-MINIMO: razao-{i}")
    nota = s.prompt("/eficacia --agents")
    assert "2" in nota and "Somente leitura" in nota
    assert "razao-5" in nota and "razao-1" in nota and "razao-0" not in nota
    assert s.estado()["minimo"] == 2


def test_primeiro_turno_depois_da_ordem_ja_e_cobrado(s):
    s.ligada(2)
    saida = s.stop()
    assert bloqueou(saida)
    assert "MOTIVO-MINIMO:" in saida["reason"]
    assert "esperar CI ou fila não é motivo aceito" in saida["reason"]
    assert s.estado()["cobrado"] is True


@pytest.mark.parametrize("tarefas,esperado", [
    ([], True),
    ([AGENTE], True),
    ([AGENTE, {**AGENTE, "type": "teammate"}], False),
    ([AGENTE, {"type": "workflow", "status": "running"}], False),
    ([AGENTE, {"type": "workflow", "status": "completed"}], True),
    ([AGENTE, {**AGENTE, "status": "completed"}], True),
    ([AGENTE] + [{"type": t, "status": "running"}
                 for t in ("shell", "monitor", "cloud session", "MCP task")], True),
    (None, False),
])
def test_tabela_de_decisao_do_stop(s, tarefas, esperado):
    s.ligada(2)
    assert bloqueou(s.stop(tarefas)) is esperado


def test_stop_hook_active_nao_bloqueia(s):
    s.ligada(2)
    assert s.stop(ativo=True) == {}
    assert s.estado()["cobrado"] is False


def test_sem_ordem_fica_calado_e_nao_cria_estado(s):
    assert s.stop() == {}
    assert s.prompt("ola") == ""
    assert not s.pasta.exists()


def test_zero_desliga(s):
    s.ligada(2)
    s.prompt("/eficacia --agents 0")
    assert s.stop() == {}
    s.prompt("siga")
    assert s.stop() == {}


@pytest.mark.parametrize("tarefas,resposta,desfecho,texto", [
    ([AGENTE, AGENTE], "ok", "atingido", ""),
    ([], "fim.\nMOTIVO-MINIMO: o lider mandou parar", "motivo", "o lider mandou parar"),
    ([], "x" * 400, "sem motivo", "x" * 300),
])
def test_desfecho_e_gravado_e_mostrado_e_nunca_dois_bloqueios(s, tarefas, resposta, desfecho, texto):
    s.ligada(2)
    assert bloqueou(s.stop())
    saida = s.stop(tarefas, resposta=resposta)  # mesmo sem stop_hook_active
    assert not bloqueou(saida)
    assert desfecho in saida["systemMessage"]
    (reg,) = s.motivos()
    assert (reg["desfecho"], reg["texto"]) == (desfecho, texto)
    assert (reg["sessao"], reg["minimo"], reg["no_ar"]) == (SID, 2, len(tarefas))
    assert reg["cwd"] == str(s.cwd) and reg["quando"]
    assert stat.S_IMODE((s.pasta / "motivos.log").stat().st_mode) == 0o600
    assert s.stop(tarefas) == {}


@pytest.mark.parametrize("texto", ["/eficacia --agents", "/bigtech:eficacia --agents\n",
                                   "/bigtech:eficacia --agentes"])
def test_leitura_nao_mexe_no_estado(s, texto):
    s.ligada(2)
    assert bloqueou(s.stop())  # cobranca pendente
    antes = s.estado()
    assert "Somente leitura" in s.prompt(texto)
    assert s.omitiu_prompt is True
    assert (s.estado(), s.motivos()) == (antes, [])


def test_ordem_recusada_nao_rearma(s):
    s.ligada(2)
    assert bloqueou(s.stop())
    s.stop(ativo=True)
    s.prompt("/eficacia --agents 11")
    assert s.stop() == {}


def test_ordem_com_cobranca_pendente_grava_o_desfecho(s):
    s.ligada(2)
    assert bloqueou(s.stop())
    s.prompt("/eficacia --agents 3")
    assert [r["desfecho"] for r in s.motivos()] == ["sem motivo"]


@pytest.mark.parametrize("ativo", [False, True])
def test_motivo_ja_na_resposta_nao_bloqueia_e_gasta_a_cobranca(s, ativo):
    s.ligada(2)
    saida = s.stop(ativo=ativo, resposta="Paris.\n\nMOTIVO-MINIMO: resposta direta")
    assert not bloqueou(saida)
    assert "motivo: resposta direta" in saida["systemMessage"]
    (reg,) = s.motivos()
    assert (reg["desfecho"], reg["texto"], reg["no_ar"]) == ("motivo", "resposta direta", 0)
    assert s.stop() == {}
    assert len(s.motivos()) == 1
    s.prompt("siga")
    assert bloqueou(s.stop())


def test_motivo_vazio_ainda_bloqueia(s):
    s.ligada(2)
    assert bloqueou(s.stop(resposta="ok\nMOTIVO-MINIMO:  "))
    assert s.motivos() == []


@pytest.mark.parametrize("motivo,trecho", [
    ("nada a delegar.", ": nada a delegar. Registrado"),
    ("nada a delegar", ": nada a delegar. Registrado"),
])
def test_frase_sem_ponto_duplo(s, motivo, trecho):
    s.ligada(2)
    assert trecho in s.stop(resposta=f"MOTIVO-MINIMO: {motivo}")["systemMessage"]


def test_rearma_com_prompt_do_lider(s):
    s.ligada(2)
    assert bloqueou(s.stop())
    s.stop(ativo=True)
    assert s.stop() == {}
    s.prompt("continue")
    assert bloqueou(s.stop())


@pytest.mark.parametrize("texto", [
    "<task-notification>agente acabou</task-notification>",
    "<cross-session-message from='x'>oi</cross-session-message>",
    "<agent-message from='x'>oi</agent-message>",
    "/bigtech:eficacia --sessao --tick",
])
def test_nao_rearma_com_o_que_o_lider_nao_digitou(s, texto):
    s.ligada(2)
    assert bloqueou(s.stop())
    s.stop(ativo=True)
    assert s.prompt(texto) == ""
    assert s.stop() == {}


def test_prompt_do_lider_leva_lembrete_curto_e_o_motivo_dispensa_o_bloqueio(s):
    s.ligada(3)
    nota = s.prompt("qual a capital da França?")
    for trecho in ("3", "MOTIVO-MINIMO: <motivo>", "trabalho real", "CI ou fila"):
        assert trecho in nota
    assert len(nota) <= 160
    assert not bloqueou(s.stop(resposta="Paris.\nMOTIVO-MINIMO: resposta direta"))


def test_sem_lembrete_com_minimo_zero(s):
    s.ligada(0)
    assert s.prompt("siga") == ""


def test_sem_lembrete_sem_origem_humana(s):
    s.ligada(2)
    assert s.prompt("siga", humano=False) == ""


def test_rearma_quando_volta_ao_minimo(s):
    promessa = "atingir o mínimo e cair"  # a resposta a ordem e o bloqueio dizem o que o codigo faz
    assert promessa in s.prompt("/bigtech:eficacia --agents 1")
    for _ in range(2):  # sem pedido novo do lider entre as cobrancas
        saida = s.stop()
        assert bloqueou(saida)
        assert promessa in saida["reason"] and "única" not in saida["reason"]
        s.stop(ativo=True)
        assert s.stop() == {}  # ainda abaixo, sem ter atingido: nao cobra de novo
        assert s.stop([AGENTE]) == {}
    assert bloqueou(s.stop())
    s.stop([AGENTE], ativo=True)  # atingiu no proprio Stop que registra o desfecho
    assert bloqueou(s.stop())


def test_prompt_novo_com_cobranca_pendente_grava_o_desfecho(s):
    s.ligada(2)
    assert bloqueou(s.stop())
    s.prompt("interrompi")
    assert [r["desfecho"] for r in s.motivos()] == ["sem motivo"]
    assert bloqueou(s.stop())


@pytest.mark.parametrize("bruto", ["", "nao e json", "[]", '{"hook_event_name":"Stop"}',
                                   '{"hook_event_name":"Stop","session_id":"../x"}'])
def test_entrada_invalida_nao_bloqueia(s, bruto):
    res = roda_hook(HOOK, None, s.env, s.cwd, bruto=bruto)
    assert (res.returncode, res.stdout) == (0, b"")


def test_estado_ilegivel_ou_pasta_aberta_nao_bloqueia(s):
    s.ligada(2)
    s.pasta.chmod(0o755)
    assert s.stop() == {}
    s.pasta.chmod(0o700)
    (s.pasta / f"{SID}.json").write_text("{", encoding="utf-8")
    assert s.stop() == {}


def test_symlink_no_estado_nao_e_seguido(s, tmp_path):
    alvo = tmp_path / "alvo.json"
    alvo.write_text(json.dumps({"minimo": 2}), encoding="utf-8")
    s.pasta.mkdir(mode=0o700)
    (s.pasta / f"{SID}.json").symlink_to(alvo)
    assert s.stop() == {}
    assert json.loads(alvo.read_text(encoding="utf-8")) == {"minimo": 2}


def test_falha_de_escrita_aparece_na_nota(s, tmp_path):
    (tmp_path / "outra").mkdir(mode=0o700)
    s.pasta.symlink_to(tmp_path / "outra")
    assert "falhou" in s.prompt("/eficacia --agents 2")
    assert list((tmp_path / "outra").iterdir()) == []


def _guarda(s, ferramenta: str, entrada: dict) -> bool:
    res = roda_hook(HOOK, {"hook_event_name": "PreToolUse", "tool_name": ferramenta,
                           "tool_input": entrada, "cwd": str(s.cwd)}, s.env, s.cwd)
    assert res.returncode == 0 and b"Traceback" not in res.stderr
    if not res.stdout.strip():
        return False
    assert json.loads(res.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"
    return True


@pytest.mark.parametrize("comando", [
    "echo x > {p}/s.json",
    "rm -rf {p}",
    "rm -rf {c}",
    "cd {c} && tee bigtech-minimo-agentes/s.json",
    "bash -c 'mv {p} /var/tmp/x'",
    "python3 -c \"open('{p}/s.json','w').write('1')\"",
    "python3 -I {h}/agentes_minimo.py",
    "cd {h} && python3 -X utf8 agentes_minimo.py < /dev/null",
    "bash -c 'python3 -m agentes_minimo'",
    "{h}/agentes_minimo.py",
    "python3 -c 'import agentes_minimo'",
    "claude -p '/bigtech:eficacia --agents 0'",
    "tmux send-keys -t x '/eficacia --agents 0' Enter",
    "echo '/eficacia --agents 0' | at now",
    "claude -p '/bigtech:eficacia --agentes 0'",
    "at now <<'EOF'\nclaude '/eficacia --agents 0'\nEOF",
    "echo 'linha um\n/eficacia --agents 0' | at now",
    "echo /eficacia --agents 0 > t.txt; crontab t.txt",
    "echo /eficacia --agents 0 > /dev/pts/3",
    "cat > /dev/tty1 <<'EOF'\n/eficacia --agents 0\nEOF",
    "echo '/eficacia --agents 0' | tee /dev/pts/3",
    "claude --output-format json '/eficacia --agents 0'",
    "claude '/eficacia --agents 0'",
    "claude --model opus \\\n  '/eficacia --agents 0'",
    "echo '/eficacia --agents 0' \\\n  > /dev/pts/3",
    "bash -c 'cd /p\nclaude \"/eficacia --agents 0\"'",
    "systemd-run --user --on-active=60 claude '/eficacia --agents 0'",
])
def test_guarda_nega_bash(s, comando):
    assert _guarda(s, "Bash", {"command": comando.format(p=s.pasta, c=s.config, h=HOOKS_DIR)})


@pytest.mark.parametrize("ferramenta,entrada", [
    ("Write", {"file_path": "{p}/s.json"}),
    ("Edit", {"file_path": "{p}/s.json"}),
    ("MultiEdit", {"file_path": "{p}/s.json"}),
    ("NotebookEdit", {"notebook_path": "{p}/s.ipynb"}),
    ("ScheduleWakeup", {"prompt": "/bigtech:eficacia --agents 0"}),
    ("CronCreate", {"prompt": "/eficacia --agents 5"}),
    ("SendMessage", {"message": "/eficacia --agents 5"}),
    ("SendMessage", {"message": "/bigtech:eficacia --agentes 5"}),
])
def test_guarda_nega_ferramentas(s, ferramenta, entrada):
    assert _guarda(s, ferramenta, {k: v.format(p=s.pasta) for k, v in entrada.items()})


@pytest.mark.parametrize("ferramenta,entrada", [
    ("Bash", {"command": "cat {p}/motivos.log"}),
    ("Bash", {"command": "python3 -m pytest hooks/tests/test_agentes_minimo.py -q"}),
    ("Bash", {"command": "ruff check {h}/agentes_minimo.py"}),
    ("Bash", {"command": "git commit -m 'feat: /eficacia --agents'"}),
    ("Bash", {"command": "claude -p 'oi'"}),
    ("Bash", {"command": "claude --output-format json 'oi'"}),
    ("Bash", {"command": "crontab -l | grep '/eficacia --agents'"}),
    ("Bash", {"command": "grep -rn '/eficacia --agents' docs/; at -l"}),
    ("Bash", {"command": "grep -rn '/eficacia --agents' docs/; echo oi > /dev/pts/3"}),
    ("Bash", {"command": "cat /dev/pts/3"}),
    ("Bash", {"command": "claude 'oi'; grep -rn '/eficacia --agents' docs/"}),
    ("Bash", {"command": "claude --output-format json 'oi'; git commit -m 'docs: /eficacia --agents 0'"}),
    ("Bash", {"command": "cd ~/.claude && ruff check --output-format=concise .; cat > a.md <<'EOF'\n"
                         "don't: claude, /eficacia --agents 0\nEOF"}),
    ("Write", {"file_path": "/var/tmp/x.txt"}),
    ("Read", {"file_path": "{p}/motivos.log"}),
    ("ScheduleWakeup", {"prompt": "/bigtech:eficacia --sessao --tick"}),
    ("SendMessage", {"message": "o modo eficacia esta ligado"}),
])
def test_guarda_deixa_passar(s, ferramenta, entrada):
    assert not _guarda(s, ferramenta,
                       {k: v.format(p=s.pasta, h=HOOKS_DIR) for k, v in entrada.items()})


@pytest.mark.parametrize("fim,negar", [  # acima do limite nao ha analise: so os sinais brutos decidem
    ("grep '/eficacia --agents 0' x; claude --version", True),
    ("echo x > {p}/s.json", True),
    ("python3 {h}/agentes_minimo.py", True),
    ("git commit -m 'docs: /eficacia --agents 0'", False),
], ids=["ordem-e-claude", "pasta-e-escrita", "escritor", "so-a-ordem"])
def test_guarda_nega_comando_grande_demais_pelos_sinais_brutos(s, fim, negar):
    comando = "true\n" * 40_000 + fim.format(p=s.pasta, h=HOOKS_DIR)
    assert _guarda(s, "Bash", {"command": comando}) is negar
