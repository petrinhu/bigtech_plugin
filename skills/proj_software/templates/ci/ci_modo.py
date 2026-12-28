"""Decides what this CI run has to test and, at the end, checks that it was tested.

Copy to `.github/ci_modo.py`. Standard library only, Python 3.11 or newer. Commands:
  decidir   writes `testes` (`false`, `tudo` or one file per line), `fechamento`, `cve`, `motivo` and
            `base` (the proven commit; empty when something forces everything)
  conferir  final job: fails when a job failed, or was expected and did not pass

A commit is proven for a job when it is an ancestor of HEAD and that job, not only the run, ended
in success on it. Only what changed since is tested. Any doubt (no proof, API down, shallow clone,
.github/ touched since) runs everything.
"""

import functools
import json
import os
import re
import subprocess
import sys
import unicodedata
import uuid
from pathlib import Path, PurePosixPath

# What the project adjusts. Patterns: `dir/` is everything under it, `*` stops at the slash and
# `**/` is any depth. Without `**/` the pattern counts from the root.
FORA = ("TODO.md",)  # no test reads it: changing it runs nothing
CVE = (  # dependencies, images and the CI: in a PR, only these call for the CVE check
    ".github/", "**/requirements*.txt", "**/requirements/*.txt", "**/pyproject.toml",
    "**/setup.*", "**/*.lock", "**/package*.json", "**/pnpm-lock.yaml", "**/composer.json",
    "**/vcpkg*.json", "**/conanfile.*", "**/.gitmodules", "**/*compose*.y*ml", "**/*Dockerfile*",
    "**/Containerfile*", "**/osv-scanner.toml",
)
TUDO = CVE + (  # changing it runs every test
    "**/CMakeLists.txt", "**/*.cmake", "**/CMake*Presets.json", "**/conftest.py", "**/pytest.ini",
    "**/tox.ini", "**/phpunit*.xml*", "**/vite*.config.*", "**/tsconfig*.json",
    "**/__init__.py", "**/__main__.py",  # imported by the name of the folder
)
TESTES = ("tests/**/test_*.py",)
APOIO = ("**/test*/", "**/__tests__/", "**/conftest.py")  # helpers of the tests
SELECIONA = False  # True: run only the test files that cite what changed
TEM_FECHAMENTO = True  # False when the project deleted the `fechamento` job
TRABALHOS = ("modo", "cve", "testes", "fechamento")
# Tool settings that name files without reading them, and this script.
NAO_LEEM = ("**/.git*", "**/.dockerignore", ".claude/", ".github/ci_modo.py")


class RodaTudo(Exception):
    """Something requires, or may require, the whole suite."""


def rodar(*comando: str) -> str:
    return os.fsdecode(subprocess.run(comando, capture_output=True, check=True, timeout=60).stdout)


@functools.cache
def casa(nome: str, padroes: tuple[str, ...]) -> bool:
    troca = {"**/": "(?:.*/)?", "**": ".*", "*": "[^/]*"}
    partes = (re.split(r"(\*\*/|\*\*|\*)", re.sub("/$", "/**", p)) for p in padroes)
    regex = "|".join("".join(troca.get(p) or re.escape(p) for p in parte) for parte in partes)
    return bool(re.fullmatch(regex, nome, re.DOTALL))


def eh_texto(nome: str) -> bool:
    """Known kinds only: code, or an unknown file, is not text even inside docs/."""
    return bool(re.search(r"\.md\Z|^docs/.*\.(txt|rst|png|jpe?g|gif|svg|webp|pdf)\Z", nome.lower()))


def ler_leitores() -> dict[str, str]:
    """Content of every tracked file that could read another one: tests, helpers, code."""
    leitores = {}
    for nome in rodar("git", "ls-files", "-z").split("\0")[:-1]:
        if casa(nome, FORA + NAO_LEEM) or (eh_texto(nome) and not casa(nome, TESTES)):
            continue
        if os.path.islink(nome):
            leitores[nome] = os.readlink(nome)
        elif os.path.isfile(nome):
            leitores[nome] = unicodedata.normalize("NFC", Path(nome).read_text("utf-8", "replace"))
    return leitores


