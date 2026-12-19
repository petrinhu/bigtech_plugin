"""Revisao 8 do contrato da bandeira v2 (skills/autopilot/references/flag-v2.md).

Regras novas ou alteradas, uma por grupo de testes:
- git_common_dir (4, 2.2, 5.6, 8, E23, I5): escritor grava na criacao e no --on em repositorio,
  leitor valida e concede git so com a chave;
- authorize nunca concede legal nem secret-key (5.2, 5.5);
- nome de log de decisoes sem sufixo de data e prioridade de docs/ (2.4);
- --off na raiz errada com colisao de slug recusa e preserva o outro flag (2.2, 3.6);
- caminhos resolvidos por realpath antes das comparacoes e DIR_UNSAFE para config nao canonico
  (2.1, 6.1, 6.4 passo 0);
- --off passa pela raiz do plugin antes da guarda, e PROVA_INCOMPLETA para ids fora do padrao
  (11.2, F-12, 6.3).

Os testes puros usam os fixtures do contrato como base. Os de escritor usam pastas temporarias
(somente POSIX, secao 16).
"""

from __future__ import annotations

import dataclasses
import json
import os
import pathlib
import subprocess
import sys

import autopilot_flag as af
import pytest
from autopilot_flag_harness import FIXTURES, contexto_de

POSIX_OK = sys.platform in ("linux", "darwin")
pytestmark = pytest.mark.skipif(not POSIX_OK, reason="secao 16: so Linux e macOS")

AGORA = 1797000000
ORDEM = af.Ordem
PROMPT_ON = "/bigtech:autopilot --on"


def _caso(nome: str) -> af.Contexto:
    dados = json.loads((FIXTURES / f"{nome}.verdict.json").read_text(encoding="utf-8"))
    return contexto_de(dados, af)


def _bytes(nome: str) -> bytes:
    return (FIXTURES / f"{nome}.json").read_bytes()


def _obj(nome: str) -> dict:
    return json.loads(_bytes(nome))


def _valida(obj: dict, ctx: af.Contexto) -> af.Veredito:
    return af.validate(json.dumps(obj).encode("utf-8"), ctx)


# ---------------------------------------------------------------------------
# Leitor: git_common_dir (E23, I5)
# ---------------------------------------------------------------------------


def test_fixture_base_com_chave_git_common_dir_e_valida():
    ctx = _caso("v2-on-ok")
    assert af.validate(_bytes("v2-on-ok"), ctx).reason == "OK"
    assert _obj("v2-on-ok")["git_common_dir"] == "/work/proj/.git"


@pytest.mark.parametrize(("valor", "codigo"), [
    (None, "BAD_TYPE"),
    (1, "BAD_TYPE"),
    (["/work/proj/.git"], "BAD_TYPE"),
    ("/work/outro/.git", "BAD_VALUE"),
    ("/work/proj/.git/", "BAD_VALUE"),
    ("/work/proj", "BAD_VALUE"),
    ("work/proj/.git", "BAD_VALUE"),
    ("/work/proj/./.git", "BAD_VALUE"),
    ("/work/proj//.git", "BAD_VALUE"),
])
def test_e23_recusa_forma_e_valor_invalidos(valor, codigo):
    obj = _obj("v2-on-ok")
    obj["git_common_dir"] = valor
    veredito = _valida(obj, _caso("v2-on-ok"))
    assert (veredito.valid, veredito.reason) == (False, codigo)


def test_e23_chave_ausente_fora_de_repositorio_e_aceita():
    obj = _obj("v2-on-ok")
    obj.pop("git_common_dir")
    ctx = dataclasses.replace(_caso("v2-on-ok"), git="none", git_common_dir=None)
    assert _valida(obj, ctx).reason == "OK"


def test_i5_repositorio_sem_chave_no_flag_perde_escopos_git():
    # Flag escrito fora de git e depois de git init: so clean sobra (5.6, I5).
    obj = _obj("v2-on-ok")
    obj.pop("git_common_dir")
    veredito = _valida(obj, _caso("v2-on-ok"))
    assert veredito.valid
    assert veredito.effective.escopos == frozenset({"clean"})
    assert af.authorize(veredito, {"op": "push", "target": "default"}) is False
    assert af.authorize(veredito, {"op": "tag"}) is False
    assert af.authorize(veredito, {"op": "clean"}) is True


def test_i5_com_chave_mantem_escopos_git():
    veredito = _valida(_obj("v2-on-ok"), _caso("v2-on-ok"))
    assert veredito.effective.escopos == frozenset({"push", "merge", "tag", "clean"})
    assert af.authorize(veredito, {"op": "push", "target": "default"}) is True


