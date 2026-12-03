"""SEC-ES1 (decisao CISO, secao 4): guarda AST por allowlist da E/S do
tab_pendencias.

Escopo: todo .py sob tools/ (inclusive pastas com ponto) e o hook de topo
hooks/tab_pendencias_reminder.py. Fora: os testes (que plantam ataque).

A regra e allowlist: o que nao esta permitido reprova. A catraca (_PENDENTE)
congela, por arquivo, a contagem de violacoes medida pela propria guarda em
8a5af2b. As migracoes so reduzem a contagem; nenhum arquivo novo pode ter
violacao. Autotestes: positivo (passa), negativo (reprova, com a linha) e
varredura vazia (reprova). Sabotagem numa copia fora da arvore (L-27).
"""

import ast
import os
import shutil
import subprocess

import pytest

TESTS = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.normpath(os.path.join(TESTS, "..", "..", ".."))

TOOLS = "skills/tab_pendencias/tools"
TOP_HOOK = "hooks/tab_pendencias_reminder.py"
GIT_CRU = f"{TOOLS}/git_cru.py"
TODO_LIB = f"{TOOLS}/todo_lib.py"
TODO_AUDIT = f"{TOOLS}/todo_audit.py"
TODO_INTAKE = f"{TOOLS}/todo_intake.py"
TODO_MIGRATE = f"{TOOLS}/todo_migrate_inbox.py"
NO_MDASH = f"{TOOLS}/hooks/no_mdash.py"

# E1: o modulo da porta e o backend Windows, isentos da guarda (sao a porta).
ISENTOS = frozenset({f"{TOOLS}/es_confinada.py", f"{TOOLS}/es_confinada_win.py"})

# Allowlist de imports (4.2). `subprocess` e governado pela guarda de processo.
IMPORTS_OK = frozenset({
    "__future__", "os", "sys", "json", "re", "stat", "time", "datetime", "hashlib",
    "random", "secrets", "argparse", "configparser", "dataclasses", "typing",
    "collections", "functools", "itertools", "textwrap", "unicodedata", "string",
    "math", "enum", "errno", "contextlib", "threading", "uuid", "base64", "struct",
    "posixpath", "ntpath", "traceback", "warnings", "copy", "operator", "fnmatch",
    "difflib", "shlex", "locale", "platform", "types", "abc", "logging", "io", "shutil",
})
PROCESSO = frozenset({"subprocess"})
OS_OK = frozenset({
    "path", "environ", "getenv", "getcwd", "getpid", "getuid", "name", "sep", "altsep",
    "linesep", "pathsep", "curdir", "pardir", "extsep", "devnull", "fspath",
    "fsencode", "fsdecode", "cpu_count",
})
OSPATH_OK = frozenset({
    "join", "dirname", "basename", "normpath", "normcase", "splitext", "split",
    "splitdrive", "isabs", "relpath", "commonpath", "commonprefix", "abspath", "sep",
})
IO_OK = frozenset({"StringIO", "BytesIO"})
SHUTIL_OK = frozenset({"which"})
BUILTINS_PROIBIDOS = frozenset({
    "open", "exec", "eval", "compile", "__import__", "breakpoint", "input",
    "globals", "vars",
})
ATRIBUTOS_PROIBIDOS = frozenset({
    "read_file", "readfp", "read_text", "write_text", "read_bytes", "write_bytes",
    "iterdir", "rglob", "touch", "spec_from_file_location", "exec_module",
    "open_code", "import_module",
})
# Reflexao: nome literal permitido por modulo. Modulo ausente daqui: nenhum nome.
REFLEXAO_OK = {
    "os": OS_OK, "io": IO_OK, "shutil": SHUTIL_OK,
}
REFLEXAO_SENSIVEL = frozenset({
    "os", "io", "shutil", "sys", "builtins", "importlib", "configparser", "es_confinada",
})

