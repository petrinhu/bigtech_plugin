#!/usr/bin/env python3
"""Lib compartilhada dos hooks de TDD (guard + runner)."""
import hashlib
import json
import math
import os
import re
import sys
from typing import NamedTuple


class Aviso(NamedTuple):
    """Aviso de exit 0 em dois canais: `tela` (pt-br, vai em systemMessage) e
    `modelo` (ingles, vai em additionalContext). Os templates usam {campos} de str.format."""
    tela: str
    modelo: str

    def formata(self, **campos) -> "Aviso":
        return Aviso(self.tela.format(**campos), self.modelo.format(**campos))


def _glob_to_regex(pattern: str) -> str:
    pattern = pattern.strip("/")
    out, i, n = [], 0, len(pattern)
    while i < n:
        ch = pattern[i]
        if ch == "*":
            if i + 1 < n and pattern[i + 1] == "*":  # '**'
                j = i + 2
                if j < n and pattern[j] == "/":
                    out.append(r"(?:.*/)?")   # '**/' -> zero+ segmentos ancorados em '/'
                    j += 1
                else:
                    out.append(".*")          # '**' final -> casa tudo
                i = j
                continue
            out.append("[^/]*")  # '*' fica num unico segmento
            i += 1
        elif ch == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(ch))
            i += 1
    return "^" + "".join(out) + "$"


def _normpath(rel_path: str) -> str:
    """Normaliza o separador para '/' antes do match de glob.

    Cross-OS: no Windows, os.path.relpath devolve caminhos com '\\'. Os globs
    (presets e config) sao sempre POSIX ('/'). Sem normalizar, nenhum glob
    casaria no Windows e classify() retornaria sempre 'ignored' -> guard/runner
    ficariam inertes. No Linux/mac o separador ja e '/', entao isto e no-op.
    """
    return rel_path.replace("\\", "/")


def glob_match(rel_path: str, pattern: str) -> bool:
    rel_path = _normpath(rel_path)
    return re.match(_glob_to_regex(pattern), rel_path.strip("/")) is not None


PRESETS = {
    "python-pytest": {
        # Mesmo interpretador do hook (venv/CI/Windows); evita binario "pytest" fora do PATH.
        "test_command": f"{sys.executable} -m pytest -x -q",
        "production_globs": ["**/*.py"],
        "test_globs": ["tests/**", "**/test_*.py", "**/*_test.py", "**/conftest.py"],
    },
    "php-phpunit": {
        # O test_command roda no shell do SO (shell=True). No Windows (cmd.exe)
        # a barra POSIX "vendor/bin/phpunit" pode nao resolver; o usuario ajusta
        # o caminho na sua config (.claude/tdd-guard.json), ex.:
        # "vendor\\bin\\phpunit" ou "php vendor/bin/phpunit". Nao normalizamos
        # aqui de proposito: o comando e responsabilidade do usuario/SO.
        "test_command": "vendor/bin/phpunit",
        "production_globs": ["**/*.php"],
        "test_globs": ["tests/**", "**/*Test.php"],
    },
    "node-vitest": {
        "test_command": "npx vitest run",
        "production_globs": ["**/*.js", "**/*.ts", "**/*.jsx", "**/*.tsx"],
        "test_globs": ["**/*.test.js", "**/*.test.ts", "**/*.test.jsx",
                       "**/*.test.tsx", "**/*.spec.js", "**/*.spec.ts"],
    },
    "node-jest": {
        "test_command": "npx jest",
        "production_globs": ["**/*.js", "**/*.ts", "**/*.jsx", "**/*.tsx"],
        "test_globs": ["__tests__/**", "**/*.test.js", "**/*.test.ts"],
    },
    "go-test": {
        "test_command": "go test ./...",
        "production_globs": ["**/*.go"],
        "test_globs": ["**/*_test.go"],
    },
    "cpp-ctest": {
        "test_command": "ctest --output-on-failure",
        "production_globs": ["**/*.cpp", "**/*.cc", "**/*.cxx", "**/*.h", "**/*.hpp"],
        "test_globs": ["tests/**", "**/test_*.cpp", "**/*_test.cpp"],
    },
    "dotnet-test": {
        "test_command": "dotnet test",
        "production_globs": ["**/*.cs"],
        "test_globs": ["**/*Tests.cs", "**/*Test.cs"],
    },
}

_DEFAULTS = {
    "enabled": True,
    "strict": True,
    "timeout_sec": 120,
    "fast_command": None,
    "exclude_globs": [],
    "production_globs": [],
    "test_globs": [],
    "test_command": None,
}


def _is_str_or_none(v) -> bool:
    return v is None or isinstance(v, str)


def _is_str_list(v) -> bool:
    return isinstance(v, list) and all(isinstance(x, str) for x in v)


def _is_timeout(v) -> bool:
    # null = sem limite (o main ja tratava assim). Negativo, NaN e inf nao sao
    # timeout valido: NaN/inf quebrariam subprocess.run no runner.
    if v is None:
        return True
    return (isinstance(v, (int, float)) and not isinstance(v, bool)
            and math.isfinite(v) and v >= 0)


