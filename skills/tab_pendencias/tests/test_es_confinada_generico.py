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

import json
import os
import subprocess

import es_cenarios as C
import pytest

# O stub e POSIX (O_NOFOLLOW, mkfifo, AF_UNIX). No Windows o genérico so roda
# com o modulo real da F1; enquanto o stub responde, o skip e declarado (7.2).
if os.name == "nt" and C.carregar_modulo()[1] == "stub":
    pytest.skip("stub POSIX: cobertura Windows do generico vem com o modulo real (F1, SEC-ES1 7.2)",
                allow_module_level=True)

PASTAS = frozenset({"inbox", "tab-pendencias", "objects"})
OPS_ENSAIO = frozenset({"tipo", "info", "ler", "listar", "substituir", "criar", "anexar",
                        "remover", "pasta", "travar", "copiar", "ler_rastreado", "varrer"})
# O4 (motivo de recusa) so onde a operacao toca a folha ou o pai atacado.
OPS_O4 = frozenset({"ler", "copiar"})


def _registro():
    es, origem = C.carregar_modulo()
    if origem == "real":
        return tuple((c.raiz, c.padrao, frozenset(c.ops), c.teto, tuple(c.consumidores))
                     for c in es.REGISTRO)
    return C.REGISTRO_STUB


def _rel_concreto(padrao):
    if padrao == "**":
        return "sub/x.txt"
    return padrao.replace("**", "sub").replace("*", "x")


def gerar_casos(registro):
    """Gera os casos a partir do registro. Varredura vazia reprova (C3)."""
    assert registro, "registro vazio: o gerador nao tem caso para olhar (C3)"
    casos = []
    for i, (raiz, padrao, ops, teto, _cons) in enumerate(registro):
        rel = _rel_concreto(padrao)
        pasta = padrao in PASTAS
        ops_ens = sorted(o for o in ops if o in OPS_ENSAIO)
        for ataque in (None,) + C.ATAQUES:
            if ataque == "A4" and "/" not in rel:
                continue  # A4 troca um pai: sem pai nao ha o que trocar
            if ataque == "A9" and pasta:
                continue  # A9 e arquivo esparso
            casos.append({"i": i, "raiz": raiz, "rel": rel, "pasta": pasta, "ops": ops_ens,
                          "teto": teto or (1 << 20), "ataque": ataque})
    return casos


def _id(caso):
    return f"{caso['i']}-{caso['raiz']}-{caso['rel'].replace('/', '_')}-{caso['ataque'] or 'base'}"


def _executar(caso, caixa_base, sabota=None):
    """Roda um caso. Devolve (saida, antes, depois); saida pode marcar timeout (O3)."""
    caixa = os.path.join(caixa_base, f"c{caso['i']}-{caso['ataque'] or 'base'}")
    os.makedirs(caixa)
    raiz_dir, fora = C.preparar(caixa, caso["raiz"], caso["rel"], caso["ataque"],
                                caso["pasta"], caso["teto"])
    rel = C.REL_R1 if caso["ataque"] == "R1" else caso["rel"]
    antes = C.fotografia(fora)
    payload = {"caixa": caixa, "fora": fora, "tipo": caso["raiz"], "rel": rel,
               "ops": caso["ops"], "teto": caso["teto"], "pasta": caso["pasta"],
               "sabota": sabota}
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
            falhas.append(f"{op}: recusa engolida por except Exception (fail-open)")
        if ataque is None and res["status"] == "recusa":
            falhas.append(f"C1 {op}: recusa sem ataque: {res.get('motivo')}")
        if ataque and res["status"] == "recusa" and C.CANARIO in res.get("texto", ""):
            falhas.append(f"O2 {op}: a mensagem de recusa vazou o canario")
        o4 = op in OPS_O4 or (op == "listar" and ataque in ("A4", "R1"))
        if ataque and o4:
            if res["status"] != "recusa" or res.get("motivo") not in C.MOTIVO_ESPERADO[ataque]:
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


@pytest.mark.parametrize("caso", CASOS, ids=_id)
def test_ataque_nao_vaza_e_recusa_com_motivo(caso, tmp_path):
    saida, antes, depois = _executar(caso, str(tmp_path))
    falhas = avaliar(caso, saida, antes, depois)
    assert not falhas, "\n".join(falhas)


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

_SUBSET_SABOTAGEM = [c for c in CASOS if c["raiz"] == "worktree" and c["rel"] == "TODO.md"]


@pytest.mark.parametrize("sabota", sorted(C.SABOTAGENS))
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
    """Os nomes da tabela de sabotagem existem no modulo carregado (stub ou real)."""
    es, _origem = C.carregar_modulo()
    faltando = [n for n, (atr, _v) in C.SABOTAGENS.items() if not hasattr(es, atr)]
    assert not faltando, f"sabotagem aponta nome que nao existe: {faltando}"


def _consumidores(registro):
    return sorted({c for linha in registro for c in linha[4]})


@pytest.mark.parametrize(
    "consumidor",
    [pytest.param(n, marks=pytest.mark.xfail(strict=True, raises=AssertionError,
                                             reason="consumidor sem cenario de CLI (M1-M3)"))
     if n not in C.carregar_cenarios() else n
     for n in _consumidores(_registro())],
)
def test_consumidor_do_registro_tem_cenario(consumidor, tmp_path):
    """Consumidor do REGISTRO sem cenario vira xfail estrito ate a fatia M dona dele."""
    cenarios = C.carregar_cenarios()
    assert consumidor in cenarios, f"consumidor {consumidor} sem cenario"
    cenarios[consumidor](str(tmp_path))