# Fabricas com callsite restrito (4.2): nome -> {arquivo: None (qualquer funcao) ou funcoes}.
FABRICAS = {
    "raiz_de_repo": {GIT_CRU: None},
    "raiz_sombra": {GIT_CRU: None},
    "remover_arvore": {GIT_CRU: None},
    "raiz_sem_repo": {TODO_LIB: None},
    "ler_rastreado": {GIT_CRU: frozenset({"arquivo_sujo"})},
    "raiz_operador": {
        TODO_AUDIT: frozenset({"main"}),
        TODO_INTAKE: frozenset({"_load_judgments"}),
        TODO_MIGRATE: frozenset({"_resolver_todo"}),
        NO_MDASH: frozenset({"excecao_de_origem"}),
    },
}

# Pontos de entrada (6.1): cada funcao precisa de `except ...Recusa`, e so
# nelas o `except` largo e permitido.
ENTRADAS = {
    f"{TOOLS}/todo_sync.py": ("main", "run"),
    f"{TOOLS}/todo_intake.py": ("main",),
    f"{TOOLS}/todo_fix.py": ("main",),
    f"{TOOLS}/todo_migrate_inbox.py": ("main",),
    f"{TOOLS}/todo_audit.py": ("main",),
    f"{TOOLS}/todo_health.py": ("main",),
    f"{TOOLS}/todo_freshness.py": ("main",),
    f"{TOOLS}/intake_journal.py": ("main",),
    f"{TOOLS}/wsjf.py": ("main",),
    f"{TOOLS}/hooks/no_mdash_staged.py": ("main",),
    f"{TOOLS}/hooks/no_mdash.py": ("main",),
    f"{TOOLS}/hooks/tab_pendencias_reminder.py": ("main",),
    TOP_HOOK: ("main",),
    f"{TOOLS}/checks/chk_projeto.py": ("chk21",),
}


def _qual(no, alias):
    """Nome pontilhado resolvido por alias (ex.: `es.ler` -> `es_confinada.ler`)."""
    if isinstance(no, ast.Name):
        return alias.get(no.id, no.id)
    if isinstance(no, ast.Attribute):
        base = _qual(no.value, alias)
        return f"{base}.{no.attr}" if base else None
    return None


def _com_funcao(arvore):
    """Gera (no, nome da funcao que o contem ou None) para todo no."""
    pilha = [(arvore, None)]
    while pilha:
        no, func = pilha.pop()
        yield no, func
        prox = no.name if isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef)) else func
        for filho in ast.iter_child_nodes(no):
            pilha.append((filho, prox))


def _aliases(arvore):
    alias = {}
    for no in ast.walk(arvore):
        if isinstance(no, ast.Import):
            for a in no.names:
                alias[a.asname or a.name.split(".")[0]] = a.name if a.asname else a.name.split(".")[0]
        elif isinstance(no, ast.ImportFrom) and no.level == 0:
            for a in no.names:
                alias[a.asname or a.name] = f"{no.module}.{a.name}"
    return alias


