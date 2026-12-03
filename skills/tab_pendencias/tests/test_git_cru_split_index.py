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
from tab_helpers import ENV_GIT_TESTE, git_init_isolado, versao_git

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
    """Caminho do sharedindex do index atual, pelo proprio git (nao por listagem)."""
    out = _git(caminho, "rev-parse", "--shared-index-path").strip()
    assert out, "repo sem split index"
    alvo = os.path.join(str(caminho), out) if not os.path.isabs(out) else out
    return type(caminho)(alvo)


_LINKS = []  # symlinks criados pelos testes; desfeitos antes do rmtree


@pytest.fixture(autouse=True)
def _desfaz_links():
    yield
    while _LINKS:
        p = str(_LINKS.pop())
        if os.path.lexists(p):
            os.unlink(p)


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
    _LINKS.append(link)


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
    """GIT_INDEX_FILE apontando para uma copia do index na raiz do gitdir, com o nome
    que o git usa no pre-commit com `commit -a` (index.lock, CISO 11.2): o sharedindex
    fica ao lado dessa copia."""
    repo = _repo_dividido(tmp_path / "r", 4)
    alvo = repo / ".git" / "index.lock"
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


@pytest.mark.skipif(versao_git() < (2, 40), reason="index.skipHash entrou no git 2.40; o debian:12 tem 2.39 (CI da v2.3.14)")
def test_skip_hash_com_split_recusa_no_gate_e_no_staged(tmp_path):
    """index.skipHash + split grava hash zero: o git_cru recusa. Gate e
    staged_vs_head tem de recusar, nunca devolver resultado sobre o lixo do git."""
    repo = _repo_dividido(tmp_path / "r", 4, ("index.skipHash", "true"))
    (repo / "novo.md").write_text("texto\n", encoding="utf-8")
    _git(repo, "add", "novo.md")
    msg = _recusa(git_cru.staged_vs_head, str(repo))
    assert "nao verificavel" in msg
    hook = os.path.join(HOOKS, "no_mdash_staged.py")
    p = subprocess.run([sys.executable, "-I", hook], cwd=str(repo),
                       capture_output=True, text=True, timeout=60)
    assert p.returncode != 0, p.stdout + p.stderr
    assert "nao verificavel" in p.stdout + p.stderr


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


def test_shared_de_outro_repo_no_nome_esperado_recusa_sem_vazar(tmp_path):
    """Um sharedindex valido de OUTRO repo, colocado no nome que o index pede:
    o hash do conteudo nao bate com o nome. Nao pode vazar o nome das entradas."""
    repo = _repo_dividido(tmp_path / "r", 4)
    outro = tmp_path / "o"
    outro.mkdir()
    git_init_isolado(outro)
    (outro / "segredo-outro.txt").write_text("x\n", encoding="utf-8")
    _git(outro, "add", "segredo-outro.txt")
    _git(outro, "commit", "-qm", "feat: outro")
    _git(outro, "config", "core.splitIndex", "true")
    _git(outro, "update-index", "--index-version", "4")
    (outro / "segredo-outro.txt").write_text("y\n", encoding="utf-8")
    _git(outro, "add", "segredo-outro.txt")
    _shared(repo).write_bytes(_shared(outro).read_bytes())
    msg = _recusa(git_cru.entradas_indice, str(repo))
    assert "nao verificavel" in msg
    assert "git update-index --no-split-index" in msg
    assert "segredo-outro" not in msg


def test_shared_como_symlink_recusa_mesmo_com_alvo_identico(tmp_path):
    """O alvo fora do repo tem o MESMO conteudo e hash validos: so o link e o que
    tem de recusar. Se o alvo fosse aceito, o teste nao provaria o check de link."""
    repo = _repo_dividido(tmp_path / "r", 4)
    arq = _shared(repo)
    fora = tmp_path / "fora-shared"
    fora.write_bytes(arq.read_bytes())
    arq.unlink()
    _symlink_ou_pula(fora, arq)
    msg = _recusa(git_cru.entradas_indice, str(repo))
    assert "nao verificavel" in msg
    assert "git update-index --no-split-index" in msg
    assert str(fora) not in msg


@pytest.mark.skipif(os.name == "nt", reason="hard link de sharedindex: teste POSIX (nlink)")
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
    """Extensao que o parser nao conhece e pulada por tamanho: nao recusa e nao
    e confundida com link."""
    dados, _ = _indice_sintetico("sha1", [(b"ZZZZ", b"abc")])
    assert git_cru._analisa_indice(dados, "sha1") is None


