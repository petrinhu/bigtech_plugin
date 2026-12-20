"""Matriz de sabotagem da bandeira v2 (revisao 3): cada mutante tem de deixar um teste vermelho.

Linha de base verde: primeiro roda a copia intacta e exige tudo verde. Depois, cada mutante
(uma troca de texto unica no modulo) roda os testes de conformidade em um subprocesso com o
modulo mutado no PYTHONPATH, e exige ao menos uma falha. Mutantes marcados `posix` so rodam
onde os testes vivos rodam (Linux e macOS); os demais rodam em qualquer plataforma.
"""

from __future__ import annotations

import os
import pathlib
import re
import shutil
import site
import subprocess
import sys

import pytest

HOOKS = pathlib.Path(__file__).resolve().parent.parent
FONTE = HOOKS / "autopilot_flag.py"
TESTES_PUROS = [
    str(HOOKS / "tests" / "test_autopilot_flag_fixtures.py"),
    str(HOOKS / "tests" / "test_autopilot_flag_maquina.py"),
]
TESTES_VIVOS = [str(HOOKS / "tests" / "test_autopilot_flag_vivo.py"),
                str(HOOKS / "tests" / "test_autopilot_flag_rev8.py")]  # rev 8: regras novas
POSIX = os.name == "posix"

# Matriz inteira: cada mutante roda o pytest em subprocesso (~245 s no Linux). Produto so POSIX.
# Marca `slow`: fora do PR e do preci.sh (-m "not slow"); roda no job sabotagem do CI.
pytestmark = [pytest.mark.slow, pytest.mark.skipif(sys.platform not in ("linux", "darwin"), reason=(
    "matriz de sabotagem: produto so POSIX (secao 16) e ~245 s a matriz inteira em subprocessos"))]

