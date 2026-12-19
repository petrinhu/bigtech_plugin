"""Lacunas r3 do escritor e do leitor da bandeira (AP-3b, mutacao independente r2).

Cada teste fixa um comportamento de skills/autopilot/references/flag-v2.md (revisao 8). Quando o
contrato nao fixa o valor, o teste pina a constante atual do codigo e diz isso no docstring.
Entradas derivadas dos fixtures do contrato; nenhum fixture e alterado. Nenhum teste importa
arquivo fora de hooks/ e skills/.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import os
import subprocess
import sys

import autopilot_flag as af
import pytest
from autopilot_flag_harness import FIXTURES, contexto_de

POSIX_OK = sys.platform in ("linux", "darwin")
pytestmark = pytest.mark.skipif(not POSIX_OK, reason="secao 16: so Linux e macOS")

SEMPRE = frozenset({"main", "master"})


def _caso(nome: str) -> af.Contexto:
    dados = json.loads((FIXTURES / f"{nome}.verdict.json").read_text(encoding="utf-8"))
    return contexto_de(dados, af)


def _obj(nome: str) -> dict:
    return json.loads((FIXTURES / f"{nome}.json").read_text(encoding="utf-8"))


def _valida(obj: dict, ctx: af.Contexto) -> af.Veredito:
    return af.validate(json.dumps(obj).encode("utf-8"), ctx)


# ---------------------------------------------------------------------------
# Defeito real: recursao profunda deve ser MALFORMED (B, linha 525 do contrato)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("profundidade", [1200, 3000, 30000])
def test_json_com_recursao_excessiva_e_malformed(profundidade):
    """Defeito: _sem_substitutos (recursao Python) estourava RecursionError fora do try de
    _decodifica e virava INTERNAL_ERROR. Json aceito pelo C scanner com essa profundidade.
    Toda falha de decodificacao e MALFORMED (etapa B)."""
    corpo = b'{"a":' + b"[" * profundidade + b"]" * profundidade + b"}"
    veredito = af.validate(corpo, _caso("v2-on-ok"))
    assert veredito.valid is False
    assert veredito.reason == "MALFORMED"


# ---------------------------------------------------------------------------
# Lacunas reais (contrato confirma): tipos, limites e formas de campos do flag
# ---------------------------------------------------------------------------


def test_epoch_acima_de_2_31_e_aceito_F09():
    """Mutante F09: limite do epoch em 2^31. Contrato E2 e tabela: 0 < v < 2^53."""
    obj = _obj("v2-on-ok")
    base = 2**31
    obj["ligado_em_epoch"] = base + 1000
    ctx = dataclasses.replace(_caso("v2-on-ok"), agora=base + 2000)
    assert _valida(obj, ctx).reason == "OK"


def test_epoch_booleano_e_bad_type_F29():
    """Mutante F29: epoch booleano aceito. Tabela: integer (linha 214)."""
    obj = _obj("v2-on-ok")
    obj["ligado_em_epoch"] = True
    assert _valida(obj, _caso("v2-on-ok")).reason == "BAD_TYPE"


def test_texto_legivel_com_65_caracteres_e_bad_value_F33():
    """Mutante F33: texto legivel de 65 caracteres aceito. Tabela: 1 a 64 caracteres (linha 215)."""
    obj = _obj("v2-on-ok")
    obj["ligado_em_legivel"] = "x" * 65
    assert _valida(obj, _caso("v2-on-ok")).reason == "BAD_VALUE"


def test_texto_legivel_vazio_e_bad_value_F34():
    """Mutante F34: texto legivel vazio aceito. Mesma linha da tabela (215)."""
    obj = _obj("v2-on-ok")
    obj["ligado_em_legivel"] = ""
    assert _valida(obj, _caso("v2-on-ok")).reason == "BAD_VALUE"


def test_item_nao_textual_em_nunca_e_bad_type_F37():
    """Mutante F37: item nao textual em nunca aceito. Tabela: array of strings (219)."""
    obj = _obj("v2-on-ok")
    obj["nunca"] = [1, 2]
    assert _valida(obj, _caso("v2-on-ok")).reason == "BAD_TYPE"


def test_session_id_com_quebra_de_linha_e_bad_value_F40():
    """Mutante F40: session_id com quebra de linha aceito. Tabela: [A-Za-z0-9_-]{1,128}."""
    obj = _obj("v2-on-ok")
    obj["origem"]["session_id"] = "abc\n"
    assert _valida(obj, _caso("v2-on-ok")).reason == "BAD_VALUE"


def test_campo_extra_em_origem_e_unknown_field_F42():
    """Mutante F42: campo extra em origem aceito. Tabela: exactly the four members, schema fechado
    (linha 207)."""
    obj = _obj("v2-on-ok")
    obj["origem"]["extra"] = "x"
    assert _valida(obj, _caso("v2-on-ok")).reason == "UNKNOWN_FIELD"


def test_ordem_gravada_so_com_comando_e_bad_value_F45():
    """Mutante F45: ordem gravada so com o comando, sem tokens. E17 (569): at least one token."""
    obj = _obj("v2-on-ok")
    obj["ordem_verbatim"] = obj["origem"]["comando"]
    assert _valida(obj, _caso("v2-on-ok")).reason == "BAD_VALUE"


def test_project_root_nao_textual_e_bad_type_F49():
    """Mutante F49: project_root nao string aceito na etapa E. Tabela: string, canonical path (216)."""
    obj = _obj("v2-on-ok")
    obj["project_root"] = 123
    assert _valida(obj, _caso("v2-on-ok")).reason == "BAD_TYPE"


def test_dormindo_inteiro_e_bad_type_F51():
    """Mutante F51: dormindo inteiro aceito. Tabela: boolean."""
    obj = _obj("v2-on-ok")
    obj["dormindo"] = 1
    assert _valida(obj, _caso("v2-on-ok")).reason == "BAD_TYPE"


def test_expiracao_do_yolo_em_float_e_bad_type_F58():
    """Mutante F58: expiracao do yolo em float aceita. Tabela: integer (223)."""
    obj = _obj("v2-gitlater-yolo")
    obj["yolo_expira_epoch"] = obj["yolo_ligado_em_epoch"] + 28800.0
    assert _valida(obj, _caso("v2-gitlater-yolo")).reason == "BAD_TYPE"


def test_expiracao_do_sono_em_float_e_bad_type_F59():
    """Mutante F59: expiracao do sono em float aceita. Tabela: integer (226)."""
    obj = _obj("v2-sleep-in-window")
    obj["sleep_expira_epoch"] = float(obj["sleep_ligado_em_epoch"] + 36000)
    assert _valida(obj, _caso("v2-sleep-in-window")).reason == "BAD_TYPE"


def test_prompt_sha256_curto_e_bad_value_F64():
    """Mutante F64: prompt_sha256 curto aceito. Tabela: 64 lowercase hex digits (233)."""
    obj = _obj("v2-on-ok")
    obj["origem"]["prompt_sha256"] = "a" * 10
    assert _valida(obj, _caso("v2-on-ok")).reason == "BAD_VALUE"


def test_prompt_sha256_em_maiusculas_e_bad_value_F125():
    """Mutante F125: hexadecimal em maiusculas aceito. Tabela: lowercase (233)."""
    obj = _obj("v2-on-ok")
    obj["origem"]["prompt_sha256"] = "A" * 64
    assert _valida(obj, _caso("v2-on-ok")).reason == "BAD_VALUE"


def test_versao_do_escritor_com_65_caracteres_e_bad_value_F126():
    """Mutante F126: versao do escritor com 65 caracteres aceita. Tabela: {0,63} apos o primeiro (236)."""
    obj = _obj("v2-on-ok")
    obj["escritor"]["versao"] = "1" * 65
    assert _valida(obj, _caso("v2-on-ok")).reason == "BAD_VALUE"


def test_settings_de_600k_caracteres_e_lido_F10(tmp_path):
    """Mutante F10: teto de settings.json menor que o do codigo. A especificacao nao fixa o teto
    (lacuna de teste, nao de contrato): este teste pina LIMITE_CONFIG (1 MiB) do codigo atual."""
    conteudo = {"x": "a" * 600_000}
    (tmp_path / "settings.json").write_text(json.dumps(conteudo), encoding="utf-8")
    assert af.ler_configuracoes(str(tmp_path)) == conteudo


def test_nunca_com_repeticao_e_bad_value_F53():
    """Mutante F53: nunca com repeticao aceito. A especificacao diz so 'o conjunto {spend,
    dangerous}'; o teste pina o comportamento atual (lacuna de teste, nao de contrato)."""
    obj = _obj("v2-on-ok")
    obj["nunca"] = ["spend", "dangerous", "spend"]
    assert _valida(obj, _caso("v2-on-ok")).reason == "BAD_VALUE"


