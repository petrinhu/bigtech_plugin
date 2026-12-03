import json
import os
import sys
import threading

import pytest
import tab_pendencias_reminder as t

# Fixture de repo git sem subprocess neste arquivo: o helper da skill (ja auditado).
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))), "skills", "tab_pendencias", "tests"))
from tab_helpers import git_init_isolado

# Apos CONS-14 o plugin so emite o gatilho 4 (tempo de sessao) e carimba a
# sessao. CRIAR e STALENESS sao do produto `tab_pendencias`, registrado
# diretamente em hooks.json (ver test_hooks_json_sessionstart.py).


@pytest.fixture(autouse=True)
def _modo_padrao(monkeypatch):
    """Isola a suite da maquina: o modo do usuario nao altera os testes."""
    monkeypatch.delenv(t.MODO_ENV, raising=False)


@pytest.fixture
def estado(tmp_path, monkeypatch):
    """Raiz de estado do hook dentro de tmp_path (XDG_RUNTIME_DIR da caixa, SEC-ES1):
    nunca toca o estado real da maquina. Devolve o diretorio do estado."""
    xdg = tmp_path / "xdg"
    xdg.mkdir(mode=0o700)
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(xdg))
    return xdg / t.STATE_DIRNAME


def _proj(tmp_path, porte=True, todo=True):
    git_init_isolado(tmp_path)
    if porte:
        (tmp_path / t.PORTE_MARKER).write_text("early\n")
    if todo:
        (tmp_path / t.TODO_FILE).write_text("# TODO\n")
    return {"cwd": str(tmp_path)}


# ------------------------------ carimbo de sessao ---------------------------

def test_carimbo_roundtrip_e_nao_sobrescreve(estado):
    t.carimbar_sessao("sess-1", 100.0)
    t.carimbar_sessao("sess-1", 999.0)  # nao sobrescreve start
    estado_lido = t.ler_sessao("sess-1")
    assert estado_lido["start"] == 100.0
    assert estado_lido["avisado"] is False


def test_limpa_sessoes_antigas(estado):
    t.carimbar_sessao("velha", 0.0)
    p = estado / t.nome_sessao("velha")
    os.utime(p, (0, 0))  # mtime epoch -> bem antiga
    t.limpar_sessoes_antigas(t.STATE_TTL_S + 10)
    assert not p.is_file()


# ------------------------------ gatilho 4: tempo de sessao ------------------

def test_userprompt_avisa_apos_limiar_uma_vez(tmp_path, estado):
    data = _proj(tmp_path)
    data["session_id"] = "abc"
    t.carimbar_sessao("abc", 0.0)
    # 3h depois (> default 2h): avisa
    msg = t.avaliar_userprompt(data, 3 * 3600.0)
    assert msg and "hygiene" in msg
    assert "user's decision" in msg
    assert "only if the priority" not in msg
    assert "/bigtech:tab_pendencias --reorder" in msg
    # segunda chamada na mesma sessao: silencioso (avisado=True)
    assert t.avaliar_userprompt(data, 4 * 3600.0) is None


def test_userprompt_silencioso_antes_do_limiar(tmp_path, estado):
    data = _proj(tmp_path)
    data["session_id"] = "abc"
    t.carimbar_sessao("abc", 0.0)
    assert t.avaliar_userprompt(data, 1 * 3600.0) is None


def test_userprompt_sem_estado_e_inerte(tmp_path, estado):
    data = _proj(tmp_path)
    data["session_id"] = "nunca-carimbada"
    assert t.avaliar_userprompt(data, 9e9) is None


def test_userprompt_exige_porte_e_todo(tmp_path, estado):
    data = _proj(tmp_path, porte=True, todo=False)  # sem TODO.md
    data["session_id"] = "abc"
    t.carimbar_sessao("abc", 0.0)
    assert t.avaliar_userprompt(data, 9e9) is None


def test_off_em_config_silencia_gatilho_4(tmp_path, estado):
    data = _proj(tmp_path, porte=True, todo=True)
    (tmp_path / t.CONFIG_FILE).write_text(json.dumps({"off": True}))
    data["session_id"] = "abc"
    t.carimbar_sessao("abc", 0.0)
    assert t.avaliar_userprompt(data, 10 * 3600.0) is None


def test_modo_off_silencia_tudo(tmp_path, estado, monkeypatch):
    monkeypatch.setenv(t.MODO_ENV, "off")
    data = _proj(tmp_path, porte=True, todo=True)
    data["session_id"] = "s-off-1"
    t.carimbar_sessao("s-off-1", 0.0)
    assert t.avaliar_userprompt(data, 10 * 3600.0) is None


def test_modo_invalido_cai_em_auto(monkeypatch):
    monkeypatch.setenv(t.MODO_ENV, "lixo")
    assert t.modo_operacao() == "auto"


# ------------------- lembrete unico: texto sempre com prefixo -----------------

def test_plugin_nao_emite_criar_nem_staleness():
    """CRIAR e STALENESS sao do produto; o plugin nao tem mais esses gatilhos."""
    assert not hasattr(t, "avaliar_sessionstart")
    assert not hasattr(t, "msg_staleness")
    assert not hasattr(t, "produto_registrado")


