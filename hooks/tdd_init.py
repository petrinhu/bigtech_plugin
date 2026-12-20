#!/usr/bin/env python3
"""Propose or write .claude/tdd-guard.json for a new project (deterministic).

  tdd_init.py propose <root>   print the config JSON; exit 3 if no stack preset
  tdd_init.py write <root>     create <root>/.claude/tdd-guard.json; exit 3 if no
                               stack, exit 4 if the file already exists

Never approves the config and never writes to the Claude config directory's state.
"""
import contextlib
import json
import os
import re
import subprocess
import sys

HOOKS_DIR = os.path.dirname(os.path.abspath(__file__))
if HOOKS_DIR not in sys.path:
    sys.path.insert(0, HOOKS_DIR)
import tdd_common

# Invariant: 60 x 2-min pesado cap (120 s) <= outer timeout 135 s;
# outer timeout + pesado cleanup (~25 s) + runner slack <= timeout_sec 165 <= runner cap 170.
# Queue busy or pesado missing -> 126 (not run, guard warns). A cap hit (124) -> 126, never red.
# Build dir guard: base and per-user dir are created private (umask 077, mode 700) and must be
# real dirs (no symlink), owned by the current user, with no group/other write bit. Any failure
# -> 126 and nothing is compiled. Validation runs after mkdir, never through an unvalidated base.
# The queue is found by name on PATH (only an absolute path counts); without it, the old
# location in the config dir is the fallback, so a machine that did not move it keeps working.
RESOLVE_PESADO = (
    'P=$(command -v pesado 2>/dev/null); '
    'case "$P" in /*) ;; *) P="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/bin/pesado";; esac; '
)
CMD_CPP = (
    RESOLVE_PESADO +
    '[ -x "$P" ] || { echo "tdd: pesado not found, run skipped" >&2; exit 126; }; '
    '"$P" --fila | grep -qx "fila vazia" || { echo "tdd: pesado queue busy, run skipped" >&2; exit 126; }; '
    'BASE=/var/tmp/builds; S=$BASE/$(id -u); D=$S/tdd; '
    '{ [ -L "$BASE" ] || [ -L "$S" ]; } || (umask 077; mkdir -p -m 700 "$D") 2>/dev/null; '
    'for d in "$BASE" "$S" "$D"; do [ -d "$d" ] && [ ! -L "$d" ] && [ -O "$d" ] '
    '&& case "$(stat -L -c %a "$d" 2>/dev/null || stat -L -f %Lp "$d" 2>/dev/null)" in *[0145][0145]) ;; *) false;; esac '
    '|| { echo "tdd: build dir unsafe ($d), run skipped" >&2; exit 126; }; done; '
    'B=$D/$(pwd | sha1sum | cut -c1-12); '
    'timeout 135 "$P" --teto 2 -- sh -c "{ [ -f $B/build.ninja ] || cmake -S . -B $B -G Ninja '
    '-DCMAKE_BUILD_TYPE=Debug -DBUILD_TESTING=ON -DCMAKE_CXX_COMPILER_LAUNCHER=ccache '
    '-DCMAKE_C_COMPILER_LAUNCHER=ccache >/dev/null; } && cmake --build $B && QT_QPA_PLATFORM=offscreen '
    'ctest --test-dir $B --output-on-failure --no-tests=error"; '
    'r=$?; [ "$r" -eq 124 ] && exit 126; exit "$r"'
)

# Rust (cargo) compila: mesma regra de fila do C++ (pesado, teto 2 min, outer 135 s, 124 -> 126).
CMD_RUST = (
    RESOLVE_PESADO +
    '[ -x "$P" ] || { echo "tdd: pesado not found, run skipped" >&2; exit 126; }; '
    '"$P" --fila | grep -qx "fila vazia" || { echo "tdd: pesado queue busy, run skipped" >&2; exit 126; }; '
    'timeout 135 "$P" --teto 2 -- cargo test --quiet; '
    'r=$?; [ "$r" -eq 124 ] && exit 126; exit "$r"'
)
# Marcador que o `npm init` grava como script "test" quando ninguem declarou um runner.
NPM_PLACEHOLDER = "no test specified"

