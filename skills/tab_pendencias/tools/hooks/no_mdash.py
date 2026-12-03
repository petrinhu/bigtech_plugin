#!/usr/bin/env python3
"""
<config>/hooks/no_mdash.py

Blocks em-dash (U+2014) and en-dash (U+2013) ONLY in content that the
end user will read rendered: HTML pages, README.md and
CHANGELOG.md (project showcase), and public doc files inside
folders that serve static content (e.g. `public_html/`, `public/`,
`docs/site/`, `site/`).

DOES NOT block internal content:
- Source code (.php, .js, .ts, .tsx, .jsx, .css, .py, .sh, .go, .rs,
  .cpp, .h, .hpp, .qml, .java, .kt, .rb, .pl, .lua, .sql, .yml, .yaml,
  .toml, .json, .ini, .conf, .htaccess, .env, .gitignore, .lock).
- Internal docs (TODO.md, MEMORY.md, CLAUDE.md, AGILE.md, AGENTS.md,
  GEMINI.md), files under the config dir, under `docs/auditoria/`,
  `docs/superpowers/`, `docs/lgpd/`, `tests/`, `.githooks/`, `vendor/`,
  `node_modules/`, `.git/`.
- String literals inside code (simple scope by extension; manual
  review covers the UI string case with an em-dash).

Triggers PreToolUse on Write/Edit/MultiEdit. Returns exit 2 (block +
shows stderr to the agent) when it detects a user-facing file. The agent
rewrites it using a comma, semicolon, colon, parentheses or a plain
hyphen, as the case calls for.

The prohibition has always been about punctuation in text someone reads. A block
marked between GLYPH_BLOCK_START and GLYPH_BLOCK_END is not read text: it is
glyph art (e.g. a hex-dump wall, or a font catalog grid in a broken terminal
mockup). strip_glyph_blocks() removes from the content ONLY the matched
opening+closing pairs, before counting.
An opening without a matching closing is fail-closed: nothing is removed
from there on, and the text keeps being counted normally.

Specific exceptions (even in user-facing files):
- content inside literal URLs (http and https forms)
- content inside matched GLYPH_BLOCK_START/GLYPH_BLOCK_END pairs
- files whose name contains "no_mdash" or "no-mdash" (rule tests)
- binary files

Per-project opt-in: a .no_mdash.json file at the repo root lists the public docs
(see ARQUIVO_OPTIN and carregar_optin). The two hooks (this one and the pre-commit
one) share these functions, so they decide the same way. Without the file,
the rule is the usual one. Invalid JSON warns and follows the default rule.

Usage (in the settings.json of your Claude Code config dir):
{
  "hooks": {
    "PreToolUse": [
      { "matcher": "Write|Edit|MultiEdit",
        "hooks": [{"type": "command", "command": "python3 <path>/no_mdash.py"}] }
    ]
  }
}
"""
import hashlib
import json
import os
import sys
import re
import time

_AQUI = os.path.dirname(os.path.abspath(__file__))
# E/S confinada (SEC-ES1): o modulo e o gate de git ficam em tools/, um nivel acima.
sys.path.insert(0, os.path.normpath(os.path.join(_AQUI, "..")))
import es_confinada as es  # noqa: E402
import git_cru  # noqa: E402

EM_DASH = "\u2014"
EN_DASH = "\u2013"

# Glyph-block markers: a matched pair that delimits character art (not read
# text). Only the matched pair is removed before counting; an opening without a
# closing is fail-closed (see strip_glyph_blocks).
GLYPH_BLOCK_START = "<!-- no-mdash:glifos:inicio -->"
GLYPH_BLOCK_END = "<!-- no-mdash:glifos:fim -->"

URL_RE = re.compile(r"https?://\S+")

# Public doc extensions rendered to the user (HTML is always user-facing).
PUBLIC_HTML_EXT = (".html", ".htm", ".xhtml")

