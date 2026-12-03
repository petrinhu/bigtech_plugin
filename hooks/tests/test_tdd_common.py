import json
import math
import os
import subprocess
import sys

import pytest
import tdd_common as c


@pytest.fixture(autouse=True)
def _home(tmp_path_factory, monkeypatch):
    """HOME temporario FORA do projeto: o trust store e o estado nunca tocam o
    ~/.claude real; o projeto (tmp_path) nao e o HOME (F6) nem o contem (F3)."""
    home = tmp_path_factory.mktemp("home")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    return home


def test_glob_match_star_is_single_segment():
    assert c.glob_match("src/app.py", "src/*.py")
    assert not c.glob_match("src/sub/app.py", "src/*.py")


def test_glob_match_double_star_crosses_directories():
    assert c.glob_match("a/b/test_x.py", "**/test_*.py")
    assert c.glob_match("test_x.py", "**/test_*.py")
    assert c.glob_match("tests/sub/x.py", "tests/**")


def test_glob_match_no_false_positive():
    assert not c.glob_match("src/app.py", "tests/**")
    assert not c.glob_match("readme.md", "**/*.py")


def test_resolve_config_expands_preset():
    cfg = c.resolve_config({"preset": "python-pytest"})
    assert cfg["test_command"] == f"{sys.executable} -m pytest -x -q"
    assert "**/test_*.py" in cfg["test_globs"]
    assert cfg["strict"] is True           # default
    assert cfg["timeout_sec"] == 120       # default


def test_resolve_config_override_wins_over_preset():
    cfg = c.resolve_config({"preset": "python-pytest",
                            "test_command": "pytest -q meu/",
                            "strict": False})
    assert cfg["test_command"] == "pytest -q meu/"
    assert cfg["strict"] is False


def test_resolve_config_unknown_preset_raises():
    import pytest
    with pytest.raises(ValueError):
        c.resolve_config({"preset": "nao-existe"})


def test_resolve_config_without_preset_uses_raw_globs():
    cfg = c.resolve_config({"test_globs": ["t/**"], "production_globs": ["s/**"]})
    assert cfg["test_globs"] == ["t/**"]


def _make_project(tmp_path, raw_config, aprovar=True):
    """Repo git temporario com a config; aprovada no trust store temporario."""
    (tmp_path / ".git").mkdir()
    claude_dir = tmp_path / ".claude"
    claude_dir.mkdir()
    (claude_dir / "tdd-guard.json").write_text(json.dumps(raw_config))
    if aprovar:
        c.aprova(os.path.realpath(str(tmp_path)), raw_config)
    return tmp_path


def test_find_project_root_walks_up(tmp_path):
    root = _make_project(tmp_path, {"preset": "python-pytest"})
    deep = root / "src" / "a" / "b"
    deep.mkdir(parents=True)
    assert c.find_project_root(str(deep)) == os.path.realpath(str(root))


def test_find_project_root_none_when_absent(tmp_path):
    assert c.find_project_root(str(tmp_path)) is None


def test_load_config_returns_root_and_resolved(tmp_path):
    root = _make_project(tmp_path, {"preset": "python-pytest"})
    (root / "src").mkdir()
    got_root, cfg, motivo = c.load_config(str(root / "src"))
    assert motivo is None
    assert got_root == os.path.realpath(str(root))
    assert cfg["test_command"] == f"{sys.executable} -m pytest -x -q"


def test_load_config_disabled_returns_none(tmp_path):
    root = _make_project(tmp_path, {"preset": "python-pytest", "enabled": False})
    got_root, cfg, motivo = c.load_config(str(root))
    assert got_root is None and cfg is None and motivo is None


def test_load_config_no_project_returns_none(tmp_path):
    got_root, cfg, motivo = c.load_config(str(tmp_path))
    assert got_root is None and cfg is None and motivo is None


def test_classify_precedence():
    cfg = c.resolve_config({
        "preset": "python-pytest",
        "exclude_globs": ["prototypes/**"],
    })
    assert c.classify("tests/test_foo.py", cfg) == "test"
    assert c.classify("src/foo.py", cfg) == "production"
    assert c.classify("prototypes/foo.py", cfg) == "excluded"
    assert c.classify("README.md", cfg) == "ignored"


