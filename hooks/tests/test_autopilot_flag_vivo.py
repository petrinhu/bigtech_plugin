"""Camada viva da bandeira v2 (revisao 2): escritor, leitor, raiz por git e CLI.

Tudo roda em pastas temporarias: CLAUDE_CONFIG_DIR, XDG_STATE_HOME e HOME apontam para
tmp_path e cada chamada recebe os caminhos explicitos. Somente POSIX (secao 16): nas
plataformas nao suportadas o escritor recusa com UNSUPPORTED_PLATFORM (W17).
"""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import shutil
import stat
import subprocess
import sys
import threading
import types

import autopilot_flag as af
import pytest

pytestmark = pytest.mark.skipif(sys.platform not in ("linux", "darwin"), reason=(
    "bandeira v2 viva: so Linux e macOS (secao 16); nas outras plataformas o escritor "
    "recusa com UNSUPPORTED_PLATFORM e o teste puro cobre o restante"))

AGORA = 1797000000
ORDEM = af.Ordem
PROMPT = "/bigtech:autopilot --on"
PROMPT_OFF = "/bigtech:autopilot --off"


def _tokens(ordem):
    return [("--on", ordem.on), ("--sleep", ordem.sleep), ("--wake", ordem.wake),
            ("--yolo", ordem.yolo), ("--off", ordem.off)]


def _git_env() -> dict[str, str]:
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def _git(args, cwd, vazio) -> None:
    subprocess.run(
        ["git", "-c", f"core.hooksPath={vazio}", "-c", "user.name=teste",
         "-c", "user.email=teste@example.invalid", "-c", "init.defaultBranch=main",
         "-c", "commit.gpgsign=false", *args],
        cwd=cwd, env=_git_env(), check=True, stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)


@pytest.fixture
def amb(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    cfg = tmp_path / "cfg"
    cfg.mkdir()
    state = tmp_path / "state"
    vazio = tmp_path / "hooks-vazios"
    vazio.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(cfg))
    monkeypatch.setenv("XDG_STATE_HOME", str(state))
    (cfg / "settings.json").write_text(
        json.dumps({"enabledPlugins": {"bigtech@petrinhu": True}}), encoding="utf-8")
    plugin = tmp_path / "plugin"
    (plugin / ".claude-plugin").mkdir(parents=True)
    (plugin / ".claude-plugin" / "plugin.json").write_text('{"version": "2.4.0"}', encoding="utf-8")
    (plugin / "hooks").mkdir()
    (plugin / "hooks" / "hooks.json").write_text(json.dumps({"hooks": {"PreToolUse": [{
        "matcher": "ScheduleWakeup|CronCreate|RemoteTrigger|SendMessage",
        "hooks": [{"type": "command", "command": "${CLAUDE_PLUGIN_ROOT}/hooks/autopilot_guarda.py"}],
    }]}}), encoding="utf-8")
    (plugin / "hooks" / "autopilot_guarda.py").write_text("# guarda\n", encoding="utf-8")

    class Amb:
        cfg_dir = str(cfg)
        state_home = str(state)
        plugin_root = str(plugin)
        vazio_dir = vazio
        tmp = tmp_path

        def repo(self, nome):
            caminho = tmp_path / nome
            caminho.mkdir()
            _git(["init", "-q"], caminho, vazio)
            _git(["commit", "-q", "--allow-empty", "-m", "init"], caminho, vazio)
            return caminho.resolve()

        def escreve(self, cwd, ordem=None, prompt=None, agora=AGORA, **kw):
            ordem = ORDEM(on=True) if ordem is None else ordem
            if prompt is None:
                prompt = "/bigtech:autopilot" + "".join(" " + t for t, on in _tokens(ordem) if on)
            return af.aplicar_ordem(
                str(cwd), prompt, prompt_id=kw.pop("prompt_id", "p-1"),
                session_id=kw.pop("session_id", "sess-1"), plugin_root=self.plugin_root,
                sessao_interativa=kw.pop("sessao_interativa", True),
                config_dir=self.cfg_dir, state_home=self.state_home, agora=agora, **kw)

        def sel(self, cwd, agora=AGORA):
            return af.avaliar_projeto(str(cwd), config_dir=self.cfg_dir, agora=agora)

        def pasta(self):
            return os.path.join(self.cfg_dir, "autonomo")

        def arquivo(self, raiz):
            return os.path.join(self.pasta(), af.slug_do_projeto(str(raiz)) + ".json")

        def fila(self, raiz):
            return os.path.join(self.state_home, "bigtech-eficacia", "fila.md")

    return Amb()


# ---------------------------------------------------------------------------
# Raiz do projeto (2.2)
# ---------------------------------------------------------------------------


def test_raiz_no_repositorio_principal_e_no_subdiretorio(amb):
    raiz = amb.repo("proj")
    sub = raiz / "src"
    sub.mkdir()
    assert af.project_root_de(str(raiz)) == str(raiz)
    assert af.project_root_de(str(sub)) == str(raiz)


def test_worktree_vinculada_resolve_para_a_raiz_principal(amb):
    raiz = amb.repo("proj")
    wt = amb.tmp / "proj-feature"
    _git(["worktree", "add", "-q", str(wt), "-b", "feature"], raiz, amb.vazio_dir)
    assert af.project_root_de(str(wt.resolve())) == str(raiz)


def test_repositorio_aninhado_tem_raiz_propria(amb):
    pai = amb.repo("proj")
    lib = pai / "vendor" / "lib"
    lib.mkdir(parents=True)
    _git(["init", "-q"], lib, amb.vazio_dir)
    _git(["commit", "-q", "--allow-empty", "-m", "init"], lib, amb.vazio_dir)
    assert af.project_root_de(str(lib.resolve())) == str(lib.resolve())
    assert af.project_root_de(str(pai)) == str(pai)


def test_pasta_fora_de_git_nao_tem_raiz(amb):
    solta = amb.tmp / "solta"
    solta.mkdir()
    assert af.project_root_de(str(solta)) is None


def test_git_dir_separado_nao_e_suportado(amb):
    sep = amb.tmp / "gitdir-sep"
    trab = amb.tmp / "trab"
    trab.mkdir()
    _git(["init", "-q", f"--separate-git-dir={sep}"], trab, amb.vazio_dir)
    _git(["commit", "-q", "--allow-empty", "-m", "init"], trab, amb.vazio_dir)
    assert af.project_root_de(str(trab)) is None


def test_nome_de_pasta_com_quebra_de_linha_nao_tem_raiz_e_nao_herda_o_pai(amb):
    # Revisao 2 (2.2 passo 5, 4.1): caminho com controle nao e canonico, sem raiz.
    # A versao antiga cortava no LF e devolvia o pai: a heranca indevida que o contrato proibe.
    pai = amb.repo("proj")
    estranho = pai / "X\nY"
    estranho.mkdir()
    _git(["init", "-q"], estranho, amb.vazio_dir)
    _git(["commit", "-q", "--allow-empty", "-m", "init"], estranho, amb.vazio_dir)
    assert af.project_root_de(str(estranho)) is None
    assert af.project_root_de(str(pai)) == str(pai)


def test_git_dir_do_ambiente_nao_altera_a_resolucao(amb, monkeypatch):
    raiz = amb.repo("proj")
    monkeypatch.setenv("GIT_DIR", str(amb.tmp / "nao-existe"))
    monkeypatch.setenv("GIT_WORK_TREE", str(amb.tmp / "nao-existe"))
    assert af.project_root_de(str(raiz)) == str(raiz)


