#!/usr/bin/env python3
"""Decides what a CI run has to prove: mode, full matrix or not, sabotage matrix and CVE check.

- `fechamento`: the full matrix (Windows and both Pythons). Everything except a draft pull request, a
  manual run in mode `testes` and the daily run. GitHub does not merge a draft, so leaving the draft
  state is what closes a pull request.
- `base`: newest green run of the branch, then of main, whose commit is an ancestor of HEAD. A closing
  run only trusts closing runs, told apart by the name of their final job (CI_FINAL). None: everything runs.
- `sabotagem`: the files of the autopilot guard (GUARDA) changed since the base or anywhere in the pull
  request, or it is a tag.
- `cve`: dependency, image or the check itself changed in the pull request; always on a tag, a manual
  run, the daily run and a push to main that is not text only.
- `watchcode`, `eficacia`, `manter_ligado`: the shell suite of the skill. In a run that does not close, only when
  its files changed since the base (SUITES).
- `modo`: `cve` in the daily run (no tests); otherwise `md` or `completo`, by the rules below.

`md` (leve: so texto, roda os testes que citam o texto mudado) ou `completo`. Regras (fail closed; todo motivo sai impresso):
- Arquivo que casa com a LISTA DE PULO nao gera teste nem entra no plano: TODO.md, .claude/**,
  evals/**/*.md, docs/(campanha|auditoria|submission|superpowers)/** (qualquer arquivo nessas pastas).
  E a mesma lista que o CI ja pulava no main.
- Qualquer outro arquivo que nao e .md -> `completo`.
- .md em .github/, .claude-plugin/, bin/ ou hooks/, ou lido pela guarda -> `completo` (CI,
  configuracao e produto).
- Diff vazio, erro do git, base ausente ou invalida, ou qualquer excecao -> `completo`.
- Modo `md`: o plano tem os testes que citam o nome de cada .md relevante (texto) e os gates que
  leem agents/, skills/*/SKILL.md, docs/house e a raiz. Sem nenhum .md relevante, o plano e vazio.
- Seguranca e privacidade: o job `privacidade` e o `secrets-scan` rodam sempre. A seguranca roda
  na matriz completa; no modo md so entra quando um teste de seguranca cita o .md mudado.

Uso:
  python3 scripts/ci_selecao.py --saida "$GITHUB_OUTPUT"   (job mudanca; le o evento do ambiente)
  python3 scripts/ci_selecao.py --base <sha> --listar      (job md; sai 2 se nao for md)

--saida grava uma linha por decisao. --listar imprime o plano: `pytest <arquivos>` (uma linha),
`shell <arquivo>` e `script <comando>`. As decisoes e o motivo vao para o stderr.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

from ci_reuso import _api_gh

RAIZ = Path(__file__).resolve().parent.parent
SHA = re.compile(r"[0-9a-f]{40}")

# Names of the final job in ci.yml. The name is what tells a closing run from a partial one.
CI_FINAL = "CI final (confere o modo decidido)"
CI_PARCIAL = "CI parcial (falta o fechamento)"
TETO_DE_RODADAS = 10  # runs opened in the API per branch

# What the guard and its sabotage matrix import and read. test_ci_selecao.py follows their
# imports and paths in the code, and fails when a file is missing here.
GUARDA = re.compile(
    r"hooks/autopilot_.+|hooks/hooks\.json|hooks/tests/(conftest|ci_plataforma|.*autopilot.*)\.py"
    r"|skills/autopilot/(references/flag-v2\.md|tests/.+)|pytest\.ini", re.DOTALL)
# Dependencies, images (the digests are in ci.yml) and the CVE check itself.
DEPENDENCIA = re.compile(r"(.*/)?requirements[^/]*\.txt|\.github/.+|scripts/ci_selecao\.py", re.DOTALL)

# Suites of one skill, and what each one reads outside its folder. A change to the CI itself, to pytest.ini or
# to the test dependencies runs them all.
SUITES = {nome: re.compile(rf"({pastas}|\.github|scripts/ci_.+|pytest\.ini|requirements-dev\.txt)(/.+)?", re.DOTALL) for nome, pastas in {
    "watchcode": "skills/watchcode",
    "eficacia": r"skills/eficacia|skills/autopilot|hooks|\.claude-plugin",
    "manter_ligado": "skills/manter_ligado",
}.items()}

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


def ancestral(sha: str) -> bool:
    return bool(SHA.fullmatch(sha)) and subprocess.run(
        ["git", "merge-base", "--is-ancestor", sha, "HEAD"],
        cwd=RAIZ, capture_output=True, timeout=60,
    ).returncode == 0


def ultimo_verde(repo: str, ramo: str, eventos: tuple[str, ...], jobs_finais: tuple[str, ...]) -> str:
    """Commit of the newest green run of the branch that is an ancestor of HEAD; empty if none."""
    rodadas = _api_gh(f"repos/{repo}/actions/workflows/ci.yml/runs"
                      f"?branch={quote(ramo, safe='')}&status=success&per_page=100")["workflow_runs"]
    servem = [r for r in rodadas if r["event"] in eventos and ancestral(r["head_sha"])]
    for r in servem[:TETO_DE_RODADAS]:
        jobs = _api_gh(f"repos/{repo}/actions/runs/{int(r['id'])}/jobs?per_page=100")["jobs"]
        if any(j["name"] in jobs_finais and j["conclusion"] == "success" for j in jobs):
            return r["head_sha"]
    return ""


def achar_base(repo: str, evento: str, ref: str, ramo: str, fecha: bool) -> str:
    """Commit to compare with. Empty: nothing proven, or an event that always runs everything."""
    if ref.startswith("refs/tags/") or (evento == "workflow_dispatch" and fecha):
        return ""
    try:
        base = ""
        if evento == "pull_request" or ref != "refs/heads/main":
            finais = (CI_FINAL,) if fecha else (CI_FINAL, CI_PARCIAL)
            base = ultimo_verde(repo, ramo, ("pull_request", "workflow_dispatch"), finais)
        return base or ultimo_verde(repo, "main", ("push",), (CI_FINAL,))
    except Exception as exc:  # fail closed: no base, everything runs
        print(f"base: {type(exc).__name__}", file=sys.stderr)
        return ""


def arquivos_mudados(base: str) -> list[str]:
    """Caminhos entre base e HEAD, sem renomeio: um renomeio vira apagar + criar (ambos contam)."""
    if not SHA.fullmatch(base or ""):
        raise Completo("base ausente ou invalida")
    try:
        saida = subprocess.run(
            ["git", "diff", "--name-only", "--no-renames", "-z", base, "HEAD"],
            cwd=RAIZ, capture_output=True, check=True, timeout=60,
        ).stdout.decode("utf-8", "surrogateescape")
    except (OSError, subprocess.SubprocessError) as exc:
        raise Completo(f"git erro ({type(exc).__name__})") from exc
    return [p for p in saida.split("\0") if p]


def tocou(padrao: re.Pattern[str], base: str) -> bool:
    """True when a changed file matches, or when the change cannot be read."""
    try:
        return any(padrao.fullmatch(nome) for nome in arquivos_mudados(base))
    except Completo:
        return True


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

    for nome in pytest_arqs | shell_arqs:  # each one becomes an argument in the md job
        if not re.fullmatch(r"[\w./-]+", nome, re.ASCII):
            raise Completo(f"nome de teste incomum: {nome}")

    linhas = []
    if pytest_arqs:
        linhas.append("pytest " + " ".join(sorted(pytest_arqs)))
    linhas += [f"shell {arq}" for arq in sorted(shell_arqs)]
    linhas += [f"script {cmd}" for cmd in sorted(scripts)]
    return linhas


def decidir(base: str) -> tuple[str, str, list[str]]:
    """Devolve (modo, motivo, plano). Qualquer excecao inesperada vira completo."""
    try:
        paths = arquivos_mudados(base)
        if not paths:
            raise Completo("diff vazio")
        relevantes = []
        for rel in paths:
            if LISTA_DE_PULO.match(rel):
                continue
            if not rel.endswith(".md"):
                raise Completo(f"arquivo fora de .md e fora da lista de pulo: {rel}")
            if rel.startswith(MD_QUE_E_CODIGO) or GUARDA.fullmatch(rel):
                raise Completo(f"md sob pasta de CI, configuracao ou produto: {rel}")
            relevantes.append(rel)
        linhas = plano(relevantes)
    except Completo as exc:
        return "completo", str(exc), []
    except Exception as exc:  # fail closed: qualquer erro roda o diff completo
        return "completo", f"erro na decisao ({type(exc).__name__}: {exc})", []
    motivo = f"leve: {len(paths)} arquivo(s), {len(relevantes)} relevante(s) de .md, {len(linhas)} linha(s) de plano"
    return "md", motivo, linhas


def decisao(env) -> dict[str, str]:
    """Every output of the job mudanca. Only an explicit small run gets less than everything."""
    evento, ref = env.get("EVENTO", ""), env.get("REF", "")
    if evento == "schedule":
        return {"modo": "cve", "fechamento": "false", "sabotagem": "false", "cve": "true",
                **dict.fromkeys(SUITES, "false"), "base": "", "motivo": "daily run: only the CVE check"}
    fecha = not (evento == "pull_request" and env.get("RASCUNHO") == "true"
                 or evento == "workflow_dispatch" and env.get("MODO_MANUAL") == "testes")
    base = achar_base(env.get("GITHUB_REPOSITORY", ""), evento, ref, env.get("RAMO", ""), fecha)
    modo, motivo, _ = decidir(base)
    sabotagem = ref.startswith("refs/tags/") or tocou(GUARDA, base)
    if evento == "pull_request":  # the whole pull request, not only what changed since the last green
        pr_base = env.get("PR_BASE", "")
        cve = tocou(DEPENDENCIA, pr_base)
        sabotagem = sabotagem or tocou(GUARDA, pr_base)
    else:
        cve = not (evento == "push" and ref == "refs/heads/main" and modo == "md")
    logico = {"fechamento": fecha, "cve": cve, "sabotagem": sabotagem,
              **{nome: fecha or tocou(padrao, base) for nome, padrao in SUITES.items()}}
    return {"modo": modo, **{n: str(v).lower() for n, v in logico.items()}, "base": base, "motivo": motivo}


def limpar(texto: str) -> str:
    """One ASCII line that the runner does not read as a command (it obeys `##[` anywhere)."""
    return " ".join(texto.split()).encode("ascii", "backslashreplace").decode().replace("##[", "# #[")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default="", help="SHA da base, so para --listar")
    acao = ap.add_mutually_exclusive_group(required=True)
    acao.add_argument("--saida", help="arquivo (GITHUB_OUTPUT) onde gravar as decisoes")
    acao.add_argument("--listar", action="store_true", help="imprime o plano; sai 2 se o modo nao for md")
    args = ap.parse_args(argv)

    if args.saida:
        linhas = [f"{nome}={limpar(valor)}" for nome, valor in decisao(os.environ).items()]
        print("\n".join(linhas), file=sys.stderr)
        with open(args.saida, "a", encoding="utf-8") as fh:
            fh.write("\n".join(linhas) + "\n")
        return 0
    modo, motivo, plano_linhas = decidir(args.base)
    print(f"modo: {modo}\nmotivo: {limpar(motivo)}", file=sys.stderr)
    if modo != "md":
        print("ERRO: --listar pedido, mas o modo decidido nao e md", file=sys.stderr)
        return 2
    print("\n".join(plano_linhas))
    return 0


if __name__ == "__main__":
    sys.exit(main())