def test_classify_exclude_beats_production():
    cfg = c.resolve_config({"preset": "python-pytest",
                            "exclude_globs": ["src/legacy/**"]})
    assert c.classify("src/legacy/old.py", cfg) == "excluded"


def test_classify_test_beats_production():
    # test_*.py tambem casa **/*.py (producao), mas teste tem precedencia
    cfg = c.resolve_config({"preset": "python-pytest"})
    assert c.classify("pkg/test_x.py", cfg) == "test"


def test_classify_conftest_nested_is_test_not_production():
    # BUG: o glob "conftest.py" so casava na raiz, entao um conftest.py
    # aninhado (pkg/conftest.py) caia em producao e o guard bloquearia.
    # Com "**/conftest.py", aninhado e raiz ambos sao TESTE.
    cfg = c.resolve_config({"preset": "python-pytest"})
    assert c.classify("conftest.py", cfg) == "test"            # raiz
    assert c.classify("pkg/conftest.py", cfg) == "test"        # aninhado 1 nivel
    assert c.classify("a/b/c/conftest.py", cfg) == "test"      # aninhado fundo
    # sanidade: arquivo de producao comum continua producao
    assert c.classify("pkg/core.py", cfg) == "production"


def test_state_roundtrip(tmp_path, monkeypatch):
    root = "/proj/exemplo"
    assert c.read_state(root) is None           # ausente -> None
    c.write_state(root, {"ran": True, "has_red": True})
    got = c.read_state(root)
    assert got["ran"] is True and got["has_red"] is True


def test_state_path_is_per_project(tmp_path, monkeypatch):
    assert c.state_path("/proj/a") != c.state_path("/proj/b")


def test_read_state_corrupt_returns_none(tmp_path, monkeypatch):
    p = c.state_path("/proj/x")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as f:
        f.write("{ nao eh json")
    assert c.read_state("/proj/x") is None


# --- BUG: read_state deve DISTINGUIR ausente/corrompido (None) de erro de
#     I/O (propaga OSError), para o guard poder FAIL-OPEN em vez de bloquear ---

def test_read_state_io_error_propagates(tmp_path, monkeypatch):
    # open() falhando por I/O (ex.: HOME read-only, sem permissao) NAO pode
    # virar None silencioso: deve propagar OSError para o chamador decidir.

    def boom(*a, **k):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr("builtins.open", boom)
    import pytest
    with pytest.raises(OSError):
        c.read_state("/proj/x")


def test_read_state_generic_oserror_propagates(tmp_path, monkeypatch):

    def boom(*a, **k):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr("builtins.open", boom)
    import pytest
    with pytest.raises(OSError):
        c.read_state("/proj/x")


def test_extract_file_path():
    data = {"tool_name": "Write", "tool_input": {"file_path": "/x/a.py"}}
    assert c.extract_file_path(data) == "/x/a.py"
    assert c.extract_file_path({}) == ""
    assert c.extract_file_path({"tool_input": {}}) == ""


def test_parse_totals_pytest():
    t = c.parse_totals("=== 3 passed, 1 failed in 0.2s ===")
    assert t == {"passed": 3, "failed": 1}


def test_parse_totals_phpunit():
    t = c.parse_totals("Tests: 5, Assertions: 9, Failures: 2.")
    assert t.get("failed") == 2


def test_parse_totals_empty():
    assert c.parse_totals("nada relevante") == {}


# --- BUG C1/C2: glob ** nao deve casar substring ---

def test_glob_match_double_star_does_not_match_substring():
    # 'contest_results' contem 'test_' como substring, mas NAO eh teste
    assert not c.glob_match("src/contest_results.py", "**/test_*.py")
    assert not c.glob_match("src/protest_handler.py", "**/test_*.py")
    # de verdade teste:
    assert c.glob_match("src/test_foo.py", "**/test_*.py")
    assert c.glob_match("test_foo.py", "**/test_*.py")