# ---------------------------------------------------------------------------
# Prova de origem (11.2) e escrita
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("prompt", [
    "x /bigtech:autopilot --on",          # nao comeca pelo comando
    " /bigtech:autopilot --on",           # espaco antes
    "/bigtech:autopilotx --on",           # sufixo colado
    "/ap0probe:autopilot --on",           # outro namespace
    "/autopilotx",                        # sufixo colado na forma curta
])
def test_prompt_que_nao_comeca_pelo_comando_e_recusado_sem_escrita(amb, prompt):
    raiz = amb.repo("proj")
    res = amb.escreve(raiz, prompt=prompt)
    assert (res.acao, res.motivo) == ("RECUSADO", "ORDEM_INVALIDA")
    assert not os.path.exists(amb.pasta())


@pytest.mark.parametrize("envelope", [
    "/bigtech:autopilot --on <task-notification>x</task-notification>",
    "/bigtech:autopilot --on\n\n",
    "/bigtech:autopilot --on\n<channel source=\"x\">oi</channel>",
])
def test_prompt_com_envelope_e_recusado(amb, envelope):
    raiz = amb.repo("proj")
    res = amb.escreve(raiz, prompt=envelope)
    assert (res.acao, res.motivo) == ("RECUSADO", "ENVELOPE")


def test_forma_curta_do_comando_e_aceita_e_registrada(amb):
    raiz = amb.repo("proj")
    res = amb.escreve(raiz, prompt="/autopilot --on")
    assert res.acao == "GRAVADO"
    reg = json.loads(open(amb.arquivo(raiz), encoding="utf-8").read())
    assert reg["origem"]["comando"] == "/autopilot"


def test_origem_grava_sha256_do_prompt_e_ids_no_esquema_novo(amb):
    import hashlib
    raiz = amb.repo("proj")
    amb.escreve(raiz, prompt=PROMPT, prompt_id="p-9", session_id="sess-9")
    reg = json.loads(open(amb.arquivo(raiz), encoding="utf-8").read())
    assert reg["origem"] == {
        "comando": "/bigtech:autopilot", "prompt_id": "p-9", "session_id": "sess-9",
        "prompt_sha256": hashlib.sha256(PROMPT.encode("utf-8")).hexdigest(),
    }


def test_prompt_com_surrogate_e_recusado_sem_excecao(amb):
    raiz = amb.repo("proj")
    res = amb.escreve(raiz, prompt="/bigtech:autopilot --on \ud800")
    assert res.acao == "RECUSADO"


def test_on_grava_com_modos_e_o_leitor_ve_ativo_em_qualquer_worktree(amb):
    raiz = amb.repo("proj")
    sub = raiz / "src"
    sub.mkdir()
    res = amb.escreve(raiz)
    assert res.acao == "GRAVADO", res
    assert stat.S_IMODE(os.stat(amb.arquivo(raiz)).st_mode) == 0o600
    assert stat.S_IMODE(os.stat(amb.pasta()).st_mode) == 0o700
    sel = amb.sel(sub)
    assert sel.status == "ACTIVE"
    assert (sel.efetivo.nivel, sel.efetivo.dormindo) == ("on", False)
    assert sel.efetivo.escopos == frozenset(af.ESCOPOS)


def test_nenhum_temporario_sobra_apos_a_escrita(amb):
    raiz = amb.repo("proj")
    amb.escreve(raiz)
    assert not [n for n in os.listdir(amb.pasta()) if n.endswith(".tmp")]


def test_sleep_nao_cria_a_fila_e_nao_a_toca(amb):
    # Revisao 2 (W13): o escritor nunca cria, le, esvazia ou move a fila.
    raiz = amb.repo("proj")
    res = amb.escreve(raiz, ordem=ORDEM(sleep=True))
    assert (res.acao, res.motivo, res.fila_devida) == ("GRAVADO", "SLEEP", False)
    assert not os.path.exists(os.path.dirname(amb.fila(raiz)))
    assert amb.sel(raiz).efetivo.dormindo is True


def test_wake_reporta_fila_devida_e_nao_mexe_no_arquivo_da_fila(amb):
    raiz = amb.repo("proj")
    amb.escreve(raiz, ordem=ORDEM(sleep=True))
    os.makedirs(os.path.dirname(amb.fila(raiz)), exist_ok=True)
    with open(amb.fila(raiz), "w", encoding="utf-8") as arq:
        arq.write("pergunta pendente\n")
    res = amb.escreve(raiz, ordem=ORDEM(wake=True), prompt="/bigtech:autopilot --wake")
    assert (res.acao, res.fila_devida) == ("GRAVADO", True)
    assert open(amb.fila(raiz), encoding="utf-8").read() == "pergunta pendente\n"


def test_yolo_grava_as_oito_classes_e_janela_de_8h(amb):
    raiz = amb.repo("proj")
    res = amb.escreve(raiz, ordem=ORDEM(yolo=True), prompt="/bigtech:autopilot --yolo")
    assert res.motivo == "YOLO"
    sel = amb.sel(raiz)
    assert (sel.efetivo.nivel, sel.efetivo.irreversivel) == ("yolo", frozenset(af.CLASSES))
    reg = json.loads(open(amb.arquivo(raiz), encoding="utf-8").read())
    assert reg["yolo_expira_epoch"] - reg["yolo_ligado_em_epoch"] == 28800


def test_yolo_de_sono_e_recusado_e_o_arquivo_nao_muda(amb):
    raiz = amb.repo("proj")
    amb.escreve(raiz, ordem=ORDEM(sleep=True))
    antes = open(amb.arquivo(raiz), "rb").read()
    res = amb.escreve(raiz, ordem=ORDEM(yolo=True))
    assert (res.acao, res.motivo) == ("RECUSADO", "YOLO_EM_SONO")
    assert open(amb.arquivo(raiz), "rb").read() == antes


def test_yolo_vencido_vira_on_no_leitor_e_normaliza_na_proxima_escrita(amb):
    raiz = amb.repo("proj")
    amb.escreve(raiz, ordem=ORDEM(yolo=True), agora=AGORA)
    depois = AGORA + 28800 + 60
    assert amb.sel(raiz, agora=depois).efetivo.nivel == "on"
    assert amb.escreve(raiz, ordem=ORDEM(sleep=True), agora=depois).acao == "GRAVADO"
    reg = json.loads(open(amb.arquivo(raiz), encoding="utf-8").read())
    assert "irreversivel" not in reg and "yolo_expira_epoch" not in reg
    assert reg["ligado_em_epoch"] == AGORA


def test_sleep_mantem_escopos_do_arquivo_e_on_os_restaura(amb):
    raiz = amb.repo("proj")
    amb.escreve(raiz)
    caminho = amb.arquivo(raiz)
    reg = json.loads(open(caminho, encoding="utf-8").read())
    reg["escopos"] = ["push"]
    with open(caminho, "w", encoding="utf-8") as arq:
        arq.write(json.dumps(reg))
    os.chmod(caminho, 0o600)
    amb.escreve(raiz, ordem=ORDEM(sleep=True))
    assert json.loads(open(caminho, encoding="utf-8").read())["escopos"] == ["push"]
    amb.escreve(raiz, ordem=ORDEM(on=True))
    assert json.loads(open(caminho, encoding="utf-8").read())["escopos"] == list(af.ESCOPOS)


def test_ligado_em_e_mantido_entre_gravacoes(amb):
    raiz = amb.repo("proj")
    amb.escreve(raiz, agora=AGORA)
    amb.escreve(raiz, ordem=ORDEM(sleep=True), agora=AGORA + 500)
    reg = json.loads(open(amb.arquivo(raiz), encoding="utf-8").read())
    assert reg["ligado_em_epoch"] == AGORA


