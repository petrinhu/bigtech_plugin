#!/usr/bin/env python3
"""Propose or write .claude/tdd-guard.json for a new project (deterministic).

  tdd_init.py propose <root>   print the config JSON; exit 3 if no stack preset
  tdd_init.py write <root>     create <root>/.claude/tdd-guard.json; exit 3 if no
                               stack, exit 4 if the file already exists

Never approves the config and never writes to the Claude config directory's state.
"""
import json
import os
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
CMD_CPP = (
    'P="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/bin/pesado"; '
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
    "dotnet": ["**/Program.cs", "**/Migrations/**"],
}
SKIP_DIRS = {"node_modules", "vendor", "third_party"}


def _files(root):
    if os.path.exists(os.path.join(root, ".git")):
        try:
            out = subprocess.run(["git", "-C", root, "ls-files"], capture_output=True,
                                 text=True, timeout=30, check=True).stdout
            return out.splitlines()
        except (OSError, subprocess.SubprocessError):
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
            return json.load(f)
    except (OSError, ValueError):
        return {}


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
    if any(has(n) for n in ("pyproject.toml", "setup.py", "pytest.ini")) or any(
            n.startswith("requirements") and n.endswith(".txt") for n in names):
        found.append("python")
    if has("package.json"):
        pkg = _read_json(os.path.join(root, "package.json"))
        deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
        if "vitest" in deps:
            found.append("node-vitest")
        elif "jest" in deps:
            found.append("node-jest")
        else:
            found.append("node-sem-runner")
    if has("composer.json"):
        found.append("php" if os.path.isfile(os.path.join(root, "vendor", "bin", "phpunit"))
                     else "php-sem-phpunit")
    if has("go.mod"):
        found.append("go")
    if any(n.endswith((".sln", ".csproj")) for n in names):
        found.append("dotnet")
    if not found:
        return None, "no recognized stack marker at the root"
    if found[0] in ("node-sem-runner", "php-sem-phpunit"):
        return None, f"{found[0]}: no test runner declared"
    return found[0], found[1:]


def propose(root):
    kind, extra = _detect(root)
    if kind is None:
        return None, extra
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