def test_link_com_hash_zero_recusa_com_desligamento(tmp_path):
    """Link de hash zero (estado do skipHash + split) nao e aceito: recusa."""
    dados, _ = _indice_sintetico("sha1", [(b"link", b"\x00" * 20)])
    with pytest.raises(git_cru.GitCruErro) as info:
        git_cru._analisa_indice(dados, "sha1")
    assert "git update-index --no-split-index" in str(info.value)


def test_link_com_bitmaps_depois_do_hash_nao_recusa(tmp_path):
    """Git grava o hash base seguido dos bitmaps de delecao e substituicao; o
    tamanho passa de h. Isso e normal, nao truncado."""
    base = b"\x11" * 20
    dados, _ = _indice_sintetico("sha1", [(b"link", base + b"\x00" * 8)])
    assert git_cru._analisa_indice(dados, "sha1") == base.hex()


def test_trailer_divergente_recusa(tmp_path):
    dados, _ = _indice_sintetico("sha1", [])
    ruim = dados[:-1] + bytes([dados[-1] ^ 0xFF])
    with pytest.raises(git_cru.GitCruErro):
        git_cru._analisa_indice(ruim, "sha1")


@pytest.mark.skipif(os.name == "nt", reason="dono por st_uid: so POSIX")
def test_index_de_outro_dono_recusa_com_split(tmp_path, monkeypatch):
    repo = _repo_dividido(tmp_path / "r", 4)
    import es_confinada as es
    monkeypatch.setattr(es, "_UID", os.getuid() + 1)
    msg = _recusa(git_cru.entradas_indice, str(repo))
    assert "nao verificavel" in msg


def test_index_acima_do_teto_recusa_com_split(tmp_path, monkeypatch):
    repo = _repo_dividido(tmp_path / "r", 4)
    monkeypatch.setattr(git_cru, "_LIMITE_INDICE", 8)
    msg = _recusa(git_cru.entradas_indice, str(repo))
    assert "nao verificavel" in msg


def test_worktree_ligado_com_split_index(tmp_path):
    """Worktree ligado com split index: o sharedindex sai de onde o git grava
    (dirname do index usado, que e o gitdir do worktree por padrao)."""
    repo = _repo_dividido(tmp_path / "r", 4)
    ligado = tmp_path / "ligado"
    _git(repo, "worktree", "add", "-q", str(ligado))
    _git(ligado, "config", "core.splitIndex", "true")
    _git(ligado, "update-index", "--index-version", "4")
    (ligado / "a.txt").write_text("x\n", encoding="utf-8")
    _git(ligado, "add", "a.txt")
    assert len(git_cru.entradas_indice(str(ligado))) == 2


# --- parser v4: nomes e entradas limitados, sem copia quadratica (SEC-ES1) ------

def _entrada_v4(strip, sufixo):
    """Entrada v4 minima: metadados zerados, oid zero, flags, varint do prefixo
    cortado (so valores < 128 aqui), sufixo e NUL. Sem padding na v4."""
    assert strip < 128
    return (b"\0" * 40 + b"\0" * 20 + b"\0\0" + bytes([strip]) + sufixo + b"\0")


def _indice_v4(entradas):
    corpo = b"DIRC" + (4).to_bytes(4, "big") + len(entradas).to_bytes(4, "big")
    corpo += b"".join(entradas)
    return corpo + _sha("sha1", corpo)


def test_v4_nome_que_cresce_ate_o_teto_recusa_no_limite():
    """Cada entrada acrescenta 2 bytes ao nome. No teto (4096) o nome ainda
    passa; a entrada seguinte estoura e tem de recusar."""
    entradas = [_entrada_v4(0, b"a" * 4094), _entrada_v4(0, b"bb")]   # 4094, depois 4096
    ok = _indice_v4(entradas)
    assert git_cru._analisa_indice(ok, "sha1") is None
    estoura = _indice_v4(entradas + [_entrada_v4(0, b"cc")])          # 4098
    with pytest.raises(git_cru.GitCruErro) as info:
        git_cru._analisa_indice(estoura, "sha1")
    assert "nao verificavel" in str(info.value)


