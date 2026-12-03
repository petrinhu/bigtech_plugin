"""SEC-ES1 / F3: index dividido (`core.splitIndex`) e lido pelo git_cru.

Antes desta fatia, qualquer repo com split index era recusado ("nao verificavel"),
e o gate pre-commit bloqueava o commit. Agora o git_cru le a extensao `link` do
index, copia o sharedindex validado para a sombra e so entao roda o git.

Cada recusa tem de vir com "nao verificavel", com o desligamento sugerido e sem
vazar o conteudo do sharedindex nem do alvo de um link.
"""

import hashlib
import os
import subprocess
import sys

import pytest
from tab_helpers import ENV_GIT_TESTE, git_init_isolado

TOOLS = os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "tools")
HOOKS = os.path.join(TOOLS, "hooks")
sys.path.insert(0, TOOLS)

import git_cru

SEGREDO = "SEGREDO-SPLIT-F3-7c1e"


def _git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, env=ENV_GIT_TESTE,
                          capture_output=True, text=True, check=True).stdout


def _repo_dividido(caminho, versao, *cfg):
    """Repo com dois arquivos commitados e index dividido na versao pedida.
    `update-index --split-index` sozinho nao grava o split em todos os casos;
    o que grava e core.splitIndex ligado + uma escrita real do index."""
    caminho.mkdir(parents=True, exist_ok=True)
    git_init_isolado(caminho)
    (caminho / "a.txt").write_text("a\n", encoding="utf-8")
    (caminho / "b.txt").write_text(SEGREDO + "\n", encoding="utf-8")
    _git(caminho, "add", "a.txt", "b.txt")
    _git(caminho, "commit", "-qm", "feat: base")
    _git(caminho, "config", "core.splitIndex", "true")
    for chave, valor in cfg:
        _git(caminho, "config", chave, valor)
    _git(caminho, "update-index", "--index-version", str(versao))
    (caminho / "b.txt").write_text(SEGREDO + " 2\n", encoding="utf-8")
    _git(caminho, "add", "b.txt")
    return caminho


def _shared(caminho):
    gd = caminho / ".git"
    arquivos = sorted(p for p in gd.iterdir() if p.name.startswith("sharedindex."))
    assert len(arquivos) == 1, arquivos
    return arquivos[0]


def _sha(fmt, dados):
    return hashlib.new(fmt, dados).digest()


def _recusa(fn, *args):
    with pytest.raises(git_cru.GitCruErro) as info:
        fn(*args)
    return str(info.value)


def _symlink_ou_pula(alvo, link):
    try:
        os.symlink(str(alvo), str(link))
    except OSError as exc:
        pytest.skip(f"symlink indisponivel neste runner: {exc}")


# --- caminho feliz: git real escreve o split index em cada versao -------------

@pytest.mark.parametrize("versao", [2, 3, 4])
def test_split_index_entradas_batem_com_ls_files(tmp_path, versao):
    repo = _repo_dividido(tmp_path / "r", versao)
    # intent-to-add: entrada com extended flags (bit 0x4000), que mudam o padding
    # das versoes 2 e 3.
    (repo / "novo.txt").write_text("n\n", encoding="utf-8")
    _git(repo, "add", "-N", "novo.txt")
    esperado = _git(repo, "ls-files", "-s").splitlines()
    obtido = git_cru.entradas_indice(str(repo))
    assert len(obtido) == len(esperado)
    assert set(obtido) == {ln.split("\t", 1)[1] for ln in esperado}


def test_split_index_sha256_funciona(tmp_path):
    caminho = tmp_path / "r256"
    caminho.mkdir()
    subprocess.run(["git", "init", "-q", "--object-format=sha256"], cwd=caminho,
                   env=ENV_GIT_TESTE, capture_output=True, check=True)
    _git(caminho, "symbolic-ref", "HEAD", "refs/heads/main")
    (caminho / "a.txt").write_text("a\n", encoding="utf-8")
    (caminho / "b.txt").write_text("b\n", encoding="utf-8")
    _git(caminho, "add", "a.txt", "b.txt")
    _git(caminho, "commit", "-qm", "feat: base")
    _git(caminho, "config", "core.splitIndex", "true")
    _git(caminho, "update-index", "--index-version", "4")
    (caminho / "b.txt").write_text("b2\n", encoding="utf-8")
    _git(caminho, "add", "b.txt")
    assert len(_shared(caminho).name) == len("sharedindex.") + 64
    assert len(git_cru.entradas_indice(str(caminho))) == 2


