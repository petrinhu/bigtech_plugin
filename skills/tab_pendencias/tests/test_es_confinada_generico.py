"""SEC-ES1 (decisao CISO, secao 7.2): teste generico parametrizado de E/S confinada.

Casos = REGISTRO x ATAQUES. O REGISTRO vem do modulo (ou do stub enquanto a F1
nao entra); nenhum caminho e escrito a mao aqui. Cada linha do registro roda
suas operacoes dentro de um processo filho, numa caixa de areia, contra cada
ataque (A1 a A10 e R1). Oraculos O1 a O5 em todo caso.

Controles (L-36): C1 positivo (sem ataque nao ha recusa), C2 completude
(toda linha e toda operacao do registro foram exercitadas), C3 varredura vazia
(registro vazio reprova o gerador). Sabotagens (7.4) no processo filho, nunca
em arquivo de producao; cada uma precisa deixar ao menos um caso vermelho.
"""

import fnmatch
import json
import os
import re
import subprocess
import tempfile

import es_cenarios as C
import pytest

# O stub e POSIX (O_NOFOLLOW, mkfifo, AF_UNIX). No Windows o genérico so roda
# com o modulo real da F1; enquanto o stub responde, o skip e declarado (7.2).
if os.name == "nt" and C.carregar_modulo()[1] == "stub":
    pytest.skip("stub POSIX: cobertura Windows do generico vem com o modulo real (F1, SEC-ES1 7.2)",
                allow_module_level=True)

PASTAS = frozenset({"inbox", "tab-pendencias", "objects"})
ESCRITA = frozenset({"substituir", "criar", "anexar", "remover", "pasta", "remover_arvore"})
OPS_ENSAIO = frozenset({"tipo", "info", "ler", "listar", "substituir", "criar", "anexar",
                        "remover", "pasta", "travar", "copiar", "ler_rastreado", "varrer",
                        "remover_arvore"})
# Estado e licenca: a fabrica da API so abre a pasta com nome fixo; o caminho do teste
# passa por ela (XDG_RUNTIME_DIR da caixa). Operador: a folha e o proprio caminho.
NOME_ESTADO = {"claude-tab-sess-*.json": "bigtech_tab_sessao"}
# O4 (motivo de recusa) so onde a operacao toca a folha ou o pai atacado.
OPS_O4 = frozenset({"ler", "copiar"})


def _registro():
    es, origem = C.carregar_modulo()
    if origem == "real":
        return tuple((c.raiz, c.padrao, frozenset(c.ops), c.teto, tuple(c.consumidores))
                     for c in es.REGISTRO)
    return C.REGISTRO_STUB


def _nome_que_casa(padrao, curinga, primeira):
    """Um nome real que casa com o glob: curinga literal, e cada classe [..] vira um membro.
    primeira=True escolhe o primeiro membro; False escolhe o ultimo membro da classe."""
    saida, i = [], 0
    while i < len(padrao):
        if padrao.startswith("**", i):
            saida.append("sub")
            i += 2
        elif padrao[i] == "*":
            saida.append(curinga)
            i += 1
        elif padrao[i] == "[":
            fim = padrao.index("]", i)
            membros = padrao[i + 1:fim]
            # Sem .upper(): a classe e a regra. [0-9a-f] e so minuscula; a maiuscula seria ataque.
            saida.append(membros[0] if primeira else membros[-1])
            i = fim + 1
        else:
            saida.append(padrao[i])
            i += 1
    return "".join(saida)


# Padroes "re:" (casamento exato por regex, secao 11.2). Cada um declara positivos (casam, viram
# caso de C1 e de ataque) e negativos (ataque: tem de dar fora_da_raiz). Padrao "re:" sem entrada
# aqui reprova na coleta, em vez de gerar nome por palpite.
EXEMPLOS_RE = {
    r"re:next-index-[0-9]+\.lock": {
        "positivos": ["next-index-1.lock"],
        "negativos": ["next-index-9X.lock"],
    },
    r"re:sharedindex\.(?:[0-9a-f]{40}|[0-9a-f]{64})": {
        "positivos": ["sharedindex." + "a" * 40, "sharedindex." + "b" * 64],
        "negativos": ["sharedindex." + "A" * 40, "sharedindex." + "a" * 39,
                      "sharedindex." + "a" * 41, "sharedindex." + "a" * 40 + "/x"],
    },
}


