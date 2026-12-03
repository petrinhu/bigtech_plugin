"""SEC-ES1 M3 (decisao CISO, secoes 7.1 e 9.3 M3): provas portadas da revisao.

Casos:
- chk21_fifo_tracked e chk21_fifo_nogit: FIFO com nome .md travava o CHK-21
  (chk_projeto.py open() sem O_NONBLOCK).
- md_read: .md rastreado que e symlink para arquivo de fora nao pode ser lido.
- optin_read: .no_mdash.json que e symlink para arquivo de fora nao pode
  valer como opt-in.
- head_symlink: HEAD que e symlink nao pode virar arvore vazia (`{}`).

O caso de FIFO roda em filho com timeout: dentro do processo de teste, um
open() bloqueado travaria a suite inteira. Os controles positivos (C1, L-36)
provam que o mesmo caminho sem ataque produz o achado esperado.
"""

import importlib.util
import os
import subprocess
import sys
import textwrap
import types

import pytest
from tab_helpers import ENV_GIT_TESTE

TESTS = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.normpath(os.path.join(TESTS, "..", "tools"))
NO_MDASH = os.path.join(TOOLS, "hooks", "no_mdash.py")
sys.path.insert(0, TOOLS)

import es_confinada as es
import git_cru
import todo_lib as L
from checks import chk_projeto

CANARIO = "CANARIO-M3-5e1d"
TABELA = ("| ID | Item | Status |\n"
          "|---|---|---|\n"
          "| 1 | primeiro | ✅ |\n"
          "| 2 | segundo | ⏳ |\n")
TIMEOUT_FILHO = 20


def _git(cwd, *args):
    return subprocess.run(["git", *args], cwd=str(cwd), env=ENV_GIT_TESTE,
                          capture_output=True, text=True, check=True).stdout


def _repo(caminho):
    caminho.mkdir(parents=True, exist_ok=True)
    _git(caminho, "init", "-q")
    return caminho


def _ctx(raiz):
    return types.SimpleNamespace(root=str(raiz), todo_path=None, config=None)


def _chk21_em_filho(raiz, todo=None):
    """Roda chk21 num processo filho com timeout. Devolve (rc, stdout, stderr)."""
    codigo = textwrap.dedent(f"""
        import sys, types
        sys.path.insert(0, {TOOLS!r})
        from checks import chk_projeto
        ctx = types.SimpleNamespace(root={str(raiz)!r}, todo_path={str(todo) if todo else None!r}, config=None)
        achados = chk_projeto.chk21(ctx)
        print("\\n".join(a.message for a in achados))
    """)
    try:
        proc = subprocess.run([sys.executable, "-c", codigo], capture_output=True,
                              text=True, timeout=TIMEOUT_FILHO)
    except subprocess.TimeoutExpired:
        pytest.fail(f"chk21 travou (mais de {TIMEOUT_FILHO}s) numa FIFO .md")
    return proc.returncode, proc.stdout, proc.stderr


def _fifo_rastreado(repo):
    """Entrada .md no indice do git, com um FIFO no lugar do arquivo."""
    alvo = repo / "lista.md"
    alvo.write_text("base\n", encoding="utf-8")
    _git(repo, "add", "lista.md")
    _git(repo, "commit", "-qm", "base")
    alvo.unlink()
    os.mkfifo(alvo)
    return alvo


# --- chk21 -------------------------------------------------------------