def test_config_ausente_no_fixture_sem_git_e_project_unresolved_F95():
    """Mutante F95: config_dir ausente aceito na etapa H3 do fixture sem git. A regra da config
    (6.4) nao foi lida na rodada; o teste pina H3 do codigo atual (lacuna de teste)."""
    ctx = dataclasses.replace(_caso("v2-nogit-cwd-root"), config_dir=None)
    assert _valida(_obj("v2-nogit-cwd-root"), ctx).reason == "PROJECT_UNRESOLVED"


def test_caminho_nao_canonico_fora_de_git_nao_e_permitido_F102():
    """Mutante F102: caminho nao canonico fora de git aceito. Contrato project_root: canonical path
    (linha 216)."""
    assert af.raiz_nao_git_permitida("/home/u/../x", "/home/u", None, "linux") is False


def test_op_com_target_nao_textual_nao_levanta_F111():
    """Mutante F111: target fora de default/other levanta excecao em op_key. Linha 431: forma
    invalida nunca levanta, devolve None."""
    assert af.op_key({"op": "push", "target": []}) is None


def _plugin_com_guarda(raiz, matcher: str) -> str:
    (raiz / "hooks").mkdir(parents=True)
    (raiz / "hooks" / "autopilot_guarda.py").write_text("# guarda\n", encoding="utf-8")
    registro = {"hooks": {"PreToolUse": [{
        "matcher": matcher,
        "hooks": [{"type": "command", "command": f"python3 {af.TEXTO_GUARDA}"}],
    }]}}
    (raiz / "hooks" / "hooks.json").write_text(json.dumps(registro), encoding="utf-8")
    return str(raiz)