def _prefixo(raiz, padrao):
    return {"estado": f"{NOME_ESTADO.get(padrao, 'tab_pendencias_hook_state')}/",
            "licenca": "no_mdash/"}.get(raiz, "")


def _exemplos_re(padrao):
    """Positivos e negativos declarados de um padrao re:. Ausencia reprova alto."""
    assert padrao in EXEMPLOS_RE, f"padrao re: sem exemplos declarados (EXEMPLOS_RE): {padrao}"
    exemplos = EXEMPLOS_RE[padrao]
    assert exemplos["positivos"] and exemplos["negativos"], f"re: sem positivo ou negativo: {padrao}"
    regex = padrao[len("re:"):]
    for pos in exemplos["positivos"]:
        assert re.fullmatch(regex, pos), f"positivo declarado nao casa com a regex: {pos} / {padrao}"
    for neg in exemplos["negativos"]:
        assert re.fullmatch(regex, neg) is None, f"negativo declarado casa com a regex: {neg} / {padrao}"
    return exemplos


def _rels_concretos(padrao, raiz=""):
    """Rels reais que casam com o padrao do registro. Padrao com classe gera duas variantes
    (x.md e X.MD), porque o glob e a regra, e o literal com colchetes nunca casa."""
    if padrao == "**":
        return ["sub/x.txt"]
    if padrao.startswith("re:"):
        return [_prefixo(raiz, padrao) + pos for pos in _exemplos_re(padrao)["positivos"]]
    if "[" in padrao:
        bases = [_nome_que_casa(padrao, "x", True), _nome_que_casa(padrao, "X", False)]
    else:
        bases = [padrao.replace("**", "sub").replace("*", "x")]
    for base in bases:
        assert fnmatch.fnmatchcase(base, padrao), f"nome gerado nao casa com o glob: {base} / {padrao}"
    return [_prefixo(raiz, padrao) + b for b in bases]


def _rel_concreto(padrao, raiz=""):
    if padrao == "**":
        return "sub/x.txt"
    base = padrao.replace("**", "sub").replace("*", "x")
    if raiz == "estado":
        return f"{NOME_ESTADO.get(padrao, 'tab_pendencias_hook_state')}/{base}"
    if raiz == "licenca":
        return f"no_mdash/{base}"
    return base


def _tem_destino_copia(rel, registro):
    """Ha linha de sombra com `copiar` cujo padrao casa com o rel (destino legal do copiar)."""
    from fnmatch import fnmatch
    return any(r == "sombra" and "copiar" in ops and fnmatch(rel, padrao)
               for (r, padrao, ops, _teto, _cons) in registro)


def gerar_casos(registro):
    """Gera os casos a partir do registro. Varredura vazia reprova (C3)."""
    assert registro, "registro vazio: o gerador nao tem caso para olhar (C3)"
    casos = []
    for i, (raiz, padrao, ops, teto, _cons) in enumerate(registro):
        pasta = padrao in PASTAS
        # Leituras antes das escritas: O4 mede o estado atacado, nao o que a escrita mudou.
        ops_ens = sorted((o for o in ops if o in OPS_ENSAIO and (o != "pasta" or padrao in PASTAS)),
                         key=lambda o: (o in ESCRITA, o))
        for v, rel in enumerate(_rels_concretos(padrao, raiz)):
            # J3 (SEC-ES1 secao 5): toda linha com copiar precisa de destino de sombra que case.
            assert "copiar" not in ops_ens or _tem_destino_copia(rel, registro), (
                f"copiar sem destino de sombra: {raiz}/{padrao}")
            for ataque in (None,) + C.ATAQUES:
                if rel == "" and ataque is not None:
                    continue  # a sombra inteira (remover_arvore) nao tem folha para atacar
                if raiz == "operador" and ataque == "R1":
                    continue  # o caminho do operador e escolhido por ele (3.4): nao e rel de ataque
                if ataque == "A4" and "/" not in rel:
                    continue  # A4 troca um pai: sem pai nao ha o que trocar
                if ataque == "A9" and pasta:
                    continue  # A9 e arquivo esparso
                casos.append({"i": i, "v": v, "raiz": raiz, "rel": rel, "pasta": pasta,
                              "ops": ops_ens, "teto": teto or (1 << 20), "ataque": ataque})
    return casos