# (descricao, trecho antigo, trecho novo, precisa de POSIX)
MUTANTES = [
    ("A0 sem checagem de plataforma",
     '_exige(ctx.platform in ("linux", "darwin"), "UNSUPPORTED_PLATFORM")',
     '_exige(True, "UNSUPPORTED_PLATFORM")', False),
    ("A3 aceita ligacao extra (nlink)",
     "_exige(f.regular and f.nlink == 1, \"NOT_REGULAR_FILE\")",
     '_exige(f.regular, "NOT_REGULAR_FILE")', False),
    ("B2 aceita substituto isolado",
     "        _sem_substitutos(obj)  # recursao Python: profundidade excessiva estoura aqui (B, MALFORMED)\n",
     "", False),
    ("B1 aceita BOM",
     '_exige(data[:3] != b"\\xef\\xbb\\xbf", "MALFORMED")',
     '_exige(True, "MALFORMED")', False),
    ("C2 aceita versao 1",
     "_exige(type(versao) is int and versao == VERSAO_FLAG, \"UNSUPPORTED_VERSION\")",
     "_exige(type(versao) is int and versao in (VERSAO_FLAG, 1), \"UNSUPPORTED_VERSION\")", False),
    ("E10 aceita irreversivel com nivel on",
     '_exige(not presentes_yolo, "IRREVERSIBLE_WITHOUT_YOLO")',
     '_exige(True, "IRREVERSIBLE_WITHOUT_YOLO")', False),
    ("E17 aceita --sleep com --wake",
     '_exige(not ("--sleep" in normais and "--wake" in normais), "BAD_VALUE")',
     '_exige(True, "BAD_VALUE")', False),
    ("E17 aceita token repetido",
     '_exige(len(set(normais)) == len(normais), "BAD_VALUE")',
     '_exige(True, "BAD_VALUE")', False),
    ("E18 ignora comando igual a primeira palavra",
     '_exige(ordem.split(" ")[0] == comando, "BAD_VALUE")',
     '_exige(True, "BAD_VALUE")', False),
    ("E18 aceita outro namespace de comando",
     '_exige(comando in COMANDOS, "BAD_VALUE")',
     '_exige(True, "BAD_VALUE")', False),
    ("E19 aceita outro plugin no escritor",
     '_exige(escritor["plugin"] == PLUGIN_NOME, "BAD_VALUE")',
     '_exige(True, "BAD_VALUE")', False),
    ("E20 aceita fila que nao e a de maquina",
     'fila.endswith("/bigtech-eficacia/fila.md")',
     'fila.endswith("/fila.md")', False),
    ("E21 aceita decisoes fora da raiz",
     'decisoes.startswith(raiz + "/") and decisoes.endswith(".md")',
     'decisoes.endswith(".md")', False),
    ("E22 ignora o nome do arquivo",
     'ctx.arquivo.nome == slug_do_projeto(obj["project_root"]) + ".json"',
     'ctx.arquivo.nome.endswith(".json")', False),
    ("F0 aceita ativacao no futuro",
     '_exige(obj["ligado_em_epoch"] <= ctx.agora + FOLGA_FUTURO, "FUTURE_DATED")  # F0',
     '_exige(True, "FUTURE_DATED")  # F0', False),
    ("F1 aceita janela de yolo maior que 8 h",
     'obj["yolo_expira_epoch"] - obj["yolo_ligado_em_epoch"] == JANELA_YOLO',
     'obj["yolo_expira_epoch"] - obj["yolo_ligado_em_epoch"] >= JANELA_YOLO', False),
    ("F3 folga de futuro exclusiva (60 s vira 59 s)",
     '_exige(obj["yolo_ligado_em_epoch"] <= ctx.agora + FOLGA_FUTURO, "FUTURE_DATED")',
     '_exige(obj["yolo_ligado_em_epoch"] < ctx.agora + FOLGA_FUTURO, "FUTURE_DATED")', False),
    ("I1 yolo vencido nao degrada no instante exato",
     'if nivel == "yolo" and ctx.agora >= obj["yolo_expira_epoch"]:',
     'if nivel == "yolo" and ctx.agora > obj["yolo_expira_epoch"]:', False),
    ("I2 sono vencido nao degrada no instante exato",
     'if dormindo and ctx.agora >= obj["sleep_expira_epoch"]:',
     'if dormindo and ctx.agora > obj["sleep_expira_epoch"]:', False),
    ("G1 aceita plugin habilitado com string 'true'",
     'ativos.get(PLUGIN_ID) is True', 'ativos.get(PLUGIN_ID)', False),
    ("H2 ignora a raiz do flag",
     '_exige(posixpath.dirname(comum) == obj["project_root"], "PROJECT_MISMATCH")',
     '_exige(True, "PROJECT_MISMATCH")', False),
    ("5.5 ignora a condicao de classes irreversiveis",
     'return escopos <= efetivo.escopos and classes <= efetivo.irreversivel',
     'return escopos <= efetivo.escopos', False),
    ("5.5 merge para a default nao exige merge-main",
     '("merge", "default"): (frozenset({"merge"}), frozenset({"merge-main"})),',
     '("merge", "default"): (frozenset({"merge"}), frozenset()),', False),
    ("5.5 tag-rewrite nao exige history-rewrite",
     '("tag-rewrite", None): (frozenset({"tag"}), frozenset({"history-rewrite"})),',
     '("tag-rewrite", None): (frozenset({"tag"}), frozenset()),', False),
    ("2.2 slug com 40 caracteres em vez de 48",
     '[:48] or "proj"', '[:40] or "proj"', False),
    ("8 --on a partir de SLEEP nao devolve a fila devida",
     'fila = fila or estado.tipo == "SLEEP"',
     'fila = fila or False', False),
    ("W13 wake nao reporta a fila devida",
     '        estado = dataclasses.replace(estado, tipo="ON", sono_ini=None)\n        fila = True',
     '        estado = dataclasses.replace(estado, tipo="ON", sono_ini=None)\n        fila = False', False),
    ("11.2 passo 2 ignora o '<' do envelope",
     'if "\\r" in prompt or "<" in prompt:', 'if "\\r" in prompt:', True),
    ("11.2 passo 1 aceita LF logo apos o comando sem espaco",
     'prompt[fim] in " \\n"', 'prompt[fim] in " "', True),
    ("11.2 passo 5 ignora a guarda registrada",
     "    if not _guarda_registrada(plugin_root):",
     "    if False:", True),
    ("11.2 passo 5 aceita matcher que nao cobre as quatro ferramentas",
     "        if not all(_matcher_cobre(matcher, nome) for nome in FERRAMENTAS_GUARDA):",
     "        if False:", True),
    ("11.2 passo 4 aceita sessao nao interativa (None)",
     "    if sessao_interativa is not True:", "    if sessao_interativa is False:", True),
    ("F-12 (rev 7) --off pula a raiz do plugin antes da guarda",
     '        install_id, versao = _plugin_do_escritor(plugin_root)       # 4 (rev 8: tambem --off, F-12)',
     '        install_id, versao = ("", "") if "--off" in tokens else _plugin_do_escritor(plugin_root)', True),
    ("2.4 regra 1 (rev 8) nao rechecka o log do flag",
     'registro is not None and log_proprio(registro["decisoes"], root)',
     'registro is not None', True),
    ("2.4 XDG relativo nao e recusado",
     'return xdg if os.path.isabs(xdg) else None', 'return xdg', False),
    ("6.4 leitor nao checa plataforma nao suportada",
     "    if not PLATAFORMA_SUPORTADA:\n        return Selecao",
     "    if False:\n        return Selecao", True),
    ("3.3 aceita ligacao extra na leitura",
     "if not stat_mod.S_ISREG(lst.st_mode) or lst.st_nlink != 1:",
     "if not stat_mod.S_ISREG(lst.st_mode):", True),
    ("H0 estado desconhecido busca ancestral",
     '        raise _Falha("PROJECT_UNRESOLVED")  # H0: sem busca por ancestral',
     '        return  # H0 mutado', False),
    ("git que falha vira none (desconhecido como none)",
     '    if proc.returncode != 0:\n        return ("unknown", None) if _existe_entrada_git(cwd) else ("none", None)',
     '    if proc.returncode != 0:\n        return ("none", None)', False),
    ("timeout e erro do git viram none",
     '        return ("unknown", None)  # inclui timeout',
     '        return ("none", None)  # inclui timeout', False),
    ("entrada .git ilegivel nao conta como existente",
     '        except OSError:\n            return True\n        pai',
     '        except OSError:\n            return False\n        pai', False),
    ("ignora HOME e seus ancestrais",
     '    if caminho == home or _dentro(home, caminho):\n        return False',
     '    if caminho == home:\n        return False', False),
    ("comparacao de raiz por prefixo",
     '    return caminho == pai or caminho.startswith(pai.rstrip("/") + "/")',
     '    return caminho.startswith(pai)', False),
    ("fora de git nao remove escopos de git",
     '        efetivo_escopos = efetivo_escopos - {"push", "merge", "tag"}',
     '        efetivo_escopos = efetivo_escopos', False),
    ("fora de git nao remove classes de git",
     '        efetivo_irrev = efetivo_irrev - {"force-push", "history-rewrite", "merge-main"}',
     '        efetivo_irrev = efetivo_irrev', False),
    ("diretorio de sistema /etc permitido fora de git",
     '    "/etc", "/usr", "/var", "/boot", "/bin",',
     '    "/usr", "/var", "/boot", "/bin",', False),
    ("/tmp permitido fora de git",
     '"/proc", "/sys", "/dev", "/run", "/tmp", "/opt", "/srv", "/mnt", "/media",',
     '"/proc", "/sys", "/dev", "/run", "/opt", "/srv", "/mnt", "/media",', False),
    ("/opt permitido fora de git",
     '"/tmp", "/opt", "/srv", "/mnt", "/media",',
     '"/tmp", "/srv", "/mnt", "/media",', False),
    ("/srv permitido fora de git",
     '"/tmp", "/opt", "/srv", "/mnt", "/media",',
     '"/tmp", "/opt", "/mnt", "/media",', False),
    ("/mnt permitido fora de git",
     '"/tmp", "/opt", "/srv", "/mnt", "/media",',
     '"/tmp", "/opt", "/srv", "/media",', False),
    ("/media permitido fora de git",
     '"/tmp", "/opt", "/srv", "/mnt", "/media",',
     '"/tmp", "/opt", "/srv", "/mnt",', False),
    ("excecao de HOME removida",
     '    if _dentro(caminho, home):\n        return True  # excecao de HOME',
     '    if False:\n        return True  # excecao de HOME', False),
    ("regra do diretorio de config removida",
     '    if cfg is not None and _dentro(caminho, cfg):\n        return False',
     '    if False:\n        return False', False),
    ("aceita flag de raiz descendente do cwd",
     'obj["project_root"] in raizes_cobrindo(ctx.cwd, ctx.home, ctx.config_dir, ctx.platform),',
     'obj["project_root"] in raizes_cobrindo(ctx.cwd, ctx.home, ctx.config_dir, ctx.platform) or obj["project_root"].startswith(ctx.cwd + "/"),', False),
    ("selecao escolhe o flag valido mais distante",
     '        validos.sort(key=lambda nv: cobertura.index(nv[1].raiz))',
     '        validos.sort(key=lambda nv: -cobertura.index(nv[1].raiz))', False),
    ("W3 aceita cwd fora da lista de raizes permitidas",
     '    if not raiz_nao_git_permitida(sessao.cwd, sessao.home, sessao.config_dir, sys.platform):\n        raise _Recusa("ROOT_NOT_ALLOWED")',
     '    if False:\n        raise _Recusa("ROOT_NOT_ALLOWED")', False),
    ("W3 ignora o flag ativo do ancestral",
     '            if sessao.git == "none":  # W3: sob a trava, o flag ativo de um ancestral governa o cwd',
     '            if False:  # W3 mutado', False),
]