def escanear_fonte(rel, fonte, proprios):
    """Devolve [(linha, regra, detalhe)] das violacoes do arquivo `rel`.

    `proprios`: nomes de modulos do proprio plugin (import permitido). O arquivo
    isento (E1) nao tem violacao por definicao.
    """
    if rel in ISENTOS:
        return []
    arvore = ast.parse(fonte, filename=rel)
    alias = _aliases(arvore)
    achados = []
    func_entrada = ENTRADAS.get(rel, ())
    # E3: `os.path.realpath(__file__)` (o proprio codigo do plugin, nao dado do repo).
    e3 = {id(c.func) for c in ast.walk(arvore)
          if isinstance(c, ast.Call) and c.args and isinstance(c.args[0], ast.Name)
          and c.args[0].id == "__file__"}

    def marca(linha, regra, detalhe):
        achados.append((linha, regra, detalhe))

    for no, func in _com_funcao(arvore):
        if isinstance(no, ast.Import):
            for a in no.names:
                top = a.name.split(".")[0]
                if top in PROCESSO:
                    continue  # guarda de processo (checada na sua propria guarda)
                if top not in IMPORTS_OK and top not in proprios:
                    marca(no.lineno, "import", a.name)
        elif isinstance(no, ast.ImportFrom):
            if no.level > 0:
                continue
            top = no.module.split(".")[0]
            if top in PROCESSO:
                continue
            if top not in IMPORTS_OK and top not in proprios:
                marca(no.lineno, "import", f"from {no.module}")
            if top == "os":
                for a in no.names:
                    if a.name not in OS_OK:
                        marca(no.lineno, "os", f"from os import {a.name}")
            if top == "io":
                for a in no.names:
                    if a.name not in IO_OK:
                        marca(no.lineno, "io", f"from io import {a.name}")
            if top == "shutil":
                for a in no.names:
                    if a.name not in SHUTIL_OK:
                        marca(no.lineno, "shutil", f"from shutil import {a.name}")
            if top == "es_confinada":
                for a in no.names:
                    if a.name.startswith("_"):
                        marca(no.lineno, "privado", f"from es_confinada import {a.name}")
        elif isinstance(no, ast.Attribute):
            q = _qual(no, alias)
            if q is None:
                continue
            p = q.split(".")
            if no.attr in ATRIBUTOS_PROIBIDOS:
                marca(no.lineno, "attr", f".{no.attr}")
            if p[0] == "os" and len(p) == 2 and p[1] not in OS_OK:
                marca(no.lineno, "os", f"os.{p[1]}")
            elif p[0] == "os" and len(p) == 3 and p[1] == "path":
                if p[2] == "realpath":
                    if rel != GIT_CRU and id(no) not in e3:
                        marca(no.lineno, "os.path", "os.path.realpath fora de E2/E3")
                elif p[2] not in OSPATH_OK:
                    marca(no.lineno, "os.path", f"os.path.{p[2]}")
            elif p[0] == "io" and len(p) == 2 and p[1] not in IO_OK:
                marca(no.lineno, "io", f"io.{p[1]}")
            elif p[0] == "shutil" and len(p) == 2 and p[1] not in SHUTIL_OK:
                marca(no.lineno, "shutil", f"shutil.{p[1]}")
            elif p[0] == "sys" and len(p) == 2 and p[1] == "modules":
                marca(no.lineno, "reflexao", "sys.modules")
            elif p[0] == "es_confinada" and len(p) >= 2 and p[1].startswith("_"):
                marca(no.lineno, "privado", q)
            if len(p) >= 2 and p[0] == "es_confinada" and p[-1] in FABRICAS:
                _checa_fabrica(marca, no.lineno, rel, func, p[-1])
        elif isinstance(no, ast.Name) and isinstance(no.ctx, ast.Load):
            if no.id in BUILTINS_PROIBIDOS and no.id not in alias:
                marca(no.lineno, "builtin", no.id)
            q = alias.get(no.id)
            if q and q.startswith("es_confinada.") and q.split(".")[-1] in FABRICAS:
                _checa_fabrica(marca, no.lineno, rel, func, q.split(".")[-1])
            if q and q.startswith("es_confinada.") and q.split(".")[1].startswith("_"):
                marca(no.lineno, "privado", q)
        elif isinstance(no, ast.Call):
            f = no.func
            if isinstance(f, ast.Attribute) and f.attr == "read":
                if no.keywords or not (
                    not no.args
                    or (len(no.args) == 1 and isinstance(no.args[0], ast.Constant)
                        and isinstance(no.args[0].value, int))
                ):
                    marca(no.lineno, "read", "read(arg nao literal)")
            if _qual(f, alias) == "json.load":
                if not (no.args and ast.unparse(no.args[0]) == "sys.stdin"):
                    marca(no.lineno, "json.load", "json.load(fh)")
            if isinstance(f, ast.Name) and f.id in ("getattr", "setattr", "hasattr") and f.id not in alias:
                _checa_reflexao(marca, no, alias)
        elif isinstance(no, ast.ExceptHandler):
            if (no.type is None or "BaseException" in ast.unparse(no.type)) and func not in func_entrada:
                marca(no.lineno, "except", "except largo fora de ponto de entrada")

    # Pontos de entrada: existem e tratam a recusa explicitamente.
    for nome in func_entrada:
        alvo = next((n for n in arvore.body
                     if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == nome), None)
        if alvo is None:
            marca(0, "entrada", f"{nome} ausente")
            continue
        tratou = any(isinstance(h, ast.ExceptHandler) and h.type is not None
                     and "Recusa" in ast.unparse(h.type) for h in ast.walk(alvo))
        if not tratou:
            marca(alvo.lineno, "entrada", f"{nome} sem except es.Recusa")

    # Dedupe por (linha, regra): `os.read(...)` conta uma vez.
    vistos, saida = set(), []
    for item in sorted(achados, key=lambda t: (t[0], t[1], t[2])):
        if (item[0], item[1]) not in vistos:
            vistos.add((item[0], item[1]))
            saida.append(item)
    return saida