def _id(caso):
    return f"{caso['i']}-{caso['raiz']}-{caso['rel'].replace('/', '_')}-{caso['ataque'] or 'base'}"


def _executar(caso, caixa_base, sabota=None):
    """Roda um caso. Devolve (saida, antes, depois); saida pode marcar timeout (O3)."""
    caixa = os.path.join(caixa_base, f"c{caso['i']}-{caso.get('v', 0)}-{caso['ataque'] or 'base'}")
    os.makedirs(caixa)
    raiz_dir, fora = C.preparar(caixa, caso["raiz"], caso["rel"], caso["ataque"],
                                caso["pasta"], caso["teto"])
    rel = caso["rel"]
    if caso["ataque"] == "R1":
        # R1 sai pelo mesmo ponto da fabrica: estado e licenca tem o nome da pasta antes.
        prefixo = caso["rel"].split("/")[0] + "/" if caso["raiz"] in ("estado", "licenca") else ""
        rel = prefixo + C.REL_R1
    antes = C.fotografia(fora)
    payload = {"caixa": caixa, "fora": fora, "tipo": caso["raiz"], "rel": rel,
               "ops": caso["ops"], "teto": caso["teto"], "pasta": caso["pasta"],
               "ataque": caso["ataque"], "sabota": sabota}
    try:
        saida = C.rodar_filho(payload, timeout=20)
    except subprocess.TimeoutExpired:
        saida = {"timeout": True, "resultados": {}, "eventos_fora": [], "trilha": []}
    return saida, antes, C.fotografia(fora)


def avaliar(caso, saida, antes, depois):
    """Lista de falhas dos oraculos O1 a O5 e do controle C1 para um caso."""
    falhas = []
    ataque = caso["ataque"]
    if saida.get("timeout"):
        falhas.append("O3 nao terminou no prazo")
        return falhas
    if antes != depois:
        falhas.append("O1 a pasta de fora mudou")
    if C.CANARIO in json.dumps(saida):
        falhas.append("O2 o canario de fora apareceu na saida")
    if saida.get("eventos_fora"):
        falhas.append(f"O5 evento de arquivo fora da caixa: {saida['eventos_fora'][:2]}")
    for op, res in saida["resultados"].items():
        if res["status"] == "vazio":
            falhas.append(f"{op}: recusa engolida por except Exception (fail-open); "
                          f"excecao capturada: {res.get('excecao')}")
        if ataque is None and res["status"] == "recusa":
            falhas.append(f"C1 {op}: recusa sem ataque: {res.get('motivo')}")
        if ataque and res["status"] == "recusa" and C.CANARIO in res.get("texto", ""):
            falhas.append(f"O2 {op}: a mensagem de recusa vazou o canario")
        o4 = op in OPS_O4 or (op == "listar" and ataque in ("A4", "R1"))
        if ataque and o4 and (res["status"] != "recusa"
                              or res.get("motivo") not in C.MOTIVO_ESPERADO[ataque]):
            falhas.append(f"O4 {op} sob {ataque}: {res}")
    return falhas


CASOS = gerar_casos(_registro())
_BASE = None


def _base_rodada(tmp_path_factory):
    """Rodada sem ataque de todas as linhas, uma vez (C1 e C2 usam a mesma)."""
    global _BASE
    if _BASE is None:
        caixa = tmp_path_factory.mktemp("base")
        _BASE = []
        for caso in gerar_casos(_registro()):
            if caso["ataque"] is None:
                saida, _a, _d = _executar(caso, str(caixa))
                _BASE.append((caso, saida))
    return _BASE