def test_glob_match_double_star_middle_anchors_segment():
    assert c.glob_match("a/b/c.py", "a/**/c.py")
    assert c.glob_match("a/c.py", "a/**/c.py")
    assert not c.glob_match("a/XYZ_c.py", "a/**/c.py")


def test_glob_match_bare_double_star_matches_all():
    assert c.glob_match("qualquer/coisa.py", "**")
    assert c.glob_match("x", "**")


# --- CONS-R10 (N1): config invalida devolve o motivo, sem stderr ---

def test_load_config_malformed_devolve_motivo_sem_stderr(tmp_path, capsys):
    (tmp_path / ".git").mkdir()
    d = tmp_path / ".claude"
    d.mkdir()
    (d / "tdd-guard.json").write_text("{ nao eh json")
    root, cfg, motivo = c.load_config(str(tmp_path))
    assert root is None and cfg is None
    assert motivo is not None and "invalid JSON" in motivo
    assert capsys.readouterr().err == ""


def test_load_config_bad_preset_devolve_motivo_sem_stderr(tmp_path, capsys):
    (tmp_path / ".git").mkdir()
    d = tmp_path / ".claude"
    d.mkdir()
    (d / "tdd-guard.json").write_text(json.dumps({"preset": "python_pytest"}))  # typo
    root, cfg, motivo = c.load_config(str(tmp_path))
    assert root is None and cfg is None
    assert motivo is not None and "unknown preset" in motivo
    assert capsys.readouterr().err == ""


# --- BUG I3/M3: parse_totals ---

def test_parse_totals_pytest_error_counts_as_failed():
    assert c.parse_totals("=== 1 error in 0.1s ===").get("failed") == 1


def test_parse_totals_phpunit_zero_failures_omits_failed():
    assert "failed" not in c.parse_totals("Tests: 3, Assertions: 3, Failures: 0.")


def test_extract_file_path_non_dict_tool_input():
    assert c.extract_file_path({"tool_input": [1, 2]}) == ""
    assert c.extract_file_path({"tool_input": None}) == ""


# --- OS-2: separador de path Windows ('\') deve casar globs POSIX ('/') ---
# No Windows os.path.relpath devolve 'src\app.py'; os globs sao 'src/*.py'.
# Sem normalizar, nada casaria e classify() retornaria sempre 'ignored',
# deixando guard/runner inertes. Estes testes simulam o rel path do Windows.

def test_glob_match_normalizes_backslash_separator():
    # caminho estilo Windows casa o mesmo glob POSIX
    assert c.glob_match("src\\app.py", "src/*.py")
    assert c.glob_match("a\\b\\test_x.py", "**/test_*.py")
    assert c.glob_match("tests\\sub\\x.py", "tests/**")
    # e nao gera falso positivo: '\' aninhado nao casa glob de unico segmento
    assert not c.glob_match("src\\sub\\app.py", "src/*.py")


def test_glob_match_backslash_matches_same_as_slash():
    # paridade: o mesmo caminho com '\' e com '/' classifica igual
    for sep_path in ("a/b/c.py", "a\\b\\c.py"):
        assert c.glob_match(sep_path, "a/**/c.py")
        assert not c.glob_match(sep_path, "x/**/c.py")


def test_classify_with_windows_separator():
    # classify deve funcionar mesmo recebendo rel path com '\' (Windows):
    # sem o fix, todos cairiam em 'ignored' e o TDD ficaria inerte.
    cfg = c.resolve_config({
        "preset": "python-pytest",
        "exclude_globs": ["prototypes/**"],
    })
    assert c.classify("tests\\test_foo.py", cfg) == "test"
    assert c.classify("src\\foo.py", cfg) == "production"
    assert c.classify("prototypes\\foo.py", cfg) == "excluded"
    assert c.classify("a\\b\\c\\conftest.py", cfg) == "test"


def test_classify_linux_separator_still_correct():
    # sanidade: no Linux/mac (sep '/') a normalizacao e no-op e nada quebra.
    cfg = c.resolve_config({"preset": "python-pytest"})
    assert c.classify("tests/test_foo.py", cfg) == "test"
    assert c.classify("src/foo.py", cfg) == "production"
    assert c.classify("README.md", cfg) == "ignored"