# Doc basenames that are the project's showcase (README, CHANGELOG, LICENSE,
# CONTRIBUTING etc.). These .md files are read by outside people on GitHub.
PUBLIC_DOC_BASENAMES = {
    "README.md",
    "CHANGELOG.md",
    "CONTRIBUTING.md",
    "CONTRACT.md",
    "SECURITY.md",
    "CODE_OF_CONDUCT.md",
    "LICENSE.md",
}

# Folders under which any .md/.txt becomes public content (served to the
# end user). Substring match on the absolute path.
PUBLIC_PATH_FRAGMENTS = (
    "/public_html/",
    "/public/",
    "/site/",
    "/docs/site/",
    "/dist/",
    "/build/",
    # narrative canon: prose goes to a published book
    "/docs/narrative/",
    "/docs/book/",
)

# Basenames that are a SUPREME CANON EXCEPTION inside PUBLIC_PATH_FRAGMENTS
# (memo project_em_dash_excecao: in-world-docs prose, authored in-character).
PUBLIC_PATH_EXCEPTIONS = (
    "in-world-docs.md",
)

# Per-project opt-in: the ARQUIVO_OPTIN file at the repo root lists that project's
# public docs, in the format {"publico": ["docs/api-conventions.md",
# "docs/guia/"]}. An entry ending in a slash matches the whole folder; without one,
# it matches only that exact file. Without the file, nothing changes.
ARQUIVO_OPTIN = ".no_mdash.json"

# File extensions the opt-in may promote to public (code never qualifies).
DOC_EXT = (".md", ".txt", ".html", ".htm", ".xhtml")

# Explicitly internal folders (memory, hooks, templates, private audits,
# dependencies, tests). Even a .md under these folders is internal.
INTERNAL_PATH_FRAGMENTS = (
    "/.claude/",
    "/.git/",
    "/.githooks/",
    "/node_modules/",
    "/vendor/",
    "/tests/",
    "/test/",
    "/__tests__/",
    "/docs/auditoria/",
    "/docs/superpowers/",
    "/docs/lgpd/",
    "/docs/adr/",
    "/migrations/",
    "/scripts/",
    "/cron/",
    "/lib/",
    "/api/",
    # `/.forgejo/` is a leftover: Codeberg left on 25/07/2026 and the workflow directory
    # became `/.github/`. It stays on the list on purpose, because an old repo not yet migrated
    # may have a `.forgejo/` on disk; the entry costs nothing, it just stops matching.
    "/.forgejo/",
    "/.github/",
)

# Always-internal basenames (memory, planning, LLM contracts, configs).
INTERNAL_BASENAMES = {
    "TODO.md",
    "MEMORY.md",
    "CLAUDE.md",
    "AGILE.md",
    "AGENTS.md",
    "GEMINI.md",
    "TESTES.md",
    ".gitignore",
    ".gitattributes",
    ".editorconfig",
}

# Binary extensions to ignore.
BINARY_EXT = (
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".pdf",
    ".woff", ".woff2", ".ttf", ".otf", ".eot", ".ico",
    ".zip", ".tar", ".gz", ".bz2", ".7z", ".rar",
    ".mp3", ".mp4", ".webm", ".ogg", ".wav",
    ".db", ".sqlite", ".sqlite3",
)


def collect_content(data: dict) -> tuple[str, str]:
    """Returns (file_path, content_string) extracted from tool_input.

    NORMALIZES THE FIELD TYPES, not just the container. Until 21/08/2026 this hook
    normalized nothing and broke with AttributeError on five atypical payload shapes
    (`null`, list, string, number, and a `tool_input` that is not a dict). In practice it
    stayed fail-open, because in PreToolUse only exit code 2 blocks -- what was lost was
    the silence: a traceback was printed on the leader's screen for a payload the hook
    did not need to handle. A field with the wrong type becomes "empty" and the hook stays quiet.
    """
    if not isinstance(data, dict):
        return "", ""
    tool = data.get("tool_name", "")
    ti = data.get("tool_input", {}) or {}
    if not isinstance(ti, dict):
        return "", ""
    fp = ti.get("file_path", "") or ""
    if not isinstance(fp, str):
        fp = ""

    if tool == "Write":
        return fp, str(ti.get("content", "") or "")
    if tool == "Edit":
        return fp, str(ti.get("new_string", "") or "")
    if tool == "MultiEdit":
        edits = ti.get("edits", []) or []
        if not isinstance(edits, list):
            return fp, ""
        return fp, "\n".join(
            str(e.get("new_string", "") or "") for e in edits if isinstance(e, dict)
        )
    return fp, ""