def test_off_apaga_e_o_segundo_off_nao_escreve(amb):
    raiz = amb.repo("proj")
    amb.escreve(raiz)
    assert amb.escreve(raiz, ordem=ORDEM(off=True), prompt="/bigtech:autopilot --off").motivo == "APAGADO"
    assert not os.path.exists(amb.arquivo(raiz))
    assert amb.escreve(raiz, ordem=ORDEM(off=True)).acao == "SEM_ESCRITA"


def test_off_exige_plugin_json_antes_da_guarda(amb):
    # Rev 8 (F-12, 11.2): --off tambem passa pela raiz do plugin antes da guarda. Sem plugin.json
    # legivel: PLUGIN_NAO_RESOLVIDO, e o flag fica.
    raiz = amb.repo("proj")
    amb.escreve(raiz)
    sem_json = amb.tmp / "plugin-sem-json"
    shutil.copytree(amb.plugin_root, sem_json)
    (sem_json / ".claude-plugin" / "plugin.json").unlink()
    res = af.aplicar_ordem(str(raiz), PROMPT_OFF, prompt_id="p", session_id="s",
                           plugin_root=str(sem_json), sessao_interativa=True,
                           config_dir=amb.cfg_dir, state_home=amb.state_home, agora=AGORA)
    assert res.motivo == "PLUGIN_NAO_RESOLVIDO"
    assert os.path.exists(amb.arquivo(raiz))


def test_sem_prova_de_origem_nada_e_criado(amb):
    raiz = amb.repo("proj")
    res = amb.escreve(raiz, prompt="")
    assert (res.acao, res.motivo) == ("RECUSADO", "ORDEM_INVALIDA")
    assert not os.path.exists(amb.pasta())


def test_fora_de_git_sob_tmp_recusa_com_root_not_allowed_sem_escrever(amb):
    solta = amb.tmp / "solta"
    solta.mkdir()
    res = amb.escreve(solta)
    assert (res.acao, res.motivo) == ("RECUSADO", "ROOT_NOT_ALLOWED")
    assert not os.path.exists(amb.pasta())


def test_pasta_de_bandeiras_como_link_e_recusada(amb):
    raiz = amb.repo("proj")
    alvo = amb.tmp / "alvo"
    alvo.mkdir()
    os.symlink(alvo, amb.pasta())
    res = amb.escreve(raiz)
    assert (res.acao, res.motivo) == ("RECUSADO", "DIR_UNSAFE")
    assert os.listdir(alvo) == []


def test_pasta_com_modo_errado_e_resetada_para_0700(amb):
    raiz = amb.repo("proj")
    os.makedirs(amb.pasta(), mode=0o700)
    os.chmod(amb.pasta(), 0o755)
    assert amb.escreve(raiz).acao == "GRAVADO"
    assert stat.S_IMODE(os.stat(amb.pasta()).st_mode) == 0o700


def test_arquivo_invalido_existente_recusa_e_nao_e_sobrescrito(amb):
    raiz = amb.repo("proj")
    os.makedirs(amb.pasta(), mode=0o700)
    caminho = amb.arquivo(raiz)
    with open(caminho, "w", encoding="utf-8") as arq:
        arq.write("{ nao e json")
    os.chmod(caminho, 0o600)
    res = amb.escreve(raiz)
    assert (res.acao, res.motivo) == ("RECUSADO", "EXISTENTE_INVALIDO")
    assert open(caminho, encoding="utf-8").read() == "{ nao e json"


def test_off_sobre_arquivo_invalido_o_apaga(amb):
    raiz = amb.repo("proj")
    os.makedirs(amb.pasta(), mode=0o700)
    caminho = amb.arquivo(raiz)
    with open(caminho, "w", encoding="utf-8") as arq:
        arq.write("{ nao e json")
    os.chmod(caminho, 0o600)
    assert amb.escreve(raiz, ordem=ORDEM(off=True)).motivo == "APAGADO"
    assert not os.path.exists(caminho)


def test_off_sobre_link_remove_o_link_e_preserva_o_alvo(amb):
    raiz = amb.repo("proj")
    os.makedirs(amb.pasta(), mode=0o700)
    alvo = amb.tmp / "alvo.json"
    alvo.write_text("{}", encoding="utf-8")
    caminho = amb.arquivo(raiz)
    os.symlink(alvo, caminho)
    assert amb.escreve(raiz, ordem=ORDEM(on=True)).motivo == "EXISTENTE_INVALIDO"
    assert amb.escreve(raiz, ordem=ORDEM(off=True)).motivo == "APAGADO"
    assert not os.path.lexists(caminho)
    assert alvo.read_text(encoding="utf-8") == "{}"


def test_off_sobre_diretorio_falha_sem_remover_nada(amb):
    raiz = amb.repo("proj")
    os.makedirs(amb.pasta(), mode=0o700)
    caminho = amb.arquivo(raiz)
    os.mkdir(caminho, 0o700)
    res = amb.escreve(raiz, ordem=ORDEM(off=True))
    assert res.acao == "FALHOU"
    assert os.path.isdir(caminho)


def test_umask_permissiva_nao_altera_o_modo_0600(amb):
    raiz = amb.repo("proj")
    antiga = os.umask(0)
    try:
        assert amb.escreve(raiz).acao == "GRAVADO"
    finally:
        os.umask(antiga)
    assert stat.S_IMODE(os.stat(amb.arquivo(raiz)).st_mode) == 0o600


def test_falha_de_escrita_remove_o_temporario_e_nao_deixa_arquivo(amb, monkeypatch):
    # Secao 3.4 passo 6: falha no meio da escrita limpa o temporario.
    raiz = amb.repo("proj")

    def escrita_quebrada(fd, dados):
        raise OSError(28, "disco cheio simulado")

    monkeypatch.setattr(af.os, "write", escrita_quebrada)
    res = amb.escreve(raiz)
    monkeypatch.undo()
    assert res.acao == "FALHOU"
    assert not os.path.exists(amb.arquivo(raiz))
    assert not [n for n in os.listdir(amb.pasta()) if n.endswith(".tmp")]


def test_fsync_do_diretorio_falho_depois_do_rename_reporta_gravado_com_pendencia(amb, monkeypatch):
    # O flag ja esta no disco; reportar FALHOU mentiria (secao 3.4, relato de estado).
    raiz = amb.repo("proj")

    def fsync_quebrado(pasta):
        raise OSError(5, "fsync simulado")

    monkeypatch.setattr(af, "_fsync_diretorio", fsync_quebrado)
    res = amb.escreve(raiz)
    monkeypatch.undo()
    assert res.acao == "GRAVADO"
    assert os.path.exists(amb.arquivo(raiz))
    assert any("fsync" in p for p in res.pendencias)


def test_decisoes_nova_cai_no_log_autopilot_sem_criar_o_arquivo(amb):
    raiz = amb.repo("proj")
    res = amb.escreve(raiz)
    reg = json.loads(open(amb.arquivo(raiz), encoding="utf-8").read())
    assert reg["decisoes"] == str(raiz / "docs" / "decisoes_autopilot.md")
    assert not os.path.exists(raiz / "docs")
    assert res.acao == "GRAVADO"


def test_decisoes_usa_o_log_existente_docs_decisoes(amb):
    raiz = amb.repo("proj")
    (raiz / "docs").mkdir()
    (raiz / "docs" / "decisoes.md").write_text("# log\n", encoding="utf-8")
    amb.escreve(raiz)
    reg = json.loads(open(amb.arquivo(raiz), encoding="utf-8").read())
    assert reg["decisoes"] == str(raiz / "docs" / "decisoes.md")


