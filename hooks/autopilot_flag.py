"""Bandeira do autopiloto, versao 2 (contrato skills/autopilot/references/flag-v2.md, revisao 3).

Modulo unico, so stdlib, sem efeitos colaterais na importacao. Contem:
- validate(): secao 6 do contrato, funcao pura sobre bytes e Contexto (A0 pela plataforma);
- authorize(): secao 5.5, a tabela fechada de quinze formas; forma desconhecida = falso;
- leitura segura do arquivo (secao 3.3) e selecao do flag ativo (6.4);
- escritor (secoes 2.2, 2.4, 3.4, 5, 8, 11): o unico escritor da versao 2. Recebe o prompt
  cru do turno e prova a origem sozinho (11.2).

CLI somente leitura (nenhum outro comando existe):
    python hooks/autopilot_flag.py estado <cwd>

A saida e um objeto JSON em uma linha, com estas chaves, sempre presentes (sort_keys):
- status: NO_FLAG | NONE_VALID | ACTIVE | AMBIGUOUS | UNSUPPORTED_PLATFORM
- arquivo: nome do arquivo ativo dentro da pasta de bandeiras, ou null
- efetivo: {nivel, dormindo, escopos, irreversivel} do flag ativo, ou null
- candidatos: lista de {arquivo, reason} de cada candidato avaliado (reason = codigo de 6.3)
- project_root: raiz principal do repositorio atual, ou null
- slug: slug de 2.2 da raiz principal, ou null
Na stderr sai uma linha por candidato, so para diagnostico humano.
"""

from __future__ import annotations

import dataclasses
import errno
import hashlib
import json
import math
import os
import posixpath
import re
import secrets
import stat as stat_mod
import subprocess
import sys
import time
from dataclasses import dataclass
from typing import Any

POSIX = os.name == "posix"
PLATAFORMA_SUPORTADA = sys.platform in ("linux", "darwin")  # secao 16
VERSAO_FLAG = 2
PLUGIN_ID = "bigtech@petrinhu"
PLUGIN_NOME = "bigtech"
LIMITE_BYTES = 65536
LIMITE_EPOCH = 2**53
JANELA_YOLO = 28800
JANELA_SONO = 36000
FOLGA_FUTURO = 60
LIMITE_CONFIG = 1 << 20
TRAVA_PRAZO = 10.0
COMANDOS = ("/autopilot", "/bigtech:autopilot")
ESCOPOS = ("push", "merge", "tag", "clean")
CLASSES = (
    "force-push",
    "history-rewrite",
    "data-delete",
    "deploy-irreversible",
    "legal",
    "secret-key",
    "merge-main",
    "install",
)
NUNCA = ("spend", "dangerous")
TOKENS_ESCRITA = ("--on", "--sleep", "--wake", "--awake", "--yolo")
TOKENS_PEDIDO = TOKENS_ESCRITA + ("--off", "--status")
FERRAMENTAS_GUARDA = ("ScheduleWakeup", "CronCreate", "RemoteTrigger", "SendMessage")
TEXTO_GUARDA = "${CLAUDE_PLUGIN_ROOT}/hooks/autopilot_guarda.py"
CHAVES_SEMPRE = frozenset({
    "version", "project_root", "ligado_em_epoch", "ligado_em_legivel", "nivel",
    "dormindo", "escopos", "nunca", "ordem_verbatim", "origem", "escritor",
    "fila", "decisoes",
})
CHAVES_RESERVADAS = frozenset({"expira_epoch", "expira_legivel"})
CHAVES_YOLO = frozenset({
    "irreversivel", "yolo_ligado_em_epoch", "yolo_expira_epoch", "yolo_expira_legivel",
})
CHAVES_SONO = frozenset({"sleep_ligado_em_epoch", "sleep_expira_epoch", "sleep_expira_legivel"})
CHAVES_ORIGEM = frozenset({"comando", "prompt_id", "session_id", "prompt_sha256"})
CHAVES_ESCRITOR = frozenset({"plugin", "versao", "install_id"})
CHAVE_GIT = "git_common_dir"  # 4 (rev 8): so em repositorio, nunca null

# Caminho canonico (4.1): barra inicial, componentes nao vazios sem barra nem controle,
# nenhum componente "." ou "..". Controle = U+0000 a U+001F e U+007F.
RE_CANONICO = re.compile(r"(/[^/\x00-\x1f\x7f]+)+")
RE_TOKEN = re.compile(r"[A-Za-z0-9_.:-]{1,64}")
RE_SESSAO = re.compile(r"[A-Za-z0-9_-]{1,128}")
RE_HEX64 = re.compile(r"[0-9a-f]{64}")
RE_VERSAO = re.compile(r"[0-9A-Za-z][0-9A-Za-z.+-]{0,63}")
RE_SLUG_INVALIDO = re.compile(r"[^A-Za-z0-9_-]")

# Formas de conformidade (5.5): nome -> (escopos exigidos, classes exigidas).
FORMAS: dict[tuple[str, str | None], tuple[frozenset, frozenset]] = {
    ("push", "other"): (frozenset({"push"}), frozenset()),
    ("push", "default"): (frozenset({"push"}), frozenset()),
    ("merge", "other"): (frozenset({"merge"}), frozenset()),
    ("merge", "default"): (frozenset({"merge"}), frozenset({"merge-main"})),
    ("tag", None): (frozenset({"tag"}), frozenset()),
    ("tag-rewrite", None): (frozenset({"tag"}), frozenset({"history-rewrite"})),
    ("clean", None): (frozenset({"clean"}), frozenset()),
    ("force-push", "other"): (frozenset({"push"}), frozenset({"force-push"})),
    ("force-push", "default"): (frozenset({"push"}), frozenset({"force-push"})),
    ("history-rewrite", None): (frozenset(), frozenset({"history-rewrite"})),
    ("data-delete", None): (frozenset(), frozenset({"data-delete"})),
    ("deploy-irreversible", None): (frozenset(), frozenset({"deploy-irreversible"})),
    ("legal", None): (frozenset(), frozenset({"legal"})),
    ("secret-key", None): (frozenset(), frozenset({"secret-key"})),
    ("install", None): (frozenset(), frozenset({"install"})),
}
OP_COM_ALVO = frozenset({"push", "merge", "force-push"})


class _Falha(Exception):
    """Falha de uma etapa do contrato: carrega o codigo de motivo da secao 6.3."""

    def __init__(self, codigo: str, detalhe: str = "") -> None:
        super().__init__(codigo)
        self.codigo = codigo
        self.detalhe = detalhe


def _exige(condicao: bool, codigo: str) -> None:
    if not condicao:
        raise _Falha(codigo)


@dataclass(frozen=True)
class Efetivo:
    nivel: str
    dormindo: bool
    escopos: frozenset
    irreversivel: frozenset


@dataclass(frozen=True)
class Veredito:
    valid: bool
    reason: str
    effective: Efetivo | None
    detalhe: str = dataclasses.field(default="", compare=False)
    raiz: str | None = dataclasses.field(default=None, compare=False)


@dataclass(frozen=True)
class Diretorio:
    eh_dir: bool
    eh_link: bool
    uid: int | None
    modo: int


@dataclass(frozen=True)
class Arquivo:
    nome: str
    regular: bool
    link: bool
    uid: int | None
    modo: int
    legivel: bool
    nlink: int = 1


@dataclass(frozen=True)
class Contexto:
    """Fatos do ambiente de uma avaliacao. Mesmo formato do `context` do fixture."""

    agora: int
    uid_leitor: int | None
    diretorio: Diretorio
    arquivo: Arquivo
    git_common_dir: str | None
    configuracoes: Any
    posix: bool = POSIX
    platform: str = sys.platform
    git: str = "unknown"  # repo | none | unknown (2.2); o padrao falha fechado
    cwd: str | None = None
    home: str | None = None
    config_dir: str | None = None


# ---------------------------------------------------------------------------
# Decodificacao estrita (etapa B) e predicados de tipo e valor (etapa E)
# ---------------------------------------------------------------------------