def _normaliza_rel(caminho: str) -> str:
    """Relative path with forward slashes, without './' or a leading slash."""
    s = caminho.strip().replace("\\", "/")
    while s.startswith("./"):
        s = s[2:]
    return s.lstrip("/")


def carregar_optin(raiz: str):
    """Reads ARQUIVO_OPTIN at the repo root. Returns (publico, aviso).

    publico is None when there is no file or it is invalid (the default rule
    applies); aviso is None, or a text that names the file for the owner to fix.
    Lido pela raiz worktree confinada (SEC-ES1): link, FIFO, arquivo grande ou de
    outro dono levanta es.Recusa, e isso NAO vira "sem opt-in" (fail-secure): quem
    chama bloqueia. Repo que existe e nao se verifica levanta GitCruErro.
    """
    try:
        raizes = git_cru.raizes(raiz)
    except git_cru.SemRepositorio:
        return None, None
    try:
        texto = es.ler_texto(raizes.worktree, ARQUIVO_OPTIN, teto=es.TETOS["config"])
    finally:
        for r in (raizes.worktree, raizes.gitdir, raizes.commondir):
            r.fechar()
    if texto is None:
        return None, None
    caminho = os.path.join(raiz, ARQUIVO_OPTIN)
    try:
        dados = json.loads(texto)
    except ValueError as e:
        return None, (f"{caminho}: invalid JSON ({e.__class__.__name__}); "
                      f"following the default rule")
    lista = dados.get("publico") if isinstance(dados, dict) else None
    if not isinstance(lista, list) or not all(
        isinstance(x, str) and x.strip() for x in lista
    ):
        return None, (f"{caminho}: invalid format (expected "
                      f'{{"publico": ["arquivo.md", "pasta/"]}}); '
                      f"following the default rule")
    publico = []
    for x in lista:
        norm = _normaliza_rel(x)
        if ".." in norm.split("/"):
            return None, (f"{caminho}: entry with '..' ({x}) is not accepted; "
                          f"following the default rule")
        publico.append(norm)
    return publico, None


def casa_optin(rel: str, publico) -> bool:
    """An entry ending in a slash matches the whole folder; otherwise the exact file."""
    r = _normaliza_rel(rel)
    for entrada in publico:
        if entrada.endswith("/"):
            if r.startswith(entrada):
                return True
        elif r == entrada:
            return True
    return False


def raiz_do_repo(file_path: str):
    """Climbs from the file up to the first folder with .git (a folder or a file, because of
    worktree). None when none is found: no repo, no opt-in. So metadado (lstat, via
    es.procurar_acima); Recusa propaga."""
    if not file_path:
        return None
    # caminho fisico (realpath), como o git: symlink no file_path nao pode esconder o repo
    return es.procurar_acima(os.path.dirname(es.caminho_canonico(file_path)), ".git")