def test_decisoes_ignora_link_simbolico_como_log_existente(amb):
    raiz = amb.repo("proj")
    (raiz / "docs").mkdir()
    alvo = amb.tmp / "fora.md"
    alvo.write_text("x", encoding="utf-8")
    os.symlink(alvo, raiz / "docs" / "decisoes.md")
    amb.escreve(raiz)
    reg = json.loads(open(amb.arquivo(raiz), encoding="utf-8").read())
    assert reg["decisoes"] == str(raiz / "docs" / "decisoes_autopilot.md")


def test_reescrita_mantem_o_decisoes_do_flag_valido(amb):
    # Regra 1 de 2.4 (rev 8): o log do flag so se mantem enquanto for .md regular na raiz.
    raiz = amb.repo("proj")
    amb.escreve(raiz)
    (raiz / "docs").mkdir()
    (raiz / "docs" / "decisoes_autopilot.md").write_text("# log\n", encoding="utf-8")
    (raiz / "docs" / "decisoes.md").write_text("# outro\n", encoding="utf-8")
    amb.escreve(raiz, ordem=ORDEM(sleep=True))
    reg = json.loads(open(amb.arquivo(raiz), encoding="utf-8").read())
    assert reg["decisoes"] == str(raiz / "docs" / "decisoes_autopilot.md")


def test_estado_xdg_relativo_recusa_a_ordem(amb):
    raiz = amb.repo("proj")
    res = af.aplicar_ordem(str(raiz), PROMPT, prompt_id="p", session_id="s",
                           plugin_root=amb.plugin_root, sessao_interativa=True,
                           config_dir=amb.cfg_dir, state_home="relativo/estado", agora=AGORA)
    assert (res.acao, res.motivo) == ("RECUSADO", "ENTRADA_INVALIDA")
    assert not os.path.exists(amb.pasta())


def test_trava_bloqueia_o_escritor_ate_a_liberacao(amb):
    # Secao 3.4 passo 1: o escritor espera a trava exclusiva do .lock.
    import fcntl
    raiz = amb.repo("proj")
    os.makedirs(amb.pasta(), mode=0o700)
    fd = os.open(os.path.join(amb.pasta(), ".lock"), os.O_RDWR | os.O_CREAT, 0o600)
    fcntl.flock(fd, fcntl.LOCK_EX)
    resultado = {}

    def tenta():
        resultado["res"] = amb.escreve(raiz)

    fio = threading.Thread(target=tenta)
    fio.start()
    fio.join(timeout=0.5)
    bloqueado = fio.is_alive()
    fcntl.flock(fd, fcntl.LOCK_UN)
    os.close(fd)
    fio.join(timeout=30)
    assert bloqueado, "o escritor nao esperou a trava"
    assert resultado["res"].acao == "GRAVADO"
    assert stat.S_IMODE(os.stat(os.path.join(amb.pasta(), ".lock")).st_mode) == 0o600


# ---------------------------------------------------------------------------
# Leitor: raiz, aninhado, worktree, copia com outro nome (E22)
# ---------------------------------------------------------------------------


def test_worktree_compartilha_o_mesmo_arquivo_de_bandeira(amb):
    raiz = amb.repo("proj")
    wt = amb.tmp / "proj-wt"
    _git(["worktree", "add", "-q", str(wt), "-b", "wt"], raiz, amb.vazio_dir)
    amb.escreve(raiz)
    sel = amb.sel(wt.resolve())
    assert sel.status == "ACTIVE"
    assert sel.nome_ativo == os.path.basename(amb.arquivo(raiz))


def test_repositorio_aninhado_nao_herda_a_bandeira(amb):
    raiz = amb.repo("proj")
    lib = raiz / "vendor" / "lib"
    lib.mkdir(parents=True)
    _git(["init", "-q"], lib, amb.vazio_dir)
    _git(["commit", "-q", "--allow-empty", "-m", "init"], lib, amb.vazio_dir)
    amb.escreve(raiz)
    sel = amb.sel(lib.resolve())
    assert sel.status == "NONE_VALID"
    assert sel.candidatos[0][1] == "PROJECT_MISMATCH"


def test_copia_com_outro_nome_nao_concede_depois_do_off(amb):
    # Cenario AP3B-02: o original sai com --off, a copia com outro nome nao pode valer.
    raiz = amb.repo("proj")
    amb.escreve(raiz)
    copia = os.path.join(amb.pasta(), "copia-00000000.json")
    with open(amb.arquivo(raiz), "rb") as origem, open(copia, "wb") as destino:
        destino.write(origem.read())
    os.chmod(copia, 0o600)
    antes = amb.sel(raiz)
    assert antes.status == "ACTIVE"
    assert ("copia-00000000.json", "SLUG_MISMATCH") in antes.candidatos
    amb.escreve(raiz, ordem=ORDEM(off=True))
    sel = amb.sel(raiz)
    assert sel.status == "NONE_VALID"
    assert sel.candidatos == (("copia-00000000.json", "SLUG_MISMATCH"),)


def test_arquivos_que_nao_sao_candidatos_sao_ignorados(amb):
    raiz = amb.repo("proj")
    os.makedirs(amb.pasta(), mode=0o700)
    for nome in (".lock", ".proj.json.abc.tmp", "oneshot-clean-x.json", "notas.txt"):
        with open(os.path.join(amb.pasta(), nome), "w", encoding="utf-8") as arq:
            arq.write("x")
    assert amb.sel(raiz).status == "NO_FLAG"


# ---------------------------------------------------------------------------
# Leitura segura (3.3): cada fato de arquivo tem de virar seu motivo
# ---------------------------------------------------------------------------


def _bandeira(amb, raiz):
    amb.escreve(raiz)
    return amb.arquivo(raiz)


def test_modo_0644_e_wrong_mode(amb):
    raiz = amb.repo("proj")
    os.chmod(_bandeira(amb, raiz), 0o644)
    assert amb.sel(raiz).candidatos[0][1] == "WRONG_MODE"


@pytest.mark.skipif(hasattr(os, "geteuid") and os.geteuid() == 0,
                    reason="como root, a permissao 0000 nao impede a leitura")
def test_modo_0000_ainda_e_wrong_mode_e_nao_unreadable(amb):
    raiz = amb.repo("proj")
    os.chmod(_bandeira(amb, raiz), 0o000)
    assert amb.sel(raiz).candidatos[0][1] == "WRONG_MODE"


def test_link_simbolico_e_symlink(amb):
    raiz = amb.repo("proj")
    caminho = _bandeira(amb, raiz)
    alvo = amb.tmp / "alvo.json"
    alvo.write_bytes(open(caminho, "rb").read())
    os.chmod(alvo, 0o600)
    os.unlink(caminho)
    os.symlink(alvo, caminho)
    assert amb.sel(raiz).candidatos[0][1] == "SYMLINK"


def test_pasta_com_nome_de_flag_e_not_regular(amb):
    raiz = amb.repo("proj")
    caminho = _bandeira(amb, raiz)
    os.unlink(caminho)
    os.mkdir(caminho, 0o700)
    assert amb.sel(raiz).candidatos[0][1] == "NOT_REGULAR_FILE"