def _sem_repetidos(pares: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for chave, valor in pares:
        if chave in obj:
            raise ValueError(f"membro repetido: {chave}")
        obj[chave] = valor
    return obj


def _constante_proibida(nome: str) -> Any:
    raise ValueError(f"constante JSON proibida: {nome}")


def _sem_substitutos(valor: Any) -> None:
    """B2: nenhum texto (chave ou valor, em qualquer profundidade) tem substituto isolado."""
    if isinstance(valor, str):
        _exige(not any(0xD800 <= ord(c) <= 0xDFFF for c in valor), "MALFORMED")
    elif isinstance(valor, dict):
        for chave, item in valor.items():
            _sem_substitutos(chave)
            _sem_substitutos(item)
    elif isinstance(valor, list):
        for item in valor:
            _sem_substitutos(item)


def _decodifica(data: bytes) -> dict[str, Any]:
    _exige(data[:3] != b"\xef\xbb\xbf", "MALFORMED")
    try:
        texto = data.decode("utf-8")
        obj = json.loads(texto, object_pairs_hook=_sem_repetidos, parse_constant=_constante_proibida)
        _sem_substitutos(obj)  # recursao Python: profundidade excessiva estoura aqui (B, MALFORMED)
    except (ValueError, RecursionError) as erro:
        raise _Falha("MALFORMED", type(erro).__name__) from erro
    _exige(isinstance(obj, dict), "MALFORMED")
    return obj


def _inteiro_epoch(valor: Any) -> None:
    _exige(type(valor) is int, "BAD_TYPE")
    _exige(0 < valor < LIMITE_EPOCH, "BAD_VALUE")


def _texto_legivel(valor: Any) -> None:
    _exige(isinstance(valor, str), "BAD_TYPE")
    _exige(1 <= len(valor) <= 64, "BAD_VALUE")


def _caminho_canonico_ok(valor: str) -> bool:
    if RE_CANONICO.fullmatch(valor) is None:
        return False
    return all(parte not in (".", "..") for parte in valor.split("/")[1:])


def _caminho_canonico(valor: Any) -> None:
    _exige(isinstance(valor, str), "BAD_TYPE")
    _exige(_caminho_canonico_ok(valor), "BAD_VALUE")


def _lista_de_textos(valor: Any) -> None:
    _exige(isinstance(valor, list), "BAD_TYPE")
    _exige(all(isinstance(item, str) for item in valor), "BAD_TYPE")


def _conjunto(valor: Any, universo: tuple[str, ...], codigo_desconhecido: str) -> frozenset:
    _lista_de_textos(valor)
    _exige(len(valor) > 0, "BAD_VALUE")
    for item in valor:
        _exige(item in universo, codigo_desconhecido)
    _exige(len(set(valor)) == len(valor), "BAD_VALUE")
    return frozenset(valor)


def _token(valor: Any, rx: re.Pattern[str]) -> None:
    _exige(isinstance(valor, str), "BAD_TYPE")
    _exige(rx.fullmatch(valor) is not None, "BAD_VALUE")


def _objeto_exato(valor: Any, chaves: frozenset) -> dict[str, Any]:
    _exige(isinstance(valor, dict), "BAD_TYPE")
    for chave in chaves:
        _exige(chave in valor, "MISSING_FIELD")
    for chave in valor:
        _exige(chave in chaves, "UNKNOWN_FIELD")
    return valor


def _ordem_de_escrita_ok(ordem: str) -> None:
    """E17: gramatica de 11.2 sem a linha final, so tokens que escrevem, sem repeticao."""
    _exige(all(0x20 <= ord(c) <= 0x7E for c in ordem), "BAD_VALUE")
    partes = ordem.split(" ")
    _exige(partes[0] in COMANDOS, "BAD_VALUE")
    tokens = partes[1:]
    _exige(len(tokens) > 0, "BAD_VALUE")
    for token in tokens:
        _exige(token in TOKENS_ESCRITA, "BAD_VALUE")
    normais = ["--wake" if t == "--awake" else t for t in tokens]
    _exige(len(set(normais)) == len(normais), "BAD_VALUE")
    _exige(not ("--sleep" in normais and "--wake" in normais), "BAD_VALUE")
    _exige(not ("--sleep" in normais and "--yolo" in normais), "BAD_VALUE")


# ---------------------------------------------------------------------------
# Validacao (secao 6): funcao pura. Nenhuma E/S, nenhum relogio, nenhum git.
# ---------------------------------------------------------------------------


def _etapa_a(data: bytes | None, ctx: Contexto) -> None:
    d, f = ctx.diretorio, ctx.arquivo
    _exige(ctx.platform in ("linux", "darwin"), "UNSUPPORTED_PLATFORM")
    _exige(d.eh_dir and not d.eh_link, "DIR_UNSAFE")
    if ctx.posix:
        _exige(d.uid == ctx.uid_leitor and d.modo == 0o700, "DIR_UNSAFE")
    _exige(not f.link, "SYMLINK")
    _exige(f.regular and f.nlink == 1, "NOT_REGULAR_FILE")
    if ctx.posix:
        _exige(f.uid == ctx.uid_leitor, "WRONG_OWNER")
        _exige(f.modo == 0o600, "WRONG_MODE")
    _exige(data is None or len(data) <= LIMITE_BYTES, "TOO_LARGE")
    _exige(data is not None and f.legivel, "UNREADABLE")


def _etapa_e_base(obj: dict[str, Any]) -> dict[str, Any]:
    _caminho_canonico(obj["project_root"])
    _inteiro_epoch(obj["ligado_em_epoch"])
    _texto_legivel(obj["ligado_em_legivel"])
    for chave in CHAVES_RESERVADAS:
        if chave in obj:
            _exige(obj[chave] is None, "BAD_VALUE")
    nivel = obj["nivel"]
    _exige(isinstance(nivel, str), "BAD_TYPE")
    _exige(nivel in ("on", "yolo"), "BAD_VALUE")
    dormindo = obj["dormindo"]
    _exige(type(dormindo) is bool, "BAD_TYPE")
    _exige(not (nivel == "yolo" and dormindo), "SLEEP_WITH_YOLO")
    obj["_escopos"] = _conjunto(obj["escopos"], ESCOPOS, "SCOPE_UNKNOWN")
    _lista_de_textos(obj["nunca"])
    _exige(len(obj["nunca"]) == 2 and set(obj["nunca"]) == set(NUNCA), "BAD_VALUE")
    presentes_yolo = [c for c in CHAVES_YOLO if c in obj]
    if nivel == "on":
        _exige(not presentes_yolo, "IRREVERSIBLE_WITHOUT_YOLO")
    else:
        for chave in CHAVES_YOLO:
            _exige(chave in obj, "MISSING_FIELD")
    return {"nivel": nivel, "dormindo": dormindo}


def _etapa_e_janelas(obj: dict[str, Any], nivel: str, dormindo: bool) -> None:
    if nivel == "yolo":
        obj["_irrev"] = _conjunto(obj["irreversivel"], CLASSES, "IRREVERSIBLE_UNKNOWN")
        _inteiro_epoch(obj["yolo_ligado_em_epoch"])
        _inteiro_epoch(obj["yolo_expira_epoch"])
        _texto_legivel(obj["yolo_expira_legivel"])
    if not dormindo:
        _exige(not any(c in obj for c in CHAVES_SONO), "SLEEP_FIELDS_WITHOUT_SLEEP")
    else:
        for chave in CHAVES_SONO:
            _exige(chave in obj, "MISSING_FIELD")
        _inteiro_epoch(obj["sleep_ligado_em_epoch"])
        _inteiro_epoch(obj["sleep_expira_epoch"])
        _texto_legivel(obj["sleep_expira_legivel"])


def _etapa_e_git(obj: dict[str, Any]) -> None:
    """E23 (rev 8): git_common_dir, quando presente, e texto canonico igual a <project_root>/.git.
    Ausente fora de git. null e numero sao BAD_TYPE; outro caminho ou forma com barra final, BAD_VALUE."""
    if CHAVE_GIT not in obj:
        return
    valor = obj[CHAVE_GIT]
    _exige(isinstance(valor, str), "BAD_TYPE")
    _exige(_caminho_canonico_ok(valor) and valor == obj["project_root"] + "/.git", "BAD_VALUE")


def _etapa_e_proveniencia(obj: dict[str, Any]) -> None:
    ordem = obj["ordem_verbatim"]
    _exige(isinstance(ordem, str), "BAD_TYPE")
    _ordem_de_escrita_ok(ordem)  # E17
    origem = _objeto_exato(obj["origem"], CHAVES_ORIGEM)  # E18
    comando = origem["comando"]
    _exige(isinstance(comando, str), "BAD_TYPE")
    _exige(comando in COMANDOS, "BAD_VALUE")
    _token(origem["prompt_id"], RE_SESSAO)
    _token(origem["session_id"], RE_SESSAO)
    _token(origem["prompt_sha256"], RE_HEX64)
    _exige(ordem.split(" ")[0] == comando, "BAD_VALUE")
    escritor = _objeto_exato(obj["escritor"], CHAVES_ESCRITOR)  # E19
    _exige(isinstance(escritor["plugin"], str), "BAD_TYPE")
    _exige(escritor["plugin"] == PLUGIN_NOME, "BAD_VALUE")
    _token(escritor["versao"], RE_VERSAO)
    _token(escritor["install_id"], RE_HEX64)
    fila = obj["fila"]  # E20
    _exige(isinstance(fila, str), "BAD_TYPE")
    _exige(_caminho_canonico_ok(fila) and fila.endswith("/bigtech-eficacia/fila.md"), "BAD_VALUE")
    decisoes = obj["decisoes"]  # E21
    _caminho_canonico(decisoes)
    raiz = obj["project_root"]
    _exige(decisoes.startswith(raiz + "/") and decisoes.endswith(".md"), "BAD_VALUE")


def _plugin_ativo(configuracoes: Any) -> bool:
    if not isinstance(configuracoes, dict):
        return False
    ativos = configuracoes.get("enabledPlugins")
    return isinstance(ativos, dict) and ativos.get(PLUGIN_ID) is True


def _valida(data: bytes | None, ctx: Contexto, *, verificar_plugin: bool) -> Veredito:
    _etapa_a(data, ctx)
    assert data is not None  # garantido pela etapa A
    obj = _decodifica(data)
    _exige("version" in obj, "MISSING_FIELD")
    versao = obj["version"]
    _exige(type(versao) is int and versao == VERSAO_FLAG, "UNSUPPORTED_VERSION")
    for chave in CHAVES_SEMPRE:
        _exige(chave in obj, "MISSING_FIELD")
    permitidas = CHAVES_SEMPRE | CHAVES_RESERVADAS | CHAVES_YOLO | CHAVES_SONO | {"version", CHAVE_GIT}
    for chave in obj:
        _exige(chave in permitidas, "UNKNOWN_FIELD")
    base = _etapa_e_base(obj)
    nivel, dormindo = base["nivel"], base["dormindo"]
    _etapa_e_janelas(obj, nivel, dormindo)
    _etapa_e_proveniencia(obj)
    # E22: o nome do arquivo tem de ser o slug da raiz declarada (2.2, 6.3).
    _exige(ctx.arquivo.nome == slug_do_projeto(obj["project_root"]) + ".json", "SLUG_MISMATCH")
    _etapa_e_git(obj)  # E23 (rev 8)

    # Etapa F: janelas e ativacao no futuro.
    _exige(obj["ligado_em_epoch"] <= ctx.agora + FOLGA_FUTURO, "FUTURE_DATED")  # F0
    if nivel == "yolo":
        _exige(obj["yolo_expira_epoch"] - obj["yolo_ligado_em_epoch"] == JANELA_YOLO, "WINDOW_INVALID")
        _exige(obj["yolo_ligado_em_epoch"] <= ctx.agora + FOLGA_FUTURO, "FUTURE_DATED")
    if dormindo:
        _exige(obj["sleep_expira_epoch"] - obj["sleep_ligado_em_epoch"] == JANELA_SONO, "WINDOW_INVALID")
        _exige(obj["sleep_ligado_em_epoch"] <= ctx.agora + FOLGA_FUTURO, "FUTURE_DATED")

    # Etapa G: plugin habilitado (pula apenas no caminho do escritor, W12).
    if verificar_plugin:
        _exige(_plugin_ativo(ctx.configuracoes), "PLUGIN_DISABLED")

    _etapa_h(obj, ctx)

    # Etapa I: resultado. Degradacao calculada, nunca escrita.
    razao = "OK"
    efetivo_nivel = nivel
    efetivo_dormindo = dormindo
    efetivo_irrev = obj.get("_irrev", frozenset()) if nivel == "yolo" else frozenset()
    if nivel == "yolo" and ctx.agora >= obj["yolo_expira_epoch"]:
        razao = "OK_YOLO_DEGRADED"
        efetivo_nivel = "on"
        efetivo_irrev = frozenset()
    if dormindo and ctx.agora >= obj["sleep_expira_epoch"]:
        razao = "OK_SLEEP_DEGRADED"
        efetivo_dormindo = False
    efetivo_escopos = obj["_escopos"]
    # I4 e I5 (5.6, rev 8): fora de git, ou em repositorio sem git_common_dir igual ao da sessao,
    # sem escopos nem classes de git. Sem a chave o flag foi escrito fora de git (2.2).
    if ctx.git == "none" or (ctx.git == "repo" and obj.get(CHAVE_GIT) != ctx.git_common_dir):
        efetivo_escopos = efetivo_escopos - {"push", "merge", "tag"}
        efetivo_irrev = efetivo_irrev - {"force-push", "history-rewrite", "merge-main"}
    efetivo = Efetivo(efetivo_nivel, efetivo_dormindo, efetivo_escopos, efetivo_irrev)
    return Veredito(True, razao, efetivo, raiz=obj["project_root"])


def _etapa_h(obj: dict[str, Any], ctx: Contexto) -> None:
    """Etapa H (6.2): H0 estado desconhecido, H1 e H2 em git, H3 e H4 fora de git."""
    if ctx.git == "unknown":
        raise _Falha("PROJECT_UNRESOLVED")  # H0: sem busca por ancestral
    if ctx.git == "repo":
        comum = ctx.git_common_dir
        _exige(comum is not None and _caminho_canonico_ok(comum)
               and posixpath.basename(comum) == ".git", "PROJECT_UNRESOLVED")  # H1
        _exige(posixpath.dirname(comum) == obj["project_root"], "PROJECT_MISMATCH")  # H2
        return
    _exige(ctx.git == "none", "PROJECT_UNRESOLVED")
    _exige(all(isinstance(x, str) and _caminho_canonico_ok(x)
               for x in (ctx.cwd, ctx.home, ctx.config_dir)), "PROJECT_UNRESOLVED")  # H3
    _exige(obj["project_root"] in raizes_cobrindo(ctx.cwd, ctx.home, ctx.config_dir, ctx.platform),
           "PROJECT_MISMATCH")  # H4


def _dentro(caminho: str, pai: str) -> bool:
    """Comparacao por componentes inteiros: /work/notes-evil nao esta dentro de /work/notes."""
    return caminho == pai or caminho.startswith(pai.rstrip("/") + "/")


DIRETORIOS_PROIBIDOS = (
    "/etc", "/usr", "/var", "/boot", "/bin", "/sbin", "/lib", "/lib32", "/lib64",
    "/proc", "/sys", "/dev", "/run", "/tmp", "/opt", "/srv", "/mnt", "/media",
)


def _proibidos(platform: str) -> tuple[str, ...]:
    """2.2: formas canonicas. Em macOS /etc, /var e /tmp estao sob /private."""
    if platform == "darwin":
        return tuple(("/private" + d) if d in ("/etc", "/var", "/tmp") else d
                     for d in DIRETORIOS_PROIBIDOS)
    return DIRETORIOS_PROIBIDOS


def raiz_nao_git_permitida(caminho: str, home: str | None, cfg: str | None, platform: str) -> bool:
    """2.2: raiz fora de git permitida. Negada: /, HOME e ancestrais, o diretorio de config e
    o que esta dentro dele, e diretorios proibidos, salvo quando estao dentro de HOME."""
    if caminho == "/" or home is None or not _caminho_canonico_ok(caminho):
        return False
    if caminho == home or _dentro(home, caminho):
        return False
    if cfg is not None and _dentro(caminho, cfg):
        return False
    if _dentro(caminho, home):
        return True  # excecao de HOME: diretorios proibidos abaixo de HOME sao usaveis
    return not any(_dentro(caminho, d) for d in _proibidos(platform))


def raizes_cobrindo(cwd: str | None, home: str | None, cfg: str | None, platform: str) -> list[str]:
    """2.2: raizes permitidas que cobrem o cwd, a mais proxima primeiro."""
    if cwd is None:
        return []
    raizes: list[str] = []
    atual = cwd
    while True:
        if raiz_nao_git_permitida(atual, home, cfg, platform):
            raizes.append(atual)
        pai = posixpath.dirname(atual)
        if pai == atual:
            return raizes
        atual = pai


def validate(data: bytes | None, ctx: Contexto) -> Veredito:
    """Secao 6: valida os bytes do flag. Funcao pura; falha fecha (fail-closed)."""
    return _validate_com_etapas(data, ctx, verificar_plugin=True)


def _validate_com_etapas(data: bytes | None, ctx: Contexto, *, verificar_plugin: bool) -> Veredito:
    try:
        return _valida(data, ctx, verificar_plugin=verificar_plugin)
    except _Falha as falha:
        return Veredito(False, falha.codigo, None, falha.detalhe)
    except Exception as erro:  # contrato 6.2: excecao inesperada vira INTERNAL_ERROR
        return Veredito(False, "INTERNAL_ERROR", None, type(erro).__name__)


# ---------------------------------------------------------------------------
# Regra de combinacao (secao 5.5)
# ---------------------------------------------------------------------------


def op_key(operacao: Any) -> tuple[str, str | None] | None:
    """Chave da forma de conformidade (5.5), ou None se a forma nao esta na tabela de quinze."""
    if not isinstance(operacao, dict):
        return None
    nome = operacao.get("op")
    if not isinstance(nome, str):
        return None
    if nome in OP_COM_ALVO:
        if set(operacao) != {"op", "target"} or operacao["target"] not in ("default", "other"):
            return None
        chave = (nome, operacao["target"])
    else:
        if set(operacao) != {"op"}:
            return None
        chave = (nome, None)
    return chave if chave in FORMAS else None


def authorize(verdict: Veredito, operation: Any) -> bool:
    """Secao 5.5, condicoes 1, 3 e 4. Forma desconhecida ou invalida e falso; nunca levanta."""
    chave = op_key(operation)
    if chave is None or not verdict.valid or verdict.effective is None:
        return False
    if chave[0] in ("legal", "secret-key"):  # 5.2 (rev 8): decisao do lider, nunca pelo flag
        return False
    escopos, classes = FORMAS[chave]
    efetivo = verdict.effective
    return escopos <= efetivo.escopos and classes <= efetivo.irreversivel


def pode_autorizar(verdict: Veredito, operation: Any) -> bool:
    """Gate de producao: igual a authorize, que ja nega em vez de levantar."""
    return authorize(verdict, operation)


# ---------------------------------------------------------------------------
# Raiz do projeto e slug (secao 2.2)
# ---------------------------------------------------------------------------


def _existe_entrada_git(cwd: str) -> bool:
    """2.2, passo 3: ha uma entrada `.git` (de qualquer tipo) no cwd ou em ancestral?
    Qualquer erro que nao seja ENOENT conta como existente (falha fechada)."""
    atual = cwd
    while True:
        try:
            os.lstat(os.path.join(atual, ".git"))
            return True
        except FileNotFoundError:
            pass
        except OSError:
            return True
        pai = posixpath.dirname(atual)
        if pai == atual:
            return False
        atual = pai


TIMEOUT_GIT_PADRAO = 5.0  # 2.2, passo 1: teto da sonda git
TIMEOUT_GIT_PISO = 0.5  # o orcamento do chamador nao desce abaixo disto quando a sonda roda


def _prazo_git(timeout_git: Any) -> float | None:
    """Prazo da sonda: min(5, pedido), com piso de 0,5 s. None = nao sondar (mesmo veredito de um
    git que estourou o prazo, `unknown`). Sem argumento, o prazo e 5 s. Bool, texto, NaN e valor
    <= 0 nao sao prazo."""
    if timeout_git is None:
        return TIMEOUT_GIT_PADRAO
    if isinstance(timeout_git, bool) or not isinstance(timeout_git, (int, float)):
        return None
    if isinstance(timeout_git, float) and math.isnan(timeout_git):
        return None
    if timeout_git <= 0:
        return None
    if timeout_git >= TIMEOUT_GIT_PADRAO:
        return TIMEOUT_GIT_PADRAO
    return max(TIMEOUT_GIT_PISO, float(timeout_git))


def sonda_git(cwd: str, timeout_git: float | None = None) -> tuple[str, str | None]:
    """Estado git da sessao (2.2): ("repo", C), ("none", None) ou ("unknown", None).

    A saida e lida como bytes: so a primeira quebra de linha separa o caminho (um nome de
    pasta com LF nao pode forjar outra raiz), e ele tem de ser UTF-8 estrito.
    `timeout_git` (opcional) limita o prazo: min(5, pedido), piso de 0,5 s; valor sem prazo valido
    nao roda a sonda e devolve `unknown`, o mesmo veredito do estouro de prazo.
    """
    prazo = _prazo_git(timeout_git)
    if prazo is None:
        return ("unknown", None)
    ambiente = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    try:
        proc = subprocess.run(
            ["git", "-C", cwd, "rev-parse", "--path-format=absolute", "--git-common-dir"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env=ambiente,
            timeout=prazo,
            check=False,
        )
    except FileNotFoundError:
        # git ausente (ou cwd inexistente): so e `none` sem nenhuma entrada .git
        return ("unknown", None) if _existe_entrada_git(cwd) else ("none", None)
    except (OSError, subprocess.SubprocessError):
        return ("unknown", None)  # inclui timeout
    if proc.returncode != 0:
        return ("unknown", None) if _existe_entrada_git(cwd) else ("none", None)
    indice = proc.stdout.find(b"\n")
    if indice <= 0:
        return ("unknown", None)
    try:
        caminho = proc.stdout[:indice].decode("utf-8")
    except UnicodeError:
        return ("unknown", None)
    return ("repo", os.path.realpath(caminho))


def git_common_dir(cwd: str) -> str | None:
    """Compatibilidade: o diretorio git comum canonico quando o estado e `repo`, senao None."""
    estado, comum = sonda_git(cwd)
    if estado != "repo" or comum is None or not _caminho_canonico_ok(comum):
        return None
    return comum


@dataclass(frozen=True)
class Sessao:
    """Fatos da sessao que o leitor e o escritor usam (2.2). Caminhos ja canonicos ou None."""

    git: str
    comum: str | None
    cwd: str | None
    home: str | None
    config_dir: str | None


def _home(home: str | None) -> str | None:
    if home is not None:
        return home
    valor = os.path.expanduser("~")
    return None if valor == "~" else valor


def _canonico(valor: str | None) -> str | None:
    return None if not valor else os.path.realpath(valor)


def _sessao(cwd: str, *, config_dir: str, home: str | None,
            timeout_git: float | None = None) -> Sessao:
    cwd_real = _canonico(cwd)
    if timeout_git is None:  # chamada identica a de antes sem o argumento
        estado, comum = sonda_git(cwd_real or cwd)
    else:
        estado, comum = sonda_git(cwd_real or cwd, timeout_git)
    return Sessao(estado, comum, cwd_real, _canonico(home), _canonico(config_dir))


def raiz_principal(comum: str | None) -> str | None:
    """Passo 4 de 2.2: so existe raiz principal quando o ultimo componente e .git."""
    if comum is None or posixpath.basename(comum) != ".git":
        return None
    return posixpath.dirname(comum)


def project_root_de(cwd: str) -> str | None:
    return raiz_principal(git_common_dir(cwd))


def slug_do_projeto(project_root: str) -> str:
    """Slug de 2.2: nome, sanitizado, mais 8 hex do sha256 da raiz principal."""
    nome = posixpath.basename(project_root)
    base = RE_SLUG_INVALIDO.sub("-", nome).lstrip("-")[:48] or "proj"
    digest = hashlib.sha256(project_root.encode("utf-8")).hexdigest()[:8]
    slug = f"{base}-{digest}"
    if slug.startswith("oneshot-clean-"):
        slug = "p-" + slug
    return slug


def diretorio_config() -> str:
    return os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")


def config_resolvida(config_dir: str | None = None) -> str | None:
    """6.1 passos 1 e 2 (rev 8): CLAUDE_CONFIG_DIR, quando definido e nao vazio, e checado como
    escrito com 4.1 antes de qualquer resolucao; depois realpath. None = nao canonico (DIR_UNSAFE)."""
    bruto = config_dir or os.environ.get("CLAUDE_CONFIG_DIR")
    if bruto:
        return os.path.realpath(bruto) if _caminho_canonico_ok(bruto) else None
    return os.path.realpath(os.path.join(os.path.expanduser("~"), ".claude"))


def diretorio_bandeiras(config_dir: str | None = None) -> str:
    return os.path.join(config_dir or diretorio_config(), "autonomo")


def diretorio_estado(state_home: str | None = None) -> str | None:
    """Estado de maquina (2.4). XDG_STATE_HOME relativo e recusado: None, nunca cai no padrao."""
    if state_home is not None:
        return state_home if os.path.isabs(state_home) else None
    xdg = os.environ.get("XDG_STATE_HOME")
    if xdg:
        return xdg if os.path.isabs(xdg) else None
    return os.path.join(os.path.expanduser("~"), ".local", "state")


def caminho_fila(state_home: str | None = None) -> str | None:
    """Fila de maquina (2.4): uma so para a maquina, nunca por projeto."""
    estado = diretorio_estado(state_home)
    if estado is None:
        return None
    return os.path.join(estado, "bigtech-eficacia", "fila.md")


def ler_configuracoes(config_dir: str) -> Any:
    caminho = os.path.join(config_dir, "settings.json")
    try:
        with open(caminho, "rb") as arq:
            bruto = arq.read(LIMITE_CONFIG + 1)
        if len(bruto) > LIMITE_CONFIG:
            return None
        # C: chave repetida em qualquer profundidade torna o arquivo ilegivel (6.1, contexto settings = null)
        return json.loads(bruto.decode("utf-8"), object_pairs_hook=_sem_repetidos)
    except (OSError, ValueError):
        return None


# ---------------------------------------------------------------------------
# Leitura segura (3.1 a 3.3) e selecao (6.4)
# ---------------------------------------------------------------------------


def _uid(st: os.stat_result) -> int | None:
    return st.st_uid if POSIX else None


def _facts_diretorio(pasta: str) -> Diretorio:
    st = os.lstat(pasta)
    return Diretorio(
        eh_dir=stat_mod.S_ISDIR(st.st_mode),
        eh_link=stat_mod.S_ISLNK(st.st_mode),
        uid=_uid(st),
        modo=stat_mod.S_IMODE(st.st_mode),
    )


def _le_limitado(fd: int) -> bytes | None:
    partes: list[bytes] = []
    total = 0
    try:
        while total <= LIMITE_BYTES:
            bloco = os.read(fd, LIMITE_BYTES + 1 - total)
            if not bloco:
                break
            partes.append(bloco)
            total += len(bloco)
    except OSError:
        return None
    return b"".join(partes)


def _coleta(pasta: str, nome: str) -> tuple[bool, Arquivo | None, bytes | None]:
    """Fatos do arquivo (3.3). Devolve (existe, fatos, bytes). Erro inesperado levanta OSError."""
    caminho = os.path.join(pasta, nome)
    try:
        lst = os.lstat(caminho)
    except FileNotFoundError:
        return False, None, None
    if stat_mod.S_ISLNK(lst.st_mode):
        fatos = Arquivo(nome, stat_mod.S_ISREG(lst.st_mode), True, _uid(lst),
                        stat_mod.S_IMODE(lst.st_mode), True, lst.st_nlink)
        return True, fatos, None
    if not stat_mod.S_ISREG(lst.st_mode) or lst.st_nlink != 1:
        # 3.3 passo 1: nao regular ou com ligacao extra nao e aberto (FIFO, dispositivo).
        fatos = Arquivo(nome, stat_mod.S_ISREG(lst.st_mode), False, _uid(lst),
                        stat_mod.S_IMODE(lst.st_mode), False, lst.st_nlink)
        return True, fatos, None
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) \
        | getattr(os, "O_CLOEXEC", 0)
    try:
        fd = os.open(caminho, flags)
    except OSError as erro:
        ligacao = erro.errno == errno.ELOOP
        fatos = Arquivo(nome, stat_mod.S_ISREG(lst.st_mode), ligacao, _uid(lst),
                        stat_mod.S_IMODE(lst.st_mode), False, lst.st_nlink)
        return True, fatos, None
    try:
        fst = os.fstat(fd)
        trocado = (fst.st_dev, fst.st_ino) != (lst.st_dev, lst.st_ino)
        dados = None if trocado else _le_limitado(fd)
        fatos = Arquivo(nome, stat_mod.S_ISREG(fst.st_mode), False, _uid(fst),
                        stat_mod.S_IMODE(fst.st_mode), dados is not None, fst.st_nlink)
    finally:
        os.close(fd)
    return True, fatos, dados


@dataclass(frozen=True)
class Selecao:
    status: str  # NO_FLAG | NONE_VALID | ACTIVE | AMBIGUOUS | UNSUPPORTED_PLATFORM
    candidatos: tuple[tuple[str, str], ...]
    ativo: Veredito | None
    nome_ativo: str | None
    efetivo: Efetivo | None


def _uid_leitor() -> int | None:
    geteuid = getattr(os, "geteuid", None)
    return geteuid() if geteuid is not None else None


def avaliar_projeto(cwd: str, *, config_dir: str | None = None, agora: int | None = None,
                    home: str | None = None, verificar_plugin: bool = True,
                    timeout_git: float | None = None) -> Selecao:
    """Secao 6.4 com E/S: le e valida cada candidato da pasta. Nunca escreve."""
    if not PLATAFORMA_SUPORTADA:
        return Selecao("UNSUPPORTED_PLATFORM", (), None, None, None)
    cfg = config_resolvida(config_dir)
    if cfg is None:  # 6.4 passo 0 (rev 8): diretorio de config nao canonico, sem varredura
        return Selecao("DIR_UNSAFE", (), None, None, None)
    return _selecionar(_sessao(cwd, config_dir=cfg, home=_home(home), timeout_git=timeout_git),
                       cfg, agora, verificar_plugin)


def _selecionar(sessao: Sessao, cfg: str, agora: int | None, verificar_plugin: bool) -> Selecao:
    """6.4 sobre uma sessao ja medida. verificar_plugin=False so no caminho do escritor (W12)."""
    pasta = diretorio_bandeiras(cfg)
    relogio = int(time.time()) if agora is None else agora
    try:
        _facts_diretorio(pasta)
    except FileNotFoundError:
        return Selecao("NO_FLAG", (), None, None, None)
    except OSError:
        return Selecao("NONE_VALID", (("<pasta>", "DIR_UNSAFE"),), None, None, None)
    try:
        nomes = sorted(entrada.name for entrada in os.scandir(pasta))
    except OSError:
        return Selecao("NONE_VALID", (("<pasta>", "UNREADABLE"),), None, None, None)
    candidatos = [n for n in nomes if n.endswith(".json") and not n.startswith(".")
                  and not n.startswith("oneshot-clean-")]
    if not candidatos:
        return Selecao("NO_FLAG", (), None, None, None)

    settings = ler_configuracoes(cfg)
    uid = _uid_leitor()
    registros: list[tuple[str, Veredito]] = []
    for nome in candidatos:
        try:
            existe, arq, dados = _coleta(pasta, nome)
            diretorio = _facts_diretorio(pasta)
        except OSError:
            registros.append((nome, Veredito(False, "UNREADABLE", None)))
            continue
        if not existe or arq is None:
            registros.append((nome, Veredito(False, "UNREADABLE", None)))
            continue
        ctx = Contexto(relogio, uid, diretorio, arq, sessao.comum, settings, git=sessao.git,
                       cwd=sessao.cwd, home=sessao.home, config_dir=sessao.config_dir)
        registros.append((nome, _validate_com_etapas(dados, ctx, verificar_plugin=verificar_plugin)))

    validos = [(n, v) for n, v in registros if v.valid]
    candidatos_out = tuple((n, v.reason) for n, v in registros)
    if not validos:
        return Selecao("NONE_VALID", candidatos_out, None, None, None)
    if len({v.raiz for _, v in validos}) < len(validos):  # 6.4 passo 6: mesma raiz, inativo
        return Selecao("AMBIGUOUS", candidatos_out, None, None, None)
    if sessao.git == "none":  # 6.4 passo 4: a valida de raiz mais proxima do cwd vence
        cobertura = raizes_cobrindo(sessao.cwd, sessao.home, sessao.config_dir, sys.platform)
        validos.sort(key=lambda nv: cobertura.index(nv[1].raiz))
    elif len(validos) > 1:  # 6.4 passo 3 e 6: dentro de git, mais de uma valida e ambigua
        return Selecao("AMBIGUOUS", candidatos_out, None, None, None)
    nome, veredito = validos[0]
    return Selecao("ACTIVE", candidatos_out, veredito, nome, veredito.effective)


# ---------------------------------------------------------------------------
# Escritor: prova de origem (11.2), estado (8), planejamento e escrita atomica (3.4)
# ---------------------------------------------------------------------------


class _Recusa(Exception):
    def __init__(self, codigo: str, caminhos: tuple[str, ...] = ()) -> None:
        super().__init__(codigo)
        self.codigo = codigo
        self.caminhos = caminhos  # so DECISOES_AMBIGUO: os logs que empatam (2.4, regra 6)


@dataclass(frozen=True)
class Ordem:
    """Ordem interpretada do prompt. --yolo sempre abre as oito classes (5.2)."""

    on: bool = False
    wake: bool = False  # --wake e --awake
    sleep: bool = False
    yolo: bool = False
    off: bool = False


@dataclass(frozen=True)
class Origem:
    """Prova de origem (11.2), registrada no flag. Montada pelo escritor a partir do prompt."""

    comando: str
    prompt_id: str
    session_id: str
    prompt_sha256: str

    def como_dict(self) -> dict[str, str]:
        return {
            "comando": self.comando,
            "prompt_id": self.prompt_id,
            "session_id": self.session_id,
            "prompt_sha256": self.prompt_sha256,
        }


def _ancora(prompt: str) -> str:
    """11.2 passo 1: o prompt cru comeca pelo comando, seguido de fim, espaco ou LF."""
    for comando in COMANDOS:
        fim = len(comando)
        if prompt.startswith(comando) and (len(prompt) == fim or prompt[fim] in " \n"):
            return comando
    raise _Recusa("ORDEM_INVALIDA")


def _gramatica(prompt: str, comando: str) -> tuple[str, list[str]]:
    """11.2 passos 2 e 3: sem envelope, depois a gramatica estrita. Devolve (corpo, tokens)."""
    if "\r" in prompt or "<" in prompt:
        raise _Recusa("ENVELOPE")
    corpo = prompt.removesuffix("\n")
    if "\n" in corpo:
        raise _Recusa("ENVELOPE")
    if not all(0x20 <= ord(c) <= 0x7E for c in corpo):
        raise _Recusa("ORDEM_INVALIDA")
    partes = corpo.split(" ")
    tokens = partes[1:]
    if partes[0] != comando:
        raise _Recusa("ORDEM_INVALIDA")
    for token in tokens:
        if token not in TOKENS_PEDIDO:
            raise _Recusa("ORDEM_INVALIDA")
    normais = ["--wake" if t == "--awake" else t for t in tokens]
    if len(set(normais)) != len(normais):
        raise _Recusa("ORDEM_INVALIDA")
    if "--status" in tokens and len(tokens) > 1:
        raise _Recusa("ORDEM_INVALIDA")
    return corpo, tokens


def ordem_de_tokens(tokens: list[str]) -> Ordem:
    return Ordem(
        on="--on" in tokens,
        wake="--wake" in tokens or "--awake" in tokens,
        sleep="--sleep" in tokens,
        yolo="--yolo" in tokens,
        off="--off" in tokens,
    )


def origem_do_prompt(prompt: str, prompt_id: str, session_id: str, comando: str) -> Origem:
    """11.2: prova de origem gravada no flag. Ids invalidos sao prova incompleta."""
    if RE_SESSAO.fullmatch(prompt_id) is None or RE_SESSAO.fullmatch(session_id) is None:
        raise _Recusa("PROVA_INCOMPLETA")
    digest = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
    return Origem(comando, prompt_id, session_id, digest)


def _guarda_registrada(plugin_root: str | None) -> bool:
    """11.2 passo 5: hooks.json da raiz do plugin registra a guarda; o arquivo existe e nao e link."""
    if not plugin_root:
        return False
    raiz = os.path.realpath(plugin_root)
    try:
        with open(os.path.join(raiz, "hooks", "hooks.json"), "rb") as arq:
            obj = _decodifica(arq.read(LIMITE_CONFIG + 1))
    except (OSError, _Falha):
        return False
    pre = obj.get("hooks", {}).get("PreToolUse") if isinstance(obj.get("hooks"), dict) else None
    if not isinstance(pre, list):
        return False
    for entrada in pre:
        if not isinstance(entrada, dict):
            continue
        matcher = entrada.get("matcher", "")
        if not isinstance(matcher, str):
            continue
        if not all(_matcher_cobre(matcher, nome) for nome in FERRAMENTAS_GUARDA):
            continue
        for gancho in entrada.get("hooks", []) if isinstance(entrada.get("hooks"), list) else []:
            if not isinstance(gancho, dict) or not isinstance(gancho.get("command"), str):
                continue
            args = gancho.get("args", [])
            textos = [gancho["command"]] + (args if isinstance(args, list) and all(
                isinstance(a, str) for a in args) else [])
            if any(TEXTO_GUARDA in t for t in textos):
                try:
                    st = os.lstat(os.path.join(raiz, "hooks", "autopilot_guarda.py"))
                except OSError:
                    return False
                return stat_mod.S_ISREG(st.st_mode) and not stat_mod.S_ISLNK(st.st_mode)
    return False


def _matcher_cobre(matcher: str, nome: str) -> bool:
    if matcher == "":
        return True
    try:
        return re.fullmatch(matcher, nome) is not None
    except re.error:
        return False


def _plugin_do_escritor(plugin_root: str | None) -> tuple[str, str]:
    """4.2 e W6: install_id e versao do plugin, ou PLUGIN_NAO_RESOLVIDO."""
    if not plugin_root:
        raise _Recusa("PLUGIN_NAO_RESOLVIDO")
    try:
        return install_id_do_plugin(plugin_root)
    except (OSError, ValueError, KeyError, TypeError) as erro:
        raise _Recusa("PLUGIN_NAO_RESOLVIDO") from erro


@dataclass
class Estado:
    tipo: str  # OFF | ON | SLEEP | YOLO
    ligado: int | None = None
    escopos: tuple[str, ...] = ESCOPOS
    irrev: tuple[str, ...] = ()
    sono_ini: int | None = None
    yolo_ini: int | None = None


@dataclass(frozen=True)
class Plano:
    acao: str  # SEM_ESCRITA | APAGAR | ESCREVER
    estado: Estado | None
    fila_devida: bool


def estado_do_registro(registro: dict[str, Any] | None, agora: int) -> Estado:
    """Estado que o escritor enxerga (8): yolo vencido conta como ON; sono vencido segue SLEEP."""
    if registro is None:
        return Estado("OFF")
    escopos = tuple(e for e in ESCOPOS if e in registro["escopos"])
    ligado = registro["ligado_em_epoch"]
    if registro["nivel"] == "yolo":
        if agora >= registro["yolo_expira_epoch"]:
            return Estado("ON", ligado, escopos)
        return Estado("YOLO", ligado, escopos,
                      irrev=tuple(c for c in CLASSES if c in registro["irreversivel"]),
                      yolo_ini=registro["yolo_ligado_em_epoch"])
    if registro["dormindo"]:
        return Estado("SLEEP", ligado, escopos, sono_ini=registro["sleep_ligado_em_epoch"])
    return Estado("ON", ligado, escopos)


def planejar(atual: Estado, ordem: Ordem, agora: int) -> Plano:
    """Maquina de estados da secao 8, pura. Levanta _Recusa para ordem proibida."""
    if ordem.off:
        return Plano("SEM_ESCRITA" if atual.tipo == "OFF" else "APAGAR", None, False)
    if ordem.sleep and ordem.wake:
        raise _Recusa("SLEEP_WAKE_CONTRADITORIO")
    if ordem.sleep and ordem.yolo:
        raise _Recusa("SLEEP_YOLO_COMBINADO")

    estado = dataclasses.replace(atual)
    escreve = False
    fila = False
    if ordem.on:
        if estado.tipo == "OFF":
            estado = Estado("ON", ligado=agora)
        else:
            # 8: --on a partir de SLEEP funciona como --wake; a fila fica devida ao chamador.
            fila = fila or estado.tipo == "SLEEP"
            estado = dataclasses.replace(estado, tipo="ON", sono_ini=None, yolo_ini=None, irrev=())
        estado = dataclasses.replace(estado, escopos=ESCOPOS)
        escreve = True
    if ordem.wake and estado.tipo == "SLEEP":
        estado = dataclasses.replace(estado, tipo="ON", sono_ini=None)
        fila = True
        escreve = True
    if ordem.sleep:
        if estado.tipo == "OFF":
            estado = Estado("SLEEP", ligado=agora, escopos=ESCOPOS, sono_ini=agora)
        else:
            estado = dataclasses.replace(estado, tipo="SLEEP", yolo_ini=None, irrev=(), sono_ini=agora)
        escreve = True
    if ordem.yolo:
        if estado.tipo == "SLEEP":
            raise _Recusa("YOLO_EM_SONO")
        if estado.tipo == "OFF":
            estado = Estado("ON", ligado=agora, escopos=ESCOPOS)
        estado = dataclasses.replace(estado, tipo="YOLO", irrev=CLASSES, yolo_ini=agora)
        escreve = True
    if not escreve:
        return Plano("SEM_ESCRITA", None, False)
    return Plano("ESCREVER", estado, fila)


def _data_legivel(epoch: int) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(epoch))