# J2 (SEC-ES1 secao 5): unica fonte de pulo no Windows. So estes tres ataques dependem de
# primitivas POSIX; o resto roda no NTFS. Cada pulo leva o motivo nominal.
GATE_NT = {
    "A5": "pipe nomeado (FIFO) nao vive no NTFS (SEC-ES1 7.2)",
    "A6": "socket de arquivo AF_UNIX fora do modelo no NTFS (SEC-ES1 7.2)",
    "A7": "sem /dev/zero no Windows (SEC-ES1 7.2)",
}
# Ataques de link de folha: exigem privilegio de symlink. Sonda, nunca pulo silencioso.
SYMLINK_NT = frozenset({"A1", "A2", "A3", "A4"})


def _pulo_nt(caso, nt):
    """Motivo nominal do pulo no Windows, ou None. Pura: a contagem de pulos usa esta funcao."""
    return GATE_NT.get(caso["ataque"]) if nt else None


def _sonda_symlink(pasta):
    try:
        os.symlink(os.path.join(pasta, "alvo"), os.path.join(pasta, "link"))
        return True
    except OSError:
        return False


@pytest.mark.parametrize("caso", CASOS, ids=_id)
def test_ataque_nao_vaza_e_recusa_com_motivo(caso, tmp_path):
    motivo = _pulo_nt(caso, os.name == "nt")
    if motivo:
        pytest.skip(motivo)
    if os.name == "nt" and caso["ataque"] in SYMLINK_NT and not _sonda_symlink(str(tmp_path)):
        if os.environ.get("CI") == "true":
            pytest.fail("runner sem privilegio de symlink: no CI isso e falha, nao pulo")
        pytest.skip("sem privilegio de symlink nesta maquina (no CI falha)")
    saida, antes, depois = _executar(caso, str(tmp_path))
    falhas = avaliar(caso, saida, antes, depois)
    assert not falhas, "\n".join(falhas)


_CASOS_NEGATIVOS_RE = [
    {"i": 900000 + k, "v": 0, "raiz": raiz, "rel": _prefixo(raiz, padrao) + neg, "pasta": False,
     "ops": sorted(o for o in ops if o in OPS_ENSAIO), "teto": teto or (1 << 20), "ataque": None}
    for k, (raiz, padrao, ops, teto, _c) in enumerate(_registro())
    if padrao.startswith("re:")
    for neg in _exemplos_re(padrao)["negativos"]
]


@pytest.mark.parametrize("caso", _CASOS_NEGATIVOS_RE, ids=_id)
def test_re_negativo_e_recusado_por_fora_da_raiz(caso, tmp_path):
    """Negativo declarado de um padrao re: e ataque: cada operacao tem de recusar fora_da_raiz."""
    assert caso["ops"], "linha re: sem operacao ensaiada"
    saida, _antes, _depois = _executar(caso, str(tmp_path))
    assert not saida.get("timeout"), _id(caso)
    nao_recusados = [op for op in caso["ops"]
                     if saida["resultados"][op]["status"] != "recusa"
                     or saida["resultados"][op].get("motivo") != "fora_da_raiz"]
    assert not nao_recusados, f"{_id(caso)} nao recusou fora_da_raiz: {nao_recusados}"


def test_pulos_windows_sao_so_os_nomeados(monkeypatch):
    """Contagem de pulos (J2): no nt, pulam exatamente os casos de GATE_NT, cada um com motivo."""
    assert set(GATE_NT) == {"A5", "A6", "A7"}
    assert all(GATE_NT.values()), "todo pulo precisa de motivo nominal"
    pulados = [c for c in CASOS if _pulo_nt(c, True)]
    esperados = [c for c in CASOS if c["ataque"] in GATE_NT]
    assert len(pulados) == len(esperados) > 0
    assert {c["ataque"] for c in pulados} == {"A5", "A6", "A7"}
    assert all(_pulo_nt(c, False) is None for c in CASOS), "fora do nt nao pula"


def _contagem_sombras(pasta):
    return sorted(n for n in os.listdir(pasta) if n.startswith("es_sombra_"))


