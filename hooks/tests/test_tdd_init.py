import json
import os
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest
import tdd_common as c

# CMake com teste registrado no CTest (o preset C/C++ exige isso).
CTEST_OK = "enable_testing()\nadd_test(NAME unit COMMAND unit)\n"

INIT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tdd_init.py")


def _path_sem_pesado():
    """PATH do runner sem as pastas que tem um `pesado`: o comando acha o pesado pelo PATH primeiro,
    e o teste nunca pode chegar ao pesado real da maquina."""
    pastas = os.environ.get("PATH", "").split(os.pathsep)
    return os.pathsep.join(p for p in pastas if not os.path.exists(os.path.join(p or ".", "pesado")))


@pytest.fixture(autouse=True)
def _home(tmp_path_factory, monkeypatch):
    home = tmp_path_factory.mktemp("home")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.setenv("PATH", _path_sem_pesado())
    return home


def _run(*args):
    return subprocess.run([sys.executable, INIT, *args], capture_output=True, text=True)


def _touch(root, rel, text=""):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def _propose(root):
    r = _run("propose", str(root))
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_t1_python_with_venv(tmp_path):
    _touch(tmp_path, "pyproject.toml", "[tool.pytest.ini_options]\n")
    _touch(tmp_path, ".venv/bin/python")
    cfg = _propose(tmp_path)
    assert cfg["preset"] == "python-pytest"
    assert cfg["test_command"].startswith(".venv/bin/python -m pytest")
    c.resolve_config(cfg)


def test_t2_c_only_is_production(tmp_path):
    _touch(tmp_path, "CMakeLists.txt", CTEST_OK)
    _touch(tmp_path, "src/a.c")
    cfg = c.resolve_config(_propose(tmp_path))
    assert c.classify("src/a.c", cfg) == "production"


def test_t3_cpp_builds_before_ctest_and_excludes(tmp_path):
    _touch(tmp_path, "CMakeLists.txt", CTEST_OK)
    _touch(tmp_path, "src/a.cpp")
    cfg = c.resolve_config(_propose(tmp_path))
    cmd = cfg["test_command"]
    assert cmd.index("cmake --build") < cmd.index("ctest")
    assert c.classify("src/ui/janela.cpp", cfg) == "excluded"
    assert c.classify("tests/ui/janela_test.cpp", cfg) == "test"


def test_t4_empty_root_exits_3_and_writes_nothing(tmp_path):
    r = _run("propose", str(tmp_path))
    assert r.returncode == 3
    assert "sem preset" in r.stderr
    r = _run("write", str(tmp_path))
    assert r.returncode == 3
    assert not (tmp_path / ".claude").exists()


def test_t5_write_never_overwrites(tmp_path):
    _touch(tmp_path, "pyproject.toml", "[tool.pytest.ini_options]\n")
    _touch(tmp_path, ".claude/tdd-guard.json", '{"preset": "go-test"}')
    before = (tmp_path / ".claude/tdd-guard.json").read_bytes()
    r = _run("write", str(tmp_path))
    assert r.returncode == 4
    assert (tmp_path / ".claude/tdd-guard.json").read_bytes() == before


def test_write_creates_file(tmp_path):
    _touch(tmp_path, "go.mod")
    r = _run("write", str(tmp_path))
    assert r.returncode == 0
    cfg = json.loads((tmp_path / ".claude/tdd-guard.json").read_text())
    assert cfg["preset"] == "go-test"
    assert cfg["test_command"] == "go test ./..."


FAKE_PESADO = (
    '#!/bin/sh\n'
    'if [ "$1" = "--fila" ]; then echo "$FAKE_FILA"; exit 0; fi\n'
    'echo "$*" >> "$HOME/log"\n'
    'exit ${FAKE_RC:-0}\n'
)


BASE_LITERAL = "BASE=/var/tmp/builds;"
POSIX_ONLY = pytest.mark.skipif(os.name == "nt", reason="POSIX shell command")


def _with_base(cmd, base):
    """Testes trocam a base literal por um tmp; o resto do comando e o real."""
    assert cmd.count(BASE_LITERAL) == 1, "CMD_CPP perdeu a atribuicao de BASE"
    return cmd.replace(BASE_LITERAL, f"BASE={base};")


def _proj(tmp_path):
    root = tmp_path / "proj"
    _touch(root, "CMakeLists.txt", CTEST_OK)
    _touch(root, "src/a.cpp")
    return root