def montar_registro(estado: Estado, *, project_root: str, ordem_verbatim: str, origem: Origem,
                    install_id: str, versao: str, fila: str, decisoes: str,
                    git_common_dir: str | None = None) -> dict[str, Any]:
    """Secao 4 e W5: registro completo, com janelas exatas e campos condicionais."""
    registro: dict[str, Any] = {
        "version": VERSAO_FLAG,
        "project_root": project_root,
        "ligado_em_epoch": estado.ligado,
        "ligado_em_legivel": _data_legivel(estado.ligado),
        "nivel": "yolo" if estado.tipo == "YOLO" else "on",
        "dormindo": estado.tipo == "SLEEP",
        "escopos": [e for e in ESCOPOS if e in estado.escopos],
        "nunca": list(NUNCA),
        "ordem_verbatim": ordem_verbatim,
        "origem": origem.como_dict(),
        "escritor": {"plugin": PLUGIN_NOME, "versao": versao, "install_id": install_id},
        "fila": fila,
        "decisoes": decisoes,
    }
    if git_common_dir is not None:  # 4 (rev 8): so em repositorio; nunca null
        registro[CHAVE_GIT] = git_common_dir
    if estado.tipo == "YOLO":
        registro["irreversivel"] = list(estado.irrev)
        registro["yolo_ligado_em_epoch"] = estado.yolo_ini
        registro["yolo_expira_epoch"] = estado.yolo_ini + JANELA_YOLO
        registro["yolo_expira_legivel"] = _data_legivel(estado.yolo_ini + JANELA_YOLO)
    if estado.tipo == "SLEEP":
        registro["sleep_ligado_em_epoch"] = estado.sono_ini
        registro["sleep_expira_epoch"] = estado.sono_ini + JANELA_SONO
        registro["sleep_expira_legivel"] = _data_legivel(estado.sono_ini + JANELA_SONO)
    return registro