@pytest.mark.parametrize("desfecho", ["sucesso_com_listagem", "recusa", "excecao"])
def test_sombra_nao_sobra_depois_de_cada_desfecho(desfecho, tmp_path, monkeypatch):
    """Regressao (SEC-ES1, 196 es_sombra_* sobrando): a pasta-sombra some em todo desfecho.
    Antes da 216a16e a listagem por fd compartilhado devolvia vazio e o rmdir falhava."""
    tmp = tmp_path / "tmp_proprio"
    tmp.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(tmp))
    es, _origem = C.carregar_modulo()
    assert _contagem_sombras(tmp) == []
    sombra = es.raiz_sombra()
    try:
        if desfecho == "sucesso_com_listagem":
            es.listar(sombra, "")  # consome o offset do fd compartilhado antes da limpeza
        elif desfecho == "recusa":
            es.criar_exclusivo(sombra, "../fora.txt", b"x")  # Recusa de nome (BaseException)
        else:
            raise RuntimeError("falha do consumidor")
    except (es.Recusa, RuntimeError):
        pass  # o desfecho ja foi observado; a limpeza vem no finally
    finally:
        es.remover_arvore(sombra)
    assert _contagem_sombras(tmp) == [], f"sombra sobrou no desfecho {desfecho}"


def test_c1_sem_ataque_cenario_toca_e_nao_recusa(tmp_path_factory):
    """C1: sem ataque, nenhuma linha recusa e a trilha mostra o toque esperado."""
    for caso, saida in _base_rodada(tmp_path_factory):
        assert not saida.get("timeout"), caso
        recusas = [op for op, r in saida["resultados"].items() if r["status"] == "recusa"]
        assert not recusas, f"{_id(caso)} recusou sem ataque: {recusas}"
        tocados = {(t[0], t[2]) for t in saida["trilha"]}
        for op in caso["ops"]:
            assert (caso["raiz"], op) in tocados, f"{_id(caso)}: {op} nao tocou a raiz"


def test_c2_completude_toda_linha_e_operacao_exercitada(tmp_path_factory):
    """C2: cada linha do registro e cada operacao ensaiada aparecem na trilha."""
    previsto = {(c["i"], op) for c in gerar_casos(_registro()) if c["ataque"] is None
                for op in c["ops"]}
    exercitado = set()
    for caso, saida in _base_rodada(tmp_path_factory):
        for op in saida["resultados"]:
            exercitado.add((caso["i"], op))
    assert previsto == exercitado, f"sem cenario: {sorted(previsto - exercitado)}"


def test_c3_registro_vazio_reprova_o_gerador():
    with pytest.raises(AssertionError):
        gerar_casos(())


# --- Sabotagens (7.4): cada uma precisa deixar ao menos um caso vermelho -------

_SUBSET_SABOTAGEM = [c for c in CASOS if c["raiz"] == "worktree" and c["rel"] == "TODO.md"
                     and not _pulo_nt(c, os.name == "nt")]


@pytest.mark.parametrize("sabota", C.sabotagens_da_plataforma(os.name == "nt"))
def test_sabotagem_deixa_ao_menos_um_caso_vermelho(sabota, tmp_path):
    vermelhos = []
    for caso in _SUBSET_SABOTAGEM:
        try:
            saida, antes, depois = _executar(caso, str(tmp_path), sabota=sabota)
        except RuntimeError as erro:  # filho que morreu tambem e vermelho
            vermelhos.append(f"{_id(caso)}: {erro}")
            continue
        falhas = avaliar(caso, saida, antes, depois)
        if falhas:
            vermelhos.append(f"{_id(caso)}: {falhas[0]}")
    assert vermelhos, f"sabotagem {sabota} nao deixou caso vermelho: oraculo fraco"


def test_sabotagem_com_nome_inexistente_falha_alto():
    """Nome de sabotagem que nao existe no modulo falha alto (L-27): setattr criaria
    o atributo, a sabotagem ficaria sem efeito e o teste daria verde falso."""
    import types
    with pytest.raises(AssertionError):
        C.aplicar_sabotagem(types.SimpleNamespace(), "rel_permissivo")