def test_guarda_sem_sendmessage_no_matcher_nao_esta_registrada_F122(tmp_path):
    """Mutante F122: SendMessage fora da lista da guarda. Linha 917: a lista inclui SendMessage.
    O controle com SendMessage no matcher garante que o teste mede a ausencia, nao outra falha."""
    com = _plugin_com_guarda(tmp_path / "com", "ScheduleWakeup|CronCreate|RemoteTrigger|SendMessage")
    sem = _plugin_com_guarda(tmp_path / "sem", "ScheduleWakeup|CronCreate|RemoteTrigger")
    assert af._guarda_registrada(com) is True
    assert af._guarda_registrada(sem) is False


def test_slug_preserva_underscore_do_nome_F129():
    """Mutante F129: underscore do nome convertido em '-' no slug. Regra do slug, passo 2:
    [A-Za-z0-9_-] mantem o underscore."""
    digest = hashlib.sha256(b"/work/my_proj").hexdigest()[:8]
    assert af.slug_do_projeto("/work/my_proj") == f"my_proj-{digest}"


def test_git_ausente_com_entrada_git_acima_do_cwd_e_unknown_F132(tmp_path, monkeypatch):
    """Mutante F132: git ausente com .git presente devolve none. Linha 72: falha de git com .git
    acima do cwd e unknown (fail-closed)."""
    (tmp_path / ".git").mkdir()
    cwd = tmp_path / "src"
    cwd.mkdir()

    def git_ausente(*_args, **_kwargs):
        raise FileNotFoundError("git")

    monkeypatch.setattr(af.subprocess, "run", git_ausente)
    assert af.sonda_git(str(cwd)) == ("unknown", None)