# Mutantes equivalentes (sem efeito observavel pelos testes, por cobertura de outra regra):
EQUIVALENTES = {
    "B1 aceita BOM": "json.loads ja rejeita BOM em texto (ValueError -> MALFORMED)",
    "E18 aceita outro namespace de comando": "E17 recusa comando fora de COMANDOS antes de E18",
    "2.4 XDG relativo nao e recusado": "caminho relativo cai na checagem canonica (ENTRADA_INVALIDA)",
}

# Os quatro sites de 'ter o modulo mutado' precisam de texto unico no modulo.
_SEM_ALVO_UNICO = [m for m in MUTANTES if FONTE.read_text(encoding="utf-8").count(m[1]) != 1]


def _roda(modulo_dir: pathlib.Path, arquivos: list[str], casa: pathlib.Path) -> subprocess.CompletedProcess:
    ambiente = dict(os.environ)
    ambiente["PYTHONPATH"] = os.pathsep.join([str(modulo_dir), str(HOOKS)])
    ambiente.pop("PYTEST_ADDOPTS", None)
    # Casa, configuracao e estado isolados: o subprocesso nunca toca o HOME real do usuario.
    for chave, pasta in (("HOME", "home"), ("CLAUDE_CONFIG_DIR", "cfg"), ("XDG_STATE_HOME", "state")):
        (casa / pasta).mkdir(parents=True, exist_ok=True)
        ambiente[chave] = str(casa / pasta)
    # pytest pode viver no site do usuario (fora do HOME isolado): aponta a base real do usuario.
    ambiente["PYTHONUSERBASE"] = site.USER_BASE
    return subprocess.run(
        [sys.executable, "-P", "-m", "pytest", *arquivos, "-q", "-p", "no:cacheprovider", "--tb=no"],
        cwd=str(modulo_dir), env=ambiente, capture_output=True, text=True, timeout=600,
        stdin=subprocess.DEVNULL,
    )


