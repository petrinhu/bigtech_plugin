"""Harness de conformidade da bandeira v2 (contrato secao 13), em modo puro.

Modulo auxiliar dos testes (nao e teste: nao comeca com test_). Recebe o modulo
validador como parametro, para que os testes de sabotagem rodem o mesmo harness
sobre copias mutadas. Nao toca em arquivo fora da pasta de fixtures dada.
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import re
from dataclasses import dataclass, field
from types import ModuleType
from typing import Any

REPO = pathlib.Path(__file__).resolve().parents[2]
FIXTURES = REPO / "skills" / "autopilot" / "tests" / "fixtures" / "flags"
CONTRATO = REPO / "skills" / "autopilot" / "references" / "flag-v2.md"
RE_NOME_JSON = re.compile(r"[a-z0-9][a-z0-9-]*\.json")
RE_NOME_VERDICT = re.compile(r"[a-z0-9][a-z0-9-]*\.verdict\.json")


def cabecalho_do_contrato(caminho: pathlib.Path = CONTRATO) -> dict[str, str]:
    """Le as seis linhas `CHAVE: valor` do bloco de cabecalho (secao 13, passo 1 do contrato)."""
    texto = caminho.read_text(encoding="utf-8")
    bloco = texto.split("```text", 1)[1].split("```", 1)[0]
    saida: dict[str, str] = {}
    for linha in bloco.splitlines():
        if ": " in linha:
            chave, valor = linha.split(": ", 1)
            saida[chave.strip()] = valor.strip()
    return saida


def sha256_do_diretorio(pasta: pathlib.Path) -> str:
    """Secao 13.6, mesma funcao do contrato."""
    nomes = sorted((p.name for p in pasta.iterdir() if p.is_file() and p.name.endswith(".json")),
                   key=lambda n: n.encode("utf-8"))
    manifesto = "".join(f"{hashlib.sha256((pasta / n).read_bytes()).hexdigest()}  {n}\n" for n in nomes)
    return hashlib.sha256(manifesto.encode("utf-8")).hexdigest()


def contexto_de(caso: dict[str, Any], modulo: ModuleType) -> Any:
    ctx = caso["context"]
    d = ctx["dir"]
    f = ctx["file"]
    return modulo.Contexto(
        agora=ctx["now"],
        uid_leitor=ctx["reader_uid"],
        diretorio=modulo.Diretorio(eh_dir=d["is_dir"], eh_link=d["is_symlink"], uid=d["uid"],
                                   modo=int(d["mode"], 8)),
        arquivo=modulo.Arquivo(f["name"], f["is_regular"], f["is_symlink"], f["uid"],
                               int(f["mode"], 8), f["readable"], nlink=f["nlink"]),
        git_common_dir=ctx["session"]["git_common_dir"],
        configuracoes=ctx["settings"],
        posix=True,
        platform=ctx["platform"],
        git=ctx["session"]["git"],
        cwd=ctx["session"]["cwd"],
        home=ctx["session"]["home"],
        config_dir=ctx["session"]["config_dir"],
    )


def _efetivo_igual(obtido: Any, esperado: dict[str, Any] | None) -> bool:
    if esperado is None or obtido is None:
        return esperado is None and obtido is None
    return (obtido.nivel == esperado["nivel"]
            and obtido.dormindo == esperado["dormindo"]
            and obtido.escopos == frozenset(esperado["escopos"])
            and obtido.irreversivel == frozenset(esperado["irreversivel"]))


@dataclass
class Relatorio:
    encontrados: int = 0
    analisados: int = 0
    falhas: list[str] = field(default_factory=list)
    grants: int = 0

    @property
    def ok(self) -> bool:
        return not self.falhas and self.encontrados > 0 and self.analisados == self.encontrados

    def resumo(self) -> str:
        return (f"found {self.encontrados} / analyzed {self.analisados} / "
                f"failed {len(self.falhas)} / grant cases {self.grants}")


def _grants_do_caso(caso: dict[str, Any], veredito: Any, modulo: ModuleType) -> list[str]:
    erros: list[str] = []
    for item in caso.get("grants", []):
        if modulo.op_key(item["operation"]) is None:  # 13.5: forma fora das quinze e erro de fixture
            erros.append(f"fixture error (forma de operacao): {item['operation']!r}")
            continue
        obtido = modulo.authorize(veredito, item["operation"])
        if obtido is not item["allowed"]:
            erros.append(f"grant {item['operation']!r}: esperado {item['allowed']}, obtido {obtido}")
    return erros


def avalia_caso(modulo: ModuleType, pasta: pathlib.Path, nome: str) -> list[str]:
    """Uma falha por linha; lista vazia quando o caso passa (verdict e grants)."""
    verdict_path = pasta / f"{nome}.verdict.json"
    flag_path = pasta / f"{nome}.json"
    caso = json.loads(verdict_path.read_text(encoding="utf-8"))
    erros: list[str] = []
    if caso["case"] != nome:
        erros.append(f"campo case {caso['case']!r} difere do nome {nome!r}")
    dados = flag_path.read_bytes()
    veredito = modulo.validate(dados, contexto_de(caso, modulo))
    if veredito.valid is not caso["valid"] or veredito.reason != caso["reason"]:
        erros.append(f"verdict: esperado valid={caso['valid']} reason={caso['reason']}, "
                     f"obtido valid={veredito.valid} reason={veredito.reason}"
                     f" ({veredito.detalhe})")
    elif not _efetivo_igual(veredito.effective, caso["effective"]):
        erros.append(f"effective divergente: obtido {veredito.effective}")
    erros.extend(_grants_do_caso(caso, veredito, modulo))
    return erros


def executa(modulo: ModuleType, pasta: pathlib.Path = FIXTURES,
            contagem_declarada: int | None = None, sha_declarado: str | None = None) -> Relatorio:
    """Secao 13.5: roda o harness inteiro e aplica as regras de falha da secao 13.5."""
    rel = Relatorio()
    if not pasta.is_dir():
        rel.falhas.append(f"pasta de fixtures ausente: {pasta}")
        return rel
    nomes_json = sorted((p.name for p in pasta.iterdir() if p.name.endswith(".json")
                         and not p.name.endswith(".verdict.json")), key=lambda n: n.encode())
    verdicts = sorted((p.name for p in pasta.iterdir() if p.name.endswith(".verdict.json")),
                      key=lambda n: n.encode())
    for nome in nomes_json + verdicts:
        if not (RE_NOME_JSON.fullmatch(nome) or RE_NOME_VERDICT.fullmatch(nome)):
            rel.falhas.append(f"nome fora do padrao: {nome}")
    casos = [v[: -len(".verdict.json")] for v in verdicts]
    for caso in casos:
        if f"{caso}.json" not in nomes_json:
            rel.falhas.append(f"verdict sem arquivo de flag: {caso}")
    for flag in nomes_json:
        base = flag[: -len(".json")]
        if base not in casos:
            rel.falhas.append(f"arquivo de flag sem verdict: {flag}")
    rel.encontrados = len(casos)
    for caso in casos:
        rel.analisados += 1
        try:
            falhas = avalia_caso(modulo, pasta, caso)
        except (OSError, ValueError, KeyError) as erro:
            falhas = [f"erro ao analisar: {type(erro).__name__}: {erro}"]
        rel.falhas.extend(f"{caso}: {f}" for f in falhas)
        rel.grants += len(json.loads((pasta / f"{caso}.verdict.json").read_text(encoding="utf-8"))
                          .get("grants", []))
    if contagem_declarada is not None and rel.encontrados != contagem_declarada:
        rel.falhas.append(f"FIXTURES-COUNT: declarado {contagem_declarada}, encontrado {rel.encontrados}")
    if sha_declarado is not None:
        real = sha256_do_diretorio(pasta)
        if real != sha_declarado:
            rel.falhas.append(f"FIXTURES-SHA256 divergente: {real}")
    return rel