def install_id_do_plugin(plugin_root: str) -> tuple[str, str]:
    """Secao 4.2: sha256 de R + LF + V. Levanta OSError, ValueError ou TypeError se falhar."""
    raiz = os.path.realpath(plugin_root)
    with open(os.path.join(raiz, ".claude-plugin", "plugin.json"), "rb") as arq:
        versao = json.loads(arq.read().decode("utf-8"))["version"]
    if not isinstance(versao, str):
        raise TypeError("versao do plugin nao e texto")
    if RE_VERSAO.fullmatch(versao) is None:
        raise ValueError("versao do plugin fora do padrao")
    digest = hashlib.sha256((raiz + "\n" + versao).encode("utf-8")).hexdigest()
    return digest, versao


RE_LOG_DE_DECISOES = re.compile(r"(?![^\n]*[0-9]{4})decis(?:oes|ões|ions?)(?:[_-][a-z0-9_-]*)?\.md")
ERROS_DE_CAMINHO_AUSENTE = (errno.ENOENT, errno.ENOTDIR, errno.ELOOP)


def _logs_em(pasta: str, raiz: str) -> list[str]:
    """Caminhos reais dos candidatos de uma pasta (2.4, regras 2 e 3). Nome e lido em minusculas;
    o caminho real tem de ser arquivo regular .md dentro da raiz. Link pendurado, diretorio e
    alvo de fora sao pulados; outro erro de sistema sobe e vira FALHA_IO."""
    try:
        nomes = os.listdir(pasta)
    except (FileNotFoundError, NotADirectoryError):
        return []
    achados = []
    for nome in nomes:
        if RE_LOG_DE_DECISOES.fullmatch(nome.lower()) is None:
            continue
        real = os.path.realpath(os.path.join(pasta, nome))
        if not real.endswith(".md") or not _dentro(real, raiz):
            continue
        try:
            st = os.stat(real)
        except OSError as erro:
            if erro.errno in ERROS_DE_CAMINHO_AUSENTE:
                continue
            raise
        if stat_mod.S_ISREG(st.st_mode):
            achados.append(real)
    return achados