def test_i5_yolo_sem_chave_perde_classes_git_e_mantem_as_outras():
    obj = _obj("v2-yolo-all")
    obj.pop("git_common_dir")
    veredito = _valida(obj, _caso("v2-yolo-all"))
    assert veredito.valid
    irrev = veredito.effective.irreversivel
    assert not {"force-push", "history-rewrite", "merge-main"} & irrev
    assert {"data-delete", "deploy-irreversible", "install"} <= irrev
    assert af.authorize(veredito, {"op": "force-push", "target": "other"}) is False
    assert af.authorize(veredito, {"op": "data-delete"}) is True
    assert af.authorize(veredito, {"op": "install"}) is True


# ---------------------------------------------------------------------------
# authorize: legal e secret-key nunca concedidos (5.2, 5.5)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("operacao", [{"op": "legal"}, {"op": "secret-key"}])
def test_authorize_nega_legal_e_secret_key_mesmo_com_todas_as_classes(operacao):
    veredito = af.Veredito(True, "OK", af.Efetivo(
        "yolo", False, frozenset(af.ESCOPOS), frozenset(af.CLASSES)))
    assert af.authorize(veredito, operacao) is False


def test_authorize_legal_continua_reconhecida_pela_chave_da_forma():
    # A tabela de 5.5 ainda contem a forma: so authorize a nega (senao a fixture aponta erro).
    assert af.op_key({"op": "legal"}) == ("legal", None)
    assert af.op_key({"op": "secret-key"}) == ("secret-key", None)


def test_authorize_com_yolo_all_nega_legal_e_concede_data_delete():
    veredito = _valida(_obj("v2-yolo-all"), _caso("v2-yolo-all"))
    assert af.authorize(veredito, {"op": "legal"}) is False
    assert af.authorize(veredito, {"op": "secret-key"}) is False
    assert af.authorize(veredito, {"op": "data-delete"}) is True


# ---------------------------------------------------------------------------
# Log de decisoes: sufixo de data nao conta, docs/ tem prioridade (2.4)
# ---------------------------------------------------------------------------


def _raiz(tmp_path) -> str:
    raiz = os.path.realpath(tmp_path / "proj")
    os.makedirs(os.path.join(raiz, "docs"))
    return raiz


def _escreve(caminho: str) -> str:
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, "w", encoding="utf-8") as arq:
        arq.write("# log\n")
    return caminho


def _padrao(raiz: str) -> str:
    return os.path.join(raiz, "docs", "decisoes_autopilot.md")


@pytest.mark.parametrize("nome", [
    "decisoes_2025.md", "decisoes-2026-12-18.md", "decisoes_20251218.md",
    "decisoes_x1234.md",
])
def test_sufixo_de_data_nao_conta_como_log_na_raiz(tmp_path, nome):
    raiz = _raiz(tmp_path)
    _escreve(os.path.join(raiz, nome))
    assert af.decisoes_do_projeto(raiz) == _padrao(raiz)


def test_sufixo_de_data_nao_conta_dentro_de_docs(tmp_path):
    raiz = _raiz(tmp_path)
    _escreve(os.path.join(raiz, "docs", "decisoes_2026.md"))
    assert af.decisoes_do_projeto(raiz) == _padrao(raiz)


def test_nome_sem_quatro_digitos_seguidos_continua_contando(tmp_path):
    raiz = _raiz(tmp_path)
    alvo = _escreve(os.path.join(raiz, "decisoes_v2_log.md"))
    assert af.decisoes_do_projeto(raiz) == os.path.realpath(alvo)


def test_docs_tem_prioridade_sobre_a_raiz(tmp_path):
    raiz = _raiz(tmp_path)
    _escreve(os.path.join(raiz, "decisoes.md"))
    alvo = _escreve(os.path.join(raiz, "docs", "decisoes.md"))
    assert af.decisoes_do_projeto(raiz) == os.path.realpath(alvo)


def test_docs_com_so_link_pendurado_deixa_a_raiz_valer(tmp_path):
    # 2.4 regra 4: docs/ so tem prioridade quando tem candidato contado. Link pendurado nao conta.
    raiz = _raiz(tmp_path)
    alvo = _escreve(os.path.join(raiz, "decisoes.md"))
    os.symlink(os.path.join(raiz, "nao-existe.md"), os.path.join(raiz, "docs", "decisoes.md"))
    assert af.decisoes_do_projeto(raiz) == os.path.realpath(alvo)