def _cmd(root, base):
    return _with_base(_propose(root)["test_command"], str(base))


def _fake_pesado(home):
    pesado = home / ".claude" / "bin" / "pesado"
    pesado.parent.mkdir(parents=True, exist_ok=True)
    pesado.write_text(FAKE_PESADO)
    pesado.chmod(0o755)


def _perfil_no_tmp(home):
    """Windows: o perfil do hook e a pasta do teste (SEC-ES1, W-MODO), nunca o do runner.
    SYSTEMROOT e os demais vem do os.environ de cada chamada."""
    local = os.path.join(str(home), "AppData", "Local")
    os.makedirs(local, exist_ok=True)
    return {"USERPROFILE": str(home), "LOCALAPPDATA": local, "TEMP": local, "TMP": local}


def _exec(cmd, cwd, home, fila="fila vazia", rc=None, config_dir=None):
    env = os.environ | {"HOME": str(home), "FAKE_FILA": fila} | _perfil_no_tmp(home)
    env.pop("FAKE_RC", None)
    env.pop("CLAUDE_CONFIG_DIR", None)
    if config_dir is not None:
        env["CLAUDE_CONFIG_DIR"] = str(config_dir)
    if rc is not None:
        env["FAKE_RC"] = str(rc)
    return subprocess.run(["sh", "-c", cmd], cwd=cwd, env=env,
                          capture_output=True, text=True)


def _assert_refused(r, home, needle):
    assert r.returncode == 126, r.stderr
    assert "unsafe" in r.stderr and needle in r.stderr, r.stderr
    assert not (home / "log").exists(), "pesado nao deve rodar com a base insegura"


@POSIX_ONLY
def test_cpp_guard_text_has_every_check(tmp_path):
    cmd = _cmd(_proj(tmp_path), "/var/tmp/builds")
    for frag in ['[ -L "$BASE" ]', '[ -L "$S" ]', '[ ! -L "$d" ]', '[ -O "$d" ]',
                 'stat -L -c %a', '*[0145][0145]', 'umask 077', 'mkdir -p -m 700',
                 'id -u', 'B=$D/$(pwd | sha1sum | cut -c1-12)']:
        assert frag in cmd, frag


@POSIX_ONLY
def test_cpp_fresh_base_creates_private_build_dir(tmp_path, _home):
    _fake_pesado(_home)
    root = _proj(tmp_path)
    base = tmp_path / "builds"
    r = _exec(_cmd(root, base), root, _home)
    assert r.returncode == 0, r.stderr
    final = base / str(os.getuid()) / "tdd"
    assert stat.S_IMODE(final.stat().st_mode) == 0o700
    assert "--teto 2 -- sh -c" in (_home / "log").read_text()


@POSIX_ONLY
def test_cpp_refuses_symlinked_base(tmp_path, _home):
    _fake_pesado(_home)
    root = _proj(tmp_path)
    # Arvore inteira pre-criada dentro do alvo (700, nosso dono): so o -L barra.
    real = tmp_path / "real"
    (real / str(os.getuid()) / "tdd").mkdir(parents=True, mode=0o700)
    os.chmod(real, 0o700)
    os.chmod(real / str(os.getuid()), 0o700)
    link = tmp_path / "link"
    link.symlink_to(real, target_is_directory=True)
    r = _exec(_cmd(root, link), root, _home)
    _assert_refused(r, _home, str(link))


@POSIX_ONLY
def test_cpp_refuses_symlinked_final_dir(tmp_path, _home):
    _fake_pesado(_home)
    root = _proj(tmp_path)
    base = tmp_path / "builds"
    user_dir = base / str(os.getuid())
    user_dir.mkdir(parents=True, mode=0o700)
    os.chmod(base, 0o700)
    target = tmp_path / "elsewhere"
    target.mkdir(mode=0o700)
    (user_dir / "tdd").symlink_to(target, target_is_directory=True)
    r = _exec(_cmd(root, base), root, _home)
    _assert_refused(r, _home, str(user_dir / "tdd"))
    assert not any(target.iterdir())


@POSIX_ONLY
def test_cpp_refuses_group_writable_final_dir(tmp_path, _home):
    _fake_pesado(_home)
    root = _proj(tmp_path)
    base = tmp_path / "builds"
    user_dir = base / str(os.getuid())
    final = user_dir / "tdd"
    final.mkdir(parents=True)
    os.chmod(base, 0o700)
    os.chmod(user_dir, 0o700)
    os.chmod(final, 0o775)
    r = _exec(_cmd(root, base), root, _home)
    _assert_refused(r, _home, str(final))