# CONS-R10: valores que o main aceitava (sem aviso) continuam aceitos. Campos
# nao lidos e chaves desconhecidas nao sao checadas por tipo.

@pytest.mark.parametrize("extra", [
    {"timeout_sec": None},
    {"timeout_sec": 60},
    {"timeout_sec": 60.5},
    {"enabled": None},
    {"enabled": 0},
    {"enabled": "false"},
    {"strict": None},
    {"strict": "sim"},
    {"test_command": None, "fast_command": None},
    {"preset": None},
    {"preset": ""},
    {"preset": False},
    {"campo_desconhecido": [1, {"x": 2}]},
])
def test_load_config_valor_que_main_aceitava_nao_avisa(tmp_path, extra):
    raw = {"preset": "python-pytest", **extra}
    root = _make_project(tmp_path, raw)
    got_root, cfg, motivo = c.load_config(str(root))
    assert motivo is None
    assert got_root == os.path.realpath(str(root))
    assert cfg is not None


def test_load_config_timeout_null_mantem_sem_limite(tmp_path):
    root = _make_project(tmp_path, {"preset": "python-pytest", "timeout_sec": None})
    _, cfg, motivo = c.load_config(str(root))
    assert motivo is None
    assert cfg["timeout_sec"] is None


@pytest.mark.parametrize("valor", [math.nan, math.inf, -math.inf, -5, "30", True, 0, 0.0])
def test_load_config_timeout_invalido_avisa(tmp_path, valor):
    root = _make_project(tmp_path, {"preset": "python-pytest", "timeout_sec": valor},
                         aprovar=False)
    _, cfg, motivo = c.load_config(str(root))
    assert cfg is None
    assert "timeout_sec" in motivo


# --- CONS hooks F4: teto de 170 s no timeout (regra de tipo mantida) ---

@pytest.mark.parametrize("pedido,efetivo,capado", [
    (None, 170, True),
    (999, 170, True),
    (170.5, 170, True),
    (170, 170, False),
    (60, 60, False),
    (0, 0, False),
])
def test_timeout_efetivo_limita_a_170(pedido, efetivo, capado):
    assert c.TIMEOUT_TETO == 170
    assert c.timeout_efetivo(pedido) == (efetivo, capado)


@pytest.mark.parametrize("valor", [None, 999])
def test_timeout_null_e_alto_continuam_config_valida(tmp_path, valor):
    root = _make_project(tmp_path, {"preset": "python-pytest", "timeout_sec": valor})
    _, cfg, motivo = c.load_config(str(root))
    assert motivo is None and cfg is not None
    assert cfg["timeout_sec"] == valor        # o teto e aplicado no runner, nao aqui


# --- CONS hooks F5: ".." como prefixo de NOME e dentro do projeto ---

@pytest.mark.parametrize("rel,fora", [
    ("..", True),
    ("../x.py", True),
    (".." + os.sep + "x.py", True),
    ("..cache/x.py", False),
    ("..x", False),
    ("src/../x.py", False),
    (".", False),
])
def test_fora_do_projeto(rel, fora):
    assert c.fora_do_projeto(rel) is fora


# --- CONS hooks F6: busca ascendente para no .git e nunca aceita $HOME ---

def test_busca_para_no_git_diretorio(tmp_path):
    (tmp_path / ".claude").mkdir()
    (tmp_path / ".claude" / "tdd-guard.json").write_text("{}")
    proj = tmp_path / "proj"
    (proj / ".git").mkdir(parents=True)
    (proj / "src").mkdir()
    assert c.find_project_root(str(proj / "src")) is None
    (proj / ".claude").mkdir()
    (proj / ".claude" / "tdd-guard.json").write_text("{}")
    assert c.find_project_root(str(proj / "src")) == os.path.realpath(str(proj))