@functools.cache
def citacao(nome: str, em_teste: bool) -> re.Pattern[str]:
    """How a reader cites the file: its name, one of its folders or, in a test, its suffix."""
    caminho = PurePosixPath(unicodedata.normalize("NFC", nome))
    termos = [rf"(?<!\w){re.escape(caminho.name)}(?!\w)"]
    if em_teste:  # in the product, `.md` is a kind of file it handles, not this file
        termos.append(rf"[*}}\"'\\]{re.escape(caminho.suffix or caminho.name)}(?!\w)")
    if not eh_texto(nome):  # code is cited by module name
        termos.append(rf"(?<!\w){re.escape(caminho.stem)}(?!\w)")
    # A folder counts in a path, in quotes or at the end of a line (`cd book`, `source: book`).
    # `docs` cites all below it; `docs/content`, not the rest of docs/; `docs/cap` + n, cap01.md.
    for pasta, abaixo in zip(map(re.escape, caminho.parts), caminho.parts[1:]):
        inicio = "|".join(re.escape(abaixo[:n + 1]) for n in range(len(abaixo)))
        termos.append(rf"(?:[\"'`/\\]{pasta}(?!\w)|(?<!\w){pasta}(?=/|\s*$))"
                      rf"(?:(?!/\w)|/(?:{inicio})(?!\w))")
    return re.compile("|".join(termos), re.IGNORECASE | re.MULTILINE)


def mudados(intervalo: str) -> list[str]:
    return rodar("git", "diff", "--name-only", "--no-renames", "--no-ext-diff",
                 "--ignore-submodules=none", "-z", intervalo).split("\0")[:-1]


def testes_de(nome: str, leitores: dict[str, str]) -> set[str]:
    """Tests that a changed file requires; RodaTudo when they cannot be told apart."""
    eh_teste = casa(nome, TESTES)
    codigo = eh_teste or not eh_texto(nome)
    if casa(nome, FORA) and not casa(nome, TUDO):
        return set()
    if casa(nome, TUDO):
        raise RodaTudo(f"{nome!r} changed")
    if codigo and not SELECIONA:
        return {"tudo"}
    quem = {n for n, conteudo in leitores.items()
            if citacao(nome, casa(n, TESTES + APOIO)).search(conteudo)} - {nome}
    escolhidos = {n for n in quem if casa(n, TESTES)}
    if quem - escolhidos or (quem and not SELECIONA):
        raise RodaTudo(f"{nome!r} is cited by {min(quem - escolhidos or quem)!r}")
    if eh_teste and nome in leitores:  # a deleted test cannot run; the ones that cite it can
        escolhidos.add(nome)
    if not escolhidos and codigo:
        raise RodaTudo(f"no test cites {nome!r}")
    return escolhidos


def pedidos_desde(base: str, leitores: dict[str, str]) -> set[str]:
    """Tests required by what changed between a proven commit and HEAD."""
    # By history, not by content: a workflow weakened and then restored also voids the proof.
    if rodar("git", "rev-list", "-1", "--no-merges", "--full-history", f"{base}..HEAD",
             "--", ".github/"):
        raise RodaTudo(f".github/ was touched after {base}")
    return set().union(*(testes_de(nome, leitores) for nome in mudados(f"{base}..HEAD")))


def verdes() -> list[dict]:
    """The latest runs that ended green, `final` included."""
    return json.loads(rodar("gh", "run", "list", "--workflow", "ci.yml", "--limit", "100",
                            "--status", "success", "--json", "databaseId,headSha,event"))


def avaliar(trabalho: str, *linha: str) -> tuple[str, str, str]:
    """(`testes` value, reason, proven commit) for a job, from the proofs of that same job."""
    rodadas: dict[str, list[int]] = {}
    @functools.cache
    def passou(rodada: int) -> bool:
        if passou.cache_info().currsize == 20:
            raise RodaTudo("too many runs without proof")
        # A matrix job appears as `name (leg)`; every leg has to be green, and skipped is not.
        trabalhos = json.loads(rodar("gh", "run", "view", str(rodada), "--json", "jobs"))["jobs"]
        return {t["conclusion"] for t in trabalhos
                if t["name"] == trabalho or t["name"].startswith(f"{trabalho} (")} == {"success"}
    try:
        if rodar("git", "rev-parse", "--is-shallow-repository").strip() != "false":
            raise RodaTudo("shallow clone")
        for r in verdes():
            if r["event"] != "schedule":
                rodadas.setdefault(r["headSha"], []).append(r["databaseId"])
        leitores = ler_leitores()
        for commit in filter(rodadas.get, rodar("git", "rev-list", "HEAD").split()):
            try:
                pedidos = pedidos_desde(commit, leitores)
            except RodaTudo:
                continue
            if not pedidos and any(map(passou, rodadas[commit])):
                return "", f"already proven at {commit}", commit
        # A merge that reused a proof tested nothing: in a PR, the base is the commit it reused.
        for commit in filter(rodadas.get, rodar("git", "rev-list", *linha, "HEAD").split()):
            if any(map(passou, rodadas[commit])):
                pedidos = pedidos_desde(commit, leitores)
                if "tudo" in pedidos:
                    return "tudo", f"code changed since {commit}", commit
                lista = "\n".join(f"./{p}" for p in sorted(pedidos))
                if not re.fullmatch(r"[\w ./+\n-]+", lista):
                    raise RodaTudo("a name that is unusual in a shell")
                return lista, f"changed since {commit}", commit
        raise RodaTudo("no proven commit")
    except Exception as erro:  # RodaTudo or any trouble: runs everything, never skips
        return "tudo", f"{type(erro).__name__}: {erro}", ""