def _checa_fabrica(marca, linha, rel, func, nome):
    permitido = FABRICAS[nome]
    if rel not in permitido:
        marca(linha, "fabrica", f"{nome} fora de {rel}")
        return
    restr = permitido[rel]
    if restr is not None and func not in restr:
        marca(linha, "fabrica", f"{nome} fora de {func}")


def _checa_reflexao(marca, no, alias):
    if len(no.args) < 2:
        return
    nome, alvo = no.args[1], no.args[0]
    if not (isinstance(nome, ast.Constant) and isinstance(nome.value, str)):
        marca(no.lineno, "reflexao", "nome nao literal")
        return
    mod = "builtins" if isinstance(alvo, ast.Name) and alvo.id == "__builtins__" else _qual(alvo, alias)
    if mod is None:
        return
    raiz = mod.split(".")[0]
    if raiz == "__builtins__":
        raiz = "builtins"
    if raiz == "builtins" or raiz in REFLEXAO_SENSIVEL:
        if raiz == "es_confinada":
            if nome.value.startswith("_"):
                marca(no.lineno, "privado", f"{raiz}.{nome.value}")
            return
        if nome.value not in REFLEXAO_OK.get(raiz, frozenset()):
            marca(no.lineno, "reflexao", f"{raiz}.{nome.value}")


def escopo(raiz):
    """Caminhos (relativos, com /) do escopo, lidos do disco (pastas com ponto inclusive)."""
    saida = []
    base = os.path.join(raiz, *TOOLS.split("/"))
    for dirpath, _dirs, arquivos in os.walk(base):
        for nome in arquivos:
            if nome.endswith(".py"):
                caminho = os.path.join(dirpath, nome)
                saida.append(os.path.relpath(caminho, raiz).replace(os.sep, "/"))
    # O hook de topo entra se existir; se sumir, o piso contra o git reprova.
    if os.path.isfile(os.path.join(raiz, *TOP_HOOK.split("/"))):
        saida.append(TOP_HOOK)
    return sorted(set(saida))


def _proprios(raiz, rel):
    nomes = set()
    for d in (os.path.join(raiz, *TOOLS.split("/")), os.path.dirname(os.path.join(raiz, *rel.split("/")))):
        if not os.path.isdir(d):
            continue
        for item in os.listdir(d):
            caminho = os.path.join(d, item)
            if item.endswith(".py"):
                nomes.add(item[:-3])
            elif os.path.isdir(caminho) and not item.startswith("."):
                nomes.add(item)
    return frozenset(nomes)


def varrer(raiz=PLUGIN):
    """(n_arquivos, {rel: [(linha, regra, detalhe)]}) para a arvore em `raiz`."""
    resultado = {}
    caminhos = escopo(raiz)
    for rel in caminhos:
        caminho = os.path.join(raiz, *rel.split("/"))
        if not os.path.isfile(caminho):
            resultado[rel] = [(0, "ausente", "arquivo do escopo nao existe")]
            continue
        with open(caminho, encoding="utf-8") as fh:
            fonte = fh.read()
        resultado[rel] = escanear_fonte(rel, fonte, _proprios(raiz, rel))
    return len(caminhos), {k: v for k, v in resultado.items() if v}