def log_proprio(caminho: str, root: str) -> bool:
    """2.4 regra 1 (rev 8): o log do flag so se mantem enquanto o caminho real e .md regular na raiz."""
    try:
        real = os.path.realpath(caminho)
        return real.endswith(".md") and _dentro(real, os.path.realpath(root)) \
            and stat_mod.S_ISREG(os.stat(real).st_mode)
    except OSError:
        return False


def decisoes_do_projeto(root: str) -> str:
    """2.4 (revisao 7): log de decisoes resolvido pelo escritor, sem criar nada.

    Candidatos: os nomes de <raiz> e de <raiz>/docs que casam o padrao de log, contados pelo
    caminho real. Zero candidatos: docs/decisoes_autopilot.md. Um: esse caminho real. Dois ou
    mais: DECISOES_AMBIGUO, com os caminhos na excecao (a regra 6 e fail-closed de proposito).
    """
    raiz = os.path.realpath(root)
    em_docs = set(_logs_em(os.path.join(raiz, "docs"), raiz))  # 2.4 regra 4 (rev 8): docs primeiro
    achados = em_docs if em_docs else set(_logs_em(raiz, raiz))
    if not achados:
        return os.path.join(raiz, "docs", "decisoes_autopilot.md")
    if len(achados) == 1:
        return achados.pop()
    raise _Recusa("DECISOES_AMBIGUO", tuple(sorted(achados)))