def test_arquivo_acima_de_64k_e_too_large(amb):
    raiz = amb.repo("proj")
    caminho = _bandeira(amb, raiz)
    reg = json.loads(open(caminho, encoding="utf-8").read())
    reg["ordem_verbatim"] = "x" * 70000
    with open(caminho, "w", encoding="utf-8") as arq:
        arq.write(json.dumps(reg))
    os.chmod(caminho, 0o600)
    assert amb.sel(raiz).candidatos[0][1] == "TOO_LARGE"


def test_diretorio_0755_e_dir_unsafe_para_todo_candidato(amb):
    raiz = amb.repo("proj")
    _bandeira(amb, raiz)
    os.chmod(amb.pasta(), 0o755)
    assert amb.sel(raiz).candidatos[0][1] == "DIR_UNSAFE"


def test_troca_do_arquivo_entre_lstat_e_open_e_unreadable(amb, monkeypatch):
    # Secao 3.3 passo 3: inode diferente no fstat e UNREADABLE, com os fatos do lstat.
    raiz = amb.repo("proj")
    _bandeira(amb, raiz)
    real = os.fstat

    def fstat_trocado(fd):
        st = real(fd)
        return types.SimpleNamespace(st_dev=st.st_dev, st_ino=st.st_ino + 1, st_mode=st.st_mode,
                                     st_uid=st.st_uid, st_size=st.st_size, st_nlink=st.st_nlink)

    monkeypatch.setattr(af.os, "fstat", fstat_trocado)
    assert amb.sel(raiz).candidatos[0][1] == "UNREADABLE"


def test_leitor_nao_aceita_plataforma_nao_suportada(amb, monkeypatch):
    raiz = amb.repo("proj")
    _bandeira(amb, raiz)
    monkeypatch.setattr(af, "PLATAFORMA_SUPORTADA", False)
    sel = amb.sel(raiz)
    assert sel.status == "UNSUPPORTED_PLATFORM" and sel.efetivo is None


def test_escritor_recusa_plataforma_nao_suportada_antes_de_tocar_o_disco(amb, monkeypatch):
    raiz = amb.repo("proj")
    monkeypatch.setattr(af, "PLATAFORMA_SUPORTADA", False)
    res = amb.escreve(raiz, ordem=ORDEM(off=True))
    assert (res.acao, res.motivo) == ("RECUSADO", "UNSUPPORTED_PLATFORM")
    assert not os.path.exists(amb.pasta())


# ---------------------------------------------------------------------------
# CLI somente leitura: chaves do JSON estaveis (AP-4b depende delas)
# ---------------------------------------------------------------------------


CHAVES_ESTADO = {"status", "arquivo", "efetivo", "candidatos", "project_root", "slug"}


def _cli(argv, amb, cwd):
    env = _git_env()
    env.update({"HOME": os.environ["HOME"], "CLAUDE_CONFIG_DIR": amb.cfg_dir,
                "XDG_STATE_HOME": amb.state_home})
    return subprocess.run(
        [sys.executable, "-I", os.path.join(os.path.dirname(af.__file__), "autopilot_flag.py"), *argv],
        cwd=cwd, env=env, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)


def test_cli_estado_imprime_as_chaves_estaveis_e_nao_escreve_nada(amb):
    raiz = amb.repo("proj")
    antes = sorted(os.listdir(amb.tmp))
    res = _cli(["estado", str(raiz)], amb, str(raiz))
    assert res.returncode == 0, res.stderr
    saida = json.loads(res.stdout)
    assert set(saida) == CHAVES_ESTADO
    assert saida["status"] == "NO_FLAG"
    assert sorted(os.listdir(amb.tmp)) == antes
    assert not os.path.exists(amb.pasta())


def test_cli_nao_aceita_comando_de_escrita(amb):
    raiz = amb.repo("proj")
    for argv in (["on"], ["--on"], ["off"], ["--yolo"], ["sleep"]):
        assert _cli(argv, amb, str(raiz)).returncode == 2, argv
    assert not os.path.exists(amb.pasta())


# ---------------------------------------------------------------------------
# Revisao 3 (11.2): guarda, origem, gramatica, status
# ---------------------------------------------------------------------------


def _sem_guarda(amb):
    (pathlib.Path(amb.plugin_root) / "hooks" / "hooks.json").unlink()


def test_sem_guarda_registrada_recusa_toda_ordem_inclusive_off(amb):
    raiz = amb.repo("proj")
    _sem_guarda(amb)
    assert (amb.escreve(raiz).motivo) == "PROVA_INCOMPLETA"
    assert amb.escreve(raiz, ordem=ORDEM(off=True)).motivo == "PROVA_INCOMPLETA"
    assert not os.path.exists(amb.pasta())


def test_guarda_como_link_nao_conta(amb):
    raiz = amb.repo("proj")
    guarda = pathlib.Path(amb.plugin_root) / "hooks" / "autopilot_guarda.py"
    alvo = amb.tmp / "guarda-real.py"
    alvo.write_text("# real\n", encoding="utf-8")
    guarda.unlink()
    os.symlink(alvo, guarda)
    assert amb.escreve(raiz).motivo == "PROVA_INCOMPLETA"


def test_guarda_com_matcher_que_nao_cobre_as_quatro_ferramentas_nao_conta(amb):
    raiz = amb.repo("proj")
    caminho = pathlib.Path(amb.plugin_root) / "hooks" / "hooks.json"
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    dados["hooks"]["PreToolUse"][0]["matcher"] = "ScheduleWakeup"
    caminho.write_text(json.dumps(dados), encoding="utf-8")
    assert amb.escreve(raiz).motivo == "PROVA_INCOMPLETA"


def test_origem_nao_interativa_ou_desconhecida_recusa(amb):
    raiz = amb.repo("proj")
    assert amb.escreve(raiz, sessao_interativa=False).motivo == "ORIGEM_NAO_HUMANA"
    assert amb.escreve(raiz, sessao_interativa=None).motivo == "ORIGEM_NAO_HUMANA"
    assert not os.path.exists(amb.pasta())


def test_plugin_sem_plugin_json_recusa_escrita_com_plugin_nao_resolvido(amb):
    raiz = amb.repo("proj")
    sem_json = amb.tmp / "plugin-sem-json"
    shutil.copytree(amb.plugin_root, sem_json)
    (sem_json / ".claude-plugin" / "plugin.json").unlink()
    res = af.aplicar_ordem(str(raiz), PROMPT, prompt_id="p", session_id="s",
                           plugin_root=str(sem_json), sessao_interativa=True,
                           config_dir=amb.cfg_dir, state_home=amb.state_home, agora=AGORA)
    assert (res.acao, res.motivo) == ("RECUSADO", "PLUGIN_NAO_RESOLVIDO")


@pytest.mark.parametrize("prompt", [
    "/bigtech:autopilot --on --on",
    "/bigtech:autopilot --wake --awake",
    "/bigtech:autopilot  --on",
    "/bigtech:autopilot --on ",
    "/bigtech:autopilot --on\t",
    "/bigtech:autopilot --bogus",
    "/bigtech:autopilot --status --on",
    "/bigtech:autopilot --on texto livre",
    "/bigtech:autopilot --on ç",
])
def test_gramatica_estrita_recusa_com_ordem_invalida(amb, prompt):
    raiz = amb.repo("proj")
    res = amb.escreve(raiz, prompt=prompt)
    assert (res.acao, res.motivo) == ("RECUSADO", "ORDEM_INVALIDA"), prompt
    assert not os.path.exists(amb.pasta())


def test_linha_final_unica_e_aceita_e_nao_entra_em_ordem_verbatim(amb):
    raiz = amb.repo("proj")
    assert amb.escreve(raiz, prompt="/bigtech:autopilot --on\n").acao == "GRAVADO"
    reg = json.loads(open(amb.arquivo(raiz), encoding="utf-8").read())
    assert reg["ordem_verbatim"] == "/bigtech:autopilot --on"


