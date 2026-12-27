#!/usr/bin/env python3
"""Decide o modo da CI: `md` (leve: so texto, roda os testes que citam o texto mudado) ou `completo`.

Regras (fail closed; todo motivo sai impresso):
- Arquivo que casa com a LISTA DE PULO nao gera teste nem entra no plano: TODO.md, .claude/**,
  evals/**/*.md, docs/(campanha|auditoria|submission|superpowers)/** (qualquer arquivo nessas pastas).
  E a mesma lista que o CI ja pulava no main.
- Qualquer outro arquivo que nao e .md -> `completo`.
- .md em .github/, .claude-plugin/, bin/ ou hooks/ -> `completo` (CI, configuracao e produto).
- Diff vazio, erro do git, base ausente ou invalida, ou qualquer excecao -> `completo`.
- Modo `md`: o plano tem os testes que citam o nome de cada .md relevante (texto) e os gates que
  leem agents/, skills/*/SKILL.md, docs/house e a raiz. Sem nenhum .md relevante, o plano e vazio.
- Seguranca e privacidade: o job `privacidade` e o `secrets-scan` rodam sempre. A seguranca roda
  na matriz completa; no modo md so entra quando um teste de seguranca cita o .md mudado.

Uso:
  python3 scripts/ci_selecao.py --base <sha> --saida "$GITHUB_OUTPUT"   (job mudanca)
  python3 scripts/ci_selecao.py --base <sha> --listar                   (job md; sai 2 se nao for md)

--saida grava `modo=md|completo` e `motivo=...` (uma linha). --listar imprime o plano:
`pytest <arquivos>` (uma linha), `shell <arquivo>` e `script <comando>`. Modo e motivo vao para o stderr.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SHA = re.compile(r"[0-9a-f]{40}")

# Lista de pulo: a mesma que o CI ja pulava no main. Esses arquivos nao geram teste.
LISTA_DE_PULO = re.compile(
    r"^(TODO\.md|\.claude/.+|evals/.+\.md|docs/(campanha|auditoria|submission|superpowers)/.+)$"
)
# .md sob estas pastas muda CI, configuracao ou produto: roda o diff completo.
MD_QUE_E_CODIGO = (".github/", ".claude-plugin/", "bin/", "hooks/")

# Leitores por glob (grep nao acha): agents/*.md, skills/*/SKILL.md, docs/house e a raiz.
COMANDOS_AGENTES_E_SKILLS = (
    "script scripts/smoke_offline.py",
    "script scripts/check_semantic_drift.py",
    "pytest scripts/tests/test_neutralidade_regras_usuario.py",
)
COMANDOS_RAIZ_E_DOCS_HOUSE = (
    "script scripts/gate_sync_house.py --check",
    "script scripts/check_semantic_drift.py",
    "pytest scripts/tests/test_sync_house.py",
)
PASTAS_IGNORADAS = {".git", "__pycache__", "node_modules"}


class Completo(Exception):
    """Motivo para rodar o diff completo. Nao e erro: e a decisao segura."""


def arquivos_mudados(base: str) -> list[str]:
    """Caminhos entre base e HEAD, sem renomeio: um renomeio vira apagar + criar (ambos contam)."""
    try:
        saida = subprocess.run(
            ["git", "diff", "--name-only", "--no-renames", "-z", base, "HEAD"],
            cwd=RAIZ, capture_output=True, check=True, timeout=60,
        ).stdout.decode("utf-8", "surrogateescape")
    except (OSError, subprocess.SubprocessError) as exc:
        raise Completo(f"git erro ({type(exc).__name__})") from exc
    return [p for p in saida.split("\0") if p]


def arquivos(padrao_nome: str) -> list[str]:
    """Caminhos relativos de todos os arquivos cujo nome bate (os.walk, sem seguir links)."""
    achados = []
    for raiz, pastas, nomes in os.walk(RAIZ):
        pastas[:] = [p for p in pastas if p not in PASTAS_IGNORADAS]
        for nome in nomes:
            if re.fullmatch(padrao_nome, nome):
                achados.append(Path(raiz, nome).relative_to(RAIZ).as_posix())
    return achados


def testes_que_citam(nome_md: str) -> list[str]:
    """test_*.py e test_*.sh cujo texto contem o nome do .md.

    Casamento pelo nome (basename), e nao pelo final do caminho: os testes leem SKILL.md e
    README.md por caminho relativo (`$DIR/SKILL.md`), e o final do caminho nao aparece no texto.
    Casar so pelo final deixaria esses testes de fora; por isso o nome inteiro e a escolha segura.
    """
    citam = []
    for rel in arquivos(r"test_.+\.(py|sh)"):
        texto = (RAIZ / rel).read_text(encoding="utf-8", errors="replace")
        if nome_md in texto:
            citam.append(rel)
    return citam


def plano(relevantes: list[str]) -> list[str]:
    """Linhas do plano do modo md. Vazio se nao ha .md relevante."""
    pytest_arqs: set[str] = set()
    shell_arqs: set[str] = set()
    scripts: set[str] = set()

    def somar(comandos: tuple[str, ...]) -> None:
        for cmd in comandos:
            tipo, alvo = cmd.split(" ", 1)
            (pytest_arqs if tipo == "pytest" else scripts).add(alvo)

    for rel in relevantes:
        for citado in testes_que_citam(Path(rel).name):
            (pytest_arqs if citado.endswith(".py") else shell_arqs).add(citado)
        if re.fullmatch(r"agents/[^/]+\.md", rel) or re.fullmatch(r"skills/[^/]+/SKILL\.md", rel):
            somar(COMANDOS_AGENTES_E_SKILLS)
        if "/" not in rel or rel.startswith("docs/house/"):
            somar(COMANDOS_RAIZ_E_DOCS_HOUSE)

    linhas = []
    if pytest_arqs:
        linhas.append("pytest " + " ".join(sorted(pytest_arqs)))
    linhas += [f"shell {arq}" for arq in sorted(shell_arqs)]
    linhas += [f"script {cmd}" for cmd in sorted(scripts)]
    return linhas


def decidir(base: str) -> tuple[str, str, list[str]]:
    """Devolve (modo, motivo, plano). Qualquer excecao inesperada vira completo."""
    try:
        if not SHA.fullmatch(base or ""):
            raise Completo("base ausente ou invalida")
        paths = arquivos_mudados(base)
        if not paths:
            raise Completo("diff vazio")
        relevantes = []
        for rel in paths:
            if LISTA_DE_PULO.match(rel):
                continue
            if not rel.endswith(".md"):
                raise Completo(f"arquivo fora de .md e fora da lista de pulo: {rel}")
            if rel.startswith(MD_QUE_E_CODIGO):
                raise Completo(f"md sob pasta de CI, configuracao ou produto: {rel}")
            relevantes.append(rel)
        linhas = plano(relevantes)
    except Completo as exc:
        return "completo", str(exc), []
    except Exception as exc:  # fail closed: qualquer erro roda o diff completo
        return "completo", f"erro na decisao ({type(exc).__name__}: {exc})", []
    motivo = f"leve: {len(paths)} arquivo(s), {len(relevantes)} relevante(s) de .md, {len(linhas)} linha(s) de plano"
    return "md", motivo, linhas


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default="", help="SHA da base (vazio ou invalido roda o completo)")
    ap.add_argument("--saida", help="arquivo (GITHUB_OUTPUT) onde gravar modo e motivo")
    ap.add_argument("--listar", action="store_true", help="imprime o plano; sai 2 se o modo nao for md")
    args = ap.parse_args(argv)

    modo, motivo, plano_linhas = decidir(args.base)
    motivo = " ".join(motivo.split())
    print(f"modo: {modo}", file=sys.stderr)
    print(f"motivo: {motivo}", file=sys.stderr)
    if args.saida:
        with open(args.saida, "a", encoding="utf-8") as fh:
            fh.write(f"modo={modo}\nmotivo={motivo}\n")
    if args.listar:
        if modo != "md":
            print("ERRO: --listar pedido, mas o modo decidido nao e md", file=sys.stderr)
            return 2
        print("\n".join(plano_linhas))
    return 0


if __name__ == "__main__":
    sys.exit(main())