def test_split_index_gate_pre_commit_nao_recusa(tmp_path):
    """O gate pre-commit (no_mdash_staged) era bloqueado pelo split index.
    Agora ele roda e nao cita 'nao verificavel'."""
    repo = _repo_dividido(tmp_path / "r", 4)
    (repo / "novo.md").write_text("texto simples\n", encoding="utf-8")
    _git(repo, "add", "novo.md")
    hook = os.path.join(HOOKS, "no_mdash_staged.py")
    p = subprocess.run([sys.executable, "-I", hook], cwd=str(repo),
                       capture_output=True, text=True, timeout=60)
    saida = p.stdout + p.stderr
    assert "nao verificavel" not in saida, saida
    assert "sharedindex" not in saida, saida
    assert p.returncode == 0, saida


def test_split_index_com_git_index_file_no_gitdir(tmp_path, monkeypatch):
    """GIT_INDEX_FILE apontando para uma copia do index dentro do gitdir (caso do
    pre-commit com `commit -a`): o sharedindex fica ao lado dessa copia."""
    repo = _repo_dividido(tmp_path / "r", 4)
    alvo = repo / ".git" / "index.copia-f3"
    alvo.write_bytes((repo / ".git" / "index").read_bytes())
    monkeypatch.setenv("GIT_INDEX_FILE", str(alvo))
    assert len(git_cru.entradas_indice(str(repo))) == 2


def test_skip_hash_index_zerado_sem_split_nao_recusa(tmp_path):
    """index.skipHash (ligado tambem por feature.manyFiles) grava o trailer com
    zeros. Isso nao e corrupcao: o checksum so e conferido quando existe."""
    repo = tmp_path / "r"
    repo.mkdir()
    git_init_isolado(repo)
    (repo / "a.txt").write_text("a\n", encoding="utf-8")
    _git(repo, "add", "a.txt")
    _git(repo, "config", "index.skipHash", "true")
    (repo / "b.txt").write_text("b\n", encoding="utf-8")
    _git(repo, "add", "b.txt")
    assert len(git_cru.entradas_indice(str(repo))) == 2


def test_skip_hash_com_split_recusa_em_vez_de_listar_lixo(tmp_path):
    """Medido no git 2.56.1: com split index e skipHash, o proprio `git ls-files`
    lista entradas `./`. O git_cru recusa (fail-closed) em vez de devolver isso."""
    repo = _repo_dividido(tmp_path / "r", 4, ("index.skipHash", "true"))
    msg = _recusa(git_cru.entradas_indice, str(repo))
    assert "nao verificavel" in msg


# --- recusas: o sharedindex e validado como o index -----------------------------

def test_shared_ausente_recusa_com_desligamento(tmp_path):
    repo = _repo_dividido(tmp_path / "r", 4)
    _shared(repo).unlink()
    msg = _recusa(git_cru.entradas_indice, str(repo))
    assert "nao verificavel" in msg
    assert "sharedindex." in msg
    assert "git update-index --no-split-index" in msg
    assert SEGREDO not in msg


def test_shared_hash_divergente_recusa(tmp_path):
    repo = _repo_dividido(tmp_path / "r", 4)
    arq = _shared(repo)
    dados = bytearray(arq.read_bytes())
    dados[12] ^= 0x01          # altera um byte, o nome continua o do hash original
    arq.write_bytes(bytes(dados))
    msg = _recusa(git_cru.entradas_indice, str(repo))
    assert "nao verificavel" in msg
    assert "git update-index --no-split-index" in msg