def test_controle_positivo_chk21_acha_tabela_regular(tmp_path):
    """C1: sem ataque, a tabela de checklist num .md comum gera achado."""
    repo = _repo(tmp_path / "repo")
    (repo / "lista.md").write_text(TABELA, encoding="utf-8")
    _git(repo, "add", "lista.md")
    _git(repo, "commit", "-qm", "base")
    achados = chk_projeto.chk21(_ctx(repo))
    assert any("lista.md" in a.message for a in achados), achados


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="sem FIFO no NTFS (SEC-ES1 7.2)")
def test_chk21_fifo_rastreado_nao_trava(tmp_path):
    repo = _repo(tmp_path / "repo")
    _fifo_rastreado(repo)
    rc, _out, err = _chk21_em_filho(repo)
    assert rc == 0, err[-400:]


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="sem FIFO no NTFS (SEC-ES1 7.2)")
def test_chk21_fifo_sem_git_nao_trava(tmp_path):
    if not hasattr(L, "raiz_do_todo"):
        pytest.skip("depende de todo_lib.raiz_do_todo (costura da M1, 7b9973b): "
                    "entra com o merge da M1, antes do M3")
    pasta = tmp_path / "semgit"
    pasta.mkdir()
    (pasta / "TODO.md").write_text("# TODO\n", encoding="utf-8")
    os.mkfifo(pasta / "lista.md")
    rc, out, err = _chk21_em_filho(pasta, todo=pasta / "TODO.md")
    assert rc == 0, err[-400:]
    # Oraculo: o FIFO aparece como recusado, nao some em silencio.
    assert "lista.md" in out and "recusado" in out, out


def test_md_read_symlink_para_fora_nao_gera_tabela(tmp_path):
    fora = tmp_path / "fora"
    fora.mkdir()
    (fora / "lista.md").write_text(TABELA + CANARIO + "\n", encoding="utf-8")
    repo = _repo(tmp_path / "repo")
    os.symlink(fora / "lista.md", repo / "doc.md")
    _git(repo, "add", "doc.md")
    _git(repo, "commit", "-qm", "base")
    achados = chk_projeto.chk21(_ctx(repo))
    lidos = [a.message for a in achados
             if "Tabela de checklist" in a.message and "doc.md" in a.message]
    assert not lidos, "chk21 seguiu symlink para fora da raiz"
    assert not any(CANARIO in a.message for a in achados)


# --- no_mdash (opt-in) ---------------------------------------------------