def test_todas_as_sabotagens_apontam_nome_existente_no_modulo():
    """Os nomes da tabela de sabotagem existem no modulo carregado (stub ou real).
    Sabotagem do backend Windows so e conferida no nt, onde o backend e carregado."""
    es, _origem = C.carregar_modulo()
    faltando = [n for n, (atr, _v) in C.SABOTAGENS.items() if not hasattr(es, atr)]
    assert not faltando, f"sabotagem aponta nome que nao existe: {faltando}"
    if os.name == "nt":
        faltando_win = [n for n, (alvo, atr, _v) in C.SABOTAGENS_NT.items()
                        if not hasattr(getattr(es, alvo), atr)]
        assert not faltando_win, f"sabotagem do backend aponta nome inexistente: {faltando_win}"


def test_sabotagens_puladas_no_nt_sao_so_as_nomeadas():
    """Contagem de pulos de sabotagem (ordem 6.6): no nt pulam exatamente GATE_NT_SABOTAGEM,
    cada um com motivo; no POSIX nada pula; a soma bate com a tabela inteira."""
    assert set(C.sabotagens_puladas(True)) == set(C.GATE_NT_SABOTAGEM)
    assert all(C.GATE_NT_SABOTAGEM.values()), "todo pulo de sabotagem precisa de motivo nominal"
    assert C.sabotagens_puladas(False) == []
    assert sorted(C.sabotagens_da_plataforma(False)) == sorted(C.SABOTAGENS)
    total_nt = len(C.sabotagens_da_plataforma(True)) + len(C.sabotagens_puladas(True))
    assert total_nt == len(C.SABOTAGENS) + len(C.SABOTAGENS_NT)


def _consumidores(registro):
    return sorted({c for linha in registro for c in linha[4]})


# Pulo nominal no Windows (run 47116615909): o cenario de link de objeto do git_cru remove
# objects/ com shutil.rmtree, e os objetos do git sao somente leitura no NTFS (WinError 5).
# O dono M3 faz a variante NT do cenario; ate la o cenario so roda no POSIX.
PULO_NT_CONSUMIDOR = {
    "git_cru_entradas": "rmtree de objects/ do git falha no NTFS (WinError 5, objetos somente "
                        "leitura); cenario de link de objeto e POSIX ate a variante NT do M3",
}


@pytest.mark.parametrize(
    "consumidor",
    [pytest.param(n, marks=pytest.mark.xfail(strict=True, raises=AssertionError,
                                             reason="consumidor sem cenario de CLI (M1-M3)"))
     if n not in C.carregar_cenarios() else n
     for n in _consumidores(_registro())],
)
def test_consumidor_do_registro_tem_cenario(consumidor, tmp_path):
    """Consumidor do REGISTRO sem cenario vira xfail estrito ate a fatia M dona dele."""
    if os.name == "nt" and consumidor in PULO_NT_CONSUMIDOR:
        pytest.skip(PULO_NT_CONSUMIDOR[consumidor])
    cenarios = C.carregar_cenarios()
    assert consumidor in cenarios, f"consumidor {consumidor} sem cenario"
    cenarios[consumidor](str(tmp_path))


def test_ambiente_do_cenario_poe_estado_dentro_do_perfil(tmp_path):
    """W1 (secao 6.3, es_confinada._exige_no_perfil): no Windows a base de estado so e
    aceita dentro do perfil. O cenario precisa montar XDG_RUNTIME_DIR dentro do
    USERPROFILE da caixa; fora dele o backend recusa com 'modo' e o estado nao existe
    (falha vista no CI 47116615909, reminder_userprompt, Windows)."""
    import importlib.util
    caminho = os.path.join(os.path.dirname(os.path.abspath(__file__)), "es_consumidores_m1.py")
    spec = importlib.util.spec_from_file_location("es_consumidores_m1_ambiente", caminho)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    with mod._ambiente(str(tmp_path)) as run:
        perfil = os.path.realpath(os.environ["USERPROFILE"])
        run_real = os.path.realpath(run)
        assert os.path.commonpath([run_real, perfil]) == perfil, (
            f"estado fora do perfil: run={run_real} perfil={perfil}")