# Catraca: contagem de violacoes por arquivo medida pela guarda em 8a5af2b
# (release/2.3.14, tip 8a5af2b). Pode so cair. Nenhuma fatia edita isto para subir.
_PENDENTE = {
    "hooks/tab_pendencias_reminder.py": 22,
    "skills/tab_pendencias/tools/checks/chk_frescor.py": 1,
    "skills/tab_pendencias/tools/checks/chk_projeto.py": 5,
    "skills/tab_pendencias/tools/concurrent_inbox.py": 13,
    "skills/tab_pendencias/tools/diretorio_seguro.py": 3,
    "skills/tab_pendencias/tools/git_cru.py": 41,
    "skills/tab_pendencias/tools/hooks/no_mdash.py": 13,
    "skills/tab_pendencias/tools/hooks/no_mdash_staged.py": 6,
    "skills/tab_pendencias/tools/hooks/tab_pendencias_reminder.py": 16,
    "skills/tab_pendencias/tools/intake_journal.py": 13,
    "skills/tab_pendencias/tools/session_signals.py": 4,
    "skills/tab_pendencias/tools/todo_audit.py": 9,
    "skills/tab_pendencias/tools/todo_fix.py": 9,
    "skills/tab_pendencias/tools/todo_freshness.py": 4,
    "skills/tab_pendencias/tools/todo_health.py": 3,
    "skills/tab_pendencias/tools/todo_intake.py": 15,
    "skills/tab_pendencias/tools/todo_lib.py": 3,
    "skills/tab_pendencias/tools/todo_lock.py": 19,
    "skills/tab_pendencias/tools/todo_migrate_inbox.py": 9,
    "skills/tab_pendencias/tools/todo_sync.py": 17,
    "skills/tab_pendencias/tools/wsjf.py": 3,
}


def _contagens(achados):
    return {rel: len(v) for rel, v in achados.items()}


def _git_ls_files_py():
    saida = subprocess.run(
        ["git", "ls-files", "--", TOOLS, TOP_HOOK],
        cwd=PLUGIN, capture_output=True, text=True, check=True, timeout=60,
    ).stdout
    return sorted(linha for linha in saida.splitlines() if linha.endswith(".py"))


# --- Autotestes -----------------------------------------------------------

POSITIVOS = (
    "import os\nx = os.path.join('a', 'b')\n",
    "import json\nv = json.loads('{}')\n",
    "import io\nbuf = io.StringIO()\n",
    "import shutil\nachou = shutil.which('git')\n",
    "import configparser\ncp = configparser.ConfigParser()\ncp.read_string('[a]')\n",
    "import sys\ndados = sys.stdin.read()\n",
    "import es_confinada as es\nt = es.ler_texto(r, 'TODO.md', teto=1)\n",
)

NEGATIVOS = (  # (fonte, rel de teste, linha esperada)
    ("open('p')\n", TODO_LIB, 1),
    ("import io\nio.open('p')\n", TODO_LIB, 2),
    ("import builtins\nbuiltins.open('p')\n", TODO_LIB, 1),
    ("getattr(__builtins__, 'open')\n", TODO_LIB, 1),
    ("import os\nos.open('p', 0)\n", TODO_LIB, 2),
    ("import os\ngetattr(os, 'op' + 'en')\n", TODO_LIB, 2),
    ("from os import open as o\n", TODO_LIB, 1),
    ("from os import replace\n", TODO_LIB, 1),
    ("import os\nos.replace('a', 'b')\n", TODO_LIB, 2),
    ("import os\nos.rename('a', 'b')\n", TODO_LIB, 2),
    ("import os\nos.remove('a')\n", TODO_LIB, 2),
    ("import os\nos.listdir('a')\n", TODO_LIB, 2),
    ("import os\nos.scandir('a')\n", TODO_LIB, 2),
    ("import os\nos.walk('a')\n", TODO_LIB, 2),
    ("import os\nos.path.isfile('p')\n", TODO_LIB, 2),
    ("import os\nos.path.realpath('p')\n", TODO_LIB, 2),
    ("import pathlib\npathlib.Path('p').read_text()\n", TODO_LIB, 1),
    ("import shutil\nshutil.copy('a', 'b')\n", TODO_LIB, 2),
    ("import shutil\nshutil.rmtree('a')\n", TODO_LIB, 2),
    ("import tempfile\ntempfile.mkstemp()\n", TODO_LIB, 1),
    ("import glob\nglob.glob('x')\n", TODO_LIB, 1),
    ("import codecs\ncodecs.open('p')\n", TODO_LIB, 1),
    ("import fileinput\nfileinput.input()\n", TODO_LIB, 1),
    ("import mmap\nmmap.mmap(0, 1)\n", TODO_LIB, 1),
    ("import sqlite3\nsqlite3.connect('p')\n", TODO_LIB, 1),
    ("import configparser\ncp = configparser.ConfigParser()\ncp.read('p')\n", TODO_LIB, 3),
    ("import configparser\ncp = configparser.ConfigParser()\ncp.read('p', encoding='utf-8')\n", TODO_LIB, 3),
    ("import json\njson.load(fh)\n", TODO_LIB, 2),
    ("import importlib\nimportlib.import_module('io')\n", TODO_LIB, 1),
    ("__import__('io')\n", TODO_LIB, 1),
    ("import sys\nsys.modules['io']\n", TODO_LIB, 2),
    ("exec('x')\n", TODO_LIB, 1),
    ("import es_confinada\nes_confinada._abrir('p')\n", TODO_LIB, 2),
    ("import es_confinada as es\nes.raiz_operador('p')\n", TODO_LIB, 2),
    ("try:\n    pass\nexcept BaseException:\n    pass\n", TODO_LIB, 3),
)