def decidir(file_path: str, publico=None, rel=None):
    """Returns (user_facing, motivo). The short motivo feeds the pre-commit excluded list.
    publico is the opt-in list (or None); rel is the
    path relative to the repo root, used only to match the opt-in.

    Fragments and basenames match on the path with a leading slash (see below).
    The opt-in beats the internal fragments, because it is an explicit declaration by
    the project owner; even so it only applies to doc extensions (DOC_EXT).
    """
    if not file_path:
        return False, "vazio"

    # The git index hands over a RELATIVE path in staged (public/guia.md), and without the
    # leading slash no fragment matched: a public file escaped the scan.
    # Normalize first.
    fp_norm = "/" + file_path.replace("\\", "/").lstrip("/")
    base = os.path.basename(fp_norm)
    ext = os.path.splitext(base)[1].lower()

    # Files whose name contains "no_mdash" are exempt (rule tests).
    if "no_mdash" in fp_norm or "no-mdash" in fp_norm:
        return False, "teste da regra (nome com no_mdash)"

    if ext in BINARY_EXT:
        return False, "binario"

    if publico and ext in DOC_EXT:
        if casa_optin(file_path if rel is None else rel, publico):
            return True, "publico por opt-in"

    # Explicit internal folders take precedence over any positive match.
    for frag in INTERNAL_PATH_FRAGMENTS:
        if frag in fp_norm:
            return False, "caminho interno"

    # Always-internal basenames.
    if base in INTERNAL_BASENAMES:
        return False, "interno (nome)"

    # 1) HTML is always user-facing.
    if ext in PUBLIC_HTML_EXT:
        return True, "html publico"

    # 2) Project showcase (README, CHANGELOG etc.) by basename.
    if base in PUBLIC_DOC_BASENAMES:
        return True, "vitrine do projeto"

    # 3) .md or .txt content inside folders served to the user.
    if ext in (".md", ".txt"):
        # Canon exceptions (in-world-docs prose in-character)
        for exc in PUBLIC_PATH_EXCEPTIONS:
            if base == exc:
                return False, "excecao de canon (in-world-docs)"
        for frag in PUBLIC_PATH_FRAGMENTS:
            if frag in fp_norm:
                return True, "pasta publica"

    if ext not in DOC_EXT:
        return False, "extensao"
    return False, "fora do opt-in"


def is_user_facing(file_path: str, publico=None, rel=None) -> bool:
    """Decides whether the content will be shown to the end user (see decidir)."""
    return decidir(file_path, publico, rel)[0]


def strip_glyph_blocks(content: str) -> "tuple[str, list[str]]":
    """Removes matched GLYPH_BLOCK_START/GLYPH_BLOCK_END pairs from the content,
    before counting em-dash/en-dash. Returns (content_without_blocks, avisos).

    Each opening pairs with the FIRST closing that appears after it
    (no recursion -- nested markers do not exist, so a second opening found
    before the first closing is ignored and falls inside the block removed
    with it). Supports multiple pairs in the same
    content.

    Fail-closed: an opening without a matching closing does NOT remove anything
    from there on -- the rest of the content keeps being counted, and a
    warning is returned. A closing without a prior opening also removes nothing
    and raises a warning. The warnings do not change the exit code on their own;
    the caller decides what to do with them (typically: print them to
    stderr).
    """
    avisos: list[str] = []
    partes: list[str] = []
    pos = 0
    n = len(content)
    while True:
        start_idx = content.find(GLYPH_BLOCK_START, pos)
        if start_idx == -1:
            resto = content[pos:]
            if GLYPH_BLOCK_END in resto:
                avisos.append(
                    "closing glyph-block marker with no matching opening "
                    "(ignored, nothing removed)"
                )
            partes.append(resto)
            break

        antes = content[pos:start_idx]
        if GLYPH_BLOCK_END in antes:
            avisos.append(
                f"closing glyph-block marker with no matching opening "
                f"before position {start_idx} (ignored, nothing removed)"
            )
        partes.append(antes)

        end_idx = content.find(GLYPH_BLOCK_END, start_idx + len(GLYPH_BLOCK_START))
        if end_idx == -1:
            avisos.append(
                f"glyph-block opening with no matching closing "
                f"(position {start_idx}); content from there on keeps "
                f"being counted normally"
            )
            partes.append(content[start_idx:])
            pos = n
            break

        # Matched pair: removes everything from start_idx to the end of the closing marker.
        pos = end_idx + len(GLYPH_BLOCK_END)

    return "".join(partes), avisos


def strip_urls(s: str) -> str:
    return URL_RE.sub("", s)