@POSIX_ONLY
def test_cpp_refuses_base_owned_by_other_user(tmp_path, _home):
    # /usr e do root (755): sem root, mkdir falha em silencio e so o -O barra.
    if os.geteuid() == 0 or os.stat("/usr").st_uid == os.geteuid():
        pytest.skip("precisa de um diretorio de outro dono, e nao rodar como root")
    _fake_pesado(_home)
    root = _proj(tmp_path)
    r = _exec(_cmd(root, Path("/usr")), root, _home)
    _assert_refused(r, _home, "unsafe (/usr)")


@POSIX_ONLY
def test_cpp_honors_claude_config_dir(tmp_path, _home):
    # HOME sem pesado; o pesado falso so existe em CLAUDE_CONFIG_DIR. O comando
    # tem de achar o de CLAUDE_CONFIG_DIR (PES-1), nao o de $HOME/.claude.
    cfg_dir = tmp_path / "cfg"
    _fake_pesado(tmp_path / "cfg_root")
    (tmp_path / "cfg_root" / ".claude").rename(cfg_dir)
    assert (cfg_dir / "bin" / "pesado").exists()
    assert not (_home / ".claude" / "bin" / "pesado").exists()
    root = _proj(tmp_path)
    r = _exec(_cmd(root, tmp_path / "builds"), root, _home, config_dir=cfg_dir)
    assert r.returncode == 0, r.stderr
    assert "--teto 2 -- sh -c" in (_home / "log").read_text()


def _pesado_no_path(tmp_path, monkeypatch):
    """Pesado falso so numa pasta do PATH (AP-20: o pesado e chamado pelo nome, fora da configuracao)."""
    bin_dir = tmp_path / "pathbin"
    bin_dir.mkdir()
    pesado = bin_dir / "pesado"
    pesado.write_text(FAKE_PESADO)
    pesado.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")


@POSIX_ONLY
def test_cpp_finds_pesado_by_name_on_path(tmp_path, _home, monkeypatch):
    _pesado_no_path(tmp_path, monkeypatch)
    assert not (_home / ".claude" / "bin" / "pesado").exists()
    root = _proj(tmp_path)
    r = _exec(_cmd(root, tmp_path / "builds"), root, _home)
    assert r.returncode == 0, r.stderr
    assert "--teto 2 -- sh -c" in (_home / "log").read_text()


@POSIX_ONLY
def test_rust_finds_pesado_by_name_on_path(tmp_path, _home, monkeypatch):
    _touch(tmp_path, "Cargo.toml", '[package]\nname = "x"\n')
    _touch(tmp_path, "src/lib.rs", "pub fn f() {}\n")
    _pesado_no_path(tmp_path, monkeypatch)
    cmd = _propose(tmp_path)["test_command"]
    r = _exec(cmd, tmp_path, _home, fila="TICKET x")
    assert r.returncode == 126, r.stderr
    r = _exec(cmd, tmp_path, _home, fila="fila vazia", rc=0)
    assert r.returncode == 0, r.stderr
    assert "--teto 2 -- cargo test --quiet" in (_home / "log").read_text()


@POSIX_ONLY
def test_t6_cpp_command_goes_through_pesado_queue(tmp_path, _home):
    _touch(tmp_path, "CMakeLists.txt", CTEST_OK)
    _touch(tmp_path, "src/a.cpp")
    cfg = _propose(tmp_path)
    tdd_init_cmd = _with_base(cfg["test_command"], str(_home / "builds"))
    assert "flock" not in tdd_init_cmd and "pesado.lock" not in tdd_init_cmd
    assert cfg["timeout_sec"] == 165
    if os.name == "nt":
        pytest.skip("POSIX shell command")

    pesado = _home / ".claude" / "bin" / "pesado"
    pesado.parent.mkdir(parents=True)
    pesado.write_text(FAKE_PESADO)
    pesado.chmod(0o755)
    log = _home / "log"

    def run(fila, rc=None):
        env = os.environ | {"HOME": str(_home), "FAKE_FILA": fila} | _perfil_no_tmp(_home)
        env.pop("FAKE_RC", None)
        env.pop("CLAUDE_CONFIG_DIR", None)
        if rc is not None:
            env["FAKE_RC"] = str(rc)
        return subprocess.run(["sh", "-c", tdd_init_cmd], cwd=tmp_path, env=env,
                              capture_output=True, text=True).returncode

    assert run("TICKET x") == 126
    assert not log.exists()
    assert run("fila vazia", 8) == 8
    assert run("fila vazia", 124) == 126
    assert run("fila vazia", 0) == 0
    assert "--teto 2 -- sh -c" in log.read_text()

    pesado.unlink()
    assert run("fila vazia") == 126