def quer_cve(evento: str, ref: str, base: str) -> bool:
    """Never looks at proofs: the vulnerability database changes without the code changing."""
    if ref.startswith("refs/tags/") or evento != "push" and (evento != "pull_request" or not base):
        return True
    try:
        if evento == "push":
            diaria = rodar("gh", "run", "list", "--workflow", "ci.yml", "--event", "schedule",
                           "--limit", "1", "--json", "conclusion")
            if any(r["conclusion"] != "success" for r in json.loads(diaria)):
                return True  # a flaw published after the last green push
            # Since the last green push: a text after a red one must not look green.
            bons = {r["headSha"] for r in verdes() if r["event"] != "pull_request"}
            base = next(filter(bons.__contains__,
                               rodar("git", "rev-list", "--first-parent", "HEAD^").split()))
        return any(casa(nome, CVE) or (evento == "push" and not eh_texto(nome))
                   for nome in mudados(f"{base}...HEAD"))
    except Exception:  # no green push, unknown base, API down: runs
        return True


def decidir(env) -> dict[str, str]:
    evento, ref = env.get("GITHUB_EVENT_NAME", ""), env.get("GITHUB_REF", "")
    fecha = env.get("MODO") == "completo"  # only a manual run has it
    if evento in ("schedule", "workflow_dispatch"):  # the daily run is only for the CVE check
        testes, motivo, base = "" if evento == "schedule" else "tudo", evento, ""
    else:
        principal = ("--first-parent",) if evento == "push" else ()  # main: only its own line
        testes, motivo, base = avaliar("testes", *principal)
    if evento == "push":  # ci.yml limits it to the main branch and tags
        pedidos, porque, _ = avaliar("fechamento", *principal)
        fecha, motivo = bool(pedidos), f"{motivo}; fechamento: {porque}"
    return {"testes": testes or "false", "fechamento": "true" if fecha and TEM_FECHAMENTO else "false",
            "cve": "true" if quer_cve(evento, ref, env.get("BASE", "")) else "false",
            # A file name must not become a runner command: `##[add-mask]` could erase `testes`.
            "base": base, "motivo": " ".join(motivo.split()).replace("##[", "# #[")}


def conferir(needs: dict) -> list[str]:
    """Problems found in the results of the jobs (empty: approved)."""
    fins = {nome: dados["result"] for nome, dados in needs.items()}
    saidas = needs.get("modo", {}).get("outputs", {})  # GitHub omits an empty or masked output
    dispensados = {n for n in TRABALHOS[1:] if saidas.get(n) == "false"}
    problemas = [f"{n}: {fins.get(n, 'absent')}" for n in sorted({*fins, *TRABALHOS})
                 if fins.get(n) not in ("success", "skipped", None)[:3 if n in dispensados else 1]]
    if not all(map(saidas.get, ("testes", "fechamento", "cve"))):
        problemas.append("modo: wrote no decision")
    if TEM_FECHAMENTO != ("fechamento" in needs):
        problemas.append("TEM_FECHAMENTO in ci_modo.py disagrees with the `needs` of `final`")
    return problemas


def main(argv: list[str]) -> int:
    if argv == ["conferir"]:
        problemas = conferir(json.loads(os.environ["NEEDS"]))
        print("\n".join(problemas) or "every expected job passed")
        return 1 if problemas else 0
    if argv != ["decidir"]:
        sys.exit("usage: ci_modo.py decidir | conferir")
    fim = uuid.uuid4().hex  # unpredictable, so a value cannot close its own block
    with open(os.environ.get("GITHUB_OUTPUT", os.devnull), "a", encoding="utf-8") as arquivo:
        for nome, valor in decidir(os.environ).items():
            print(f"{nome}: {valor or '(nothing)'}")
            arquivo.write(f"{nome}<<{fim}\n{valor}\n{fim}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