def _modulo_tools():
    """Carrega o modulo real (tools/hooks/), que tem _save_emitted; o wrapper
    de hooks/ nao reexporta essa funcao."""
    import importlib.util
    raiz = os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))))
    caminho = os.path.join(raiz, "skills", "tab_pendencias", "tools", "hooks",
                           "tab_pendencias_reminder.py")
    spec = importlib.util.spec_from_file_location("tp_reminder_tools", caminho)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_dedupe_com_troca_falha_e_fail_open_e_avisa(tmp_path, estado, monkeypatch, capsys):
    """RACE-WR1, comportamental: se a troca do estado falha (OSError no replace),
    (a) o relatorio volta INTACTO (fail-open: emitir de novo e melhor que engolir
    o sinal), (b) a recusa aparece em stderr, (c) nada fica gravado nem
    temporario sobra no diretorio de estado. Nao depende de assinatura interna."""
    R = _modulo_tools()
    SS = R.SS
    report = SS.SignalReport(
        signals=[SS.Signal(id="sinal-x", active=True, reasons=["motivo"])],
        metrics={}, root="", now=None,
    )
    nome = R.session_state_path("sess-falha")

    def falha(src, dst, **kwargs):
        raise OSError("falha simulada")

    monkeypatch.setattr(os, "replace", falha)
    saida = R.dedupe_for_session(report, SS.EVENT_USER_PROMPT_SUBMIT,
                                 "sess-falha", now_ts=1.0)

    assert [s.id for s in saida.signals] == ["sinal-x"], "sinal nao pode sumir sem gravacao"
    assert "estado de dedupe recusado" in capsys.readouterr().err
    assert R._load_emitted(nome) == set(), "nada foi gravado"
    achados = [f for _raiz, _dirs, arqs in os.walk(str(tmp_path)) for f in arqs
               if f.endswith(".tmp")]
    assert not achados, f"temporario sobrou: {achados}"


# --- SEC-ES1 achado ALTO 4: .tab-staleness.json FIFO nao trava o hook ----------

@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="sem mkfifo nesta plataforma (Windows)")
def test_staleness_fifo_nao_trava_o_hook(tmp_path):
    git_init_isolado(tmp_path)
    os.mkfifo(os.path.join(str(tmp_path), t.CONFIG_FILE))
    saida = {}

    def alvo():
        try:
            saida["cfg"] = t.carregar_config(str(tmp_path))
        except t.es.Recusa as exc:
            saida["recusa"] = exc.motivo

    th = threading.Thread(target=alvo, daemon=True)
    th.start()
    th.join(timeout=10)
    assert not th.is_alive(), "hook travou no .tab-staleness.json FIFO"
    assert saida.get("recusa") == "nao_regular", saida


@pytest.mark.skipif(not hasattr(os, "symlink"), reason="sem symlink nesta plataforma")
def test_staleness_symlink_para_fora_nao_e_lido(tmp_path):
    git_init_isolado(tmp_path)
    fora = tmp_path.parent / (tmp_path.name + "-fora.json")
    fora.write_text(json.dumps({"off": True}), encoding="utf-8")
    try:
        os.symlink(str(fora), str(tmp_path / t.CONFIG_FILE))
        with pytest.raises(t.es.Recusa) as ei:
            t.carregar_config(str(tmp_path))
        assert ei.value.motivo == "link"
    finally:
        fora.unlink()


# --- ALTA da revisao 2314 pre (review_2314_pre.txt, I-1): o caminho UserPromptSubmit
# nao pode travar quando .tab-staleness.json e FIFO. Em processo, com limite de tempo
# (sem subprocess: o guard de processos da suite exige lista propria para isso).
# Sem a correcao, avaliar_userprompt nao retorna e a thread fica viva.

@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="sem mkfifo nesta plataforma (Windows)")
def test_userprompt_com_fifo_no_staleness_nao_trava(tmp_path, estado):
    git_init_isolado(tmp_path)
    (tmp_path / "TODO.md").write_text("# x\n", encoding="utf-8")
    (tmp_path / ".bigtech-porte").write_text("", encoding="utf-8")
    os.mkfifo(os.path.join(str(tmp_path), t.CONFIG_FILE))
    # Estado de sessao ja existente, como na prova I-1 da revisao: sem ele o hook
    # nao chega a ler o .tab-staleness.json e o teste nao exercita o travamento.
    estado.mkdir(mode=0o700)
    (estado / "claude-tab-sess-fifo-e2e.json").write_text(
        json.dumps({"start": 1, "avisado": False}), encoding="utf-8")
    data = {"hook_event_name": "UserPromptSubmit", "cwd": str(tmp_path),
            "session_id": "fifo-e2e", "prompt": "oi"}
    saida = {}

    def alvo():
        try:
            saida["msg"] = t.avaliar_userprompt(data, 1.0)
        except Exception as exc:  # o teste registra qualquer falha
            saida["erro"] = exc

    th = threading.Thread(target=alvo, daemon=True)
    th.start()
    th.join(timeout=5)
    assert not th.is_alive(), "hook travou no .tab-staleness.json FIFO (UserPromptSubmit)"
    assert "erro" not in saida, saida
