#!/usr/bin/env python3
"""Reuso da rodada verde: pula uma camada de teste quando a mesma arvore ja passou inteira.

Chave: sha256 da lista de arquivos do commit (`git ls-tree -r`), sem a entrada `TODO.md` da raiz
(status do backlog; nenhum teste le o TODO.md da raiz). Cada camada (`test`, `sabotagem`,
`distros`) so e reusada se a propria camada passou para essa chave, em uma rodada de ci.yml que
terminou em success no mesmo repositorio. Qualquer duvida roda a camada inteira e imprime o motivo.

The mark name only carries the key the origin run declared, so the key is computed again from the
commit of that run (`head_sha`). A pull request run tests the merge with main: if the branch was
behind main, the trees differ and nothing is reused. A commit missing from the clone (for example
after a squash) is not reused either.

Accepted limit: on pull_request the workflow comes from the merge with the base branch, so someone
with write access to the repository can open a pull request against another branch that has a
changed CI and publish a valid `test` or `sabotagem` mark. `distros` only accepts a push run, and a
tag never reuses `sabotagem`. A `test` mark means the full matrix: a partial run does not write one.

Comandos:
  chave [--commit X]               imprime a chave do commit (padrao HEAD)
  decidir --saida "$GITHUB_OUTPUT"  job mudanca: `reuso_<camada>=true|false` e `chave=...`
  marcar --saida F --pasta P        job final, so depois do ci_final: `marca_<camada>=true|false`;
                                    grava P/<camada>/marca.txt em cada camada que passou nesta rodada

Entradas pelo ambiente do Actions (GITHUB_EVENT_NAME, GITHUB_REF, GITHUB_REPOSITORY,
GITHUB_REPOSITORY_ID, GITHUB_RUN_ID), e GH_TOKEN para a API. Sem `pull_request_target`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

CAMADAS = ("test", "sabotagem", "distros")
JOB_DA_CAMADA = {"test": "test", "sabotagem": "sabotagem", "distros": "test-distros"}
ARQUIVO_CI = ".github/workflows/ci.yml"
ENTRADA_FORA_DA_CHAVE = b"TODO.md"
HEX_CHAVE = re.compile(r"[0-9a-f]{64}")
HEX_COMMIT = re.compile(r"[0-9a-f]{40}")


class ErroApi(Exception):
    """Falha ao consultar a API do GitHub (rede, permissao, codigo de erro, resposta que nao e JSON)."""


def chave(commit: str = "HEAD", cwd: Path | None = None) -> str:
    """Hash da lista de arquivos do commit, sem a entrada `TODO.md` da raiz."""
    saida = subprocess.run(
        ["git", "ls-tree", "-r", "-z", commit],
        cwd=cwd, capture_output=True, check=True, timeout=60,
    ).stdout
    if not saida:
        raise RuntimeError("arvore vazia ou commit inexistente")
    h = hashlib.sha256()
    for registro in saida.split(b"\0"):
        if not registro:
            continue
        if registro.split(b"\t", 1)[1] == ENTRADA_FORA_DA_CHAVE:
            continue
        h.update(registro + b"\0")
    return h.hexdigest()


def camadas_reusaveis(evento: str, ref: str) -> tuple[str, ...]:
    """Layers that this event may take from another run."""
    if evento == "push" and ref.startswith("refs/tags/"):
        return ("test", "distros")
    return ("test", "sabotagem") if evento in ("push", "pull_request") else ()


def nome_marca(camada: str, chave_: str) -> str:
    return f"verde-{camada}-{chave_}"


def _int(valor) -> int | None:
    return valor if isinstance(valor, int) and not isinstance(valor, bool) else None


def _validar_marca(marca, camada, nome, chave_, repo, repo_id, run_atual, api, chave_de):
    """(True, id da rodada de origem) ou (False, motivo)."""
    if not isinstance(marca, dict):
        return False, "resposta malformada da marca"
    origem_run = marca.get("workflow_run")
    expirada = marca.get("expired")
    if not isinstance(origem_run, dict) or not isinstance(expirada, bool):
        return False, "resposta malformada da marca"
    if marca.get("name") != nome:
        return False, f"nome diferente da marca pedida ({marca.get('name')!r})"
    run_id = _int(origem_run.get("id"))
    repo_origem = _int(origem_run.get("repository_id"))
    repo_cabeca = _int(origem_run.get("head_repository_id"))
    if run_id is None or repo_origem is None or repo_cabeca is None:
        return False, "resposta malformada da marca"
    if expirada:
        return False, "marca expirada"
    if repo_origem != repo_id or repo_cabeca != repo_id:
        return False, "veio de outro repositorio ou de fork"
    if run_id == run_atual:
        return False, "e a propria rodada atual"
    try:
        rodada = api(f"repos/{repo}/actions/runs/{run_id}")
    except ErroApi as exc:
        return False, f"erro da API ao ler a rodada {run_id} ({exc})"
    if not isinstance(rodada, dict):
        return False, "resposta malformada da rodada de origem"
    if rodada.get("path") != ARQUIVO_CI:
        return False, "rodada de outro workflow"
    if rodada.get("conclusion") != "success":
        return False, f"rodada {run_id} nao terminou em success ({rodada.get('conclusion')})"
    if rodada.get("id") != run_id:
        return False, f"the API returned another run id ({rodada.get('id')!r})"
    eventos = ("push",) if camada == "distros" else ("pull_request", "push")
    if rodada.get("event") not in eventos:
        return False, f"run {run_id} came from event {rodada.get('event')!r}"
    commit = rodada.get("head_sha")
    if not isinstance(commit, str) or not HEX_COMMIT.fullmatch(commit):
        return False, f"run {run_id} has an invalid head_sha ({commit!r})"
    try:
        mesma_arvore = chave_de(commit) == chave_
    except Exception as exc:  # fail closed: no origin tree, no reuse
        return False, f"cannot read the tree of origin commit {commit} ({type(exc).__name__})"
    if not mesma_arvore:
        return False, f"origin commit {commit} has another tree"
    return True, run_id


def decidir_camada(camada, chave_, evento, ref, api, repo, repo_id, run_atual, chave_de=chave):
    """(True, 'run N') se a camada pode ser reusada; senao (False, motivo)."""
    if evento == "workflow_dispatch":
        return False, "workflow_dispatch forca tudo"
    if camada not in camadas_reusaveis(evento, ref):
        return False, "a camada nao e reusada neste evento"
    nome = nome_marca(camada, chave_)
    try:
        resposta = api(f"repos/{repo}/actions/artifacts?name={nome}&per_page=100")
    except ErroApi as exc:
        return False, f"erro da API ao listar marcas ({exc})"
    artefatos = resposta.get("artifacts") if isinstance(resposta, dict) else None
    if not isinstance(artefatos, list):
        return False, "resposta malformada da API de artefatos"
    if not artefatos:
        return False, "sem marca"
    motivos = []
    for marca in artefatos:
        ok, info = _validar_marca(marca, camada, nome, chave_, repo, repo_id, run_atual, api, chave_de)
        if ok:
            return True, f"run {info}"
        motivos.append(info)
    return False, motivos[0]


def marcar(needs: dict) -> dict[str, bool]:
    """Camada marcada = o job dela terminou em success nesta rodada (`test`: so com a matriz inteira)."""
    fechou = ((needs.get("mudanca") or {}).get("outputs") or {}).get("fechamento") == "true"
    return {
        camada: (needs.get(JOB_DA_CAMADA[camada]) or {}).get("result") == "success"
        and (fechou or camada != "test")
        for camada in CAMADAS
    }


def _api_gh(caminho: str):
    try:
        saida = subprocess.run(
            ["gh", "api", caminho], capture_output=True, check=True, timeout=60,
        ).stdout
    except subprocess.CalledProcessError as exc:
        raise ErroApi(f"gh api saiu com codigo {exc.returncode}") from exc
    except (OSError, subprocess.SubprocessError) as exc:
        raise ErroApi(type(exc).__name__) from exc
    try:
        return json.loads(saida)
    except ValueError as exc:
        raise ErroApi("resposta nao e JSON") from exc


def _escrever_saida(caminho: str | None, pares: list[tuple[str, str]]) -> None:
    if not caminho:
        return
    with open(caminho, "a", encoding="utf-8") as fh:
        fh.writelines(f"{chave_}={valor}\n" for chave_, valor in pares)


def _cmd_decidir(saida: str | None) -> int:
    evento = os.environ.get("GITHUB_EVENT_NAME", "")
    ref = os.environ.get("GITHUB_REF", "")
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    try:
        repo_id = int(os.environ["GITHUB_REPOSITORY_ID"])
        run_atual = int(os.environ["GITHUB_RUN_ID"])
        ch = chave("HEAD")
    except Exception as exc:  # fail closed: sem chave, roda tudo e o job mudanca nao falha
        print(f"chave indisponivel ({type(exc).__name__}: {exc}); roda tudo")
        for camada in CAMADAS:
            print(f"reuso {camada}: nao (chave indisponivel)")
        _escrever_saida(saida, [(f"reuso_{c}", "false") for c in CAMADAS])
        return 0
    print(f"chave: {ch}")
    pares = [("chave", ch)]
    for camada in CAMADAS:
        try:
            ok, texto = decidir_camada(camada, ch, evento, ref, _api_gh, repo, repo_id, run_atual)
        except Exception as exc:  # fail closed: erro inesperado nao reusa
            ok, texto = False, f"erro inesperado ({type(exc).__name__})"
        print(f"reuso {camada}: {'acerto (' + texto + ')' if ok else 'nao (' + texto + ')'}")
        pares.append((f"reuso_{camada}", "true" if ok else "false"))
    _escrever_saida(saida, pares)
    return 0


def _cmd_marcar(saida: str | None, pasta: str | None) -> int:
    ch = os.environ.get("CHAVE", "")
    run_id = os.environ.get("GITHUB_RUN_ID", "")
    try:
        needs = json.loads(os.environ.get("NEEDS", ""))
        if not isinstance(needs, dict):
            raise TypeError("NEEDS nao e um objeto")
    except (ValueError, TypeError) as exc:
        print(f"marcas: nada (NEEDS invalido: {exc})")
        _escrever_saida(saida, [(f"marca_{c}", "false") for c in CAMADAS])
        return 0
    marcas = marcar(needs)
    if not HEX_CHAVE.fullmatch(ch):
        print("marcas: nada (chave ausente ou invalida)")
        marcas = {camada: False for camada in CAMADAS}
    pares = []
    for camada in CAMADAS:
        ok = marcas[camada]
        if ok and pasta:
            destino = Path(pasta) / camada
            destino.mkdir(parents=True, exist_ok=True)
            (destino / "marca.txt").write_text(f"{nome_marca(camada, ch)} run {run_id}\n", encoding="utf-8")
        print(f"marca {camada}: {'sim' if ok else 'nao'}")
        pares.append((f"marca_{camada}", "true" if ok else "false"))
    _escrever_saida(saida, pares)
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_chave = sub.add_parser("chave")
    p_chave.add_argument("--commit", default="HEAD")
    p_dec = sub.add_parser("decidir")
    p_dec.add_argument("--saida")
    p_mar = sub.add_parser("marcar")
    p_mar.add_argument("--saida")
    p_mar.add_argument("--pasta")
    args = ap.parse_args(argv)
    if args.cmd == "chave":
        print(chave(args.commit))
        return 0
    if args.cmd == "decidir":
        return _cmd_decidir(args.saida)
    return _cmd_marcar(args.saida, args.pasta)


if __name__ == "__main__":
    sys.exit(main())