# --- TDS-5: presets Rust / Go / Node e C++ sem CTest (escritos antes do codigo) ---

def test_rust_cargo_preset_detected_and_generated(tmp_path):
    _touch(tmp_path, "Cargo.toml", '[package]\nname = "x"\n')
    _touch(tmp_path, "src/lib.rs", "pub fn f() {}\n")
    raw = _propose(tmp_path)
    assert raw["preset"] == "rust-cargo"
    cfg = c.resolve_config(raw)
    assert "cargo test --quiet" in cfg["test_command"]
    assert "command -v pesado" in cfg["test_command"]
    assert "${CLAUDE_CONFIG_DIR:-$HOME/.claude}/bin/pesado" in cfg["test_command"]
    assert cfg["timeout_sec"] == 165
    assert c.classify("tests/integra.rs", cfg) == "test"
    assert c.classify("src/lib.rs", cfg) == "production"


@POSIX_ONLY
def test_rust_command_goes_through_pesado_queue(tmp_path, _home):
    _touch(tmp_path, "Cargo.toml", '[package]\nname = "x"\n')
    _touch(tmp_path, "src/lib.rs", "pub fn f() {}\n")
    _fake_pesado(_home)
    cmd = _propose(tmp_path)["test_command"]
    r = _exec(cmd, tmp_path, _home, fila="TICKET x")
    assert r.returncode == 126, r.stderr
    assert not (_home / "log").exists()
    r = _exec(cmd, tmp_path, _home, fila="fila vazia", rc=124)
    assert r.returncode == 126, r.stderr
    r = _exec(cmd, tmp_path, _home, fila="fila vazia", rc=0)
    assert r.returncode == 0, r.stderr
    assert "--teto 2 -- cargo test --quiet" in (_home / "log").read_text()


def test_go_preset_detected_and_generated(tmp_path):
    # Ja existia antes do TDS-5; fica como regressao (verde desde o inicio).
    _touch(tmp_path, "go.mod", "module x\n")
    _touch(tmp_path, "main.go", "package main\n")
    raw = _propose(tmp_path)
    assert raw["preset"] == "go-test"
    cfg = c.resolve_config(raw)
    assert cfg["test_command"] == "go test ./..."
    assert c.classify("pkg/x_test.go", cfg) == "test"


def test_node_npm_preset_detected_and_generated(tmp_path):
    _touch(tmp_path, "package.json", json.dumps({"scripts": {"test": "node --test"}}))
    _touch(tmp_path, "src/index.js", "module.exports = {};\n")
    raw = _propose(tmp_path)
    assert raw["preset"] == "node-npm"
    cfg = c.resolve_config(raw)
    assert cfg["test_command"] == "npm test --silent"
    assert c.classify("src/index.js", cfg) == "production"
    assert c.classify("test/index.test.js", cfg) == "test"


@pytest.mark.parametrize("pkg", [
    {"scripts": {"test": 'echo "Error: no test specified" && exit 1'}},
    {"scripts": "nao-e-objeto"},
    {},
])
def test_node_without_real_test_script_exits_3(tmp_path, pkg):
    _touch(tmp_path, "package.json", json.dumps(pkg))
    r = _run("propose", str(tmp_path))
    assert r.returncode == 3, r.stdout
    assert "sem preset" in r.stderr


def test_cpp_without_ctest_registration_exits_3(tmp_path):
    _touch(tmp_path, "CMakeLists.txt", "project(x)\nadd_executable(x src/a.cpp)\n")
    _touch(tmp_path, "src/a.cpp")
    r = _run("propose", str(tmp_path))
    assert r.returncode == 3
    assert "CTest" in r.stderr
    r = _run("write", str(tmp_path))
    assert r.returncode == 3
    assert not (tmp_path / ".claude").exists()