def _carrega_no_mdash():
    spec = importlib.util.spec_from_file_location("no_mdash_m3_teste", NO_MDASH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_controle_positivo_optin_regular_vale(tmp_path):
    """C1: .no_mdash.json comum e valido e lido."""
    nm = _carrega_no_mdash()
    raiz = _repo(tmp_path / "repo")
    (raiz / ".no_mdash.json").write_text('{"publico": ["docs/*"]}', encoding="utf-8")
    publico, aviso = nm.carregar_optin(str(raiz))
    assert publico == ["docs/*"] and aviso is None


def test_optin_read_symlink_para_fora_nao_vale(tmp_path):
    nm = _carrega_no_mdash()
    fora = tmp_path / "fora.json"
    fora.write_text('{"publico": ["*"]}', encoding="utf-8")
    raiz = _repo(tmp_path / "repo")
    os.symlink(fora, raiz / ".no_mdash.json")
    # Fail-secure: a recusa propaga (quem chama bloqueia); nunca vira "sem opt-in".
    with pytest.raises(es.Recusa) as exc:
        nm.carregar_optin(str(raiz))
    assert exc.value.motivo == "link"


# --- git_cru.entradas_head ------------------------------------------------

def test_head_symlink_nao_vira_arvore_vazia(tmp_path):
    repo = _repo(tmp_path / "repo")
    (repo / "a.txt").write_text("a\n", encoding="utf-8")
    _git(repo, "add", "a.txt")
    _git(repo, "commit", "-qm", "base")
    fora = tmp_path / "fora-head"
    fora.write_text(_git(repo, "rev-parse", "HEAD").strip() + "\n", encoding="utf-8")
    head = repo / ".git" / "HEAD"
    head.unlink()
    os.symlink(fora, head)
    with pytest.raises(es.Recusa):
        git_cru.entradas_head(str(repo))


# --- chk_frescor: baseline todo-sync-ref ----------------------------------

def test_baseline_todo_sync_ref_symlink_nao_conta_como_presente(tmp_path):
    from checks import chk_frescor as F
    repo = _repo(tmp_path / "repo")
    (repo / "a.txt").write_text("a\n", encoding="utf-8")
    _git(repo, "add", "a.txt")
    _git(repo, "commit", "-qm", "base")
    fora = tmp_path / "fora-ref"
    fora.write_text("0" * 40 + "\n", encoding="utf-8")
    os.symlink(fora, repo / ".git" / "todo-sync-ref")
    existe, msg = F._baseline_message(str(repo))
    assert existe is False, msg


# --- git_cru: descoberta do .git (SEC-ES1 M3, decisao onda1 secao 9) -------

def _worktree_gitfile(tmp_path, conteudo_bruto):
    """Worktree cujo .git e arquivo (conteudo_bruto), com o gitdir REAL dentro dela
    (gd/), para o parser ser o que decide e nao o confinamento de caminho."""
    wt = tmp_path / "wt"
    fonte = wt / "fonte"
    fonte.mkdir(parents=True)
    _git(fonte, "init", "-q")
    os.rename(fonte / ".git", wt / "gd")
    (wt / ".git").write_bytes(conteudo_bruto)
    return wt


def test_gitfile_sem_espaco_apos_dois_pontos_nao_verificavel(tmp_path):
    """Parser igual ao git: o prefixo e 'gitdir: ' exato (com espaco)."""
    wt = _worktree_gitfile(tmp_path, b"gitdir:gd\n")
    with pytest.raises(git_cru.GitCruErro) as exc:
        git_cru.raiz_verificavel(str(wt))
    assert not isinstance(exc.value, git_cru.SemRepositorio)


def test_gitfile_duas_linhas_nao_verificavel(tmp_path):
    wt = _worktree_gitfile(tmp_path, b"gitdir: gd\nextra\n")
    with pytest.raises(git_cru.GitCruErro):
        git_cru.raiz_verificavel(str(wt))


def test_gitfile_com_nul_nao_verificavel(tmp_path):
    wt = _worktree_gitfile(tmp_path, b"gitdir: gd\x00\n")
    with pytest.raises(git_cru.GitCruErro):
        git_cru.raiz_verificavel(str(wt))


def test_gitfile_vazio_nao_verificavel(tmp_path):
    wt = _worktree_gitfile(tmp_path, b"gitdir: \n")
    with pytest.raises(git_cru.GitCruErro):
        git_cru.raiz_verificavel(str(wt))


def test_gitfile_com_hard_link_nao_verificavel(tmp_path):
    wt = _worktree_gitfile(tmp_path, b"gitdir: gd\n")
    os.link(wt / ".git", tmp_path / "outro-nome")
    with pytest.raises(git_cru.GitCruErro):
        git_cru.raiz_verificavel(str(wt))


def test_gitfile_valido_controle_positivo(tmp_path):
    """C1: gitfile 'gitdir: gd' de uma linha, sem link, e verificavel."""
    wt = _worktree_gitfile(tmp_path, b"gitdir: gd\n")
    assert git_cru.raiz_verificavel(str(wt)) is not None


@pytest.mark.skipif(not hasattr(os, "getuid"), reason="dono POSIX")
def test_gitdir_de_outro_dono_recusa_pela_porta(tmp_path, monkeypatch):
    """SEC-ES1 M3: as leituras de gitdir/commondir passam pela porta, que exige o
    dono do processo. Controle (L-36): com o dono certo o repo e aceito; com outro
    uid o mesmo repo vira 'nao verificavel'."""
    repo = _repo(tmp_path / "r")
    git_cru._repo(str(repo))
    monkeypatch.setattr(es, "_UID", os.getuid() + 1)
    with pytest.raises(git_cru.GitCruErro):
        git_cru._repo(str(repo))


@pytest.mark.parametrize("nome", ["outro.idx", "index.bak", "sub/index"])
def test_git_index_file_fora_dos_nomes_do_gitdir_nao_verificavel(tmp_path, monkeypatch, nome):
    """SEC-ES1 M3 (CISO 11.2): GIT_INDEX_FILE so aceita index, index.lock e
    next-index-<digitos>.lock na raiz do gitdir. Controle (L-36): index.lock e
    aceito; os outros nomes viram 'nao verificavel'."""
    repo = _repo(tmp_path / "r")
    gd = repo / ".git"
    monkeypatch.setenv("GIT_INDEX_FILE", str(gd / "index.lock"))
    git_cru._repo(str(repo))
    monkeypatch.setenv("GIT_INDEX_FILE", str(gd / nome))
    with pytest.raises(git_cru.GitCruErro):
        git_cru._repo(str(repo))


def test_reftable_presente_recusa_sem_abrir(tmp_path):
    """CISO 12 (d): reftable presente recusa (nao verificavel) e nunca e aberto.
    Controle (L-36): o mesmo repo sem reftable e aceito."""
    repo = _repo(tmp_path / "r")
    git_cru._repo(str(repo))
    (repo / ".git" / "reftable").mkdir()
    with pytest.raises(git_cru.GitCruErro):
        git_cru._repo(str(repo))


def test_info_grafts_presente_recusa(tmp_path):
    """CISO 12 (d): info/grafts presente (mesmo vazio) recusa; link conta como existente.
    Controle: sem o arquivo, o repo e aceito."""
    repo = _repo(tmp_path / "r")
    _git(repo, "commit", "--allow-empty", "-qm", "base")
    git_cru.git_cru(["rev-parse", "HEAD"], cwd=str(repo))
    info = repo / ".git" / "info"
    info.mkdir(exist_ok=True)
    (info / "grafts").write_text("", encoding="utf-8")
    with pytest.raises(git_cru.GitCruErro):
        git_cru.git_cru(["rev-parse", "HEAD"], cwd=str(repo))


def test_objects_ausente_nao_vira_loja_vazia(tmp_path):
    """CISO 12 (c): objects/ ausente nunca vira varredura vazia (fail-open). Controle:
    com objects/ presente, o repo e aceito."""
    repo = _repo(tmp_path / "r")
    git_cru._repo(str(repo))
    import shutil
    shutil.rmtree(repo / ".git" / "objects")
    with pytest.raises(git_cru.GitCruErro):
        git_cru._repo(str(repo))


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="sem FIFO no NTFS (SEC-ES1 7.2)")
def test_objects_com_fifo_recusa_sem_travar(tmp_path):
    """CISO 12 (c): entrada especial em objects/ recusa; a varredura por tipo nao abre
    o FIFO. Controle: objects/ sem FIFO e aceito."""
    repo = _repo(tmp_path / "r")
    git_cru._repo(str(repo))
    os.mkfifo(repo / ".git" / "objects" / "fifo-x")
    with pytest.raises(git_cru.GitCruErro):
        git_cru._repo(str(repo))