@pytest.mark.parametrize("prompt", ["/bigtech:autopilot", "/bigtech:autopilot --status"])
def test_comando_nu_e_status_mostram_estado_e_nao_escrevem(amb, prompt):
    raiz = amb.repo("proj")
    # Passos 4 e 5 nao se aplicam (11.2): a guarda ausente nao impede o status.
    _sem_guarda(amb)
    res = amb.escreve(raiz, prompt=prompt, sessao_interativa=None)
    assert (res.acao, res.motivo) == ("SEM_ESCRITA", "STATUS")
    assert not os.path.exists(amb.pasta())


def test_config_dir_relativo_recusa_com_entrada_invalida(amb):
    raiz = amb.repo("proj")
    res = af.aplicar_ordem(str(raiz), PROMPT, prompt_id="p", session_id="s",
                           plugin_root=amb.plugin_root, sessao_interativa=True,
                           config_dir="relativo/cfg", state_home=amb.state_home, agora=AGORA)
    assert (res.acao, res.motivo) == ("RECUSADO", "ENTRADA_INVALIDA")


def test_sleep_mais_yolo_recusado_pela_combinacao_e_yolo_liberado(amb):
    raiz = amb.repo("proj")
    assert amb.escreve(raiz, ordem=ORDEM(sleep=True, yolo=True)).motivo == "SLEEP_YOLO_COMBINADO"
    assert amb.escreve(raiz, ordem=ORDEM(yolo=True)).motivo == "YOLO"


def test_flag_com_ligacao_extra_e_not_regular_file(amb):
    # Revisao 3 (3.2, 3.3 passo 1): st_nlink != 1 nao e aberto e vira NOT_REGULAR_FILE.
    raiz = amb.repo("proj")
    caminho = _bandeira(amb, raiz)
    os.link(caminho, caminho + ".extra")
    try:
        assert amb.sel(raiz).candidatos[0][1] == "NOT_REGULAR_FILE"
    finally:
        os.unlink(caminho + ".extra")


def test_xdg_relativo_do_ambiente_recusa_a_ordem(amb, monkeypatch):
    # 2.4 (rev 3): o XDG_STATE_HOME relativo vindo do ambiente tambem e recusado, sem cair no padrao.
    raiz = amb.repo("proj")
    monkeypatch.setenv("XDG_STATE_HOME", "relativo/estado")
    res = af.aplicar_ordem(str(raiz), PROMPT, prompt_id="p", session_id="s",
                           plugin_root=amb.plugin_root, sessao_interativa=True,
                           config_dir=amb.cfg_dir, agora=AGORA)
    assert (res.acao, res.motivo) == ("RECUSADO", "ENTRADA_INVALIDA")


def test_comando_nu_com_linha_final_e_status(amb):
    # 11.2 passo 3: a linha final unica e opcional; o comando nu mostra estado e nao escreve.
    raiz = amb.repo("proj")
    res = amb.escreve(raiz, prompt="/bigtech:autopilot\n")
    assert (res.acao, res.motivo) == ("SEM_ESCRITA", "STATUS")
    assert not os.path.exists(amb.pasta())


def test_flag_com_ligacao_extra_nao_e_aberto(amb, monkeypatch):
    # 3.3 passo 1: st_nlink != 1 e recusado sem open; o teste conta as chamadas a os.open.
    raiz = amb.repo("proj")
    caminho = _bandeira(amb, raiz)
    os.link(caminho, caminho + ".extra")
    abertos = []
    real_open = os.open

    def registra(path, *args, **kwargs):
        if os.fspath(path) == caminho:
            abertos.append(path)
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr(af.os, "open", registra)
    try:
        sel = amb.sel(raiz)
    finally:
        os.unlink(caminho + ".extra")
    assert sel.candidatos[0][1] == "NOT_REGULAR_FILE"
    assert abertos == []


# ---------------------------------------------------------------------------
# Revisao 6: sem git (2.2, R8, R9, R15, W3). As pastas ficam sob HOME: fora dele, a
# raiz de /tmp e recusada (ROOT_NOT_ALLOWED).
# ---------------------------------------------------------------------------

ORIGEM_T = af.Origem("/bigtech:autopilot", "p-1", "sess-1", "a" * 64)


def _sob_home(amb, *partes):
    caminho = amb.tmp.joinpath("home", *partes)
    caminho.mkdir(parents=True, exist_ok=True)
    return caminho.resolve()


def _grava_flag_direto(amb, raiz):
    """Grava um flag valido sem o escritor, que segue o flag ativo do ancestral (W3)."""
    reg = af.montar_registro(
        af.Estado("ON", ligado=AGORA), project_root=str(raiz), ordem_verbatim=PROMPT,
        origem=ORIGEM_T, install_id="b" * 64, versao="2.4.0", fila=amb.fila(raiz),
        decisoes=os.path.join(str(raiz), "docs", "decisoes_autopilot.md"))
    os.makedirs(amb.pasta(), mode=0o700, exist_ok=True)
    caminho = amb.arquivo(raiz)
    with open(caminho, "w", encoding="utf-8") as arq:
        json.dump(reg, arq)
    os.chmod(caminho, 0o600)


def test_sonda_git_distingue_none_de_repo(amb):
    sem = _sob_home(amb, "sem")
    assert af.sonda_git(str(sem)) == ("none", None)
    repo = amb.repo("proj")
    assert af.sonda_git(str(repo)) == ("repo", str(repo / ".git"))


def test_entrada_git_que_git_nao_le_torna_o_estado_desconhecido(amb):
    pai = _sob_home(amb, "pai")
    (pai / ".git").write_text("gitdir: /nao/existe\n", encoding="utf-8")
    filho = pai / "a"
    filho.mkdir()
    assert af.sonda_git(str(filho.resolve())) == ("unknown", None)


def test_entrada_git_ilegivel_nao_cai_no_estado_none(amb, monkeypatch):
    sem = _sob_home(amb, "ilegivel")
    real = os.lstat

    def lstat_negado(caminho, *args, **kwargs):
        if str(caminho).endswith(".git"):
            raise PermissionError(13, "negado", str(caminho))
        return real(caminho, *args, **kwargs)

    monkeypatch.setattr(af.os, "lstat", lstat_negado)
    assert af.sonda_git(str(sem)) == ("unknown", None)


def test_escritor_recusa_raiz_nao_git_fora_de_home_com_root_not_allowed(amb):
    fora = amb.tmp / "fora"
    fora.mkdir()
    res = amb.escreve(fora.resolve())
    assert (res.acao, res.motivo) == ("RECUSADO", "ROOT_NOT_ALLOWED")


def test_escritor_recusa_home_como_raiz_com_root_not_allowed(amb):
    res = amb.escreve(_sob_home(amb))
    assert (res.acao, res.motivo) == ("RECUSADO", "ROOT_NOT_ALLOWED")


def test_sem_git_grava_e_leitor_aplica_a_raiz_do_cwd_sem_escopos_de_git(amb):
    cwd = _sob_home(amb, "notes", "a")
    res = amb.escreve(cwd)
    assert res.acao == "GRAVADO", res
    sel = amb.sel(cwd)
    assert (sel.status, sel.nome_ativo) == ("ACTIVE", af.slug_do_projeto(str(cwd)) + ".json")
    assert "push" not in sel.efetivo.escopos and "clean" in sel.efetivo.escopos