# Tipo esperado de cada campo LIDO pelo guard/runner (enabled e lido so como
# `is False` em load_config, strict nao e lido: ambos ficam fora de proposito).
# Campo com tipo errado vira motivo de config invalida (aviso ao usuario).
_TIPOS = {
    "timeout_sec": (_is_timeout, "number >= 0 or null"),
    "fast_command": (_is_str_or_none, "string or null"),
    "test_command": (_is_str_or_none, "string or null"),
    "exclude_globs": (_is_str_list, "list of strings"),
    "production_globs": (_is_str_list, "list of strings"),
    "test_globs": (_is_str_list, "list of strings"),
}


def resolve_config(raw: dict) -> dict:
    for campo, (ok, esperado) in _TIPOS.items():
        if campo in raw and not ok(raw[campo]):
            raise ValueError(
                f"field '{campo}' has the wrong type (expected {esperado}): "
                f"{raw[campo]!r}")
    cfg = dict(_DEFAULTS)
    preset = raw.get("preset")
    if preset and not isinstance(preset, str):
        raise ValueError(f"field 'preset' must be a string: {preset!r}")
    if preset:
        if preset not in PRESETS:
            raise ValueError(f"unknown preset: {preset}")
        cfg.update(PRESETS[preset])
    cfg.update({k: v for k, v in raw.items() if k != "preset"})
    return cfg


def find_project_root(start_dir: str):
    d = os.path.realpath(start_dir)
    while True:
        if os.path.isfile(os.path.join(d, ".claude", "tdd-guard.json")):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent


def load_config(start_dir: str):
    """Devolve (root, cfg, motivo).

    - Sem projeto ou com `enabled: false`: (None, None, None), guard inerte de propósito.
    - Config inválida (JSON quebrado ou preset desconhecido): (None, None, motivo).
      O motivo é devolvido ao chamador, que o emite como aviso em JSON no stdout.
      Não escreve em stderr: a doc de hooks diz que o Claude não lê stderr de hook
      com exit 0, então o guard não poderia desligar em silêncio.
    - Válida: (root, cfg, None).
    """
    root = find_project_root(start_dir)
    if root is None:
        return None, None, None
    config_path = os.path.join(root, ".claude", "tdd-guard.json")
    try:
        with open(config_path, encoding="utf-8") as f:
            raw = json.load(f)
    except json.JSONDecodeError as e:
        return None, None, f"invalid JSON in {config_path}: {e}"
    except Exception:
        return None, None, None
    if not isinstance(raw, dict):
        return None, None, f"{config_path}: the root must be a JSON object"
    if raw.get("enabled") is False:
        return None, None, None
    try:
        cfg = resolve_config(raw)
    except ValueError as e:
        return None, None, f"{config_path}: {e}"
    return root, cfg, None


def classify(rel_path: str, cfg: dict) -> str:
    # rel_path chega de os.path.relpath, que no Windows usa '\' (os.sep).
    # Normaliza para '/' aqui tambem (alem de glob_match) para que a
    # classificacao independa do separador do SO. No-op no Linux/mac.
    rel_path = rel_path.replace(os.sep, "/").replace("\\", "/")
    for g in cfg.get("exclude_globs", []):
        if glob_match(rel_path, g):
            return "excluded"
    for g in cfg.get("test_globs", []):
        if glob_match(rel_path, g):
            return "test"
    for g in cfg.get("production_globs", []):
        if glob_match(rel_path, g):
            return "production"
    return "ignored"


def state_path(project_root: str) -> str:
    h = hashlib.sha256(os.path.realpath(project_root).encode()).hexdigest()[:16]
    base = os.path.join(os.path.expanduser("~"), ".claude", "state", "tdd-guard", h)
    return os.path.join(base, "last-run.json")


def read_state(project_root: str):
    """Le o estado da ultima execucao de teste.

    Distingue dois casos que NAO podem ser confundidos pelo guard:
      - estado AUSENTE (arquivo nao existe) ou CORROMPIDO (JSON invalido)
        -> retorna None (legitimo; ainda nao houve red registrado).
      - ERRO DE I/O ao ler (PermissionError, disco, FS read-only, etc.)
        -> propaga OSError, para o chamador poder FAIL-OPEN em vez de tratar
        como "sem teste" e bloquear edicao de producao legitima.
    """
    try:
        with open(state_path(project_root), encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return None                 # estado ausente: legitimo
    except (ValueError, json.JSONDecodeError):
        return None                 # estado corrompido: trata como ausente
    # OSError/PermissionError e demais erros de I/O propagam de proposito.


def write_state(project_root: str, state: dict) -> None:
    p = state_path(project_root)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f)
    os.replace(tmp, p)   # escrita atomica


def extract_file_path(data: dict) -> str:
    ti = data.get("tool_input")
    if not isinstance(ti, dict):
        return ""
    return ti.get("file_path", "") or ""


def parse_totals(text: str) -> dict:
    totals = {}
    m = re.search(r"(\d+) passed", text)
    if m:
        totals["passed"] = int(m.group(1))
    m = re.search(r"(\d+) failed", text)
    if m:
        totals["failed"] = int(m.group(1))
    m = re.search(r"(\d+) error", text)         # pytest: coleta/fixture error
    if m:
        totals["failed"] = totals.get("failed", 0) + int(m.group(1))
    m = re.search(r"Failures:\s*(\d+)", text)   # phpunit
    if m and int(m.group(1)) > 0:
        totals["failed"] = int(m.group(1))
    return totals