def test_copia_do_indice_recusada_pela_porta_nao_verificavel(tmp_path, monkeypatch):
    """CISO 12 (b): a copia do index na sombra e criacao exclusiva da porta. Se a porta
    recusa (nome ja existe), o git_cru diz nao verificavel. Controle: sem o
    simulacro, o indice e lido."""
    repo = _repo(tmp_path / "r")
    _git(repo, "commit", "--allow-empty", "-qm", "base")
    git_cru.entradas_indice(str(repo))
    import es_confinada as es
    monkeypatch.setattr(es, "criar_exclusivo", lambda *a, **k: False)
    with pytest.raises(git_cru.GitCruErro):
        git_cru.entradas_indice(str(repo))


def test_sombra_nao_sobra_no_disco(tmp_path, monkeypatch):
    """CISO 12 (a): a pasta-sombra e removida ao fim do plumbing, sem deixar nada
    no diretorio temporario. Controle: a chamada volta normal."""
    repo = _repo(tmp_path / "r")
    _git(repo, "commit", "--allow-empty", "-qm", "base")
    tmp = tmp_path / "tmp"
    tmp.mkdir()
    import tempfile
    monkeypatch.setattr(tempfile, "tempdir", str(tmp))
    git_cru.git_cru(["rev-parse", "HEAD"], cwd=str(repo))
    assert list(tmp.iterdir()) == []