def _arquivos() -> list[str]:
    return TESTES_PUROS + (TESTES_VIVOS if POSIX else [])


def test_fonte_do_modulo_existe_e_os_trechos_sao_unicos():
    assert _SEM_ALVO_UNICO == [], [m[0] for m in _SEM_ALVO_UNICO]


def test_linha_de_base_verde(tmp_path):
    copia = tmp_path / "base"
    copia.mkdir()
    shutil.copyfile(FONTE, copia / "autopilot_flag.py")
    res = _roda(copia, _arquivos(), tmp_path)
    assert res.returncode == 0, res.stdout[-2000:]


def test_matriz_tem_pelo_menos_vinte_e_cinco_mutantes():
    assert len(MUTANTES) >= 25


@pytest.mark.parametrize(("descricao", "antigo", "novo", "posix"), MUTANTES,
                         ids=[m[0] for m in MUTANTES])
def test_mutante_deixa_algum_teste_vermelho(tmp_path, descricao, antigo, novo, posix):
    if descricao in EQUIVALENTES:
        pytest.skip("mutante equivalente: " + EQUIVALENTES[descricao])
    if posix and not POSIX:
        pytest.skip("mutante de escrita/leitura viva: so roda onde os testes vivos rodam")
    fonte = FONTE.read_text(encoding="utf-8")
    assert fonte.count(antigo) == 1, descricao
    copia = tmp_path / "mut"
    copia.mkdir()
    (copia / "autopilot_flag.py").write_text(fonte.replace(antigo, novo, 1), encoding="utf-8")
    res = _roda(copia, _arquivos(), tmp_path)
    # Morto = falha de teste (exit 1 com "N failed"). Exit 2 e erro de coleta (ex.: SyntaxError do
    # mutante): nao conta como teste vermelho.
    linhas = [linha for linha in res.stdout.splitlines() if linha.strip()]
    resumo = linhas[-1] if linhas else ""
    assert res.returncode == 1, f"mutante nao virou falha de teste (exit {res.returncode}): {descricao}"
    assert re.search(r"\b\d+ failed\b", resumo), f"mutante sem linha 'failed': {descricao}: {resumo}"