def test_shared_nome_com_hash_trocado_recusa(tmp_path):
    """Nome do arquivo diferente do hash que o index pede: nao pode ser aceito."""
    repo = _repo_dividido(tmp_path / "r", 4)
    arq = _shared(repo)
    outro = arq.with_name("sharedindex." + "0" * 40)
    arq.rename(outro)
    msg = _recusa(git_cru.entradas_indice, str(repo))
    assert "nao verificavel" in msg


def test_shared_como_symlink_recusa_sem_vazar_alvo(tmp_path):
    repo = _repo_dividido(tmp_path / "r", 4)
    fora = tmp_path / "fora"
    fora.write_text(SEGREDO + "\n", encoding="utf-8")
    arq = _shared(repo)
    arq.unlink()
    _symlink_ou_pula(fora, arq)
    msg = _recusa(git_cru.entradas_indice, str(repo))
    assert "nao verificavel" in msg
    assert SEGREDO not in msg
    assert str(fora) not in msg


def test_shared_com_hard_link_nlink2_recusa(tmp_path):
    repo = _repo_dividido(tmp_path / "r", 4)
    arq = _shared(repo)
    espelho = tmp_path / "espelho"
    try:
        os.link(arq, espelho)
    except OSError as exc:
        pytest.skip(f"hard link indisponivel neste runner: {exc}")
    msg = _recusa(git_cru.entradas_indice, str(repo))
    assert "nao verificavel" in msg
    assert "git update-index --no-split-index" in msg


# --- recusas: o proprio index com extensao link ruim ---------------------------

def _indice_sintetico(fmt, extensoes, entradas=0):
    """Index minimo: cabecalho DIRC v4, `entradas` entradas e as extensoes dadas,
    com trailer correto. Serve para testar o parser sem depender do git."""
    h = 20 if fmt == "sha1" else 32
    corpo = b"DIRC" + (4).to_bytes(4, "big") + entradas.to_bytes(4, "big")
    for sig, dados in extensoes:
        corpo += sig + len(dados).to_bytes(4, "big") + dados
    return corpo + _sha(fmt, corpo), h


def test_extensao_link_truncada_recusa(tmp_path):
    repo = tmp_path / "r"
    repo.mkdir()
    git_init_isolado(repo)
    dados, _ = _indice_sintetico("sha1", [(b"link", b"\x11" * 19)])
    (repo / ".git" / "index").write_bytes(dados)
    msg = _recusa(git_cru.entradas_indice, str(repo))
    assert "nao verificavel" in msg
    assert "git update-index --no-split-index" in msg


def test_indice_truncado_recusa_sem_erro_cru(tmp_path):
    """Cabecalho diz 5 entradas e o arquivo acaba antes: tem de ser
    GitCruErro, nunca struct/IndexError vazando."""
    repo = tmp_path / "r"
    repo.mkdir()
    git_init_isolado(repo)
    corpo = b"DIRC" + (2).to_bytes(4, "big") + (5).to_bytes(4, "big")
    (repo / ".git" / "index").write_bytes(corpo + _sha("sha1", corpo))
    msg = _recusa(git_cru.entradas_indice, str(repo))
    assert "nao verificavel" in msg


def test_extensao_desconhecida_e_pulada_pelo_tamanho(tmp_path):
    """Extensao que o parser nao conhece e pulada (opcional, por tamanho): nao
    recusa e nao confunde com link."""
    repo = tmp_path / "r"
    repo.mkdir()
    git_init_isolado(repo)
    dados, _ = _indice_sintetico("sha1", [(b"ZZZZ", b"abc"), (b"link", b"\x00" * 20)])
    (repo / ".git" / "index").write_bytes(dados)
    assert git_cru._analisa_indice(dados, "sha1") is None


def test_link_zero_nao_pede_shared(tmp_path):
    dados, _ = _indice_sintetico("sha1", [(b"link", b"\x00" * 20)])
    assert git_cru._analisa_indice(dados, "sha1") is None


def test_trailer_divergente_recusa(tmp_path):
    dados, _ = _indice_sintetico("sha1", [])
    ruim = dados[:-1] + bytes([dados[-1] ^ 0xFF])
    with pytest.raises(git_cru.GitCruErro):
        git_cru._analisa_indice(ruim, "sha1")