def test_cpp_ctest_registered_in_subdirectory_counts(tmp_path):
    _touch(tmp_path, "CMakeLists.txt", "project(x)\nadd_subdirectory(tests)\n")
    _touch(tmp_path, "tests/CMakeLists.txt", "add_test(NAME u COMMAND u)\n")
    _touch(tmp_path, "src/a.cpp")
    assert _propose(tmp_path)["preset"] == "cpp-ctest"


# --- revisao TDS-5: ambiguidade entre stacks (vermelhos antes do codigo) e registros CTest ---

def test_cargo_plus_real_npm_test_is_ambiguous_exits_3(tmp_path):
    _touch(tmp_path, "Cargo.toml", '[package]\nname = "x"\n')
    _touch(tmp_path, "package.json", json.dumps({"scripts": {"test": "node --test"}}))
    r = _run("propose", str(tmp_path))
    assert r.returncode == 3, r.stdout
    assert "rust" in r.stderr and "node-npm" in r.stderr, r.stderr
    r = _run("write", str(tmp_path))
    assert r.returncode == 3
    assert not (tmp_path / ".claude").exists()


def test_cargo_plus_placeholder_npm_is_rust_not_refused(tmp_path):
    _touch(tmp_path, "Cargo.toml", '[package]\nname = "x"\n')
    _touch(tmp_path, "package.json",
           json.dumps({"scripts": {"test": 'echo "Error: no test specified" && exit 1'}}))
    assert _propose(tmp_path)["preset"] == "rust-cargo"


@pytest.mark.parametrize("marcadores", [
    ("pyproject.toml", "go.mod"),
    ("go.mod", "Cargo.toml"),
])
def test_two_stacks_with_presets_is_ambiguous_exits_3(tmp_path, marcadores):
    for m in marcadores:
        _touch(tmp_path, m, "[tool.pytest.ini_options]\n" if m == "pyproject.toml" else "x\n")
    r = _run("propose", str(tmp_path))
    assert r.returncode == 3, r.stdout
    assert "sem preset" in r.stderr and "ambiguo" in r.stderr.lower(), r.stderr


# Caracterizacao (passa na base): guarda de regex, nao e red-first.
def test_qt_add_test_counts_as_ctest_registration(tmp_path):
    _touch(tmp_path, "CMakeLists.txt", "qt_add_test(janela_test janela_test.cpp)\n")
    _touch(tmp_path, "src/a.cpp")
    assert _propose(tmp_path)["preset"] == "cpp-ctest"


# Caracterizacao (passa na base): guarda de regex, nao e red-first.
def test_ecm_add_tests_counts_as_ctest_registration(tmp_path):
    _touch(tmp_path, "CMakeLists.txt", "ecm_add_tests(tests/a_test.cpp)\n")
    _touch(tmp_path, "src/a.cpp")
    assert _propose(tmp_path)["preset"] == "cpp-ctest"


# --- revisao 2 TDS-5: pyproject so de ferramentas nao e stack de teste ---

def test_cmake_with_tool_only_pyproject_is_cpp_ctest(tmp_path):
    # Vermelho antes: o pyproject de ferramentas (ruff) contava como python e recusava o par.
    _touch(tmp_path, "CMakeLists.txt", CTEST_OK)
    _touch(tmp_path, "src/a.cpp")
    _touch(tmp_path, "pyproject.toml", "[tool.ruff]\nline-length = 100\n")
    assert _propose(tmp_path)["preset"] == "cpp-ctest"


def test_tool_only_pyproject_with_jest_is_node_jest(tmp_path):
    _touch(tmp_path, "pyproject.toml", "[tool.ruff]\nline-length = 100\n")
    _touch(tmp_path, "package.json", json.dumps({"devDependencies": {"jest": "^29"}}))
    assert _propose(tmp_path)["preset"] == "node-jest"


def test_cargo_plus_maturin_pyproject_is_rust(tmp_path):
    _touch(tmp_path, "Cargo.toml", '[package]\nname = "x"\n')
    _touch(tmp_path, "pyproject.toml",
           '[build-system]\nrequires = ["maturin"]\n\n[tool.maturin]\nfeatures = ["pyo3"]\n')
    assert _propose(tmp_path)["preset"] == "rust-cargo"