# ---------------------------------------------------------------------------
# Ramos padrao (secao 5.4, revisao 7)
# ---------------------------------------------------------------------------

RAMOS_SEMPRE = frozenset({"main", "master"})
RE_CARACTERES_DE_RAMO = re.compile(r"[A-Za-z0-9._/-]+")


def _nome_de_ramo_ok(nome: str) -> bool:
    """Subconjunto conservador de check-ref-format: um nome fora dele nao entra no conjunto."""
    if RE_CARACTERES_DE_RAMO.fullmatch(nome) is None or ".." in nome or nome.endswith(("/", ".")):
        return False
    return all(parte and not parte.startswith((".", "-")) and not parte.endswith(".lock")
               for parte in nome.split("/"))


def _git_saida(cwd: str, *args: str) -> str | None:
    """git com as precaucoes de 2.2 (passo 1): sem GIT_*, entrada fechada, 5 s. Falha vira None."""
    ambiente = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    try:
        proc = subprocess.run(["git", "-C", cwd, *args], stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              env=ambiente, timeout=5, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    try:
        return proc.stdout.decode("utf-8")
    except UnicodeDecodeError:
        return None


def ramos_padrao(cwd: str) -> frozenset[str]:
    """5.4: main, master, o HEAD de cada remoto e init.defaultBranch. So acrescenta nomes: uma
    fonte que falha ou que traz nome invalido nao acrescenta nada, e nunca tira um nome."""
    ramos = set(RAMOS_SEMPRE)
    refs = _git_saida(cwd, "for-each-ref", "--format=%(refname)%00%(symref)", "refs/remotes")
    for linha in (refs or "").splitlines():
        nome, _, alvo = linha.partition("\x00")
        if not (nome.startswith("refs/remotes/") and nome.endswith("/HEAD") and alvo):
            continue
        prefixo = nome[len("refs/remotes/"):-len("HEAD")]  # "<remoto>/", com barras se houver
        if not alvo.startswith("refs/remotes/" + prefixo):
            continue
        ramo = alvo[len("refs/remotes/" + prefixo):]
        if _nome_de_ramo_ok(ramo):
            ramos.add(ramo)
    padrao = _git_saida(cwd, "config", "--get", "init.defaultBranch")
    if padrao is not None and _nome_de_ramo_ok(padrao.rstrip("\n")):
        ramos.add(padrao.rstrip("\n"))
    return frozenset(ramos)


def e_ramo_nao_padrao(ramo: str | None, ramos: frozenset[str]) -> bool:
    """5.4: um alvo e nao padrao so quando virou nome de ramo e o nome nao esta no conjunto.
    Alvo que nao virou nome de ramo (None) e tratado como padrao."""
    return ramo is not None and ramo not in ramos


@dataclass(frozen=True)
class Resultado:
    acao: str  # GRAVADO | SEM_ESCRITA | RECUSADO | FALHOU
    motivo: str = ""
    arquivo: str | None = None
    registro: dict[str, Any] | None = None
    pendencias: tuple[str, ...] = ()
    fila_devida: bool = False


def _fsync_diretorio(pasta: str) -> None:
    if not POSIX:
        return
    fd = os.open(pasta, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _garante_pasta(pasta: str) -> None:
    """3.1: cria 0700, ou recusa link e dono alheio, ou reseta o modo para 0700."""
    try:
        st = os.lstat(pasta)
    except FileNotFoundError:
        os.makedirs(os.path.dirname(pasta), exist_ok=True)
        try:
            os.mkdir(pasta, 0o700)
        except FileExistsError:
            pass
        os.chmod(pasta, 0o700)
        return
    if stat_mod.S_ISLNK(st.st_mode) or not stat_mod.S_ISDIR(st.st_mode):
        raise _Recusa("DIR_UNSAFE")
    if POSIX:
        if st.st_uid != os.geteuid():
            raise _Recusa("DIR_UNSAFE")
        if stat_mod.S_IMODE(st.st_mode) != 0o700:
            os.chmod(pasta, 0o700)


def _trava(pasta: str) -> int:
    """3.4 passo 1: flock exclusivo do .lock, com prazo. Esgotado o prazo, falha de E/S."""
    import fcntl  # importacao tardia: o modulo continua importavel onde fcntl nao existe

    fd = os.open(os.path.join(pasta, ".lock"),
                 os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0),
                 0o600)
    prazo = time.monotonic() + TRAVA_PRAZO
    try:
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return fd
            except BlockingIOError as erro:
                if time.monotonic() >= prazo:
                    raise OSError(errno.EAGAIN, "trava do autopilot ocupada") from erro
                time.sleep(0.05)
    except BaseException:
        os.close(fd)
        raise


def _destrava(fd: int) -> None:
    import fcntl

    try:
        fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)