def test_v4_muitas_entradas_com_nome_longo_termina_rapido():
    """Antes: cada entrada copiava o nome anterior inteiro (quadratico).
    Agora o tamanho do nome e controlado por inteiro: milhares de entradas
    com nome de 4000 bytes tem de terminar em poucos segundos."""
    import time
    entradas = [_entrada_v4(0, b"x" * 4000)]
    entradas += [_entrada_v4(0, b"") for _ in range(50_000)]
    dados = _indice_v4(entradas)
    inicio = time.monotonic()
    assert git_cru._analisa_indice(dados, "sha1") is None
    assert time.monotonic() - inicio < 5


# --- 0C (CISO onda 1): mensagem do skipHash + split; casos de nao regressao -----

def _repo_simples(caminho, *arquivos):
    caminho.mkdir(parents=True, exist_ok=True)
    git_init_isolado(caminho)
    for rel in arquivos:
        alvo = caminho / rel
        alvo.parent.mkdir(parents=True, exist_ok=True)
        alvo.write_text(rel + "\n", encoding="utf-8")
    _git(caminho, "add", "-A")
    _git(caminho, "commit", "-qm", "feat: base")
    return caminho


def _versao_do_indice(caminho):
    dados = (caminho / ".git" / "index").read_bytes()
    return int.from_bytes(dados[4:8], "big"), dados


@pytest.mark.skipif(versao_git() < (2, 40), reason="index.skipHash entrou no git 2.40; o debian:12 tem 2.39 (CI da v2.3.14)")
def test_skip_hash_com_split_mensagem_nova_e_acionavel(tmp_path):
    """CISO F3.1: a recusa diz o que desligar e como refazer o indice."""
    repo = _repo_dividido(tmp_path / "r", 4, ("index.skipHash", "true"))
    msg = _recusa(git_cru.entradas_indice, str(repo))
    assert "nao verificavel" in msg
    assert "index.skipHash" in msg
    assert "git config index.skipHash false" in msg
    assert "git update-index --no-split-index" in msg
    assert "git read-tree HEAD" in msg
    assert "extensao link" not in msg


@pytest.mark.skipif(versao_git() < (2, 40), reason="index.skipHash entrou no git 2.40; o debian:12 tem 2.39 (CI da v2.3.14)")
def test_nao_regressao_feature_manyfiles(tmp_path):
    """feature.manyFiles liga index v4 + skipHash: tem de ler sem recusa."""
    repo = _repo_simples(tmp_path / "r", "a.txt", "b.txt")
    # feature.manyFiles so define os padroes no init/clone; num repo existente o
    # efeito e o mesmo: index v4 e skipHash.
    _git(repo, "config", "feature.manyFiles", "true")
    _git(repo, "config", "index.version", "4")
    _git(repo, "config", "index.skipHash", "true")
    _git(repo, "update-index", "--index-version", "4")   # o git nao troca a versao sozinho
    (repo / "c.txt").write_text("c\n", encoding="utf-8")
    _git(repo, "add", "c.txt")
    versao, dados = _versao_do_indice(repo)
    assert versao == 4
    assert dados[-20:] == b"\0" * 20          # skipHash gravou trailer zero
    obtido = git_cru.entradas_indice(str(repo))
    assert set(obtido) == {"a.txt", "b.txt", "c.txt"}


def test_nao_regressao_untracked_cache(tmp_path):
    repo = _repo_simples(tmp_path / "r", "a.txt")
    _git(repo, "config", "core.untrackedCache", "true")
    _git(repo, "update-index", "--untracked-cache")
    _git(repo, "status", "--porcelain")
    _, dados = _versao_do_indice(repo)
    assert b"UNTR" in dados                    # extensao de cache de nao rastreados
    assert set(git_cru.entradas_indice(str(repo))) == {"a.txt"}


def test_nao_regressao_sparse_index(tmp_path):
    repo = _repo_simples(tmp_path / "r", "x/f.txt", "y/g.txt")
    _git(repo, "sparse-checkout", "set", "--cone", "--sparse-index", "x")
    _, dados = _versao_do_indice(repo)
    assert b"sdir" in dados                    # extensao de sparse index
    git_cru.entradas_indice(str(repo))          # nao pode recusar nem devolver lixo


def test_nao_regressao_indice_de_clone(tmp_path):
    origem = _repo_simples(tmp_path / "o", "a.txt", "sub/b.txt")
    clone = tmp_path / "c"
    _git(tmp_path, "clone", "-q", "--no-local", str(origem), str(clone))
    esperado = {ln.split("\t", 1)[1] for ln in _git(clone, "ls-files", "-s").splitlines()}
    assert set(git_cru.entradas_indice(str(clone))) == esperado