def test_cmake_with_pytest_pyproject_is_ambiguous_exits_3(tmp_path):
    # Vermelho contra origin/main (6bc760c, que escolhia cpp-ctest); guarda da recusa de ambiguidade.
    _touch(tmp_path, "CMakeLists.txt", CTEST_OK)
    _touch(tmp_path, "src/a.cpp")
    _touch(tmp_path, "pyproject.toml", "[tool.pytest.ini_options]\n")
    r = _run("propose", str(tmp_path))
    assert r.returncode == 3, r.stdout
    assert "ambiguo" in r.stderr and "cpp" in r.stderr and "python" in r.stderr, r.stderr


def test_python_tests_folder_counts_even_without_pytest_in_pyproject(tmp_path):
    _touch(tmp_path, "pyproject.toml", "[tool.ruff]\n")
    _touch(tmp_path, "tests/test_x.py", "def test_x():\n    pass\n")
    assert _propose(tmp_path)["preset"] == "python-pytest"


def test_cmake_plus_jest_is_ambiguous_exits_3(tmp_path):
    # Decisao documentada: CMake + jest na mesma raiz recusa (antes escolhia cpp pela ordem).
    _touch(tmp_path, "CMakeLists.txt", CTEST_OK)
    _touch(tmp_path, "src/a.cpp")
    _touch(tmp_path, "package.json", json.dumps({"devDependencies": {"jest": "^29"}}))
    r = _run("propose", str(tmp_path))
    assert r.returncode == 3, r.stdout
    assert "cpp" in r.stderr and "node-jest" in r.stderr, r.stderr


def test_go_with_placeholder_npm_is_go_test(tmp_path):
    # Caracterizacao (passa na base desde a melhoria): placeholder nao conta como stack.
    _touch(tmp_path, "go.mod", "module x\n")
    _touch(tmp_path, "package.json",
           json.dumps({"scripts": {"test": 'echo "Error: no test specified" && exit 1'}}))
    assert _propose(tmp_path)["preset"] == "go-test"


# --- revisao 3 TDS-5: requirements*.txt pelo mesmo gate do pyproject; CTEST_REG restrito ---

def test_cmake_with_tool_only_requirements_is_cpp_ctest(tmp_path):
    # Vermelho antes: requirements.txt marcava python sem gate e recusava o par.
    _touch(tmp_path, "CMakeLists.txt", CTEST_OK)
    _touch(tmp_path, "src/a.cpp")
    _touch(tmp_path, "requirements.txt", "ruff==0.4.4\n")
    assert _propose(tmp_path)["preset"] == "cpp-ctest"


def test_cmake_with_pytest_requirements_is_ambiguous_exits_3(tmp_path):
    # Guarda: a recusa ja existe; requirements com pytest continua sendo stack de teste.
    _touch(tmp_path, "CMakeLists.txt", CTEST_OK)
    _touch(tmp_path, "src/a.cpp")
    _touch(tmp_path, "requirements-dev.txt", "pytest==8.0\n")
    r = _run("propose", str(tmp_path))
    assert r.returncode == 3, r.stdout
    assert "ambiguo" in r.stderr and "python" in r.stderr, r.stderr


def test_ctest_marker_project_function_is_not_registration(tmp_path):
    # Vermelho antes: o regex casava qualquer <nome>_discover_tests(.
    _touch(tmp_path, "CMakeLists.txt", "my_discover_tests(app)\n")
    _touch(tmp_path, "src/a.cpp")
    r = _run("propose", str(tmp_path))
    assert r.returncode == 3, r.stdout
    assert "CTest" in r.stderr, r.stderr


def test_ctest_marker_gtest_discover_tests_counts(tmp_path):
    # Guarda: gtest_discover_tests( continua registro no CTest.
    _touch(tmp_path, "CMakeLists.txt", "gtest_discover_tests(app)\n")
    _touch(tmp_path, "src/a.cpp")
    assert _propose(tmp_path)["preset"] == "cpp-ctest"


def test_ctest_marker_commented_add_test_is_not_registration(tmp_path):
    # Guarda: linha comentada nao registra teste.
    _touch(tmp_path, "CMakeLists.txt", "# add_test(NAME u COMMAND u)\n")
    _touch(tmp_path, "src/a.cpp")
    r = _run("propose", str(tmp_path))
    assert r.returncode == 3, r.stdout
    assert "CTest" in r.stderr, r.stderr


# --- revisao 4 TDS-5: comentarios no gate Python, marcador Python solo, add_test em string ---