def _bytes_do_registro(registro: dict[str, Any]) -> bytes:
    return (json.dumps(registro, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def _valida_escrita(pasta: str, tmp: str, final: str, agora: int, sessao: Sessao) -> None:
    """W7: valida os bytes temporarios com os fatos do arquivo final, sem a etapa G."""
    _, arq, dados = _coleta(pasta, os.path.basename(tmp))
    if arq is None or dados is None:
        raise _Recusa("VALIDACAO_ESCRITA")
    arq = dataclasses.replace(arq, nome=os.path.basename(final))
    ctx = Contexto(agora, _uid_leitor(), _facts_diretorio(pasta), arq, sessao.comum, None,
                   git=sessao.git, cwd=sessao.cwd, home=sessao.home, config_dir=sessao.config_dir)
    veredito = _validate_com_etapas(dados, ctx, verificar_plugin=False)
    if veredito.reason != "OK":
        raise _Recusa("VALIDACAO_ESCRITA")


def _escreve_atomico(pasta: str, final: str, dados: bytes, slug: str, agora: int,
                     sessao: Sessao) -> tuple[str, ...]:
    """3.4: temporario O_EXCL, valida, rename atomico, fsync do diretorio.

    Falha antes do rename remove o temporario. Falha do fsync depois do rename nao desfaz o
    flag (ele ja esta no disco): vira pendencia reportada ao chamador.
    """
    tmp = os.path.join(pasta, f".{slug}.json.{secrets.token_hex(8)}.tmp")
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
                     | getattr(os, "O_CLOEXEC", 0), 0o600)
        try:
            restante = memoryview(dados)
            while restante:
                escritos = os.write(fd, restante)
                restante = restante[escritos:]
            os.fchmod(fd, 0o600)
            os.fsync(fd)
        finally:
            os.close(fd)
        _valida_escrita(pasta, tmp, final, agora, sessao)
        os.replace(tmp, final)
    except BaseException:
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass
        raise
    try:
        _fsync_diretorio(pasta)
    except OSError as erro:
        return (f"fsync do diretorio falhou apos o rename: {type(erro).__name__}",)
    return ()


def _raiz_da_escrita(sessao: Sessao) -> str:
    """W3 (2.2): a raiz do projeto para a escrita, ou recusa. Fora de git o cwd e a raiz
    provisoria; a trava pode trocar por um ancestral ativo (ver aplicar_ordem)."""
    if sessao.git == "repo":
        root = raiz_principal(sessao.comum)
        if root is None or not _caminho_canonico_ok(root):
            raise _Recusa("PROJECT_UNRESOLVED")
        return root
    if sessao.git != "none" or sessao.cwd is None or sessao.home is None \
            or not _caminho_canonico_ok(sessao.cwd) or not _caminho_canonico_ok(sessao.home):
        raise _Recusa("PROJECT_UNRESOLVED")
    if not raiz_nao_git_permitida(sessao.cwd, sessao.home, sessao.config_dir, sys.platform):
        raise _Recusa("ROOT_NOT_ALLOWED")
    return sessao.cwd


def aplicar_ordem(cwd: str, prompt: str, *, prompt_id: str, session_id: str,
                  plugin_root: str | None, sessao_interativa: bool | None,
                  config_dir: str | None = None, state_home: str | None = None,
                  agora: int | None = None, home: str | None = None) -> Resultado:
    """Unico escritor da versao 2 (W1). Segue a ordem de verificacao da secao 11.2.

    sessao_interativa: resultado da inspecao do processo ancestral (11.2 passo 4, AP-6).
    None ou False recusa com ORIGEM_NAO_HUMANA (falha fechada).
    """
    try:
        comando = _ancora(prompt)                                   # 1
        if not PLATAFORMA_SUPORTADA:                                # 2
            return Resultado("RECUSADO", "UNSUPPORTED_PLATFORM")
        corpo, tokens = _gramatica(prompt, comando)                 # 3 (passos 2 e 3)
        if tokens in ([], ["--status"]):
            return Resultado("SEM_ESCRITA", "STATUS")               # sem passos 4 e 5
        if sessao_interativa is not True:                           # 3 (passo 4)
            raise _Recusa("ORIGEM_NAO_HUMANA")
        install_id, versao = _plugin_do_escritor(plugin_root)       # 4 (rev 8: tambem --off, F-12)
        if not _guarda_registrada(plugin_root):                     # 5 (passo 5)
            raise _Recusa("PROVA_INCOMPLETA")
        origem = origem_do_prompt(prompt, prompt_id, session_id, comando)
        relogio = int(time.time()) if agora is None else agora
        cfg_bruto = config_dir or diretorio_config()                # 6.1 passo 1: bruto, antes de tudo
        if not _caminho_canonico_ok(cfg_bruto):
            raise _Recusa("ENTRADA_INVALIDA")
        cfg = os.path.realpath(cfg_bruto)                           # 6.1 passo 2
        casa_bruta = _home(home)                                    # 6 (2.1, rev 7: sempre)
        if casa_bruta is None or not os.path.isabs(casa_bruta):
            raise _Recusa("ENTRADA_INVALIDA")
        casa = os.path.realpath(casa_bruta)
        estado_dir = diretorio_estado(state_home)
        fila = caminho_fila(state_home)
        if not _caminho_canonico_ok(cfg) or not _caminho_canonico_ok(casa) or estado_dir is None \
                or fila is None or not _caminho_canonico_ok(fila):
            raise _Recusa("ENTRADA_INVALIDA")
        sessao = _sessao(cwd, config_dir=cfg, home=casa)            # 8 (W3, 2.2)
        root = _raiz_da_escrita(sessao)
        pasta = diretorio_bandeiras(cfg)
        final = os.path.join(pasta, f"{slug_do_projeto(root)}.json")
        if ordem_de_tokens(tokens).off and not os.path.lexists(pasta):
            return Resultado("SEM_ESCRITA", "NADA_LIGADO", final)
        _garante_pasta(pasta)
        fd = _trava(pasta)
        try:
            if sessao.git == "none":  # W3: sob a trava, o flag ativo de um ancestral governa o cwd
                selecao = _selecionar(sessao, cfg, relogio, verificar_plugin=False)
                if selecao.status == "ACTIVE" and selecao.ativo is not None and selecao.ativo.raiz:
                    root = selecao.ativo.raiz
                    final = os.path.join(pasta, f"{slug_do_projeto(root)}.json")
            return _sob_trava(pasta, final, slug_do_projeto(root), ordem_de_tokens(tokens),
                              relogio, sessao, root, origem, corpo, install_id, versao, fila)
        finally:
            _destrava(fd)
    except _Recusa as recusa:
        return Resultado("RECUSADO", recusa.codigo, pendencias=recusa.caminhos)
    except OSError as erro:
        return Resultado("FALHOU", "FALHA_IO", None, None, (type(erro).__name__,))


def _entrada_de_outra_raiz(ctx: Contexto, dados: bytes | None, root: str) -> bool:
    """3.6 (rev 8): a entrada passa das etapas A2 a B3 (link, arquivo regular, dono, modo, tamanho,
    leitura, objeto JSON) e tem project_root de topo texto diferente da raiz da ordem. E flag de outra
    raiz no mesmo slug: --off recusa e nao apaga. Qualquer outro motivo continua removivel."""
    try:
        _etapa_a(dados, ctx)
        assert dados is not None  # garantido pela etapa A
        obj = _decodifica(dados)
    except _Falha:
        return False
    return isinstance(obj.get("project_root"), str) and obj["project_root"] != root


def _sob_trava(pasta: str, final: str, slug: str, ordem: Ordem, agora: int, sessao: Sessao,
               root: str, origem: Origem, corpo: str, install_id: str, versao: str,
               fila: str) -> Resultado:
    existe, arq, dados = _coleta(pasta, os.path.basename(final))  # 9
    registro: dict[str, Any] | None = None
    if existe and arq is not None:
        ctx = Contexto(agora, _uid_leitor(), _facts_diretorio(pasta),
                       dataclasses.replace(arq, nome=os.path.basename(final)), sessao.comum,
                       None, git=sessao.git, cwd=sessao.cwd, home=sessao.home,
                       config_dir=sessao.config_dir)
        veredito = _validate_com_etapas(dados, ctx, verificar_plugin=False)
        if not veredito.valid:
            if ordem.off:
                if _entrada_de_outra_raiz(ctx, dados, root):  # 3.6 (rev 8): colisao de slug
                    raise _Recusa("EXISTENTE_INVALIDO")
                os.unlink(final)
                _fsync_diretorio(pasta)
                return Resultado("GRAVADO", "APAGADO", final)
            raise _Recusa("EXISTENTE_INVALIDO")
        registro = json.loads(dados.decode("utf-8"))

    plano = planejar(estado_do_registro(registro, agora), ordem, agora)  # 10
    if plano.acao == "SEM_ESCRITA":
        return Resultado("SEM_ESCRITA", "SEM_MUDANCA", final)
    if plano.acao == "APAGAR":
        os.unlink(final)
        _fsync_diretorio(pasta)
        return Resultado("GRAVADO", "APAGADO", final)

    estado = plano.estado
    assert estado is not None
    # 2.4 regra 1 (rev 8): o log do flag so se mantem enquanto for .md regular na raiz.
    decisoes = registro["decisoes"] if registro is not None and log_proprio(registro["decisoes"], root) \
        else decisoes_do_projeto(root)
    # 4 e W5 (rev 8): a chave git_common_dir nasce na criacao e no --on, em repositorio; nas demais
    # transicoes ela segue como estava. Fora de git ela nao existe (nunca null).
    if registro is None or ordem.on:
        git_dir = f"{root}/.git" if sessao.git == "repo" else None
    else:
        git_dir = registro.get(CHAVE_GIT)
    novo = montar_registro(estado, project_root=root, ordem_verbatim=corpo, origem=origem,
                           install_id=install_id, versao=versao, fila=fila, decisoes=decisoes,
                           git_common_dir=git_dir)
    pendencias = _escreve_atomico(pasta, final, _bytes_do_registro(novo), slug, agora, sessao)  # 11
    return Resultado("GRAVADO", estado.tipo, final, novo, pendencias, plano.fila_devida)


# ---------------------------------------------------------------------------
# CLI somente leitura: python hooks/autopilot_flag.py estado <cwd>
# ---------------------------------------------------------------------------


def _efetivo_em_dict(efetivo: Efetivo | None) -> dict[str, Any] | None:
    if efetivo is None:
        return None
    return {
        "nivel": efetivo.nivel,
        "dormindo": efetivo.dormindo,
        "escopos": [e for e in ESCOPOS if e in efetivo.escopos],
        "irreversivel": [c for c in CLASSES if c in efetivo.irreversivel],
    }


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[0] != "estado":
        sys.stderr.write("uso: autopilot_flag.py estado <cwd>\n")
        return 2
    cwd = argv[1]
    selecao = avaliar_projeto(cwd)
    for nome, razao in selecao.candidatos:
        sys.stderr.write(f"candidato {nome}: {razao}\n")
    if selecao.status == "ACTIVE" and selecao.ativo is not None:
        raiz = selecao.ativo.raiz
    else:
        raiz = project_root_de(cwd)
    saida = {
        "status": selecao.status,
        "arquivo": selecao.nome_ativo,
        "efetivo": _efetivo_em_dict(selecao.efetivo),
        "candidatos": [{"arquivo": n, "reason": r} for n, r in selecao.candidatos],
        "project_root": raiz,
        "slug": slug_do_projeto(raiz) if raiz else None,
    }
    sys.stdout.write(json.dumps(saida, ensure_ascii=False, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