COMMON_EXCLUDES = [
    "docs/**", "build/**", "build-*/**", "cmake-build-*/**", "third_party/**",
    "vendor/**", "assets/**", "resources/**", "scripts/**", "tools/**",
    "examples/**", "prototypes/**", "packaging/**", ".github/**", ".claude/**",
    ".worktrees/**",
]
NATIVE_EXCLUDES = [
    "src/**/ui/**", "src/**/gui/**", "src/**/presentation/**",
    "src/**/platform/**", "src/**/*.ui", "src/**/*.qml", "src/**/main.cpp",
    "src/**/main.c", "cmake/**",
]
EXTRA_EXCLUDES = {
    "python": ["**/__main__.py", "setup.py", "**/migrations/**"],
    "node-vitest": ["dist/**", "public/**", "**/*.config.js", "**/*.config.ts"],
    "node-jest": ["dist/**", "public/**", "**/*.config.js", "**/*.config.ts"],
    "php": ["src/**/templates/**", "public_html/**/*.php"],
    "go": ["cmd/**/main.go"],
    "rust": ["target/**", "src/main.rs", "build.rs"],
    "node-npm": ["dist/**", "public/**", "**/*.config.js", "**/*.config.ts"],
    "dotnet": ["**/Program.cs", "**/Migrations/**"],
}
SKIP_DIRS = {"node_modules", "vendor", "third_party"}


def _git_cru():
    """Gate SEC-CF1 do tab_pendencias (unico ponto de git do plugin). Carregado
    por caminho relativo ao plugin, sem mexer no sys.path."""
    import importlib.util
    raiz = os.path.dirname(HOOKS_DIR)
    caminho = os.path.join(raiz, "skills", "tab_pendencias", "tools", "git_cru.py")
    spec = importlib.util.spec_from_file_location("git_cru_sec_cf1", caminho)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@contextlib.contextmanager
def _tools_no_sys_path():
    """git_cru importa es_confinada por nome simples (lazy, dentro das funcoes). Com a
    pasta tools no sys.path so durante a chamada, o carregamento por caminho funciona
    sem deixar estado global depois."""
    tools = os.path.join(os.path.dirname(HOOKS_DIR), "skills", "tab_pendencias", "tools")
    sys.path.insert(0, tools)
    try:
        yield
    finally:
        sys.path.remove(tools)


def _files(root):
    if os.path.exists(os.path.join(root, ".git")):
        try:
            with _tools_no_sys_path():
                out = _git_cru().git_cru_texto(["ls-files", "-z"], cwd=root, timeout=30)
            return [x for x in out.split("\0") if x]
        except (OSError, ImportError, RuntimeError, subprocess.SubprocessError):
            # GitCruErro e RuntimeError: cai na listagem do disco (sem executar nada)
            pass
    found = []
    for d, dirs, names in os.walk(root):
        dirs[:] = [x for x in dirs if not x.startswith(".") and not x.startswith("build")
                   and x not in SKIP_DIRS]
        found += [os.path.relpath(os.path.join(d, n), root) for n in names]
    return found


def _read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _npm_test_real(pkg):
    """True quando package.json declara scripts.test de verdade (nao o placeholder do npm init)."""
    scripts = pkg.get("scripts")
    if not isinstance(scripts, dict):
        return False
    script = scripts.get("test")
    return isinstance(script, str) and script.strip() != "" and NPM_PLACEHOLDER not in script


# Marcadores de registro no CTest: enable_testing, add_test, include(CTest), gtest/catch/doctest
# discover_tests e qt_add_test/ecm_add_tests (que chamam add_test por dentro). Comentarios
# ja sao descartados antes do regex (split em '#').
CTEST_REG = re.compile(
    r"\b(enable_testing|add_test|gtest_discover_tests|catch_discover_tests|doctest_discover_tests"
    r"|qt_add_test|ecm_add_tests)\s*\("
    r"|\binclude\s*\(\s*CTest\s*\)", re.IGNORECASE)


