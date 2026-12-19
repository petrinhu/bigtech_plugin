"""Funcoes puras: slug (2.2), install_id (4.2), maquina de estados (8), limites (6.2 F, 7).

Revisao 2 do contrato. Roda em todos os SOs: sem arquivo, sem git, sem relogio real.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import os

import autopilot_flag as af
import pytest
from autopilot_flag_harness import FIXTURES, contexto_de

AGORA = 1797000000
ORDEM = af.Ordem
TODAS = af.CLASSES
ESCOPOS_TODOS = ("push", "merge", "tag", "clean")


# ---------------------------------------------------------------------------
# Slug (2.2, passos 1 a 5)
# ---------------------------------------------------------------------------


def test_slug_do_exemplo_do_contrato():
    assert af.slug_do_projeto("/work/proj") == "proj-277ae841"


def test_slug_corta_em_48_caracteres_antes_do_hash():
    nome = "a" * 60
    slug = af.slug_do_projeto("/work/" + nome)
    digest = hashlib.sha256(("/work/" + nome).encode()).hexdigest()[:8]
    assert slug == "a" * 48 + "-" + digest


def test_slug_sem_caracteres_utilizaveis_usa_proj():
    assert af.slug_do_projeto("/x/---").startswith("proj-")


def test_slug_substitui_caracteres_fora_do_conjunto_e_tira_hifen_inicial():
    assert af.slug_do_projeto("/x/-a+b c").startswith("a-b-c-")


def test_slug_com_prefixo_oneshot_clean_recebe_p():
    assert af.slug_do_projeto("/x/oneshot-clean").startswith("p-oneshot-clean-")


def _casos_com_raiz_legivel():
    saida = []
    for verdict in sorted(FIXTURES.glob("*.verdict.json")):
        caso = json.loads(verdict.read_text(encoding="utf-8"))
        # v1-flag: formato antigo. v2-project-root-slash: raiz "/", sem basename, sem slug.
        # v2-slug-mismatch: nome de proposito diferente do slug (coberto por E22).
        if caso["case"] in {"v1-flag", "v2-project-root-slash", "v2-slug-mismatch"}:
            continue
        bruto = (FIXTURES / f"{caso['case']}.json").read_bytes()
        try:
            obj = json.loads(bruto.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            continue
        if isinstance(obj, dict) and isinstance(obj.get("project_root"), str):
            saida.append((caso["case"], caso["context"]["file"]["name"], obj["project_root"]))
    return saida


@pytest.mark.parametrize(("caso", "nome_em_disco", "raiz"), _casos_com_raiz_legivel())
def test_nome_em_disco_e_o_slug_da_raiz_declarada(caso, nome_em_disco, raiz):
    assert af.slug_do_projeto(raiz) == nome_em_disco[: -len(".json")], caso


# ---------------------------------------------------------------------------
# install_id (4.2)
# ---------------------------------------------------------------------------


def test_install_id_e_sha_de_raiz_lf_versao(tmp_path):
    raiz = tmp_path / "plugin"
    (raiz / ".claude-plugin").mkdir(parents=True)
    (raiz / ".claude-plugin" / "plugin.json").write_text('{"version": "2.4.0"}', encoding="utf-8")
    install_id, versao = af.install_id_do_plugin(str(raiz))
    real = os.path.realpath(str(raiz))
    esperado = hashlib.sha256((real + "\n2.4.0").encode("utf-8")).hexdigest()
    assert (install_id, versao) == (esperado, "2.4.0")


def test_install_id_recusa_versao_fora_do_padrao(tmp_path):
    raiz = tmp_path / "plugin"
    (raiz / ".claude-plugin").mkdir(parents=True)
    (raiz / ".claude-plugin" / "plugin.json").write_text('{"version": "2 .4"}', encoding="utf-8")
    with pytest.raises(ValueError):
        af.install_id_do_plugin(str(raiz))


# ---------------------------------------------------------------------------
# Estado que o escritor enxerga (8): yolo vencido conta como ON
# ---------------------------------------------------------------------------


def _registro(nivel="on", dormindo=False, **extra):
    base = {
        "ligado_em_epoch": 1000, "nivel": nivel, "dormindo": dormindo,
        "escopos": ["push", "merge", "tag", "clean"],
    }
    base.update(extra)
    return base


def test_estado_sem_arquivo_e_off():
    assert af.estado_do_registro(None, AGORA).tipo == "OFF"


def test_yolo_vencido_conta_como_on_com_escopos_mantidos():
    reg = _registro("yolo", escopos=["push"], yolo_ligado_em_epoch=AGORA - 40000,
                    yolo_expira_epoch=AGORA - 11200, irreversivel=list(TODAS))
    estado = af.estado_do_registro(reg, AGORA)
    assert (estado.tipo, estado.irrev, estado.escopos) == ("ON", (), ("push",))


def test_yolo_aberto_reconhece_as_oito_classes():
    reg = _registro("yolo", yolo_ligado_em_epoch=AGORA - 60, yolo_expira_epoch=AGORA + 28740,
                    irreversivel=list(TODAS))
    estado = af.estado_do_registro(reg, AGORA)
    assert (estado.tipo, estado.irrev) == ("YOLO", TODAS)


def test_sono_vencido_continua_sono():
    reg = _registro(dormindo=True, sleep_ligado_em_epoch=AGORA - 40000)
    assert af.estado_do_registro(reg, AGORA).tipo == "SLEEP"


# ---------------------------------------------------------------------------
# Transicoes (8): tabela por tabela, revisao 2
# ---------------------------------------------------------------------------


def _plano(atual, ordem, agora=AGORA):
    return af.planejar(atual, ordem, agora)


def test_off_mais_on_cria_on_com_escopos_padrao_e_ligado_agora():
    p = _plano(af.Estado("OFF"), ORDEM(on=True))
    assert (p.acao, p.estado.tipo, p.estado.ligado, p.estado.escopos) == (
        "ESCREVER", "ON", AGORA, ESCOPOS_TODOS)


def test_on_rescreve_escopos_para_o_padrao():
    p = _plano(af.Estado("ON", ligado=500, escopos=("push",)), ORDEM(on=True))
    assert (p.estado.escopos, p.estado.ligado) == (ESCOPOS_TODOS, 500)


def test_on_mais_sleep_mantem_ligado_e_abre_janela_agora():
    p = _plano(af.Estado("ON", ligado=500), ORDEM(sleep=True))
    assert (p.estado.tipo, p.estado.ligado, p.estado.sono_ini) == ("SLEEP", 500, AGORA)


def test_sleep_a_partir_de_on_mantem_escopos_do_arquivo():
    # Revisao 2 (5.1, 8): --sleep nao reescreve escopos; so --on o faz.
    p = _plano(af.Estado("ON", ligado=500, escopos=("push", "tag")), ORDEM(sleep=True))
    assert p.estado.escopos == ("push", "tag")


def test_sleep_a_partir_de_off_usa_escopos_padrao():
    p = _plano(af.Estado("OFF"), ORDEM(sleep=True))
    assert (p.estado.tipo, p.estado.escopos, p.estado.ligado) == ("SLEEP", ESCOPOS_TODOS, AGORA)


def test_sleep_mais_sleep_reinicia_a_janela_e_mantem_escopos():
    p = _plano(af.Estado("SLEEP", ligado=500, sono_ini=AGORA - 3600, escopos=("merge",)),
               ORDEM(sleep=True))
    assert (p.estado.tipo, p.estado.sono_ini, p.estado.escopos) == ("SLEEP", AGORA, ("merge",))


def test_sleep_mais_wake_vira_on_e_reporta_fila_devida_sem_consumir():
    p = _plano(af.Estado("SLEEP", ligado=500, sono_ini=AGORA - 60, escopos=("push",)), ORDEM(wake=True))
    assert (p.acao, p.estado.tipo, p.estado.escopos, p.fila_devida) == (
        "ESCREVER", "ON", ("push",), True)


def test_on_a_partir_de_sono_funciona_como_wake_e_reporta_fila_devida():
    p = _plano(af.Estado("SLEEP", ligado=500, sono_ini=AGORA - 60), ORDEM(on=True))
    assert (p.estado.tipo, p.estado.escopos, p.fila_devida) == ("ON", ESCOPOS_TODOS, True)


@pytest.mark.parametrize("tipo", ["ON", "YOLO", "OFF"])
def test_wake_sem_sono_nao_escreve_nem_reporta_fila(tipo):
    atual = af.Estado(tipo, ligado=1 if tipo != "OFF" else None)
    p = _plano(atual, ORDEM(wake=True))
    assert (p.acao, p.fila_devida) == ("SEM_ESCRITA", False)


def test_on_mais_yolo_abre_yolo_com_as_oito_classes():
    p = _plano(af.Estado("OFF"), ORDEM(on=True, yolo=True))
    assert (p.estado.tipo, p.estado.irrev) == ("YOLO", TODAS)


def test_yolo_a_partir_de_on_mantem_escopos_e_abre_janela():
    p = _plano(af.Estado("ON", ligado=500, escopos=("tag",)), ORDEM(yolo=True))
    assert (p.estado.tipo, p.estado.ligado, p.estado.yolo_ini, p.estado.escopos, p.estado.irrev) == (
        "YOLO", 500, AGORA, ("tag",), TODAS)


def test_yolo_aberto_reinicia_a_janela_e_mantem_as_oito():
    atual = af.Estado("YOLO", ligado=500, irrev=TODAS, yolo_ini=AGORA - 900)
    p = _plano(atual, ORDEM(yolo=True))
    assert (p.estado.yolo_ini, p.estado.irrev) == (AGORA, TODAS)


def test_yolo_a_partir_de_sono_e_recusado():
    with pytest.raises(af._Recusa) as exc:
        _plano(af.Estado("SLEEP", ligado=5, sono_ini=AGORA), ORDEM(yolo=True))
    assert exc.value.codigo == "YOLO_EM_SONO"


def test_sono_vencido_tambem_recusa_yolo():
    with pytest.raises(af._Recusa):
        _plano(af.Estado("SLEEP", ligado=5, sono_ini=AGORA - 40000), ORDEM(yolo=True))


def test_yolo_vencido_mais_yolo_abre_janela_nova():
    reg = _registro("yolo", yolo_ligado_em_epoch=AGORA - 40000, yolo_expira_epoch=AGORA - 11200,
                    irreversivel=list(TODAS))
    p = _plano(af.estado_do_registro(reg, AGORA), ORDEM(yolo=True))
    assert (p.estado.tipo, p.estado.yolo_ini, p.estado.irrev) == ("YOLO", AGORA, TODAS)


def test_yolo_mais_on_volta_a_on_sem_classes_e_mantem_ligado():
    p = _plano(af.Estado("YOLO", ligado=500, irrev=TODAS, yolo_ini=AGORA - 60), ORDEM(on=True))
    assert (p.estado.tipo, p.estado.irrev, p.estado.ligado) == ("ON", (), 500)


def test_yolo_mais_sleep_limpa_yolo_e_abre_sono_mantendo_escopos():
    p = _plano(af.Estado("YOLO", ligado=500, irrev=TODAS, yolo_ini=AGORA - 60, escopos=("merge",)),
               ORDEM(sleep=True))
    assert (p.estado.tipo, p.estado.irrev, p.estado.yolo_ini, p.estado.sono_ini, p.estado.escopos) == (
        "SLEEP", (), None, AGORA, ("merge",))


def test_on_mais_sleep_em_uma_ordem_termina_em_sono():
    assert _plano(af.Estado("OFF"), ORDEM(on=True, sleep=True)).estado.tipo == "SLEEP"


def test_wake_mais_yolo_de_sono_termina_em_yolo_e_reporta_fila():
    p = _plano(af.Estado("SLEEP", ligado=5, sono_ini=AGORA - 60), ORDEM(wake=True, yolo=True))
    assert (p.estado.tipo, p.fila_devida) == ("YOLO", True)


def test_sleep_mais_yolo_e_recusado_como_combinacao():
    with pytest.raises(af._Recusa) as exc:
        _plano(af.Estado("OFF"), ORDEM(sleep=True, yolo=True))
    assert exc.value.codigo == "SLEEP_YOLO_COMBINADO"


def test_sleep_mais_wake_e_recusado_como_contraditorio():
    with pytest.raises(af._Recusa) as exc:
        _plano(af.Estado("ON", ligado=1), ORDEM(sleep=True, wake=True))
    assert exc.value.codigo == "SLEEP_WAKE_CONTRADITORIO"


@pytest.mark.parametrize(("atual", "esperado"), [
    (af.Estado("OFF"), "SEM_ESCRITA"),
    (af.Estado("ON", ligado=1), "APAGAR"),
    (af.Estado("SLEEP", ligado=1, sono_ini=AGORA), "APAGAR"),
    (af.Estado("YOLO", ligado=1, irrev=TODAS, yolo_ini=AGORA), "APAGAR"),
])
def test_off_com_outras_ordens_e_off_exato(atual, esperado):
    p = _plano(atual, ORDEM(off=True, sleep=True, yolo=True))
    assert (p.acao, p.estado) == (esperado, None)


# ---------------------------------------------------------------------------
# Registro escrito (4, W5): janelas exatas, campos condicionais, sem expira_*
# ---------------------------------------------------------------------------

ORIGEM = af.Origem("/bigtech:autopilot", "p-1", "sess-1", "a" * 64)


def _montar(estado):
    return af.montar_registro(estado, project_root="/work/proj", ordem_verbatim="/bigtech:autopilot --on",
                              origem=ORIGEM, install_id="b" * 64, versao="2.4.0",
                              fila="/s/bigtech-eficacia/fila.md",
                              decisoes="/work/proj/docs/decisoes_autopilot.md")


def test_registro_de_on_nao_tem_chaves_condicionais():
    reg = _montar(af.Estado("ON", ligado=AGORA))
    for chave in ("irreversivel", "yolo_expira_epoch", "sleep_expira_epoch", "expira_epoch", "expira_legivel"):
        assert chave not in reg
    assert reg["version"] == 2 and reg["nivel"] == "on" and reg["dormindo"] is False


def test_registro_grava_origem_no_esquema_da_revisao_2():
    reg = _montar(af.Estado("ON", ligado=AGORA))
    assert set(reg["origem"]) == {"comando", "prompt_id", "session_id", "prompt_sha256"}
    assert "turnOrigin" not in reg["origem"] and "promptSource" not in reg["origem"]


def test_registro_de_yolo_tem_janela_de_8h_exata_e_as_oito_classes():
    reg = _montar(af.Estado("YOLO", ligado=AGORA, irrev=TODAS, yolo_ini=AGORA))
    assert reg["yolo_expira_epoch"] - reg["yolo_ligado_em_epoch"] == 28800
    assert reg["irreversivel"] == list(TODAS) and "sleep_expira_epoch" not in reg


def test_registro_de_sono_tem_janela_de_10h_exata():
    reg = _montar(af.Estado("SLEEP", ligado=AGORA, sono_ini=AGORA))
    assert reg["sleep_expira_epoch"] - reg["sleep_ligado_em_epoch"] == 36000
    assert reg["dormindo"] is True and "yolo_expira_epoch" not in reg


def test_registro_novo_passa_pela_validacao_com_slug_do_arquivo():
    reg = _montar(af.Estado("SLEEP", ligado=AGORA, sono_ini=AGORA))
    dados = json.dumps(reg).encode("utf-8")
    ctx = af.Contexto(
        agora=AGORA, uid_leitor=1000,
        diretorio=af.Diretorio(True, False, 1000, 0o700),
        arquivo=af.Arquivo("proj-277ae841.json", True, False, 1000, 0o600, True),
        git_common_dir="/work/proj/.git", git="repo",
        configuracoes={"enabledPlugins": {"bigtech@petrinhu": True}},
    )
    assert af.validate(dados, ctx).reason == "OK"


def test_ligado_em_e_mantido_quando_o_registro_anterior_existe():
    estado = af.estado_do_registro(_registro("on", ligado_em_epoch=500), AGORA)
    assert _plano(estado, ORDEM(sleep=True)).estado.ligado == 500


# ---------------------------------------------------------------------------
# Limites do validador (F3/F4, F1/F2 e I) com fixtures reescritos em memoria
# ---------------------------------------------------------------------------


def _fixture(caso):
    return json.loads((FIXTURES / f"{caso}.verdict.json").read_text(encoding="utf-8")), \
        (FIXTURES / f"{caso}.json").read_bytes()


def test_fronteira_do_sono_no_instante_exato_do_fim_ja_esta_degradada():
    verdict, bruto = _fixture("v2-sleep-in-window")
    fim = json.loads(bruto)["sleep_expira_epoch"]
    base = contexto_de(verdict, af)
    antes = dataclasses.replace(base, agora=fim - 1)
    no_limite = dataclasses.replace(base, agora=fim)
    assert af.validate(bruto, antes).reason == "OK"
    assert af.validate(bruto, no_limite).reason == "OK_SLEEP_DEGRADED"


def _yolo_com_inicio(delta):
    verdict, bruto = _fixture("v2-yolo-all")
    reg = json.loads(bruto)
    agora = verdict["context"]["now"]
    reg["yolo_ligado_em_epoch"] = agora + delta
    reg["yolo_expira_epoch"] = agora + delta + 28800
    ctx = contexto_de(verdict, af)
    return json.dumps(reg).encode("utf-8"), ctx


def test_folga_de_futuro_de_60_segundos_e_aceita_no_limite():
    dados, ctx = _yolo_com_inicio(60)
    assert af.validate(dados, ctx).reason == "OK"


def test_folga_de_futuro_de_61_segundos_e_recusada():
    dados, ctx = _yolo_com_inicio(61)
    assert af.validate(dados, ctx).reason == "FUTURE_DATED"


@pytest.mark.parametrize("ordem", [
    "/bigtech:autopilot --sleep --wake",
    "/bigtech:autopilot --on --on",
    "/bigtech:autopilot --wake --awake",
    "/bigtech:autopilot --status",
])
def test_e17_recusa_ordem_que_nao_e_gramatica_de_escrita(ordem):
    # E17 (rev 3): so tokens que escrevem, sem repeticao, sem sleep com wake/yolo.
    verdict, bruto = _fixture("v2-on-ok")
    obj = json.loads(bruto)
    obj["ordem_verbatim"] = ordem
    obj["origem"]["comando"] = "/bigtech:autopilot"
    dados = json.dumps(obj).encode("utf-8")
    veredito = af.validate(dados, contexto_de(verdict, af))
    assert (veredito.valid, veredito.reason) == (False, "BAD_VALUE"), ordem


# ---------------------------------------------------------------------------
# Revisao 6: raiz fora de git (2.2), etapas H0, H3, H4 e I4 (6.2)
# ---------------------------------------------------------------------------

HOME_T = "/users/user"
CFG_T = "/users/user/.claude"
PROIBIDOS_LINUX = [
    "/", "/users", HOME_T, CFG_T, CFG_T + "/autonomo", "/etc", "/etc/x", "/usr/lib/x",
    "/var/x", "/boot", "/bin", "/sbin", "/lib", "/lib32", "/lib64", "/proc", "/sys",
    "/dev", "/run", "/tmp", "/tmp/x", "/opt/x", "/srv/x", "/mnt/x", "/media/x",
]


@pytest.mark.parametrize("caminho", PROIBIDOS_LINUX)
def test_raiz_fora_de_git_recusa_diretorio_proibido_home_e_config(caminho):
    assert af.raiz_nao_git_permitida(caminho, HOME_T, CFG_T, "linux") is False


@pytest.mark.parametrize(("caminho", "home", "cfg"), [
    ("/work/notes", HOME_T, CFG_T),
    (HOME_T + "/proj", HOME_T, CFG_T),
    ("/var/lib/u/proj", "/var/lib/u", "/var/lib/u/.claude"),
    ("/mnt/disco/home/u/proj", "/mnt/disco/home/u", "/mnt/disco/home/u/.claude"),
    ("/srv/home/u/proj", "/srv/home/u", "/srv/home/u/.claude"),
])
def test_raiz_fora_de_git_aceita_caminho_comum_e_excecao_de_home(caminho, home, cfg):
    assert af.raiz_nao_git_permitida(caminho, home, cfg, "linux") is True


def test_raiz_fora_de_git_em_macos_usa_a_forma_privada_dos_proibidos():
    assert af.raiz_nao_git_permitida("/private/tmp/x", HOME_T, CFG_T, "darwin") is False
    assert af.raiz_nao_git_permitida("/private/etc/x", HOME_T, CFG_T, "darwin") is False
    assert af.raiz_nao_git_permitida("/work/x", HOME_T, CFG_T, "darwin") is True


def test_cobertura_fora_de_git_vai_do_cwd_ate_antes_de_home_nunca_o_home():
    assert af.raizes_cobrindo("/work/notes/a/b", HOME_T, CFG_T, "linux") == [
        "/work/notes/a/b", "/work/notes/a", "/work/notes", "/work"]


def test_cobertura_compara_componentes_inteiros_e_nao_prefixo():
    cobertos = af.raizes_cobrindo("/work/notes-evil/x", HOME_T, CFG_T, "linux")
    assert "/work/notes" not in cobertos
    assert cobertos == ["/work/notes-evil/x", "/work/notes-evil", "/work"]


def test_cobertura_nunca_inclui_home_nem_seus_ancestrais():
    cobertos = af.raizes_cobrindo(HOME_T + "/proj/a", HOME_T, CFG_T, "linux")
    assert HOME_T not in cobertos and "/users" not in cobertos and "/" not in cobertos


def _bytes_de_raiz(raiz, **extra):
    reg = _montar(af.Estado("ON", ligado=AGORA))
    reg["project_root"] = raiz
    reg["decisoes"] = raiz + "/docs/decisoes_autopilot.md"  # E21: dentro da raiz declarada
    reg.update(extra)
    return json.dumps(reg).encode("utf-8")


def _ctx_sem_git(cwd, *, raiz_nome_de, git="none", home=HOME_T, cfg=CFG_T, **kw):
    return af.Contexto(
        agora=AGORA, uid_leitor=1000,
        diretorio=af.Diretorio(True, False, 1000, 0o700),
        arquivo=af.Arquivo(af.slug_do_projeto(raiz_nome_de) + ".json", True, False, 1000, 0o600, True),
        git_common_dir=None, configuracoes={"enabledPlugins": {"bigtech@petrinhu": True}},
        git=git, cwd=cwd, home=home, config_dir=cfg, **kw)


def test_h0_estado_git_desconhecido_nao_busca_ancestral_e_recusa():
    ctx = _ctx_sem_git("/work/notes/a", raiz_nome_de="/work/notes", git="unknown")
    veredito = af.validate(_bytes_de_raiz("/work/notes"), ctx)
    assert (veredito.valid, veredito.reason) == (False, "PROJECT_UNRESOLVED")


def test_h3_cwd_fora_de_forma_canonica_e_recusado_sem_raiz():
    ctx = _ctx_sem_git("/work/notes/", raiz_nome_de="/work/notes")
    assert af.validate(_bytes_de_raiz("/work/notes"), ctx).reason == "PROJECT_UNRESOLVED"


def test_h3_home_ausente_e_recusado_sem_raiz():
    ctx = _ctx_sem_git("/work/notes/a", raiz_nome_de="/work/notes", home=None)
    assert af.validate(_bytes_de_raiz("/work/notes"), ctx).reason == "PROJECT_UNRESOLVED"


def test_h4_flag_de_raiz_proibida_nao_cobre_mesmo_sendo_ancestral():
    ctx = _ctx_sem_git("/tmp/x", raiz_nome_de="/tmp")
    assert af.validate(_bytes_de_raiz("/tmp"), ctx).reason == "PROJECT_MISMATCH"


def test_h4_flag_com_raiz_home_nao_cobre_o_projeto_do_home():
    ctx = _ctx_sem_git(HOME_T + "/proj", raiz_nome_de=HOME_T)
    assert af.validate(_bytes_de_raiz(HOME_T), ctx).reason == "PROJECT_MISMATCH"


def test_h4_flag_do_ancestral_permitido_cobre_o_cwd():
    ctx = _ctx_sem_git("/work/notes/a/b", raiz_nome_de="/work/notes")
    veredito = af.validate(_bytes_de_raiz("/work/notes"), ctx)
    assert (veredito.valid, veredito.reason, veredito.raiz) == (True, "OK", "/work/notes")


def test_i4_fora_de_git_remove_escopos_e_classes_de_git_sem_mudar_o_codigo():
    reg = _montar(af.Estado("YOLO", ligado=AGORA, yolo_ini=AGORA, escopos=ESCOPOS_TODOS, irrev=TODAS))
    reg["project_root"] = "/work/notes"
    reg["decisoes"] = "/work/notes/docs/decisoes_autopilot.md"
    reg["git_common_dir"] = "/work/notes/.git"  # rev 8 (I5): flag escrito em repositorio tem a chave
    dados = json.dumps(reg).encode("utf-8")
    fora = af.validate(dados, _ctx_sem_git("/work/notes", raiz_nome_de="/work/notes"))
    dentro = af.validate(dados, af.Contexto(
        agora=AGORA, uid_leitor=1000,
        diretorio=af.Diretorio(True, False, 1000, 0o700),
        arquivo=af.Arquivo(af.slug_do_projeto("/work/notes") + ".json", True, False, 1000, 0o600, True),
        git_common_dir="/work/notes/.git", configuracoes={"enabledPlugins": {"bigtech@petrinhu": True}},
        git="repo"))
    assert fora.reason == dentro.reason == "OK"
    assert "push" not in fora.effective.escopos and "clean" in fora.effective.escopos
    assert not {"force-push", "history-rewrite", "merge-main"} & set(fora.effective.irreversivel)
    assert "deploy-irreversible" in fora.effective.irreversivel
    assert "push" in dentro.effective.escopos and "force-push" in dentro.effective.irreversivel


# ---------------------------------------------------------------------------
# Lacunas da mutacao independente do AP-3b (rodada 6): slug, janelas, folgas, H1, modo
# ---------------------------------------------------------------------------


def test_prefixo_oneshot_sem_clean_nao_recebe_p():
    slug = af.slug_do_projeto("/work/oneshot-x")
    assert slug.startswith("oneshot-x-")
    assert not slug.startswith("p-")


@pytest.mark.parametrize("delta", [28799, 28801])
def test_janela_de_yolo_fora_de_8h_exatas_e_window_invalid(delta):
    verdict, bruto = _fixture("v2-yolo-all")
    reg = json.loads(bruto)
    reg["yolo_expira_epoch"] = reg["yolo_ligado_em_epoch"] + delta
    assert af.validate(json.dumps(reg).encode("utf-8"), contexto_de(verdict, af)).reason == \
        "WINDOW_INVALID"


@pytest.mark.parametrize(("delta", "esperado"), [(60, "OK"), (61, "FUTURE_DATED")])
def test_inicio_do_sono_no_futuro_respeita_a_folga_de_60_segundos(delta, esperado):
    verdict, bruto = _fixture("v2-sleep-in-window")
    reg = json.loads(bruto)
    agora = verdict["context"]["now"]
    reg["sleep_ligado_em_epoch"] = agora + delta
    reg["sleep_expira_epoch"] = agora + delta + af.JANELA_SONO
    assert af.validate(json.dumps(reg).encode("utf-8"), contexto_de(verdict, af)).reason == esperado


@pytest.mark.parametrize(("delta", "esperado"), [(60, "OK"), (61, "FUTURE_DATED")])
def test_ativacao_no_futuro_respeita_a_folga_de_60_segundos_f0(delta, esperado):
    verdict, bruto = _fixture("v2-on-ok")
    reg = json.loads(bruto)
    reg["ligado_em_epoch"] = verdict["context"]["now"] + delta
    assert af.validate(json.dumps(reg).encode("utf-8"), contexto_de(verdict, af)).reason == esperado


def test_h1_common_dir_com_controle_recusa_com_project_unresolved():
    # H1 (6.2): o caminho C tem de ser canonico; sem isso o motivo seria PROJECT_MISMATCH.
    verdict, bruto = _fixture("v2-on-ok")
    ctx = dataclasses.replace(contexto_de(verdict, af), git_common_dir="/work/pr\x01oj/.git")
    assert af.validate(bruto, ctx).reason == "PROJECT_UNRESOLVED"


@pytest.mark.parametrize("modo", [0o500, 0o100, 0o000])
def test_pasta_de_bandeiras_com_modo_que_nao_e_0700_e_dir_unsafe(modo):
    # A1 (3.1): o modo tem de ser exatamente 0700, nao "sem bits de grupo e outros".
    verdict, bruto = _fixture("v2-on-ok")
    ctx = dataclasses.replace(
        contexto_de(verdict, af),
        diretorio=af.Diretorio(eh_dir=True, eh_link=False, uid=1000, modo=modo))
    assert af.validate(bruto, ctx).reason == "DIR_UNSAFE"