def test_autoteste_positivos_passam():
    for fonte in POSITIVOS:
        achados = escanear_fonte(TODO_LIB, fonte, frozenset({"es_confinada"}))
        assert achados == [], f"falso positivo em {fonte!r}: {achados}"


@pytest.mark.parametrize("fonte, rel, linha", NEGATIVOS)
def test_autoteste_negativos_reprovam_na_linha(fonte, rel, linha):
    achados = escanear_fonte(rel, fonte, frozenset({"es_confinada"}))
    linhas = {a[0] for a in achados}
    assert linha in linhas, f"sem violacao na linha {linha} para {fonte!r}: {achados}"


def test_varredura_vazia_nao_passa_pelo_piso(tmp_path):
    """Controle de varredura vazia (L-36): arvore sem escopo da zero arquivos,
    e o piso (n > 0, em test_escopo_bate_com_git_ls_files) tem de reprovar isso."""
    n, _achados = varrer(str(tmp_path))
    assert n == 0, "arvore sem escopo deve varrer zero arquivos"
    rastreados = len(_git_ls_files_py())
    assert not (n == rastreados and rastreados > 0), "zero arquivos nunca pode passar no piso"


def test_escopo_bate_com_git_ls_files():
    """Piso nao vazio: o escopo do disco e igual ao .py rastreado pelo git."""
    n, _achados = varrer(PLUGIN)
    rastreados = _git_ls_files_py()
    assert n == len(rastreados) > 0, f"disco {n} x git {len(rastreados)}"


def test_guarda_reprova_violacao_nova_em_copia_fora_da_arvore(tmp_path):
    """Sabotagem (L-27): copia fora da arvore, um open() novo em todo_sync.py.
    A catraca tem de reprovar; o arquivo real nao e tocado."""
    copia = tmp_path / "plugin"
    shutil.copytree(os.path.join(PLUGIN, *TOOLS.split("/")), copia / TOOLS.replace("/", os.sep))
    (copia / TOOLS.replace("/", os.sep) / "todo_sync.py").open("a", encoding="utf-8").write(
        "\n\ndef _sabotagem():\n    return open('x')\n")
    (copia / "hooks").mkdir()
    shutil.copy(os.path.join(PLUGIN, *TOP_HOOK.split("/")), copia / TOP_HOOK)
    _n, achados = varrer(str(copia))
    novos = {rel: len(v) for rel, v in achados.items()
             if len(v) > _PENDENTE.get(rel, 0)}
    assert f"{TOOLS}/todo_sync.py" in novos, "sabotagem nao reprovou a catraca"
    assert any(regra == "builtin" for _l, regra, _d in achados[f"{TOOLS}/todo_sync.py"])


def test_catraca_so_encolhe_e_arquivo_novo_nao_tem_violacao():
    """Catraca: arquivo fora de _PENDENTE tem 0 violacao; dentro, no maximo o congelado."""
    _n, achados = varrer(PLUGIN)
    excesso = {}
    for rel, v in achados.items():
        teto = _PENDENTE.get(rel, 0)
        if len(v) > teto:
            excesso[rel] = (len(v), teto, v[:5])
    assert not excesso, f"violacao acima da catraca: {excesso}"