def _ctest_registrado(root):
    """True se algum CMakeLists.txt ou *.cmake do projeto registra testes no CTest."""
    for rel in _files(root):
        rel = rel.replace("\\", "/")
        partes = rel.split("/")
        if any(p in SKIP_DIRS or p.startswith(("build", ".")) for p in partes[:-1]):
            continue
        if partes[-1] != "CMakeLists.txt" and not rel.endswith(".cmake"):
            continue
        try:
            with open(os.path.join(root, rel), encoding="utf-8", errors="replace") as f:
                texto = f.read()
        except OSError:
            continue
        for linha in texto.splitlines():
            # Literal de string sai antes do comentario: add_test( dentro de "..." nao conta.
            if CTEST_REG.search(re.sub(r'"[^"]*"', '""', linha).split("#", 1)[0]):
                return True
    return False


def _fora_de_vendor(rel):
    partes = rel.split("/")
    return not any(p in SKIP_DIRS or p.startswith(("build", ".")) for p in partes[:-1])


def _ha_testes_python(root):
    """True se o repo tem arquivo de teste Python (test_*.py, *_test.py ou sob tests/)."""
    for rel in _files(root):
        rel = rel.replace("\\", "/")
        if not rel.endswith(".py") or not _fora_de_vendor(rel):
            continue
        nome = rel.rsplit("/", 1)[-1]
        if nome.startswith("test_") or nome.endswith("_test.py") or "/tests/" in "/" + rel:
            return True
    return False


def _python_de_teste(root, arquivos):
    """pyproject.toml, setup.py ou requirements*.txt so vira stack de teste se declarar pytest
    (fora de comentario) ou se houver testes Python no repo.

    Um arquivo de ferramentas ou de biblioteca (ruff, maturin, black, requests) nao e stack de teste.
    Quando nao ha outra stack, o marcador Python basta: ver _detect."""
    for n in arquivos:
        try:
            with open(os.path.join(root, n), encoding="utf-8", errors="replace") as f:
                for linha in f:
                    if re.search(r"\bpytest\b", linha.split("#", 1)[0], re.IGNORECASE):
                        return True
        except OSError:
            continue
    return bool(arquivos) and _ha_testes_python(root)


def _detect(root):
    """Return (kind, notes) or (None, reason). First match wins."""
    has = lambda n: os.path.isfile(os.path.join(root, n))
    names = os.listdir(root)
    found = []
    if has("CMakeLists.txt"):
        files = _files(root)
        c = sum(f.endswith(".c") for f in files)
        cpp = sum(f.endswith((".cpp", ".cc", ".cxx")) for f in files)
        found.append("c" if c > cpp else "cpp")
    if has("package.json"):
        pkg = _read_json(os.path.join(root, "package.json"))
        deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
        if "vitest" in deps:
            found.append("node-vitest")
        elif "jest" in deps:
            found.append("node-jest")
        elif _npm_test_real(pkg):
            found.append("node-npm")
        else:
            found.append("node-sem-runner")
    if has("composer.json"):
        found.append("php" if os.path.isfile(os.path.join(root, "vendor", "bin", "phpunit"))
                     else "php-sem-phpunit")
    if has("go.mod"):
        found.append("go")
    if has("Cargo.toml"):
        found.append("rust")
    if any(n.endswith((".sln", ".csproj")) for n in names):
        found.append("dotnet")
    # Python: pytest.ini ou pyproject/setup/requirements que declare pytest ou tenha testes.
    # Sem outra stack, um marcador Python basta (projeto novo, antes do primeiro teste).
    sem_runner = ("node-sem-runner", "php-sem-phpunit")
    arquivos_py = [n for n in ("pyproject.toml", "setup.py") if has(n)]
    arquivos_py += [n for n in names if n.startswith("requirements") and n.endswith(".txt")
                    and has(n)]
    if has("pytest.ini") or _python_de_teste(root, arquivos_py) or (
            arquivos_py and not any(k not in sem_runner for k in found)):
        found.append("python")
    if not found:
        return None, "no recognized stack marker at the root"
    # Marcadores sem runner (npm init placeholder, composer sem phpunit) nao contam como stack.
    prontos = [k for k in found if k not in sem_runner]
    if not prontos:
        return None, f"{found[0]}: no test runner declared"
    if len(prontos) > 1:
        # Nao escolhemos por ordem: runner errado daria verde falso. A skill pergunta ao usuario.
        return None, ("ambiguo: mais de uma stack com preset na raiz ("
                      + ", ".join(prontos) + "); escolha qual roda os testes")
    return prontos[0], [k for k in found if k != prontos[0]]


