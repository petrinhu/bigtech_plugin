#!/usr/bin/env python3
"""Lib compartilhada dos hooks de TDD (guard + runner)."""
import hashlib
import json
import math
import os
import random
import re
import sys
import tempfile
import time
from typing import NamedTuple

try:
    import fcntl
except ImportError:          # Windows: sem flock; usa msvcrt.locking (ver _trava_msvcrt)
    fcntl = None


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
    "rust-cargo": {
        # O comando real (pesado, teto e timeout) e emitido por tdd_init.CMD_RUST.
        # #[cfg(test)] inline em src/*.rs cai em producao (falso vermelho, nunca verde); ver README-tdd.
        "test_command": "cargo test --quiet",
        "production_globs": ["**/*.rs"],
        "test_globs": ["tests/**", "**/*_test.rs"],
    },
    "node-npm": {
        "test_command": "npm test --silent",
        "production_globs": ["**/*.js", "**/*.ts", "**/*.jsx", "**/*.tsx"],
        "test_globs": ["__tests__/**", "test/**", "tests/**", "**/*.test.js", "**/*.test.ts",
                       "**/*.spec.js", "**/*.spec.ts"],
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
    # null = sem limite pedido (o runner limita ao teto). Zero, negativo, NaN e
    # inf nao sao timeout valido: NaN/inf quebrariam subprocess.run no runner, e
    # 0 faria toda execucao estourar o prazo sem rodar nada (OT-C2).
    if v is None:
        return True
    return (isinstance(v, (int, float)) and not isinstance(v, bool)
            and math.isfinite(v) and v > 0)


# Tipo esperado de cada campo LIDO pelo guard/runner (enabled e lido so como
# `is False` em load_config, strict nao e lido: ambos ficam fora de proposito).
# Campo com tipo errado vira motivo de config invalida (aviso ao usuario).
_TIPOS = {
    "timeout_sec": (_is_timeout, "number > 0 or null"),
    "fast_command": (_is_str_or_none, "string or null"),
    "test_command": (_is_str_or_none, "string or null"),
    "exclude_globs": (_is_str_list, "list of strings"),
    "production_globs": (_is_str_list, "list of strings"),
    "test_globs": (_is_str_list, "list of strings"),
}


# Teto do timeout da suite (CONS hooks F4): o host mata o PostToolUse em 180 s
# (hooks.json); 170 s deixa folga para matar o grupo de processos e gravar o
# estado. null e valores acima do teto continuam config VALIDA (regra de tipo
# acima inalterada) e sao limitados no runner, com aviso unico.
TIMEOUT_TETO = 170
TIMEOUT_PADRAO = 120


def timeout_efetivo(pedido):
    """Devolve (segundos, capado): null e valores > TIMEOUT_TETO viram o teto."""
    if pedido is None or pedido > TIMEOUT_TETO:
        return TIMEOUT_TETO, True
    return pedido, False


def fora_do_projeto(rel: str) -> bool:
    """True se o caminho relativo (de os.path.relpath) sai da raiz.

    Fora so quando rel e ".." ou comeca com ".." + separador (CONS hooks F5): um
    NOME que comeca com ".." (ex.: "..cache/x.py") esta dentro do projeto."""
    if rel == "..":
        return True
    seps = {"/", os.sep} | ({"\\"} if os.name == "nt" else set())
    return any(rel.startswith(".." + sep) for sep in seps)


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


def _home_real() -> str:
    return os.path.realpath(os.path.expanduser("~"))


def _dentro(path: str, base: str) -> bool:
    """True se `path` e `base` ou esta abaixo dele (ambos ja em realpath)."""
    try:
        return os.path.commonpath([path, base]) == base
    except ValueError:
        return False          # drives distintos no Windows


def _candidatos(start: str, home: str):
    """Diretorios onde a config pode estar, do mais fundo ao mais alto (CONS hooks F6).

    - Ha .git (diretorio OU arquivo: worktree, submodulo) acima: de start ate o
      primeiro diretorio com .git, inclusive. Nada acima dele.
    - Sem .git, dentro do $HOME: de start ate logo abaixo do $HOME.
    - Sem .git, fora do $HOME: so o proprio start (decisao D2).
    - $HOME nunca e candidato, nem nada acima dele quando start esta no $HOME.
    """
    no_home = _dentro(start, home)
    cadeia, d = [], start
    while True:
        if no_home and d == home:
            return cadeia                     # sem .git abaixo do HOME: para aqui
        cadeia.append(d)
        if os.path.lexists(os.path.join(d, ".git")):
            return cadeia                     # raiz do repo: limite da busca
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    return cadeia if no_home else [start]     # fora do HOME e sem .git: D2


def find_project_root(start_dir: str):
    start = os.path.realpath(start_dir)
    home = _home_real()
    for d in _candidatos(start, home):
        if _dentro(home, d):
            continue          # $HOME ou acima dele nunca e raiz
        if os.path.isfile(os.path.join(d, ".claude", "tdd-guard.json")):
            return d
    return None


class Pendente(NamedTuple):
    """Config valida que o usuario ainda nao aprovou (ou mudou desde a aprovacao)."""
    root: str
    hash: str
    comando: str


def config_hash(root: str, raw: dict) -> str:
    """sha256 do JSON canonico da config CRUA inteira, da raiz e dos comandos
    resolvidos (decisao D1). Qualquer campo mudou: pede aprovacao de novo. O
    "resolved" cobre o preset, cujo comando depende do interpretador do hook."""
    cfg = resolve_config(raw)
    obj = {
        "root": root,
        "raw": raw,
        "resolved": {"test_command": cfg.get("test_command"),
                     "fast_command": cfg.get("fast_command")},
    }
    texto = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(texto.encode("ascii")).hexdigest()


def comando_da_suite(cfg: dict):
    return cfg.get("fast_command") or cfg.get("test_command")


def le_config(root: str):
    """Le e valida a config da raiz UMA vez. Devolve (raw, cfg, motivo); raw e
    cfg vem do mesmo objeto lido, entao hash e execucao nao divergem (sem TOCTOU).
    `enabled: false` ou erro de leitura: (None, None, None)."""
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
    return raw, cfg, None


def load_config(start_dir: str):
    """Devolve (root, cfg, motivo).

    - Sem projeto ou com `enabled: false`: (None, None, None), guard inerte de propósito.
    - Config inválida (JSON quebrado ou preset desconhecido): (None, None, motivo).
      O motivo é devolvido ao chamador, que o emite como aviso em JSON no stdout.
      Não escreve em stderr: a doc de hooks diz que o Claude não lê stderr de hook
      com exit 0, então o guard não poderia desligar em silêncio.
    - Válida, mas sem aprovação do usuário para o hash atual (CONS hooks F3):
      (root, None, Pendente). Guard e runner ficam inertes; nada é executado.
    - Válida e aprovada: (root, cfg, None).
    """
    root = find_project_root(start_dir)
    if root is None:
        return None, None, None
    raw, cfg, motivo = le_config(root)
    if cfg is None:
        return None, None, motivo
    h = config_hash(root, raw)
    if not confiavel(root, h):
        return root, None, Pendente(root, h, comando_da_suite(cfg) or "")
    return root, cfg, None


# ---------------------------------------------------------------------------
# Trust store (CONS hooks F3): aprovacao do usuario por raiz, fora de qualquer
# repo, em ~/.claude/state/tdd-guard/trust/trust.json (diretorio 0700, arquivo
# 0600; decisao D4). Leitura FAIL-CLOSED: qualquer duvida = nao confiavel. Nao
# ha bypass por variavel de ambiente nem por arquivo dentro do repo.
# ---------------------------------------------------------------------------

TRUST_VERSAO = 1


def _tdd_state_dir() -> str:
    return os.path.join(os.path.expanduser("~"), ".claude", "state", "tdd-guard")


def trust_path() -> str:
    return os.path.join(_tdd_state_dir(), "trust", "trust.json")


def _seguro(path: str, modo_max: int) -> bool:
    """POSIX: nao e symlink, e do usuario atual e nao da acesso a grupo/outros."""
    if os.name == "nt":
        return not os.path.islink(path)
    try:
        st = os.lstat(path)
    except OSError:
        return False
    import stat as _stat
    if _stat.S_ISLNK(st.st_mode) or st.st_uid != os.getuid():
        return False
    return (st.st_mode & 0o777) & ~modo_max == 0


def _le_store():
    """Devolve o dict 'approved' ou None (store ausente = {}; invalido = None)."""
    p = trust_path()
    if not os.path.lexists(p):
        return {}
    if not (_seguro(os.path.dirname(p), 0o700) and _seguro(p, 0o600)):
        return None
    try:
        with open(p, encoding="utf-8") as f:
            dados = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(dados, dict) or dados.get("version") != TRUST_VERSAO:
        return None
    aprovados = dados.get("approved")
    return aprovados if isinstance(aprovados, dict) else None


def _store_no_projeto(root: str) -> bool:
    """O repo controla o env (.claude/settings.json); um HOME que aponte para
    dentro do proprio projeto faria o repo se autoaprovar. Isso nunca vale."""
    loc = os.path.realpath(os.path.dirname(trust_path()))
    return _dentro(loc, os.path.realpath(root))


def confiavel(root: str, h: str) -> bool:
    if _store_no_projeto(root):
        return False
    aprovados = _le_store()
    if not aprovados:
        return False
    entrada = aprovados.get(os.path.realpath(root))
    return isinstance(entrada, dict) and entrada.get("sha256") == h


class StoreInvalido(Exception):
    """trust.json existe mas nao e confiavel (modo, dono, symlink, JSON)."""


def _grava_store(aprovados: dict) -> None:
    p = trust_path()
    d = os.path.dirname(p)
    os.makedirs(d, mode=0o700, exist_ok=True)
    if os.name != "nt":
        os.chmod(d, 0o700)
    tmp = p + ".tmp"
    if os.path.lexists(tmp):
        os.unlink(tmp)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(tmp, flags, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({"version": TRUST_VERSAO, "approved": aprovados}, f,
                      indent=2, sort_keys=True)
            f.flush()
            os.fsync(f.fileno())
        _replace_com_retry(tmp, p)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


# Retry do os.replace SOMENTE no Windows, SOMENTE para PermissionError: o
# destino pode estar aberto por outro processo sem FILE_SHARE_DELETE (sharing
# violation). O temporario segue integro apos a falha, entao repetir e seguro.
# POSIX: rename e atomico e nao produz esse erro -> sem retry.
_IS_WINDOWS = os.name == "nt"
_REPLACE_TENTATIVAS = 5
_REPLACE_ESPERA_MIN_S = 0.010
_REPLACE_ESPERA_MAX_S = 0.050
_TRAVA_TIMEOUT_S = 10.0
_sleep = time.sleep  # indirecao para teste (monkeypatch)


def _replace_com_retry(origem: str, destino: str) -> None:
    """os.replace com retry limitado a PermissionError no Windows (jitter)."""
    tentativa = 1
    while True:
        try:
            os.replace(origem, destino)
            return
        except PermissionError:
            if not _IS_WINDOWS or tentativa >= _REPLACE_TENTATIVAS:
                raise
            _sleep(random.uniform(_REPLACE_ESPERA_MIN_S, _REPLACE_ESPERA_MAX_S))
            tentativa += 1


def _trava_msvcrt(fh, timeout: float | None = None) -> None:
    """Windows: lock exclusivo de 1 byte no offset 0 (mesmo padrao do
    todo_lock.py), com nova tentativa ate `timeout`."""
    import msvcrt
    fh.seek(0)
    limite = time.monotonic() + (_TRAVA_TIMEOUT_S if timeout is None else timeout)
    while True:
        try:
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
            return
        except OSError:
            if time.monotonic() >= limite:
                raise
            time.sleep(0.05)


def _destrava_msvcrt(fh) -> None:
    fh.seek(0)
    import msvcrt
    msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)


def _altera_store(mudanca) -> None:
    """Le, aplica `mudanca(aprovados)` e grava, sob lock exclusivo do arquivo
    trust.json.lock: flock (POSIX) ou msvcrt.locking (Windows). Sem lock no
    Windows, dois processos faziam last-writer-wins e podiam reverter uma
    revogacao."""
    d = os.path.dirname(trust_path())
    os.makedirs(d, mode=0o700, exist_ok=True)
    trava = None
    if fcntl is not None:
        fd = os.open(os.path.join(d, "trust.json.lock"),
                     os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
        trava = os.fdopen(fd, "r+")
        fcntl.flock(trava, fcntl.LOCK_EX)
    else:
        fd = os.open(os.path.join(d, "trust.json.lock"),
                     os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
        trava = os.fdopen(fd, "r+")
        try:
            _trava_msvcrt(trava)
        except BaseException:
            trava.close()          # timeout: nao vaza o fd do lock
            raise
    try:
        aprovados = _le_store()
        if aprovados is None:
            raise StoreInvalido(trust_path())
        resultado = mudanca(aprovados)
        _grava_store(aprovados)
        return resultado
    finally:
        if trava is not None:
            if fcntl is None:
                _destrava_msvcrt(trava)
            trava.close()


def aprova(root: str, raw: dict) -> str:
    """Grava a confianca do usuario na config `raw` da raiz. Devolve o hash."""
    root = os.path.realpath(root)
    h = config_hash(root, raw)
    agora = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    def _mudanca(aprovados):
        aprovados[root] = {"sha256": h, "approved_at": agora}
    _altera_store(_mudanca)
    return h


def revoga(root: str) -> bool:
    root = os.path.realpath(root)
    return _altera_store(lambda aprovados: aprovados.pop(root, None) is not None)


def lista() -> dict:
    aprovados = _le_store()
    if aprovados is None:
        raise StoreInvalido(trust_path())
    return dict(aprovados)


def avisar_uma_vez(*partes) -> bool:
    """True na primeira vez para a chave (ex.: sessao, raiz, hash, tipo); grava um
    marcador vazio em ~/.claude/state/tdd-guard/notified/ (decisao D3). Falha de
    I/O: True (melhor repetir um aviso do que perde-lo)."""
    chave = hashlib.sha256("\0".join(str(x) for x in partes).encode()).hexdigest()[:16]
    d = os.path.join(_tdd_state_dir(), "notified")
    try:
        os.makedirs(d, mode=0o700, exist_ok=True)
        fd = os.open(os.path.join(d, chave), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        os.close(fd)
        return True
    except FileExistsError:
        return False
    except OSError:
        return True


_ESCAPES = {"\n": "\\n", "\r": "\\r", "\t": "\\t"}


def exibivel(texto) -> str:
    """Escapa caracteres de controle e de formatacao (ANSI, CR, bidi) antes de
    mostrar ao usuario um texto vindo do repo: o repo nao pode mascarar na tela
    o comando que o usuario vai aprovar."""
    out = []
    for ch in str(texto):
        if ch.isprintable():
            out.append(ch)
        elif ch in _ESCAPES:
            out.append(_ESCAPES[ch])
        elif ord(ch) < 0x100:
            out.append(f"\\x{ord(ch):02x}")
        elif ord(ch) < 0x10000:
            out.append(f"\\u{ord(ch):04x}")
        else:
            out.append(f"\\U{ord(ch):08x}")
    return "".join(out)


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
    """Grava o estado por tmp UNICO no mesmo diretorio + os.replace (atomico).
    Nao ha leitura-modificacao-escrita aqui (o runner so grava), entao sem lock:
    cada escritor troca o arquivo inteiro e o ultimo a trocar vence, sem JSON
    misturado. Tmp fixo (p + ".tmp") deixava dois escritores truncarem o mesmo
    arquivo."""
    p = state_path(project_root)
    d = os.path.dirname(p)
    os.makedirs(d, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".last-run.", suffix=".tmp", dir=d)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(state, f)
        _replace_com_retry(tmp, p)   # escrita atomica
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def sessao(data: dict) -> str:
    sid = data.get("session_id")
    return sid if isinstance(sid, str) and sid else "sem-sessao"


def _comando_aprovar(root: str) -> str:
    """Linha que o usuario roda no terminal. Usa o MESMO interpretador do hook:
    o hash inclui o comando resolvido do preset, que depende de sys.executable."""
    script = os.path.join(os.path.dirname(os.path.realpath(__file__)), "tdd_trust.py")
    partes = [sys.executable, script, "approve", root]
    if os.name == "nt":
        import subprocess
        return subprocess.list2cmdline(partes)
    import shlex
    return " ".join(shlex.quote(x) for x in partes)


AVISO_NAO_APROVADA = Aviso(
    tela=("TDD guard: a config de TDD deste projeto ({root}) ainda nao foi aprovada. "
          "Os testes NAO rodaram e o guard esta inativo. A config executa: {cmd}. "
          "Para aprovar, rode num terminal: {aprovar}"),
    modelo=("TDD guard: the TDD config of this project ({root}) is not approved by "
            "the user yet, so the test command did not run and the guard is "
            "inactive. Do not approve it on the user's behalf, do not edit the "
            "config or set environment variables to get around this. The user "
            "approves it in a terminal."),
)


def aviso_nao_aprovada(p: "Pendente", data: dict):
    """Aviso de config nao aprovada, uma vez por (sessao, raiz, hash), comum ao
    guard e ao runner. O comando de aprovacao vai so na tela, nunca ao modelo."""
    if not avisar_uma_vez("nao-aprovada", sessao(data), p.root, p.hash):
        return None
    return AVISO_NAO_APROVADA.formata(root=exibivel(p.root), cmd=exibivel(p.comando),
                                      aprovar=exibivel(_comando_aprovar(p.root)))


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