def test_dois_logs_em_docs_seguem_ambiguos_mesmo_com_um_na_raiz(tmp_path):
    raiz = _raiz(tmp_path)
    _escreve(os.path.join(raiz, "decisoes.md"))
    _escreve(os.path.join(raiz, "docs", "decisoes.md"))
    _escreve(os.path.join(raiz, "docs", "decisions.md"))
    with pytest.raises(af._Recusa) as erro:
        af.decisoes_do_projeto(raiz)
    assert erro.value.codigo == "DECISOES_AMBIGUO"


# ---------------------------------------------------------------------------
# Caminhos e DIR_UNSAFE (2.1, 6.1, 6.4 passo 0)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("cfg", ["relativo/cfg", "/x/cfg/", "/x/./cfg", "/x/../cfg"])
def test_leitor_config_nao_canonica_responde_dir_unsafe_sem_varrer(tmp_path, cfg):
    sel = af.avaliar_projeto(str(tmp_path), config_dir=cfg, agora=AGORA)
    assert sel.status == "DIR_UNSAFE"
    assert sel.candidatos == ()


# ---------------------------------------------------------------------------
# Escritor (pastas temporarias)
# ---------------------------------------------------------------------------


def _git(args, cwd) -> None:
    ambiente = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    subprocess.run(["git", "-c", "user.name=teste", "-c", "user.email=teste@example.invalid",
                    "-c", "commit.gpgsign=false", "-c", "init.defaultBranch=main", *args],
                   cwd=cwd, env=ambiente, check=True, stdin=subprocess.DEVNULL,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)


