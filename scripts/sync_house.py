#!/usr/bin/env python3
"""Sincroniza os manuais do vault para `docs/house/` (CONS-04B).

Autoridade: o vault (fonte). A copia do plugin recebe SOMENTE transformacoes de
privacidade e estruturais, todas declaradas em TRANSFORMACOES e identificadas
por id (T1, T2, ...) no cabecalho gerado e na tabela do README.

  T1 wikilink-privado : sai a linha que contem `[[Projects/` ou `[[Areas/`
                        (nomes de projetos e areas pessoais; a linha inteira sai).
  T2 autoridade-pessoal: a linha que comeca com `**O usuário (<nome>)` vira o
                        paragrafo padrao do plugin (sem nome nem titulos pessoais).
  T3a caminho-do-vault: caminho em "cuja CWD esteja dentro de <caminho>" vira
                        "at the vault root" (frase do CLAUDE.md do vault).
  T3 caminho-local    : caminho que comeca na raiz de usuario (prefixo montado em
                        PREFIXO_HOME) vira `<caminho local removido>`.
  T4 dominio-producao : linha "- Dominio previsto em producao:" vira o placeholder
                        `{{DOMINIO_PRODUCAO}}` (o dominio pessoal sai).
  T5 link-externo     : link markdown relativo cujo alvo nao existe em docs/house
                        vira so o nome do arquivo, sem link (marca "link-externo",
                        separada das de privacidade).
  T6 wikilink-externo : `[[Alvo]]`, `[[Alvo|rotulo]]` e `![[Alvo]]` cujo alvo nao resolve
                        para um arquivo de docs/house viram texto simples: o rotulo, se
                        houver, ou so o nome do alvo (sem pasta, ancora ou .md). Os que
                        resolvem ficam. Nao mexe em codigo (span entre crases e bloco
                        cercado: `[[nodiscard]]` e exemplo de C++, nao link). Roda antes
                        de R1..R3, para que um nome privado nao escape como texto.
  R1 nome em caminho  : Projects/NOME, Areas/NOME ou ~/NOME vira {{PROJETO_PRIVADO}}
                        (NOME: pastas do vault ou termos_privados.txt, sem as publicas).
  R2 nome em prosa    : so termos de termos_privados.txt, com fronteira de palavra.
  R3 portao           : nome de pasta do vault em prosa, sem classificacao, reprova
                        --write e --check (sem gravar nada). Classificar: termos_publicos.txt
                        (liberado) ou termos_privados.txt (vira R2).

Nenhuma transformacao nomeia um termo privado: casam por estrutura ou por lista
local (~/.config/bigtech/termos_privados.txt e termos_publicos.txt, nunca versionados).

Seguranca (oraculo): o sha256 do texto ANTES da redacao NUNCA e publicado. Como
as linhas removidas tem pouca entropia, um hash cru deixaria testar palpites.
A versao do vault e autenticada por HMAC-SHA256 com chave local fora do repo
(`~/.config/bigtech/sync_house.key`, modo 600, gerada por --gerar-chave). O hash
publicado do corpo usa prefixo de dominio e reflete o que esta no arquivo.

Uso:
    python3 scripts/sync_house.py --gerar-chave              (uma vez, na maquina)
    python3 scripts/sync_house.py --vault DIR --write        (exige a chave)
    python3 scripts/sync_house.py --vault DIR --check        (confere vault e arquivos)
    Caminho do vault, nesta ordem: --vault, BIGTECH_VAULT, depois o arquivo local
    ~/.config/bigtech/vault_path (uma linha, modo 600, nunca versionado).
    BIGTECH_SYNC_KEY_FILE substitui o caminho da chave.

Saidas: 0 em dia; 1 divergencia; 2 uso ou erro; 3 check sem chave local, isto e,
o corpo foi conferido mas a versao do vault NAO foi autenticada.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import hmac
import os
import posixpath
import re
import secrets
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

MANUAIS: tuple[str, ...] = (
    "CONTRACT",
    "TESTES",
    "TOOLING",
    "pipeline_release_1.0",
    "DEPLOY_CHECKLIST",
    "lideranca_pipeline_release",
    "ORG",
    "Standards",
    "AGILE",
    "AUDITORIAS",
    "audit-seo",
    "CLAUDE",
)

# Nome do arquivo em docs/house quando ele difere do nome no vault. O CLAUDE.md do
# vault NAO pode virar CLAUDE.md dentro de docs/house: o Claude Code carrega CLAUDE.md
# de subpasta sozinho quando um arquivo dela e lido, e este texto e do vault, nao do
# plugin. O nome CLAUDE-vault.md nao e carregado de forma automatica.
DESTINO_EM_HOUSE: dict[str, str] = {"CLAUDE": "CLAUDE-vault"}


def nome_destino(nome: str) -> str:
    """Nome (sem .md) do arquivo em docs/house para o manual `nome` do vault."""
    return DESTINO_EM_HOUSE.get(nome, nome)


# Arquivos que existem em docs/house depois do sync: os manuais e o README. Conjunto
# declarado, nao lido do disco: o --write numa pasta vazia e o --check seguinte
# precisam decidir igual.
DESTINOS_HOUSE: frozenset[str] = frozenset(
    {f"{nome_destino(n)}.md" for n in MANUAIS} | {"README.md"}
)

# Nomes (sem .md) que um wikilink pode resolver dentro de docs/house (T6).
NOMES_HOUSE: frozenset[str] = frozenset(n[: -len(".md")] for n in DESTINOS_HOUSE)

# Saidas em ingles (DA-72): o sync grava em ingles qualquer que seja a lingua da fonte.
FRASE_PRECEDENCIA_LONGA = (
    "The user's instructions (the global CLAUDE.md and the project's, and the rules "
    "they reference) take precedence over the manuals, agents and reminders of this "
    "plugin in any conflict. Where they diverge, follow the user's."
)

REGRA_VAULT = (
    "If the user has the vault, the vault prevails in a material conflict; "
    "otherwise use this copy."
)

PARAGRAFO_AUTORIDADE = (
    "Whoever operates this plugin is the supreme and sovereign leader of this organization."
)

CAMINHO_REMOVIDO = "<local path removed>"

# Rotulo da troca de caminho do vault na frase de CWD (saida em ingles, DA-72).
ROTULO_RAIZ_VAULT = "at the vault root"

MARCA_INICIO = "<!-- sync:tabela inicio -->"
MARCA_FIM = "<!-- sync:tabela fim -->"

# Prefixo de dominio do hash do corpo: impede que o hash de um manual sem redacao
# coincida com o sha256 cru do vault (oraculo).
DOMINIO_CORPO = b"corpo-transformado\n"

# Prefixo montado em partes: o literal nao aparece no fonte (guarda de privacidade).
PREFIXO_HOME = "/" + "home" + "/"
RE_T1 = re.compile(r"\[\[(?:Projects|Areas)/")
# Cada ancora casa a forma pt-br e a inglesa (DA-72). Lookbehind de largura fixa por ramo.
RE_T2 = re.compile(r"^\*\*(?:O usuário|The user) \([^)\n]*\)[^\n]*$", re.MULTILINE)
RE_T3 = re.compile(re.escape(PREFIXO_HOME) + r"[^\s`)\]]+")
# Frase de CWD do CLAUDE do vault (pt-br ou ingles): o caminho inteiro vira o rotulo generico.
RE_T3A = re.compile(
    r"(?:(?<=cuja CWD esteja )dentro de|(?<=whose CWD is )inside) `"
    + re.escape(PREFIXO_HOME)
    + r"[^`]*`"
)
# Linha ancorada no rotulo do dominio (pt-br ou ingles): o valor vira o placeholder.
RE_T4 = re.compile(
    r"^(- (?:Dominio previsto em producao|Planned production domain):) .*$", re.MULTILINE
)
# Link markdown [texto](alvo); wikilink [[X]] fica de fora pelo lookbehind.
RE_T5 = re.compile(r"(?<!\[)\[([^\[\]\n]*)\]\(([^)\s]+)\)")
RE_ESQUEMA = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
# Wikilink [[alvo]], [[alvo|rotulo]] ou embed ![[alvo]], sem colchetes no meio.
RE_WIKILINK = re.compile(r"(!?)\[\[([^\[\]\n]+)\]\]")
# Separador de alias: `|` ou `\|` (o escapado aparece dentro de tabela markdown).
RE_ALIAS = re.compile(r"\\?\|")
# Span de codigo inline (com crases) e cerca de bloco de codigo.
RE_SPAN_CODIGO = re.compile(r"(`[^`\n]*`)")
RE_CERCA = re.compile(r"^\s*(```|~~~)")
RE_LINHA_README = re.compile(
    r"^\| ([^|\s]+\.md) \| `[^`]*` \| `([0-9a-f]{64})` \|", re.MULTILINE
)

CHAVE_MIN_BYTES = 32


class ErroSync(RuntimeError):
    """Falha de uso ou de estrutura que impede a sincronizacao."""


def _t1(corpo: str) -> tuple[str, int]:
    linhas = corpo.splitlines(keepends=True)
    mantidas = [ln for ln in linhas if not RE_T1.search(ln)]
    return "".join(mantidas), len(linhas) - len(mantidas)


def _t2(corpo: str) -> tuple[str, int]:
    return RE_T2.subn(PARAGRAFO_AUTORIDADE, corpo)


def _t3a(corpo: str) -> tuple[str, int]:
    return RE_T3A.subn(ROTULO_RAIZ_VAULT, corpo)


def _t3(corpo: str) -> tuple[str, int]:
    return RE_T3.subn(CAMINHO_REMOVIDO, corpo)


def _t4(corpo: str) -> tuple[str, int]:
    return RE_T4.subn(r"\1 {{DOMINIO_PRODUCAO}}", corpo)


def _alvo_externo(alvo: str) -> bool:
    """True quando o alvo relativo nao existe em docs/house. URL, ancora e caminho absoluto ficam."""
    if alvo.startswith(("#", "/")) or RE_ESQUEMA.match(alvo):
        return False
    caminho = alvo.split("#", 1)[0]
    return posixpath.normpath(caminho) not in DESTINOS_HOUSE


def _t5(corpo: str) -> tuple[str, int]:
    """Link para fora de docs/house vira so o nome do arquivo, sem link."""
    contagem = 0

    def troca(m: re.Match[str]) -> str:
        nonlocal contagem
        alvo = m.group(2)
        if not _alvo_externo(alvo):
            return m.group(0)
        contagem += 1
        nome = posixpath.basename(alvo.split("#", 1)[0].rstrip("/"))
        return nome or m.group(1)

    return RE_T5.sub(troca, corpo), contagem


def _alvo_interno(alvo: str) -> bool:
    """True quando o alvo do wikilink resolve dentro de docs/house. `[[#ancora]]` aponta
    para a propria nota, entao fica. Resolve = nome do arquivo sem .md e sem ancora."""
    base = alvo.split("#", 1)[0].strip()
    if base == "":
        return True
    return base.removesuffix(".md") in NOMES_HOUSE


def _texto_do_wikilink(conteudo: str) -> str:
    """Texto que substitui um wikilink externo: o rotulo, ou so o nome do alvo.

    Nunca devolve pasta: `Resources/Standards/AGILE` vira `AGILE`. Isso impede que o
    caminho do vault saia no manual publicado.
    """
    partes = RE_ALIAS.split(conteudo, maxsplit=1)
    if len(partes) == 2 and partes[1].strip():
        return partes[1].strip()
    alvo = partes[0].split("#", 1)[0].strip().rstrip("/")
    return posixpath.basename(alvo).removesuffix(".md")


def _t6(corpo: str) -> tuple[str, int]:
    """Wikilink para fora de docs/house vira texto. Pula blocos cercados e spans de crase."""
    contagem = 0

    def troca(m: re.Match[str]) -> str:
        nonlocal contagem
        conteudo = m.group(2)
        if _alvo_interno(RE_ALIAS.split(conteudo, maxsplit=1)[0]):
            return m.group(0)
        contagem += 1
        return _texto_do_wikilink(conteudo)

    saida: list[str] = []
    dentro_de_cerca = False
    for linha in corpo.splitlines(keepends=True):
        if RE_CERCA.match(linha):
            dentro_de_cerca = not dentro_de_cerca
            saida.append(linha)
            continue
        if dentro_de_cerca:
            saida.append(linha)
            continue
        for i, trecho in enumerate(RE_SPAN_CODIGO.split(linha)):
            # split com grupo de captura: indices impares sao os spans de crase.
            saida.append(trecho if i % 2 else RE_WIKILINK.sub(troca, trecho))
    return "".join(saida), contagem


@dataclass(frozen=True)
class Transformacao:
    id: str
    descricao: str
    aplicar: Callable[[str], tuple[str, int]]
    marca: str = "privacidade"


# Ordem importa: T3a (frase de CWD) roda antes da T3 generica.
TRANSFORMACOES: tuple[Transformacao, ...] = (
    Transformacao("T1", "sai a linha com wikilink de Projects/ ou Areas/", _t1),
    Transformacao("T2", "linha de autoridade pessoal vira o paragrafo padrao", _t2),
    Transformacao("T3a", "caminho do vault na frase de CWD vira 'na raiz do vault'", _t3a),
    Transformacao("T3", "caminho de raiz de usuário vira marcador neutro", _t3),
    Transformacao("T4", "dominio de producao pessoal vira o placeholder", _t4),
    Transformacao(
        "T5",
        "link markdown para fora de docs/house vira o nome do arquivo, sem link",
        _t5,
        marca="link-externo",
    ),
    Transformacao(
        "T6",
        "wikilink para fora de docs/house vira o rotulo ou o nome do alvo",
        _t6,
        marca="link-externo",
    ),
)


# ---------------------------------------------------------------------------
# Nomes privados (DA-87): regra hibrida R1/R2 e portao R3, depois de T1..T5.
# Os termos vem de arquivos locales e de pastas do vault; nunca entram no codigo.
# ---------------------------------------------------------------------------

MARCA_NOME_PRIVADO = "{{PROJETO_PRIVADO}}"
PASTAS_DO_VAULT: tuple[str, ...] = ("Projects", "Areas")
ARQ_TERMOS_PRIVADOS = "termos_privados.txt"
ARQ_TERMOS_PUBLICOS = "termos_publicos.txt"


@dataclass(frozen=True)
class Termos:
    """Conjuntos de nomes. `publicos` ja vem sem o que esta em `privados` (a lista vence)."""

    automaticos: frozenset[str] = frozenset()  # pastas de 1o nivel do vault, sem ocultas
    privados: frozenset[str] = frozenset()  # termos_privados.txt
    publicos: frozenset[str] = frozenset()  # termos_publicos.txt, classificados pelo lider

    def caminho(self) -> frozenset[str]:
        """Nomes trocados em contexto de caminho (R1)."""
        return self.privados | (self.automaticos - self.publicos)

    def gate(self) -> frozenset[str]:
        """Nomes que nao podem aparecer em prosa sem classificacao (R3)."""
        return self.automaticos - self.privados - self.publicos


TERMOS_VAZIOS = Termos()


def termos_privados_path() -> Path:
    return _diretorio_pessoal() / ".config" / "bigtech" / ARQ_TERMOS_PRIVADOS


def termos_publicos_path() -> Path:
    return _diretorio_pessoal() / ".config" / "bigtech" / ARQ_TERMOS_PUBLICOS


def _linhas_termos(arq: Path) -> frozenset[str]:
    """Uma linha por termo; `#` comenta; arquivo ausente vale vazio."""
    if not arq.is_file():
        return frozenset()
    termos = set()
    for linha in arq.read_text(encoding="utf-8").splitlines():
        limpo = linha.strip()
        if limpo and not limpo.startswith("#"):
            termos.add(limpo)
    return frozenset(termos)


def _pastas_de_primeiro_nivel(vault: Path) -> frozenset[str]:
    """Nomes das pastas de 1o nivel de Projects/ e Areas/. Ocultas ficam de fora (ex.: ~/.claude)."""
    nomes: set[str] = set()
    for pasta in PASTAS_DO_VAULT:
        base = vault / pasta
        if not base.is_dir():
            continue
        for item in base.iterdir():
            if item.is_dir() and not item.name.startswith("."):
                nomes.add(item.name)
    return frozenset(nomes)


def carregar_termos(vault: Path) -> Termos:
    privados = _linhas_termos(termos_privados_path())
    publicos = _linhas_termos(termos_publicos_path()) - privados
    return Termos(_pastas_de_primeiro_nivel(vault), privados, publicos)


# Fronteira de nome em prosa: letra ou digito colam; "_" e "-" e qualquer outro
# caractere separam (DA-87, correcao do revisor: "_" nao pode colar o nome).
_BORDA_ANTES = r"(?<![^\W_])"
_BORDA_DEPOIS = r"(?![^\W_])"


def _alternativas(nomes: frozenset[str]) -> str:
    """Alternativa regex escapada; o nome mais longo vem primeiro."""
    ordenados = sorted(nomes, key=lambda n: (-len(n), n))
    return "|".join(re.escape(n) for n in ordenados)


def _r1(corpo: str, termos: Termos) -> tuple[str, int]:
    """Caminho: Projects/NOME, Areas/NOME ou ~/NOME. O prefixo Projects/Areas sai junto."""
    nomes = termos.caminho()
    if not nomes:
        return corpo, 0
    rx = re.compile(
        r"(?<![\w-])(?:(?:Projects|Areas)/|(~/))(?:" + _alternativas(nomes) + r")(?![\w-])",
        re.IGNORECASE,
    )

    def troca(m: re.Match[str]) -> str:
        return ("~/" if m.group(1) else "") + MARCA_NOME_PRIVADO

    return rx.subn(troca, corpo)


def _r2(corpo: str, termos: Termos) -> tuple[str, int]:
    """Prosa solta: so termos da lista local, com fronteira de palavra (ver _BORDA_ANTES)."""
    nomes = termos.privados
    if not nomes:
        return corpo, 0
    rx = re.compile(_BORDA_ANTES + "(?:" + _alternativas(nomes) + ")" + _BORDA_DEPOIS, re.IGNORECASE)
    return rx.subn(MARCA_NOME_PRIVADO, corpo)


def aplicar_nomes(corpo: str, termos: Termos) -> tuple[str, dict[str, int]]:
    """R1 (caminho) e depois R2 (prosa da lista). Devolve contagem por id."""
    corpo, n1 = _r1(corpo, termos)
    corpo, n2 = _r2(corpo, termos)
    return corpo, {"R1": n1, "R2": n2}


def portao_nomes(corpo: str, termos: Termos) -> list[tuple[int, str]]:
    """R3: acertos de nome de pasta sem classificacao, em prosa, no corpo ja transformado.

    Nao troca nada. Devolve (linha do corpo, texto achado).
    """
    nomes = termos.gate()
    if not nomes:
        return []
    rx = re.compile(_BORDA_ANTES + "(?:" + _alternativas(nomes) + ")" + _BORDA_DEPOIS, re.IGNORECASE)
    achados: list[tuple[int, str]] = []
    for numero, linha in enumerate(corpo.splitlines(), start=1):
        achados.extend((numero, m.group(0)) for m in rx.finditer(linha))
    return achados


def aplicar_transformacoes(
    corpo: str, termos: Termos = TERMOS_VAZIOS
) -> tuple[str, dict[str, int]]:
    """Aplica as transformacoes em ordem e devolve (corpo, contagem por id)."""
    contagem: dict[str, int] = {}
    for t in TRANSFORMACOES:
        corpo, n = t.aplicar(corpo)
        contagem[t.id] = n
    corpo, contagem_nomes = aplicar_nomes(corpo, termos)
    contagem.update(contagem_nomes)
    return corpo, contagem


# ---------------------------------------------------------------------------
# Chave local e autenticacao da versao do vault
# ---------------------------------------------------------------------------


def _modo_posix() -> bool:
    """Bits de modo POSIX so existem fora do Windows (CONS-R11). No Windows a
    chave fica no perfil do usuario, protegida pelo ACL, e o modo 600 nao se aplica."""
    return hasattr(os, "getuid")


def _diretorio_pessoal() -> Path:
    """HOME (ou USERPROFILE, no Windows). Sem ele e erro de uso (2), nunca RuntimeError.

    Path.home() levanta RuntimeError quando nenhuma das duas variaveis existe,
    o que derrubava o gate com traceback no runner Windows (CONS-R11).
    """
    home = os.path.expanduser("~")
    if home == "~" or not os.path.isabs(home):
        raise ErroSync("nao foi possivel determinar o diretorio pessoal (HOME ou USERPROFILE)")
    return Path(home)


def caminho_chave() -> Path:
    env = os.environ.get("BIGTECH_SYNC_KEY_FILE")
    if env:
        return Path(env).expanduser()
    return _diretorio_pessoal() / ".config" / "bigtech" / "sync_house.key"


def caminho_vault_local() -> Path:
    """Arquivo local, fora do repo, com o caminho do vault em uma linha (CONS-10A)."""
    return _diretorio_pessoal() / ".config" / "bigtech" / "vault_path"


def ler_vault_local(arq: Path) -> Path | None:
    """Caminho do vault lido do arquivo local, ou None quando o arquivo nao existe.

    O arquivo tem de ter exatamente uma linha com o caminho. Vazio ou com mais de
    uma linha e erro: nunca cai calado para outra fonte.
    """
    if not arq.is_file():
        return None
    linhas = [ln.strip() for ln in arq.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if len(linhas) != 1:
        raise ErroSync(f"{arq} deve ter exatamente uma linha com o caminho do vault")
    return Path(linhas[0]).expanduser()


def resolver_vault(flag: Path | None) -> Path | None:
    """Precedencia: --vault, depois BIGTECH_VAULT, depois o arquivo local. Sem nenhum: None."""
    if flag is not None:
        return flag
    env = os.environ.get("BIGTECH_VAULT")
    if env:
        return Path(env)
    return ler_vault_local(caminho_vault_local())


def gerar_chave(path: Path) -> None:
    """Cria a chave uma vez, com modo 600. Nunca sobrescreve."""
    if path.exists():
        raise ErroSync(f"chave ja existe em {path}; nao sobrescrevo")
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(secrets.token_hex(32) + "\n")


def carregar_chave(path: Path) -> bytes | None:
    """Chave local, ou None quando o arquivo nao existe. Recusa permissao aberta."""
    if not path.is_file():
        return None
    if _modo_posix() and path.stat().st_mode & 0o077:
        raise ErroSync(f"permissao aberta na chave {path}; use chmod 600")
    try:
        chave = bytes.fromhex(path.read_text(encoding="utf-8").strip())
    except ValueError as exc:
        raise ErroSync(f"chave malformada em {path}") from exc
    if len(chave) < CHAVE_MIN_BYTES:
        raise ErroSync(f"chave curta demais em {path}")
    return chave


def hmac_vault(texto_vault: str, chave: bytes) -> str:
    return hmac.new(chave, texto_vault.encode("utf-8"), hashlib.sha256).hexdigest()


def _hash_corpo(corpo: str) -> str:
    return hashlib.sha256(DOMINIO_CORPO + corpo.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Geracao de manual e cabecalho
# ---------------------------------------------------------------------------


def _cabecalho(nome: str, data: str, autenticador: str, contagem: dict[str, int]) -> str:
    transf = " ".join(f"{k}={v}" for k, v in contagem.items())
    return (
        "<!--\n"
        "  docs/house sync\n"
        f"  origem: vault claudebrain / {nome}.md\n"
        f"  sync_date: {data}\n"
        f"  hmac_vault_sha256: {autenticador}\n"
        f"  transformacoes: {transf}\n"
        f"  regra: {FRASE_PRECEDENCIA_LONGA} {REGRA_VAULT}\n"
        "  sem segredos: não incluir tokens/credenciais\n"
        "-->\n"
    )


@dataclass(frozen=True)
class Preparado:
    texto: str
    autenticador: str
    sha_corpo: str
    contagem: dict[str, int]


def _preparar(
    texto_vault: str, nome: str, data: str, chave: bytes | None, termos: Termos = TERMOS_VAZIOS
) -> Preparado:
    corpo, contagem = aplicar_transformacoes(texto_vault, termos)
    autenticador = hmac_vault(texto_vault, chave) if chave is not None else "sem-chave-local"
    texto = _cabecalho(nome, data, autenticador, contagem) + corpo
    return Preparado(texto, autenticador, _hash_corpo(corpo), contagem)


def gerar_manual(texto_vault: str, nome: str, data: str, chave: bytes | None = None) -> str:
    return _preparar(texto_vault, nome, data, chave).texto


def extrair_data(texto_house: str) -> str:
    m = re.search(r"^  sync_date: (\S+)$", texto_house, re.MULTILINE)
    if m is None:
        raise ErroSync("cabecalho sem sync_date")
    return m.group(1)


def _corpo_apos_cabecalho(texto: str) -> str:
    return texto[texto.find("-->\n") + 4 :]


def _ids_aplicados(contagem: dict[str, int]) -> tuple[str, ...]:
    return tuple(k for k, v in contagem.items() if v > 0)


# ---------------------------------------------------------------------------
# README e sincronizacao em disco
# ---------------------------------------------------------------------------


def renderizar_readme(
    readme: str, entradas: Sequence[tuple[str, str, str, tuple[str, ...]]]
) -> str:
    """Substitui o conteudo entre as marcas pela tabela das entradas.

    Cada entrada: (arquivo, hmac_vault_sha256, sha256_corpo_transformado, ids_aplicados).
    """
    if MARCA_INICIO not in readme or MARCA_FIM not in readme:
        raise ErroSync("README sem as marcas de tabela sync:tabela inicio/fim")
    linhas = [
        "| File | hmac_vault_sha256 (local key) | sha256_transformed_body | Transformations applied |",
        "|---|---|---|---|",
    ]
    for arquivo, autent, sha_c, ids in entradas:
        aplicadas = ", ".join(ids) if ids else "none"
        linhas.append(f"| {arquivo} | `{autent}` | `{sha_c}` | {aplicadas} |")
    tabela = "\n".join(linhas)
    antes, resto = readme.split(MARCA_INICIO, 1)
    _, depois = resto.split(MARCA_FIM, 1)
    return f"{antes}{MARCA_INICIO}\n{tabela}\n{MARCA_FIM}{depois}"


def _ler_vault(vault: Path, nome: str) -> str:
    arq = vault / f"{nome}.md"
    if not arq.is_file():
        raise ErroSync(f"manual ausente no vault: {nome}.md")
    # Vault salvo com CRLF (Windows) tem de comparar igual ao manual gerado em LF.
    return arq.read_bytes().decode("utf-8").replace("\r\n", "\n")


@dataclass
class ResultadoSync:
    divergentes: list[str]
    nao_conferido: bool = False
    motivo: str = ""


MOTIVO_SEM_CHAVE = "a chave local nao esta na maquina"
MOTIVO_SEM_VAULT = "sem vault: so o corpo e a tabela do README foram conferidos"


def _sha_corpo_no_readme(readme: str) -> dict[str, str]:
    """Mapa arquivo -> sha256_corpo_transformado, lido da tabela do README."""
    return {m.group(1): m.group(2) for m in RE_LINHA_README.finditer(readme)}


def conferir_sem_vault(house: Path) -> ResultadoSync:
    """Sem vault (CI): confere cada manual contra o hash do corpo gravado no README.

    Nao autentica a versao do vault (isso exige HMAC com a chave). Por isso o
    resultado e sempre nao_conferido: a verificacao e parcial e nao vira PASS.
    """
    readme = house / "README.md"
    if not readme.is_file():
        raise ErroSync("docs/house/README.md ausente")
    shas = _sha_corpo_no_readme(readme.read_text(encoding="utf-8"))
    divergentes: list[str] = []
    for nome in MANUAIS:
        arq = house / f"{nome_destino(nome)}.md"
        if not arq.is_file():
            divergentes.append(arq.name)
            continue
        corpo = _corpo_apos_cabecalho(arq.read_text(encoding="utf-8"))
        if shas.get(arq.name) != _hash_corpo(corpo):
            divergentes.append(arq.name)
    return ResultadoSync(divergentes, True, MOTIVO_SEM_VAULT)


def _checar_manual(
    vault_text: str, nome: str, atual: str, chave: bytes | None, termos: Termos = TERMOS_VAZIOS
) -> tuple[bool, Preparado | None]:
    """Devolve (divergente, preparado). Sem chave, confere so o corpo."""
    try:
        data_cab = extrair_data(atual)
    except ErroSync:
        return True, None  # cabecalho removido ou reescrito a mao
    prep = _preparar(vault_text, nome, data_cab, chave, termos)
    if _corpo_apos_cabecalho(atual) != _corpo_apos_cabecalho(prep.texto):
        return True, prep
    if chave is not None and prep.texto != atual:
        return True, prep
    return False, prep


def _verificar_portao(vault: Path, termos: Termos) -> None:
    """R3: um nome de pasta em prosa, sem classificacao, reprova o sync inteiro.

    A mensagem traz manual:linha e o texto achado. Esse texto so sai no stderr local;
    nenhum arquivo gerado recebe o nome.
    """
    achados: list[str] = []
    for nome in MANUAIS:
        corpo, _ = aplicar_transformacoes(_ler_vault(vault, nome), termos)
        achados.extend(f"{nome}.md:{linha}: {texto}" for linha, texto in portao_nomes(corpo, termos))
    if achados:
        raise ErroSync(
            "nome de pasta do vault em prosa sem classificacao (classifique em "
            "termos_privados.txt ou termos_publicos.txt): " + "; ".join(achados)
        )


def sincronizar(
    vault: Path, house: Path, data: str | None, modo: str, chave: bytes | None
) -> ResultadoSync:
    """Grava (modo 'write') ou confere (modo 'check') os manuais e o README."""
    if modo not in ("write", "check"):
        raise ErroSync(f"modo invalido: {modo}")
    if modo == "write" and chave is None:
        raise ErroSync("--write exige a chave local; rode --gerar-chave antes")
    termos = carregar_termos(vault)
    _verificar_portao(vault, termos)  # fail-closed: antes de gravar ou conferir qualquer arquivo
    data_hoje = data or dt.date.today().isoformat()
    divergentes: list[str] = []
    entradas: list[tuple[str, str, str, tuple[str, ...]]] = []
    for nome in MANUAIS:
        texto_vault = _ler_vault(vault, nome)
        arq = house / f"{nome_destino(nome)}.md"
        if modo == "write":
            prep = _preparar(texto_vault, nome, data_hoje, chave, termos)
            house.mkdir(parents=True, exist_ok=True)
            arq.write_text(prep.texto, encoding="utf-8", newline="\n")
        else:
            if not arq.is_file():
                divergentes.append(arq.name)
                continue
            atual = arq.read_text(encoding="utf-8")
            divergente, prep_opt = _checar_manual(texto_vault, nome, atual, chave, termos)
            if divergente:
                divergentes.append(arq.name)
            if prep_opt is None:
                continue
            prep = prep_opt
        entradas.append((arq.name, prep.autenticador, prep.sha_corpo, _ids_aplicados(prep.contagem)))

    readme = house / "README.md"
    if not readme.is_file():
        raise ErroSync("docs/house/README.md ausente")
    atual_readme = readme.read_text(encoding="utf-8")
    novo_readme = renderizar_readme(atual_readme, entradas)
    if modo == "write":
        readme.write_text(novo_readme, encoding="utf-8", newline="\n")
        return ResultadoSync([], False)
    if chave is None:
        # Sem chave a tabela do README (com HMAC) nao e reproduzivel; so o corpo foi conferido.
        return ResultadoSync(divergentes, True, MOTIVO_SEM_CHAVE)
    if novo_readme != atual_readme:
        divergentes.append(readme.name)
    return ResultadoSync(divergentes, False)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--vault", type=Path, default=None, help="raiz do vault (ou BIGTECH_VAULT)")
    parser.add_argument(
        "--house",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "docs" / "house",
        help="pasta de destino (default: docs/house do plugin)",
    )
    parser.add_argument("--data", default=None, help="sync_date AAAA-MM-DD (default: hoje)")
    parser.add_argument("--gerar-chave", action="store_true", help="cria a chave local (uma vez)")
    grupo = parser.add_mutually_exclusive_group()
    grupo.add_argument("--write", action="store_const", const="write", dest="modo")
    grupo.add_argument("--check", action="store_const", const="check", dest="modo")
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code or 0)

    try:
        if args.gerar_chave:
            gerar_chave(caminho_chave())
            print(f"chave local criada em {caminho_chave()} (modo 600); nao versionar")
            return 0
        if args.modo is None:
            print("erro: informe --write, --check ou --gerar-chave", file=sys.stderr)
            return 2
        vault = resolver_vault(args.vault)
        if vault is None:
            # Sem vault so vale o --check de CI (sem chave): confere corpo e README.
            # Com chave na maquina, a conferencia exige o vault: erro 2, nunca 3.
            if args.modo != "check" or caminho_chave().is_file():
                print(
                    "erro: informe --vault ou BIGTECH_VAULT (a conferencia com chave local exige o vault)",
                    file=sys.stderr,
                )
                return 2
            res = conferir_sem_vault(args.house)
        else:
            chave = carregar_chave(caminho_chave())
            res = sincronizar(vault.resolve(), args.house, args.data, args.modo, chave)
    except ErroSync as exc:
        print(f"erro: {exc}", file=sys.stderr)
        return 2

    if args.modo == "write":
        print(f"docs/house gravado: {len(MANUAIS)} manuais e README")
        return 0
    if res.divergentes:
        print("divergentes: " + ", ".join(res.divergentes))
        return 1
    if res.nao_conferido:
        print(
            f"NAO CONFERIDO: {res.motivo}. A versao do vault nao foi autenticada "
            "(HMAC); a conferencia completa roda na maquina com vault e chave local."
        )
        return 3
    print("docs/house em dia com o vault (versao autenticada por HMAC)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