def test_sem_git_o_flag_ancestral_vale_para_o_subdiretorio(amb):
    notes = _sob_home(amb, "notes")
    cwd = _sob_home(amb, "notes", "a", "b")
    _grava_flag_direto(amb, notes)
    sel = amb.sel(cwd)
    assert (sel.status, sel.nome_ativo) == ("ACTIVE", af.slug_do_projeto(str(notes)) + ".json")


def test_sem_git_vence_o_flag_valido_mais_proximo_do_cwd(amb):
    notes = _sob_home(amb, "notes")
    inner = _sob_home(amb, "notes", "a")
    cwd = _sob_home(amb, "notes", "a", "b")
    _grava_flag_direto(amb, notes)
    _grava_flag_direto(amb, inner)
    sel = amb.sel(cwd)
    assert (sel.status, sel.nome_ativo) == ("ACTIVE", af.slug_do_projeto(str(inner)) + ".json")


def test_sem_git_flag_valido_distante_vence_flag_proximo_invalido(amb):
    notes = _sob_home(amb, "notes")
    inner = _sob_home(amb, "notes", "a")
    cwd = _sob_home(amb, "notes", "a", "b")
    _grava_flag_direto(amb, notes)
    caminho = amb.arquivo(inner)
    with open(caminho, "w", encoding="utf-8") as arq:
        arq.write("{}")
    os.chmod(caminho, 0o600)
    sel = amb.sel(cwd)
    assert (sel.status, sel.nome_ativo) == ("ACTIVE", af.slug_do_projeto(str(notes)) + ".json")


def test_sem_git_escritor_age_sobre_o_flag_ativo_do_ancestral(amb):
    notes = _sob_home(amb, "notes")
    cwd = _sob_home(amb, "notes", "a", "b")
    _grava_flag_direto(amb, notes)
    res = amb.escreve(cwd, ordem=ORDEM(off=True))
    assert (res.acao, res.motivo) == ("GRAVADO", "APAGADO")
    assert res.arquivo == amb.arquivo(notes)
    assert not os.path.exists(amb.arquivo(notes))


def test_flag_ancestral_nao_vale_quando_git_nao_le_entrada_acima(amb):
    notes = _sob_home(amb, "notes")
    _grava_flag_direto(amb, notes)
    (notes / ".git").write_text("gitdir: /nao/existe\n", encoding="utf-8")
    cwd = notes / "a"
    cwd.mkdir()
    sel = amb.sel(cwd.resolve())
    assert sel.status == "NONE_VALID"
    assert dict(sel.candidatos)[af.slug_do_projeto(str(notes)) + ".json"] == "PROJECT_UNRESOLVED"


def test_git_que_esgota_o_tempo_torna_o_estado_desconhecido(amb, monkeypatch):
    lento = _sob_home(amb, "lento")

    def expira(*args, **kwargs):
        raise subprocess.TimeoutExpired(cmd="git", timeout=5)

    monkeypatch.setattr(af.subprocess, "run", expira)
    assert af.sonda_git(str(lento)) == ("unknown", None)


def test_git_com_erro_de_sistema_torna_o_estado_desconhecido(amb, monkeypatch):
    quebrado = _sob_home(amb, "quebrado")

    def falha(*args, **kwargs):
        raise OSError(5, "erro de entrada e saida")

    monkeypatch.setattr(af.subprocess, "run", falha)
    assert af.sonda_git(str(quebrado)) == ("unknown", None)


# ---------------------------------------------------------------------------
# Lacunas da mutacao independente do AP-3b (rodada 6): sonda git, modos, escritor
# ---------------------------------------------------------------------------


def _espia_run(monkeypatch):
    """Guarda os kwargs de cada subprocess.run e deixa o git real rodar."""
    capturados = []
    real = subprocess.run

    def espiao(*args, **kwargs):
        capturados.append(kwargs)
        return real(*args, **kwargs)

    monkeypatch.setattr(af.subprocess, "run", espiao)
    return capturados


def _git_devolve(monkeypatch, saida: bytes) -> None:
    def devolve(*args, **kwargs):
        return subprocess.CompletedProcess(args, 0, stdout=saida, stderr=b"")

    monkeypatch.setattr(af.subprocess, "run", devolve)


def test_sonda_git_roda_com_prazo_de_5_segundos_e_stdin_fechado(amb, monkeypatch):
    repo = amb.repo("proj")
    capturados = _espia_run(monkeypatch)
    assert af.sonda_git(str(repo)) == ("repo", str(repo / ".git"))
    assert len(capturados) == 1
    assert capturados[0]["timeout"] == 5
    assert capturados[0]["stdin"] is subprocess.DEVNULL


def test_sonda_git_nao_repassa_nenhuma_variavel_git_do_ambiente(amb, monkeypatch):
    repo = amb.repo("proj")
    monkeypatch.setenv("GIT_COMMON_DIR", str(amb.tmp / "nao-existe" / ".git"))
    monkeypatch.setenv("GIT_INDEX_FILE", str(amb.tmp / "indice"))
    capturados = _espia_run(monkeypatch)
    assert af.sonda_git(str(repo)) == ("repo", str(repo / ".git"))
    assert not [k for k in capturados[0]["env"] if k.startswith("GIT_")]


def test_git_common_dir_herdado_que_nao_existe_nao_altera_a_resolucao(amb, monkeypatch):
    raiz = amb.repo("proj")
    monkeypatch.setenv("GIT_COMMON_DIR", str(amb.tmp / "nao-existe" / ".git"))
    assert af.sonda_git(str(raiz)) == ("repo", str(raiz / ".git"))


def test_git_common_dir_herdado_de_outro_repositorio_nao_troca_a_raiz(amb, monkeypatch):
    # Direcao grave: um GIT_COMMON_DIR herdado nao pode conceder o flag de outro projeto.
    raiz = amb.repo("proj")
    outro = amb.repo("outro")
    monkeypatch.setenv("GIT_COMMON_DIR", str(outro / ".git"))
    assert af.project_root_de(str(raiz)) == str(raiz)
    assert af.sonda_git(str(raiz)) == ("repo", str(raiz / ".git"))


def test_primeira_linha_vazia_da_sonda_git_nao_vira_caminho(amb, monkeypatch):
    cwd = _sob_home(amb, "vazio")
    _git_devolve(monkeypatch, b"\n/x/.git\n")
    assert af.sonda_git(str(cwd)) == ("unknown", None)


def test_sonda_git_devolve_o_c_canonico_mesmo_quando_git_imprime_um_link(amb, monkeypatch):
    repo = amb.repo("proj")
    link = amb.tmp / "atalho.git"
    link.symlink_to(repo / ".git")
    _git_devolve(monkeypatch, (str(link) + "\n").encode("utf-8"))
    assert af.sonda_git(str(repo)) == ("repo", os.path.realpath(str(link)))


def test_escritor_com_plugin_desabilitado_segue_o_flag_valido_do_ancestral(amb):
    # W12: o escritor nao checa habilitacao do plugin; o flag do ancestral continua o alvo.
    notes = _sob_home(amb, "notes")
    cwd = _sob_home(amb, "notes", "a", "b")
    _grava_flag_direto(amb, notes)
    pathlib.Path(amb.cfg_dir, "settings.json").write_text(
        json.dumps({"enabledPlugins": {"bigtech@petrinhu": False}}), encoding="utf-8")
    res = amb.escreve(cwd, ordem=ORDEM(sleep=True))
    assert res.acao == "GRAVADO", res
    assert res.arquivo == amb.arquivo(notes)
    assert not os.path.lexists(amb.arquivo(cwd))