def propose(root):
    kind, extra = _detect(root)
    if kind is None:
        return None, extra
    if kind in ("cpp", "c") and not _ctest_registrado(root):
        # Sem nenhum registro, ctest roda com zero testes e fica verde sempre: o guarda recusa.
        return None, ("projeto CMake sem testes registrados no CTest: acrescente enable_testing() "
                      "e add_test() (ou gtest_discover_tests(), catch_discover_tests() ou "
                      "doctest_discover_tests() para o seu framework de teste) e rode de novo "
                      "o tdd_init")
    if kind == "python":
        venv = os.path.isfile(os.path.join(root, ".venv", "bin", "python"))
        cfg = {
            "preset": "python-pytest",
            "test_command": (".venv/bin/python -m pytest -x -q" if venv
                             else "python3 -m pytest -x -q"),
            "timeout_sec": 60,
            "test_globs": ["**/tests/**", "**/test_*.py", "**/*_test.py", "**/conftest.py"],
        }
        excl = COMMON_EXCLUDES + EXTRA_EXCLUDES["python"]
    elif kind == "rust":
        cfg = {"preset": "rust-cargo", "test_command": CMD_RUST, "timeout_sec": 165}
        excl = COMMON_EXCLUDES + EXTRA_EXCLUDES["rust"]
    elif kind in ("cpp", "c"):
        cfg = {"preset": "cpp-ctest", "test_command": CMD_CPP, "timeout_sec": 165}
        if kind == "c":
            cfg["production_globs"] = ["**/*.c", "**/*.h"]
            cfg["test_globs"] = ["tests/**", "**/test_*.c", "**/*_test.c"]
        excl = COMMON_EXCLUDES + NATIVE_EXCLUDES
    else:
        preset = {"php": "php-phpunit", "go": "go-test", "dotnet": "dotnet-test"}.get(kind, kind)
        cfg = {"preset": preset, "test_command": tdd_common.PRESETS[preset]["test_command"]}
        if kind not in ("php",):
            cfg["timeout_sec"] = 120
        excl = COMMON_EXCLUDES + EXTRA_EXCLUDES[kind]
    cfg["exclude_globs"] = excl
    cfg["_onde_tdd_nao_cabe"] = (
        "Generated excludes: declarative UI, OS pass-through adapters, throwaway "
        "prototypes, one-off scripts, config/build and assets. Widen only with the "
        "reason written here.")
    if extra:
        cfg["_notas"] = "other stack markers found: " + ", ".join(extra)
    tdd_common.resolve_config(cfg)
    return cfg, None


def main(argv):
    if len(argv) != 3 or argv[1] not in ("propose", "write"):
        print("usage: tdd_init.py propose|write <root>", file=sys.stderr)
        return 2
    root = os.path.abspath(argv[2])
    cfg, reason = propose(root)
    if cfg is None:
        print(f"sem preset: {reason}", file=sys.stderr)
        return 3
    text = json.dumps(cfg, indent=2, ensure_ascii=False)
    if argv[1] == "propose":
        print(text)
        return 0
    target = os.path.join(root, ".claude", "tdd-guard.json")
    if os.path.exists(target):
        print(f"already exists, not touched: {target}", file=sys.stderr)
        return 4
    os.makedirs(os.path.dirname(target), exist_ok=True)
    try:
        with open(target, "x", encoding="utf-8") as f:
            f.write(text + "\n")
    except FileExistsError:
        return 4
    print(target)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