def test_w7_recusa_veredito_degradado_F193(tmp_path, monkeypatch):
    """Mutante F193: W7 aceita veredito degradado na validacao da escrita. W7 (873): aborta a
    menos que o resultado seja OK. Controle: OK passa."""
    tmp, final = "proj.json.tmp", "proj.json"
    arquivo = af.Arquivo(tmp, True, False, os.getuid(), 0o600, True)
    monkeypatch.setattr(af, "_coleta", lambda _pasta, _nome: (True, arquivo, b"{}"))
    sessao = af.Sessao("none", None, str(tmp_path), str(tmp_path), str(tmp_path))

    def com_veredito(razao: str):
        return lambda *_a, **_k: af.Veredito(True, razao, None)

    monkeypatch.setattr(af, "_validate_com_etapas", com_veredito("OK"))
    af._valida_escrita(str(tmp_path), tmp, final, 1797000000, sessao)

    monkeypatch.setattr(af, "_validate_com_etapas", com_veredito("OK_YOLO_DEGRADED"))
    with pytest.raises(af._Recusa) as recusa:
        af._valida_escrita(str(tmp_path), tmp, final, 1797000000, sessao)
    assert recusa.value.codigo == "VALIDACAO_ESCRITA"


# ---------------------------------------------------------------------------
# Lacunas de teste (o contrato nao fixa o valor): pinam o comportamento atual do codigo
# ---------------------------------------------------------------------------


def test_branch_remoto_de_outro_remoto_nao_entra_em_ramos_padrao_F232(tmp_path, monkeypatch):
    """Mutante F232: HEAD de remoto aponta para outro remoto e entra no conjunto. Pina o
    comportamento atual de 5.4 (lacuna de teste, a regra de fontes nao foi lida na rodada)."""
    repo = _repo_com_commit(tmp_path, monkeypatch)
    _git(["update-ref", "refs/remotes/upstream/feature", "HEAD"], repo)
    _git(["symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/upstream/feature"], repo)
    assert af.ramos_padrao(repo) == SEMPRE


def test_head_do_proprio_remoto_entra_em_ramos_padrao_controle_F232(tmp_path, monkeypatch):
    """Controle de F232: o HEAD do proprio remoto entra no conjunto. Prova que o teste acima
    mede o prefixo, nao a ausencia de refs remotas."""
    repo = _repo_com_commit(tmp_path, monkeypatch)
    _git(["update-ref", "refs/remotes/origin/feature", "HEAD"], repo)
    _git(["symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/feature"], repo)
    assert "feature" in af.ramos_padrao(repo)


def _repo_com_commit(tmp_path, monkeypatch) -> str:
    casa = tmp_path / "casa"
    casa.mkdir()
    monkeypatch.setenv("HOME", str(casa))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(casa / ".config"))
    raiz = tmp_path / "proj"
    raiz.mkdir()
    _git(["init", "-q", "-b", "main"], str(raiz))
    _git(["-c", "user.name=t", "-c", "user.email=t@example.invalid",
          "commit", "-q", "--allow-empty", "-m", "init"], str(raiz))
    return os.path.realpath(raiz)


def _git(args: list[str], cwd: str) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, stdin=subprocess.DEVNULL,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60,
                   env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")})