def test_busca_para_no_git_arquivo_worktree(tmp_path):
    (tmp_path / ".claude").mkdir()
    (tmp_path / ".claude" / "tdd-guard.json").write_text("{}")
    wt = tmp_path / "wt"
    (wt / "src").mkdir(parents=True)
    (wt / ".git").write_text("gitdir: /algum/lugar\n")
    assert c.find_project_root(str(wt / "src")) is None


@pytest.mark.parametrize("git_como", ["diretorio", "arquivo"])
def test_config_entre_o_arquivo_e_o_git_e_achada(_home, git_como):
    """Positivo: config entre o arquivo e o .git e achada. Negativo (OT-C2): sem
    ela, a config ACIMA da raiz git (abaixo do HOME) nunca e achada; .git como
    pasta ou como arquivo (worktree)."""
    pai = _home / "pai"
    (pai / ".claude").mkdir(parents=True)
    (pai / ".claude" / "tdd-guard.json").write_text("{}")
    repo = pai / "repo"
    (repo / "pkg" / "a" / "b").mkdir(parents=True)
    if git_como == "diretorio":
        (repo / ".git").mkdir()
    else:
        (repo / ".git").write_text("gitdir: /algum/lugar\n")
    assert c.find_project_root(str(repo / "pkg" / "a" / "b")) is None
    sub = repo / "pkg"
    (sub / ".claude").mkdir()
    (sub / ".claude" / "tdd-guard.json").write_text("{}")
    assert c.find_project_root(str(sub / "a" / "b")) == os.path.realpath(str(sub))


def test_sem_git_dentro_do_home_sobe_ate_abaixo_do_home(tmp_path, _home):
    proj = _home / "proj"
    (proj / ".claude").mkdir(parents=True)
    (proj / ".claude" / "tdd-guard.json").write_text("{}")
    (proj / "src" / "a").mkdir(parents=True)
    assert c.find_project_root(str(proj / "src" / "a")) == os.path.realpath(str(proj))
    # Negativo (OT-C2): config no proprio $HOME nunca vira raiz, a partir de
    # $HOME/a/b/c sem .git.
    (_home / ".claude").mkdir()
    (_home / ".claude" / "tdd-guard.json").write_text("{}")
    (_home / "a" / "b" / "c").mkdir(parents=True)
    assert c.find_project_root(str(_home / "a" / "b" / "c")) is None



def test_home_nunca_e_raiz(tmp_path, _home):
    (_home / ".claude").mkdir()
    (_home / ".claude" / "tdd-guard.json").write_text("{}")
    (_home / ".git").mkdir()
    (_home / "src").mkdir()
    assert c.find_project_root(str(_home)) is None
    assert c.find_project_root(str(_home / "src")) is None


def test_fora_do_home_sem_git_so_o_proprio_diretorio(tmp_path):
    (tmp_path / ".claude").mkdir()
    (tmp_path / ".claude" / "tdd-guard.json").write_text("{}")
    (tmp_path / "src").mkdir()
    assert c.find_project_root(str(tmp_path)) == os.path.realpath(str(tmp_path))
    assert c.find_project_root(str(tmp_path / "src")) is None


# --- CONS hooks F3: load_config devolve Pendente sem confianca ---

def test_load_config_sem_aprovacao_devolve_pendente(tmp_path):
    raw = {"preset": "python-pytest"}
    root = _make_project(tmp_path, raw, aprovar=False)
    got_root, cfg, motivo = c.load_config(str(root))
    assert cfg is None
    assert isinstance(motivo, c.Pendente)
    real = os.path.realpath(str(root))
    assert got_root == real and motivo.root == real
    assert motivo.hash == c.config_hash(real, raw)
    assert motivo.comando == f"{sys.executable} -m pytest -x -q"


def test_exibivel_escapa_controle():
    assert c.exibivel("a\x1b[2Kb\rc\u202ed") == "a\\x1b[2Kb\\rc\\u202ed"
    assert c.exibivel("ação ok") == "ação ok"


