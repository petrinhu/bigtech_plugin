import json
import os
import subprocess
import sys

import pytest
import tdd_common as c

INIT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tdd_init.py")


@pytest.fixture(autouse=True)
def _home(tmp_path_factory, monkeypatch):
    home = tmp_path_factory.mktemp("home")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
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
    _touch(tmp_path, "pyproject.toml")
    _touch(tmp_path, ".venv/bin/python")
    cfg = _propose(tmp_path)
    assert cfg["preset"] == "python-pytest"
    assert cfg["test_command"].startswith(".venv/bin/python -m pytest")
    c.resolve_config(cfg)


def test_t2_c_only_is_production(tmp_path):
    _touch(tmp_path, "CMakeLists.txt")
    _touch(tmp_path, "src/a.c")
    cfg = c.resolve_config(_propose(tmp_path))
    assert c.classify("src/a.c", cfg) == "production"


def test_t3_cpp_builds_before_ctest_and_excludes(tmp_path):
    _touch(tmp_path, "CMakeLists.txt")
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
    _touch(tmp_path, "pyproject.toml")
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


def test_t6_cpp_command_goes_through_pesado_queue(tmp_path, _home):
    _touch(tmp_path, "CMakeLists.txt")
    _touch(tmp_path, "src/a.cpp")
    cfg = _propose(tmp_path)
    tdd_init_cmd = cfg["test_command"]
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
        env = os.environ | {"HOME": str(_home), "FAKE_FILA": fila}
        env.pop("FAKE_RC", None)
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