# Origin exception (F3c, HUM-08; design in section 1.4 of PLANO-humanizar.md).
# Permanent denial with a conditional exception: only the Write tool,
# only destination <raiz>_humanizado[_n].md, only with a valid license, and the base is the
# sibling <raiz>.md or <raiz>.txt read by the hook itself. Any error blocks.
VALIDADE_LICENCA_S = 900
CLASSES = (
    ("U+2014", "inicio"),
    ("U+2014", "meio"),
    ("U+2013", "inicio"),
    ("U+2013", "meio"),
)
HUMANIZADO_RE = re.compile(r"^(?P<raiz>.+?)(?:_candidato)?_humanizado(?:_\d+)?\.md$")


def contar_travessoes(texto: str) -> dict:
    """Counts dashes per class. 'inicio' is the first character after the line's
    leading spaces; any other dash on the line is 'meio'. Counted after
    strip_glyph_blocks and strip_urls."""
    limpo = strip_urls(strip_glyph_blocks(texto)[0])
    cont = {chave: 0 for chave in CLASSES}
    for linha in limpo.splitlines():
        corpo = linha.lstrip()
        for pos, ch in enumerate(corpo):
            if ch == EM_DASH:
                marca = "U+2014"
            elif ch == EN_DASH:
                marca = "U+2013"
            else:
                continue
            cont[(marca, "inicio" if pos == 0 else "meio")] += 1
    return cont


def _nome_licenca(destino: str) -> str:
    """Nome do arquivo de licenca dentro de XDG_RUNTIME_DIR/no_mdash (chave: caminho canonico)."""
    digest = hashlib.sha256(es.caminho_canonico(destino).encode("utf-8")).hexdigest()[:16]
    return "licenca_" + digest + ".json"


def licenca_valida(destino: str, agora=None) -> bool:
    """True only with a license for the destination: folder 0700 and file 0600,
    owned by the process owner, version 1, destination equal to the real path,
    created within VALIDADE_LICENCA_S. Any doubt returns False (fail-closed).
    Lida pela raiz licenca (SEC-ES1): a fabrica confere a pasta; aqui, o arquivo."""
    try:
        nome = _nome_licenca(destino)
        raiz = es.raiz_licenca_no_mdash()
        if raiz is None:
            return False
        with raiz:
            meta = es.info(raiz, nome)
            if meta is None or meta.dono != os.getuid() or (meta.modo & 0o777) != 0o600:
                return False
            texto = es.ler_texto(raiz, nome, teto=es.TETOS["licenca"])
        if texto is None:
            return False
        dados = json.loads(texto)
        if not isinstance(dados, dict):
            return False
        versao = dados.get("versao")
        if type(versao) is not int or versao != 1:
            return False
        if dados.get("destino") != es.caminho_canonico(destino):
            return False
        criada = dados.get("criada")
        if type(criada) not in (int, float):
            return False
        if agora is None:
            agora = time.time()
        if agora - criada > VALIDADE_LICENCA_S:
            return False
        return True
    except es.Recusa:
        return False
    except Exception:
        return False


def _resumo_contagens(novo: dict, base) -> str:
    partes = []
    for marca, classe in CLASSES:
        chave = (marca, classe)
        txt = marca + " " + classe + ": conteudo=" + str(novo[chave])
        if base is not None:
            txt += " base=" + str(base[chave])
        partes.append(txt)
    return "; ".join(partes)