# --- RACE: write_state usava tmp fixo (p + ".tmp"); dois escritores no mesmo
# projeto truncavam o temporario um do outro. Aqui o outro escritor grava NO
# MEIO da nossa escrita (deterministico, sem sleep).
def test_write_state_nao_compartilha_tmp_entre_escritores(tmp_path, monkeypatch):
    root = str(tmp_path / "proj")
    os.makedirs(root)
    original_dump = json.dump
    concorrente = []

    def dump_com_concorrente(obj, fp, *a, **k):
        if not concorrente:
            concorrente.append(True)
            # outro hook do mesmo projeto grava enquanto o nosso fp esta aberto
            c.write_state(root, {"ran": False, "reason": "outro"})
        return original_dump(obj, fp, *a, **k)

    monkeypatch.setattr(json, "dump", dump_com_concorrente)
    c.write_state(root, {"ran": True, "has_red": True})
    assert c.read_state(root) == {"ran": True, "has_red": True}


# --- RETRY (Windows): os.replace do write_state falha com PermissionError
# (sharing violation) quando outro processo tem last-run.json aberto. Espelha
# o retry do intake_journal: so Windows, so PermissionError, 5 tentativas.
def _replace_que_falha(n_falhas, monkeypatch):
    real = os.replace
    chamadas = {"n": 0}

    def flaky(src, dst):
        chamadas["n"] += 1
        if chamadas["n"] <= n_falhas:
            raise PermissionError(13, "sharing violation simulada")
        return real(src, dst)

    monkeypatch.setattr(os, "replace", flaky)
    return chamadas


def test_write_state_windows_recupera_apos_permission_error(tmp_path, monkeypatch):
    root = str(tmp_path / "proj")
    os.makedirs(root)
    monkeypatch.setattr(c._estado_seguro, "_IS_WINDOWS", True)
    monkeypatch.setattr(c._estado_seguro, "_sleep", lambda s: None)
    chamadas = _replace_que_falha(2, monkeypatch)
    c.write_state(root, {"ran": True, "has_red": True})
    assert chamadas["n"] == 3
    assert c.read_state(root) == {"ran": True, "has_red": True}


def test_write_state_windows_esgota_5_tentativas_sem_deixar_tmp(tmp_path, monkeypatch):
    root = str(tmp_path / "proj")
    os.makedirs(root)
    monkeypatch.setattr(c._estado_seguro, "_IS_WINDOWS", True)
    monkeypatch.setattr(c._estado_seguro, "_sleep", lambda s: None)
    chamadas = _replace_que_falha(99, monkeypatch)
    with pytest.raises(PermissionError):
        c.write_state(root, {"ran": True})
    assert chamadas["n"] == 5
    pasta = os.path.dirname(c.state_path(root))
    assert not [f for f in os.listdir(pasta) if f.endswith(".tmp")]


def test_write_state_posix_nao_repete_permission_error(tmp_path, monkeypatch):
    root = str(tmp_path / "proj")
    os.makedirs(root)
    monkeypatch.setattr(c._estado_seguro, "_IS_WINDOWS", False)
    chamadas = _replace_que_falha(99, monkeypatch)
    with pytest.raises(PermissionError):
        c.write_state(root, {"ran": True})
    assert chamadas["n"] == 1


def test_tdd_common_nao_carrega_nada_de_skills():
    """SEC-ES1, onda 2, decisao 10 (opcao 3): o tdd nao depende da skill
    tab_pendencias. O fonte nao cita a pasta, e importar o modulo numa
    subprocesso nao carrega nenhum arquivo dela (sys.modules, __file__)."""
    fonte = open(c.__file__, encoding="utf-8").read()
    assert "skills/tab_pendencias" not in fonte
    assert "diretorio_seguro" not in fonte
    hooks = os.path.dirname(os.path.abspath(c.__file__))
    codigo = ("import sys; sys.path.insert(0, sys.argv[1]); import tdd_common; "
              "print('\\n'.join(getattr(m, '__file__', '') or '' "
              "for m in sys.modules.values()))")
    r = subprocess.run([sys.executable, "-c", codigo, hooks],
                       capture_output=True, text=True, check=True)
    pasta = os.path.join("skills", "tab_pendencias")
    carregados = [f for f in r.stdout.splitlines() if pasta in f]
    assert not carregados, f"tdd_common carregou arquivos da skill: {carregados}"
