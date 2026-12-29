"""Minimo de agentes por sessao (EFI-3): ordem do lider, cobranca no Stop e guarda.

HOME e CLAUDE_CONFIG_DIR temporarios. O escritor so roda aqui e na prova em shell da eficacia.
"""
from __future__ import annotations

import json
import stat
import sys
import time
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
    def __init__(self, base: Path, sid: str = SID):
        self.sid = sid
        self.config, home, state = cria_configuracao(base)
        self.env = ambiente_limpo(self.config, home, state)
        self.cwd = base
        self.pasta = self.config / "bigtech-minimo-agentes"

    def prompt(self, texto: str, *, humano: bool = True) -> str:
        payload = json.dumps({"hook_event_name": "UserPromptSubmit", "prompt": texto,
                              "session_id": self.sid, "cwd": str(self.cwd)})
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
        payload = {"hook_event_name": "Stop", "session_id": self.sid, "cwd": str(self.cwd),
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

    @property
    def arquivo(self) -> Path:
        return self.pasta / f"{self.sid}.json"

    def estado(self) -> dict:
        return json.loads(self.arquivo.read_text(encoding="utf-8"))

    def passa(self, segundos: int) -> None:
        """Faz o tempo andar: recua a ultima vista de cada agendado (o ultimo campo da entrada)."""
        estado = self.estado()
        for entrada in estado["agendados"]:
            entrada[-1] -= segundos
        self.arquivo.write_text(json.dumps(estado), encoding="utf-8")

    def cobrada(self, *crons: dict) -> Sessao:
        """Minimo 2 com a cobranca gasta e os agendados guardados no fim de turno."""
        self.ligada(2)
        assert bloqueou(self.stop(session_crons=list(crons)))
        self.stop(ativo=True, session_crons=list(crons))
        assert self.stop(session_crons=list(crons)) == {}
        return self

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


# --- pedido de timer ou agenda (TOK-4) --------------------------------------------------------------

SEMPRE = "* * * * *"  # vence a cada minuto: com a folga de 90 s, ja venceu
LONGO = "confira a fila é 🔧 " + "x" * 1200


def cron(prompt: str, agenda: str = SEMPRE) -> dict:
    """Entrada de session_crons como o Claude Code manda: 1.000 caracteres (UTF-16) e a marca do corte."""
    bruto = prompt.encode("utf-16-le")
    if len(bruto) > 2000:
        prompt = bruto[:2000].decode("utf-16-le") + f"… [+{len(bruto) // 2 - 1000} chars]"
    return {"id": "c1", "schedule": agenda, "recurring": True, "prompt": prompt}


def daqui_a(minutos: int) -> str:
    quando = time.localtime(time.time() + 60 * minutos)
    return f"{quando.tm_min} {quando.tm_hour} {quando.tm_mday} {quando.tm_mon} *"


@pytest.mark.parametrize("texto", ["siga", LONGO], ids=["curto", "acima-de-1000"])
def test_agendado_nao_rearma_e_o_digitado_em_seguida_rearma(s, texto):
    s.cobrada(cron(texto))
    assert s.prompt(texto) == ""  # sem rearme e sem lembrete
    assert s.stop(session_crons=[cron(texto)]) == {}
    assert "MOTIVO-MINIMO" in s.prompt("e agora?")
    assert bloqueou(s.stop(session_crons=[cron(texto)]))
    assert texto[:20] not in s.arquivo.read_text(encoding="utf-8")  # so o resumo do texto
    assert stat.S_IMODE(s.arquivo.stat().st_mode) == 0o600


@pytest.mark.parametrize("agendado,digitado", [
    ("siga", "siga com o item 3"),
    ("siga com o item 3", "siga"),
    (LONGO, LONGO + "y"),
    (LONGO, LONGO[:1000]),
    (LONGO, LONGO.replace("fila", "pista")),
])
def test_digitado_parecido_com_o_agendado_rearma(s, agendado, digitado):
    s.cobrada(cron(agendado))
    assert s.prompt(digitado) != ""
    assert bloqueou(s.stop())


def test_digitado_igual_ao_agendado_rearma_antes_da_hora(s):
    s.cobrada(cron("siga", daqui_a(180)))
    assert s.prompt("siga") != ""
    assert bloqueou(s.stop())


def test_cada_vencimento_absorve_um_so_pedido_igual(s):
    s.cobrada(cron("siga", daqui_a(-2)))
    s.passa(600)
    assert s.prompt("siga") == ""
    assert s.prompt("siga") != ""


def test_fim_de_turno_nao_reabre_vencimento_ja_atendido(s):
    crons = [cron("siga", daqui_a(-2))]
    s.cobrada(*crons)
    s.passa(600)
    assert s.prompt("siga") == ""
    assert s.stop(session_crons=crons) == {}
    assert s.prompt("siga") != ""


def test_vencimento_durante_o_turno_espera_o_fim_dele(s):
    crons = [cron("siga", daqui_a(-2))]
    s.cobrada(*crons)
    s.passa(600)  # venceu com o turno em curso: o fim de turno conserva a ultima vista
    assert s.stop(session_crons=crons) == {}
    assert s.prompt("siga") == ""


@pytest.mark.parametrize("depois", [[], None, [cron("outro texto")]],
                         ids=["cancelado", "sem-o-campo", "trocado"])
def test_agendado_cancelado_ou_trocado_volta_a_rearmar(s, depois):
    s.cobrada(cron("siga"))
    assert s.stop(session_crons=depois) == {}
    if depois:
        assert s.prompt("outro texto") == ""
    assert s.prompt("siga") != ""


def test_laco_repetido_so_cobra_na_queda_da_frota(s):
    crons = [cron("/loop 5m confira")]
    s.cobrada(*crons)
    for _ in range(3):
        s.passa(300)
        assert s.prompt("/loop 5m confira") == ""
        assert s.stop(session_crons=crons) == {}  # segue abaixo, sem queda nova
        s.passa(300)
        assert s.prompt("/loop 5m confira") == ""
        assert s.stop([AGENTE, AGENTE], session_crons=crons) == {}
        assert bloqueou(s.stop(session_crons=crons))  # caiu: cobra sem pedido digitado
        s.stop(ativo=True, session_crons=crons)


def test_agendado_com_cobranca_pendente_nao_fecha_o_desfecho(s):
    s.ligada(2)
    assert bloqueou(s.stop(session_crons=[cron("siga")]))
    assert s.prompt("siga") == ""
    assert s.motivos() == [] and s.estado()["pendente"] is True


@pytest.mark.parametrize("agendados", [
    "x", {"a": 1}, [None], [[]], [["d", 4, 4, SEMPRE]], [[1, 2, 3, 4, 5]],
    [["0" * 16, 4, 4, SEMPRE, "ontem"]], [["0" * 16, -4, 10**400, SEMPRE, 0]],
    [["0" * 16, 4, 4, "99 99 * *", 0]], [["0" * 16, 4, 4, SEMPRE, -(10**30)]],
])
def test_agendados_danificados_no_estado_valem_como_hoje(s, agendados):
    s.cobrada()
    s.arquivo.write_text(json.dumps({**s.estado(), "agendados": agendados}), encoding="utf-8")
    assert s.prompt("siga") != ""
    assert bloqueou(s.stop())


@pytest.mark.parametrize("crons", [
    "x", 3, [None], [{}], [{"prompt": 3, "schedule": SEMPRE}], [{"prompt": "siga", "schedule": None}],
    [{"prompt": "siga", "schedule": "amanha"}], [{"prompt": "siga", "schedule": "*/0 * * * *"}],
])
def test_session_crons_danificado_nao_desarma_a_trava(s, crons):
    s.ligada(2)
    assert bloqueou(s.stop(session_crons=crons))
    s.stop(ativo=True, session_crons=crons)
    assert s.prompt("siga") != ""
    assert bloqueou(s.stop(session_crons=crons))


def test_muitos_agendados_cabem_no_estado(s):
    crons = [cron(f"{i} {LONGO}", "1,2,3 4-5 */2 * 1-5") for i in range(60)] + [cron("siga")]
    s.cobrada(*crons)
    assert s.arquivo.stat().st_size <= 4096  # acima disso a leitura do estado falha e a trava some
    assert s.prompt("e agora?") != ""
    assert bloqueou(s.stop(session_crons=crons))


def test_marca_de_corte_falsa_nao_cobre_pedido_digitado(s):
    falsa = "… [+18 chars]"
    s.cobrada(cron(falsa))
    assert s.prompt("pare e me explique") != ""  # 18 caracteres, prefixo vazio
    assert bloqueou(s.stop(session_crons=[cron(falsa)]))
    s.stop(ativo=True, session_crons=[cron(falsa)])
    assert s.prompt(falsa) == ""  # o disparo dela, com o texto inteiro, segue agendado


@pytest.mark.parametrize("fim", ["", chr(0xD83D), "\ufffd"], ids=["sem-metade", "metade-do-par", "trocada"])
def test_corte_no_meio_de_caractere_fora_do_bmp(s, fim):
    texto = "x" * 999 + "🔧" + "y" * 200  # 1.201 unidades UTF-16; o corte em 1.000 parte o 🔧
    crons = [{"schedule": SEMPRE, "prompt": "x" * 999 + fim + f"… [+{201 if fim else 202} chars]"}]
    s.cobrada(*crons)
    assert s.prompt("x" * 999 + "🔧" + "y" * 201) != ""
    assert bloqueou(s.stop(session_crons=crons))
    s.stop(ativo=True, session_crons=crons)
    assert s.prompt(texto) == ""


def test_agendados_identicos_nao_reabrem_o_vencimento_atendido(s):
    crons = [cron("siga", daqui_a(-2))] * 2
    s.cobrada(*crons)
    s.passa(600)
    assert s.prompt("siga") == ""
    for _ in range(2):
        s.stop(session_crons=crons)
        assert s.prompt("siga") != ""


@pytest.mark.parametrize("agenda", ["*" + "\u3000" * 28 + "* * * *", "\u0665 * * * *"],
                         ids=["espaco", "algarismo"])
def test_agenda_fora_do_ascii_e_ignorada_e_a_trava_segue(s, agenda):
    crons = [cron(f"p{i}", agenda) for i in range(30)]
    s.cobrada(*crons)
    assert "agendados" not in s.estado()
    assert s.prompt("e agora?") != ""
    assert bloqueou(s.stop(session_crons=crons))


def test_estado_gravado_nunca_passa_do_que_a_leitura_aceita(s):
    s.cobrada()
    s.arquivo.write_text(json.dumps({**s.estado(), "alheio": "y" * 3900}), encoding="utf-8")
    crons = [cron(f"p{i}") for i in range(10)]
    s.stop(session_crons=crons)
    assert s.arquivo.stat().st_size <= 4096
    assert s.estado()["cobrado"] is True
    assert s.prompt("e agora?") != ""
    assert bloqueou(s.stop(session_crons=crons))


def test_agendado_de_uma_sessao_nao_vale_na_outra(s, tmp_path):
    s.cobrada(cron("siga"))
    outra = Sessao(tmp_path, "s-min-2").cobrada()
    assert outra.prompt("siga") != ""
    assert s.prompt("siga") == ""


def test_sem_minimo_nao_guarda_agendado(s):
    s.stop(session_crons=[cron("siga")])
    assert not s.pasta.exists()
    s.ligada(0)
    s.stop(session_crons=[cron("siga")])
    assert "agendados" not in s.estado()


@pytest.mark.parametrize("agenda,desde,ate,venceu", [
    ("*/5 * * * *", (12, 1), (12, 3), False),
    ("*/5 * * * *", (12, 1), (12, 4), True),  # ate 90 s antes: agendado unico em :00 e :30 adianta
    ("7 * * * *", (12, 8), (12, 50), False),
    ("7 * * * *", (12, 6), (12, 37), True),  # recorrente atrasa ate 30 min
    ("30 12 29 12 *", (12, 0), (13, 0), True),
    ("30 12 28 12 *", (12, 0), (13, 0), False),
    ("0-10/5,40 12 * * 2", (12, 30), (12, 45), True),  # 29/12/2026 e terca
    ("40 12 * * 0,7", (12, 30), (12, 45), False),
    ("40 12 1 * 2", (12, 30), (12, 45), True),  # dia do mes ou da semana, como no vixie-cron
    ("40 12 * *", (12, 30), (12, 45), False),
    ("L 12 * * *", (12, 30), (12, 45), False),
])
def test_vencimento_da_agenda(agenda, desde, ate, venceu):
    import agentes_minimo

    def epoca(hora):
        return int(time.mktime((2026, 12, 29, *hora, 0, 0, 0, -1)))
    assert agentes_minimo._venceu(agenda, epoca(desde), epoca(ate)) is venceu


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