def test_off_com_plugin_desabilitado_apaga_o_flag_do_ancestral(amb):
    notes = _sob_home(amb, "notes")
    cwd = _sob_home(amb, "notes", "a", "b")
    _grava_flag_direto(amb, notes)
    pathlib.Path(amb.cfg_dir, "settings.json").write_text(
        json.dumps({"enabledPlugins": {"bigtech@petrinhu": False}}), encoding="utf-8")
    res = amb.escreve(cwd, ordem=ORDEM(off=True))
    assert (res.acao, res.motivo) == ("GRAVADO", "APAGADO")
    assert res.arquivo == amb.arquivo(notes)
    assert not os.path.lexists(amb.arquivo(notes))


def test_off_sem_pasta_de_bandeiras_nao_cria_a_pasta(amb):
    raiz = _sob_home(amb, "notes")
    res = amb.escreve(raiz, ordem=ORDEM(off=True))
    assert (res.acao, res.motivo) == ("SEM_ESCRITA", "NADA_LIGADO")
    assert not os.path.lexists(amb.pasta())


def test_raiz_principal_com_controle_recusa_com_project_unresolved_sem_criar_nada(amb, monkeypatch):
    monkeypatch.setattr(af, "sonda_git", lambda cwd: ("repo", "/x\x01y/proj/.git"))
    res = amb.escreve(_sob_home(amb, "proj"))
    assert (res.acao, res.motivo) == ("RECUSADO", "PROJECT_UNRESOLVED")
    assert not os.path.lexists(amb.pasta())


def test_home_nao_canonico_fora_de_git_recusa_sem_escrever(amb, monkeypatch):
    # 2.1 e W3 (rev 7): HOME canonico e exigido sempre, no passo 6 (ENTRADA_INVALIDA), antes das
    # regras de raiz. Fora de git o cwd e canonico, so HOME nao e.
    monkeypatch.setattr(af, "sonda_git", lambda cwd: ("none", None))
    res = amb.escreve("/x/notes", home="/x\x01y")
    assert (res.acao, res.motivo) == ("RECUSADO", "ENTRADA_INVALIDA"), res
    assert not os.path.lexists(amb.pasta())


def test_home_nao_canonico_dentro_de_git_recusa_com_entrada_invalida(amb):
    # Rev 7: dentro de git o HOME tambem precisa ser canonico. Antes a ordem era gravada.
    raiz = amb.repo("proj")
    res = amb.escreve(raiz, home="/x\x01y")
    assert (res.acao, res.motivo) == ("RECUSADO", "ENTRADA_INVALIDA"), res
    assert not os.path.lexists(amb.arquivo(raiz))


def test_home_relativo_recusa_com_entrada_invalida(amb):
    raiz = amb.repo("proj")
    res = amb.escreve(raiz, home="relativo/home")
    assert (res.acao, res.motivo) == ("RECUSADO", "ENTRADA_INVALIDA"), res
    assert not os.path.lexists(amb.arquivo(raiz))


def test_decisoes_ambiguo_recusa_sem_gravar_e_lista_os_caminhos(amb):
    # Rev 8 (2.4 regra 4): docs/ tem prioridade; dois logs em docs/ recusam, e o da raiz nao conta.
    raiz = amb.repo("proj")
    (raiz / "docs").mkdir()
    (raiz / "decisoes.md").write_text("# a\n", encoding="utf-8")
    (raiz / "docs" / "decisoes.md").write_text("# b\n", encoding="utf-8")
    (raiz / "docs" / "decisions.md").write_text("# c\n", encoding="utf-8")
    res = amb.escreve(raiz)
    assert (res.acao, res.motivo) == ("RECUSADO", "DECISOES_AMBIGUO"), res
    assert not os.path.lexists(amb.arquivo(raiz))
    assert sorted(res.pendencias) == sorted([str(raiz / "docs" / "decisoes.md"),
                                             str(raiz / "docs" / "decisions.md")])


def test_decisoes_ambiguo_nao_impede_reescrita_de_flag_vivo(amb):
    # Regra 1 de 2.4: com flag valido o log nao e resolvido de novo; so a criacao o consulta.
    raiz = amb.repo("proj")
    assert amb.escreve(raiz).acao == "GRAVADO"
    (raiz / "decisoes.md").write_text("# a\n", encoding="utf-8")
    (raiz / "docs").mkdir()
    (raiz / "docs" / "decisions.md").write_text("# b\n", encoding="utf-8")
    res = amb.escreve(raiz, ordem=ORDEM(sleep=True))
    assert res.acao == "GRAVADO", res
    assert "DECISOES_AMBIGUO" != res.motivo


def test_decisoes_ambiguo_nao_impede_o_off(amb):
    raiz = amb.repo("proj")
    assert amb.escreve(raiz).acao == "GRAVADO"
    (raiz / "decisoes.md").write_text("# a\n", encoding="utf-8")
    (raiz / "docs").mkdir()
    (raiz / "docs" / "decisions.md").write_text("# b\n", encoding="utf-8")
    res = amb.escreve(raiz, ordem=ORDEM(off=True))
    assert (res.acao, res.motivo) == ("GRAVADO", "APAGADO"), res
    assert not os.path.lexists(amb.arquivo(raiz))


def test_sleep_mais_yolo_com_decisoes_ambiguo_responde_a_combinacao(amb):
    # Passo 9 vem antes do passo 10 da ordem de escrita (11.2): a combinacao e recusada primeiro.
    raiz = amb.repo("proj")
    (raiz / "decisoes.md").write_text("# a\n", encoding="utf-8")
    (raiz / "docs").mkdir()
    (raiz / "docs" / "decisions.md").write_text("# b\n", encoding="utf-8")
    res = amb.escreve(raiz, ordem=ORDEM(sleep=True, yolo=True))
    assert (res.acao, res.motivo) == ("RECUSADO", "SLEEP_YOLO_COMBINADO"), res


def test_origem_sha256_cobre_o_prompt_inteiro_com_a_linha_final(amb):
    raiz = _sob_home(amb, "notes")
    res = amb.escreve(raiz, prompt="/bigtech:autopilot --on\n")
    assert res.acao == "GRAVADO", res
    assert res.registro["origem"]["prompt_sha256"] == \
        hashlib.sha256(b"/bigtech:autopilot --on\n").hexdigest()


def test_pasta_de_bandeiras_com_modo_0500_e_dir_unsafe_para_o_leitor(amb):
    raiz = _sob_home(amb, "notes")
    _grava_flag_direto(amb, raiz)
    os.chmod(amb.pasta(), 0o500)
    try:
        sel = amb.sel(raiz)
    finally:
        os.chmod(amb.pasta(), 0o700)
    assert sel.status == "NONE_VALID"
    assert dict(sel.candidatos)[af.slug_do_projeto(str(raiz)) + ".json"] == "DIR_UNSAFE"


def test_escrita_sob_umask_restritiva_grava_o_temporario_com_0600(amb):
    raiz = _sob_home(amb, "notes")
    antiga = os.umask(0o300)
    try:
        res = amb.escreve(raiz)
    finally:
        os.umask(antiga)
    assert res.acao == "GRAVADO", res
    assert stat.S_IMODE(os.stat(res.arquivo).st_mode) == 0o600


def test_pasta_criada_sob_umask_restritiva_fica_0700(amb):
    raiz = _sob_home(amb, "notes")
    antiga = os.umask(0o700)
    try:
        res = amb.escreve(raiz)
    finally:
        os.umask(antiga)
    assert res.acao == "GRAVADO", res
    assert stat.S_IMODE(os.stat(amb.pasta()).st_mode) == 0o700