def excecao_de_origem(tool: str, file_path: str, content: str):
    """(released, motivo). Only Write, only <raiz>_humanizado[_n].md, only with a
    valid license, and only if each class of the content is less than or equal to that of
    the sibling <raiz>.md or <raiz>.txt in the same folder, read here from disk through
    the confined operator root (SEC-ES1). A refusal blocks, with its reason."""
    try:
        if tool != "Write":
            return False, "the exception only applies to Write; " + (tool or "unknown tool") + " blocked"
        m = HUMANIZADO_RE.match(os.path.basename(file_path or ""))
        if not m:
            return False, "destination does not match <raiz>_humanizado[_n].md; blocked"
        if not licenca_valida(file_path):
            return False, "no valid license for this destination; blocked"
        raiz, _folha = es.raiz_operador(file_path)
        with raiz:
            base_nome = m.group("raiz")
            irmaos = [base_nome + ext for ext in (".md", ".txt")
                      if es.tipo(raiz, base_nome + ext) == "arquivo"]
            if len(irmaos) != 1:
                return False, "sibling <raiz>.md or <raiz>.txt missing or ambiguous; blocked"
            base_txt = es.ler_texto(raiz, irmaos[0], teto=es.TETOS["todo"])
        if base_txt is None:
            return False, "sibling <raiz>.md or <raiz>.txt unreadable; blocked"
        base = contar_travessoes(base_txt)
        novo = contar_travessoes(content)
        for chave in CLASSES:
            if novo[chave] > base[chave]:
                return False, ("count above the base (" + _resumo_contagens(novo, base)
                               + "); blocked")
        return True, "origin exception applied (" + _resumo_contagens(novo, base) + ")"
    except es.Recusa as exc:
        return False, "refused (" + exc.motivo + ") reading the sibling or license; blocked"
    except Exception as e:
        return False, "error analyzing the exception (" + e.__class__.__name__ + "); blocked"


def main() -> int:
    try:
        data = json.load(sys.stdin)
    except Exception as e:
        print(f"no_mdash hook: stdin is not valid JSON ({e}); allowing.", file=sys.stderr)
        return 0

    file_path, content = collect_content(data)
    if not content:
        return 0

    # Per-project opt-in: only applies when the file is inside a repo.
    publico, aviso_optin = None, None
    rel = None
    try:
        raiz = raiz_do_repo(file_path)
        if raiz is not None:
            publico, aviso_optin = carregar_optin(raiz)
            rel = os.path.relpath(os.path.abspath(file_path), raiz).replace(os.sep, "/")
    except es.Recusa as exc:
        print(f"no_mdash hook: {exc.mensagem()}", file=sys.stderr)
        return 2
    except git_cru.GitCruErro as exc:
        print(f"no_mdash hook: repositorio nao verificavel ({exc}); blocked.", file=sys.stderr)
        return 2
    if aviso_optin:
        print(f"no_mdash hook: {aviso_optin}", file=sys.stderr)
    if not is_user_facing(file_path, publico, rel):
        return 0

    sem_glifos, avisos_glifos = strip_glyph_blocks(content)
    for aviso in avisos_glifos:
        print(f"no_mdash hook: {aviso}", file=sys.stderr)
    cleaned = strip_urls(sem_glifos)
    bad = []
    if EM_DASH in cleaned:
        bad.append(f"em-dash (U+2014): {cleaned.count(EM_DASH)} occurrence(s)")
    if EN_DASH in cleaned:
        bad.append(f"en-dash (U+2013): {cleaned.count(EN_DASH)} occurrence(s)")

    if not bad:
        return 0

    tool = data.get("tool_name", "") if isinstance(data, dict) else ""
    try:
        liberado, motivo = excecao_de_origem(tool, file_path, content)
    except Exception as e:
        liberado, motivo = False, "error in the query (" + e.__class__.__name__ + "); blocked"
    if liberado:
        print("no_mdash hook: " + motivo, file=sys.stderr)
        return 0

    msg = (
        "User-facing text contains punctuation typical of generative AI "
        "(em-dash/en-dash). Rewrite it, replacing with:\n"
        "  - comma for short pauses (e.g.: 'Text, explanation')\n"
        "  - semicolon between independent clauses (e.g.: 'A; B')\n"
        "  - colon before an explanation (e.g.: 'Text: explanation')\n"
        "  - parentheses for asides (e.g.: 'Text (aside)')\n"
        "  - plain hyphen (-) for compounds and ranges (e.g.: '1990-2000')\n\n"
        "Detected: " + " | ".join(bad) + "\n"
        "File: " + (file_path or "<no path>") + "\n\n"
        "If it is a literal quote from an external source, move the passage to an isolated field "
        "(URL, code block) or rename the file with 'no_mdash' in its name."
    )
    print(msg, file=sys.stderr)
    print("Origin exception: " + motivo, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