@pytest.fixture
def amb(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    cfg = tmp_path / "cfg"
    cfg.mkdir()
    state = tmp_path / "state"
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
    vazio = tmp_path / "hooks-vazios"
    vazio.mkdir()

    class Amb:
        cfg_dir = str(cfg)
        state_home = str(state)
        plugin_root = str(plugin)
        tmp = tmp_path
        home_dir = str(home)

        def sob_home(self, *partes) -> pathlib.Path:
            caminho = pathlib.Path(self.home_dir, *partes)
            caminho.mkdir(parents=True, exist_ok=True)
            return caminho.resolve()

        def repo(self, *partes) -> pathlib.Path:
            caminho = self.sob_home(*partes)
            _git(["init", "-q"], caminho)
            _git(["commit", "-q", "--allow-empty", "-m", "init"], caminho)
            return caminho

        def ordem(self, cwd, prompt, *, plugin_root="__padrao__", session_id="sess-1",
                  prompt_id="p-1", config_dir=None):
            return af.aplicar_ordem(
                str(cwd), prompt, prompt_id=prompt_id, session_id=session_id,
                plugin_root=self.plugin_root if plugin_root == "__padrao__" else plugin_root,
                sessao_interativa=True, config_dir=config_dir or self.cfg_dir,
                state_home=self.state_home, agora=AGORA, home=self.home_dir)

        def escreve(self, cwd, ordem=None, **kw):
            ordem = ORDEM(on=True) if ordem is None else ordem
            tokens = [t for t, on in [("--on", ordem.on), ("--sleep", ordem.sleep),
                                      ("--wake", ordem.wake), ("--yolo", ordem.yolo),
                                      ("--off", ordem.off)] if on]
            prompt = "/bigtech:autopilot" + "".join(" " + t for t in tokens)
            return self.ordem(cwd, prompt, **kw)

        def pasta(self) -> str:
            return os.path.join(self.cfg_dir, "autonomo")

        def arquivo(self, raiz) -> str:
            return os.path.join(self.pasta(), af.slug_do_projeto(str(raiz)) + ".json")

    return Amb()


def _le(caminho) -> dict:
    with open(caminho, encoding="utf-8") as arq:
        return json.load(arq)


def test_on_em_repositorio_grava_git_common_dir_e_o_leitor_aceita(amb):
    raiz = amb.repo("proj")
    res = amb.escreve(raiz)
    assert (res.acao, res.motivo) == ("GRAVADO", "ON"), res
    assert res.registro["git_common_dir"] == f"{raiz}/.git"
    assert _le(amb.arquivo(raiz))["git_common_dir"] == f"{raiz}/.git"
    assert af.avaliar_projeto(str(raiz), config_dir=amb.cfg_dir, agora=AGORA).status == "ACTIVE"


def test_on_fora_de_git_nao_grava_a_chave_nunca_null(amb):
    sub = amb.sob_home("sem-git")
    res = amb.escreve(sub)
    assert res.acao == "GRAVADO", res
    assert "git_common_dir" not in res.registro
    assert "git_common_dir" not in _le(amb.arquivo(sub))


def test_yolo_e_sleep_depois_de_git_init_nao_ganham_a_chave(amb):
    pasta = amb.sob_home("depois")
    assert amb.escreve(pasta).acao == "GRAVADO"
    _git(["init", "-q"], pasta)
    _git(["commit", "-q", "--allow-empty", "-m", "init"], pasta)
    assert amb.escreve(pasta, ordem=ORDEM(yolo=True)).acao == "GRAVADO"
    assert "git_common_dir" not in _le(amb.arquivo(pasta))
    assert amb.escreve(pasta, ordem=ORDEM(sleep=True)).acao == "GRAVADO"
    assert "git_common_dir" not in _le(amb.arquivo(pasta))


def test_on_depois_de_git_init_devolve_a_chave(amb):
    pasta = amb.sob_home("depois-on")
    assert amb.escreve(pasta).acao == "GRAVADO"
    _git(["init", "-q"], pasta)
    _git(["commit", "-q", "--allow-empty", "-m", "init"], pasta)
    assert amb.escreve(pasta).acao == "GRAVADO"
    assert _le(amb.arquivo(pasta))["git_common_dir"] == f"{pasta}/.git"


def test_off_da_raiz_errada_com_colisao_de_slug_recusa_e_preserva_o_outro(amb):
    raiz = amb.repo("proj-b")
    outro = os.path.join(amb.pasta(), af.slug_do_projeto(str(raiz)) + ".json")
    os.makedirs(amb.pasta(), mode=0o700, exist_ok=True)
    with open(outro, "w", encoding="utf-8") as arq:
        json.dump({"version": 2, "project_root": "/work/outra-raiz"}, arq)
    os.chmod(outro, 0o600)
    res = amb.escreve(raiz, ordem=ORDEM(off=True))
    assert (res.acao, res.motivo) == ("RECUSADO", "EXISTENTE_INVALIDO"), res
    assert os.path.isfile(outro)


def test_off_da_mesma_raiz_com_entrada_invalida_ainda_remove(amb):
    raiz = amb.repo("proj-c")
    os.makedirs(amb.pasta(), mode=0o700, exist_ok=True)
    caminho = amb.arquivo(raiz)
    with open(caminho, "w", encoding="utf-8") as arq:
        json.dump({"version": 1, "project_root": str(raiz)}, arq)
    os.chmod(caminho, 0o600)
    res = amb.escreve(raiz, ordem=ORDEM(off=True))
    assert (res.acao, res.motivo) == ("GRAVADO", "APAGADO"), res
    assert not os.path.lexists(caminho)


@pytest.mark.parametrize("conteudo", [b"nao e json", b'{"project_root": 5}', b"[1, 2]"])
def test_off_com_entrada_que_nao_e_outra_raiz_remove(amb, conteudo):
    raiz = amb.repo("proj-d")
    os.makedirs(amb.pasta(), mode=0o700, exist_ok=True)
    caminho = amb.arquivo(raiz)
    with open(caminho, "wb") as arq:
        arq.write(conteudo)
    os.chmod(caminho, 0o600)
    res = amb.escreve(raiz, ordem=ORDEM(off=True))
    assert (res.acao, res.motivo) == ("GRAVADO", "APAGADO"), res
    assert not os.path.lexists(caminho)


def test_off_com_link_remove_so_o_link(amb):
    raiz = amb.repo("proj-e")
    os.makedirs(amb.pasta(), mode=0o700, exist_ok=True)
    alvo = amb.tmp / "alvo-do-link.json"
    alvo.write_text('{"version": 2, "project_root": "/outra"}', encoding="utf-8")
    caminho = amb.arquivo(raiz)
    os.symlink(alvo, caminho)
    res = amb.escreve(raiz, ordem=ORDEM(off=True))
    assert (res.acao, res.motivo) == ("GRAVADO", "APAGADO"), res
    assert not os.path.lexists(caminho)
    assert alvo.is_file()


def test_off_sem_plugin_resolvido_recusa_antes_da_guarda(amb):
    raiz = amb.repo("proj-f")
    res = amb.escreve(raiz, ordem=ORDEM(off=True), plugin_root=None)
    assert (res.acao, res.motivo) == ("RECUSADO", "PLUGIN_NAO_RESOLVIDO"), res


@pytest.mark.parametrize(("campo", "valor", "codigo"), [
    ("session_id", "s" * 129, "PROVA_INCOMPLETA"),
    ("prompt_id", "p" * 129, "PROVA_INCOMPLETA"),
    ("session_id", "sessao.ponto", "PROVA_INCOMPLETA"),
    ("prompt_id", "", "PROVA_INCOMPLETA"),
])
@pytest.mark.parametrize("ordem", [ORDEM(on=True), ORDEM(off=True)])
def test_id_fora_do_padrao_recusa_prova_incompleta(amb, campo, valor, codigo, ordem):
    raiz = amb.repo("proj-g")
    if ordem.off:
        assert amb.escreve(raiz).acao == "GRAVADO"  # um flag para o --off ter o que tratar
    kw = {campo: valor}
    res = amb.escreve(raiz, ordem=ordem, **kw)
    assert (res.acao, res.motivo) == ("RECUSADO", codigo), res


def test_id_de_128_caracteres_passa(amb):
    raiz = amb.repo("proj-h")
    res = amb.escreve(raiz, session_id="s" * 128, prompt_id="p" * 128)
    assert res.acao == "GRAVADO", res


@pytest.mark.parametrize("cfg", ["relativo/cfg", "/x/cfg/", "/x/./cfg"])
def test_config_dir_nao_canonico_recusa_entrada_invalida(amb, cfg):
    raiz = amb.repo("proj-i")
    res = amb.ordem(raiz, "/bigtech:autopilot --on", config_dir=cfg)
    assert (res.acao, res.motivo) == ("RECUSADO", "ENTRADA_INVALIDA"), res


def test_log_do_flag_que_nao_existe_mais_volta_a_regra_2(amb):
    # 2.4 regra 1 (rev 8): o log do flag so se mantem enquanto for .md regular dentro da raiz.
    raiz = amb.repo("proj-j")
    assert amb.escreve(raiz).acao == "GRAVADO"
    assert _le(amb.arquivo(raiz))["decisoes"] == str(raiz / "docs" / "decisoes_autopilot.md")
    (raiz / "docs").mkdir(exist_ok=True)
    alvo = raiz / "docs" / "decisoes.md"
    alvo.write_text("# log\n", encoding="utf-8")
    assert amb.escreve(raiz, ordem=ORDEM(sleep=True)).acao == "GRAVADO"
    assert _le(amb.arquivo(raiz))["decisoes"] == str(alvo)


def test_log_do_flag_que_existe_se_mantem_mesmo_com_outro_candidato(amb):
    raiz = amb.repo("proj-k")
    assert amb.escreve(raiz).acao == "GRAVADO"
    (raiz / "docs").mkdir(exist_ok=True)
    (raiz / "docs" / "decisoes_autopilot.md").write_text("# log\n", encoding="utf-8")
    (raiz / "docs" / "decisoes.md").write_text("# outro\n", encoding="utf-8")
    assert amb.escreve(raiz, ordem=ORDEM(sleep=True)).acao == "GRAVADO"
    assert _le(amb.arquivo(raiz))["decisoes"] == str(raiz / "docs" / "decisoes_autopilot.md")


def test_cwd_por_link_fora_de_git_usa_o_caminho_real(amb):
    # 2.2 e 6.1 (rev 8): o cwd e resolvido por realpath antes de virar raiz e slug.
    real = amb.sob_home("real")
    link = pathlib.Path(amb.home_dir, "ligacao")
    os.symlink(real, link)
    res = amb.escreve(link)
    assert res.acao == "GRAVADO", res
    assert res.arquivo == amb.arquivo(real), res


def test_off_de_outra_raiz_com_modo_errado_remove_porque_nao_passa_a5(amb):
    # 6.2 e 3.6 (rev 8): a excecao do --off so vale para entrada que passa de A2 a B3. Modo 0644
    # reprova em A5, entao o --off remove a entrada (sem exceder a regra de colisao).
    raiz = amb.repo("proj-l")
    os.makedirs(amb.pasta(), mode=0o700, exist_ok=True)
    caminho = amb.arquivo(raiz)
    with open(caminho, "w", encoding="utf-8") as arq:
        json.dump({"version": 2, "project_root": "/work/outra-raiz"}, arq)
    os.chmod(caminho, 0o644)
    res = amb.escreve(raiz, ordem=ORDEM(off=True))
    assert (res.acao, res.motivo) == ("GRAVADO", "APAGADO"), res
    assert not os.path.lexists(caminho)