def test_cmake_with_requirements_pytest_in_comment_is_cpp_ctest(tmp_path):
    # Vermelho antes: "# pytest" em comentario contava como declaracao de pytest.
    _touch(tmp_path, "CMakeLists.txt", CTEST_OK)
    _touch(tmp_path, "src/a.cpp")
    _touch(tmp_path, "requirements.txt", "ruff\n# pytest\n")
    assert _propose(tmp_path)["preset"] == "cpp-ctest"


def test_cmake_with_pyproject_pytest_in_comment_is_cpp_ctest(tmp_path):
    _touch(tmp_path, "CMakeLists.txt", CTEST_OK)
    _touch(tmp_path, "src/a.cpp")
    _touch(tmp_path, "pyproject.toml", "[tool.ruff]\n# [tool.pytest.ini_options]\n")
    assert _propose(tmp_path)["preset"] == "cpp-ctest"


def test_solo_pyproject_tool_only_is_python_pytest(tmp_path):
    # Vermelho antes: sem outra stack, o marcador Python basta (como na 2.3.11).
    _touch(tmp_path, "pyproject.toml", "[tool.ruff]\nline-length = 100\n")
    assert _propose(tmp_path)["preset"] == "python-pytest"


def test_solo_setup_py_is_python_pytest(tmp_path):
    _touch(tmp_path, "setup.py", "from setuptools import setup\nsetup(name='x')\n")
    assert _propose(tmp_path)["preset"] == "python-pytest"


def test_solo_requirements_tool_only_is_python_pytest(tmp_path):
    _touch(tmp_path, "requirements.txt", "ruff==0.4.4\n")
    assert _propose(tmp_path)["preset"] == "python-pytest"


def test_cmake_with_add_test_inside_string_is_not_registration(tmp_path):
    # Vermelho antes: o regex casava add_test( dentro de literal de string.
    _touch(tmp_path, "CMakeLists.txt", 'string(APPEND msg "add_test(")\n')
    _touch(tmp_path, "src/a.cpp")
    r = _run("propose", str(tmp_path))
    assert r.returncode == 3, r.stdout
    assert "CTest" in r.stderr, r.stderr


# --- rodada 6 TDS-5: doctest_discover_tests e mensagem de recusa do CMake sem registro ---

def test_cmake_with_doctest_discover_tests_is_cpp_ctest(tmp_path):
    # Vermelho antes: doctest_discover_tests nao estava no CTEST_REG.
    _touch(tmp_path, "CMakeLists.txt", "doctest_discover_tests(app)\n")
    _touch(tmp_path, "src/a.cpp")
    assert _propose(tmp_path)["preset"] == "cpp-ctest"


def test_cmake_without_ctest_message_names_the_fix(tmp_path):
    # Vermelho antes: a mensagem nao dizia o que acrescentar nem para rodar de novo.
    _touch(tmp_path, "CMakeLists.txt", "project(x)\nadd_executable(x src/a.cpp)\n")
    _touch(tmp_path, "src/a.cpp")
    r = _run("propose", str(tmp_path))
    assert r.returncode == 3
    for trecho in ("enable_testing()", "add_test()", "gtest_discover_tests()", "rode de novo"):
        assert trecho in r.stderr, r.stderr


def _modulo_init():
    import importlib.util
    spec = importlib.util.spec_from_file_location("tdd_init_files_t", INIT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_files_com_git_lista_so_rastreados(tmp_path, monkeypatch):
    """Defeito achado no ramo de integracao: o inicializador nao conseguia carregar o
    gate git_cru (git_cru importa es_confinada por nome simples, fora de sys.path) e
    caia na listagem do disco, incluindo arquivos fora do git. Com .git presente, so
    os arquivos rastreados (git ls-files -z) podem entrar na lista."""
    # Processo de teste (in-process): o perfil e o tmp_path, como nos subprocessos (W-MODO).
    # tempfile guarda o diretorio temporario em cache, por isso tambem se fixa tempfile.tempdir.
    for nome, valor in _perfil_no_tmp(tmp_path).items():
        monkeypatch.setenv(nome, valor)
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path / "AppData" / "Local"))
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    _touch(tmp_path, "a.py", "x = 1\n")
    subprocess.run(["git", "-C", str(tmp_path), "add", "a.py"], check=True)
    _touch(tmp_path, "solto.py", "y = 2\n")  # no disco, fora do indice
    achados = _modulo_init()._files(str(tmp_path))
    assert achados == ["a.py"], achados
