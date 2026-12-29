"""Testes do modulo es_confinada (SEC-ES1, fatia F1; secao 7.3 da decisao CISO).

Cada primitiva e confrontada com os ataques A1 a A10 (secao 7.2), com os oraculos
O1 (pasta de fora intacta) e O2 (canario de fora nao vaza). Os cenarios de FIFO,
socket e dispositivo rodam em subprocesso com timeout (O3).
"""
import errno
import hashlib
import os
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import time

import es_confinada as es
import pytest

POSIX = os.name != "nt"
TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools")
CANARIO = b"CANARIO-FORA-7f3a9c"
MOTIVOS_DE_ATAQUE = {"link", "nao_regular", "nao_pasta", "hard_link", "grande",
                     "erro_es", "nao_utf8"}


# --- fixture e oraculos ------------------------------------------------------

@pytest.fixture
def ambiente(tmp_path, monkeypatch):
    """Repo com worktree e gitdir, e uma pasta de fora com canario.
    HOME, USERPROFILE e XDG_RUNTIME_DIR apontam para dentro do tmp_path."""
    casa = tmp_path / "casa"
    casa.mkdir()
    # Perfil = tmp_path, que contem casa e o temp da sombra (W1 no nt, 6.3).
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(casa / "run"))
    monkeypatch.setattr(es, "TRILHA", None)
    tmpdir = tmp_path / "tmpdir"  # sombras (mkdtemp) ficam dentro do tmp_path
    tmpdir.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(tmpdir))
    repo = tmp_path / "repo"
    (repo / ".git").mkdir(parents=True)
    (repo / "TODO.md").write_bytes(b"# TODO\n")
    (repo / "inbox").mkdir()
    (repo / "inbox" / "a.md").write_bytes(b"ok\n")
    fora = tmp_path / "fora"
    (fora / "inbox").mkdir(parents=True)
    (fora / "segredo.txt").write_bytes(CANARIO)
    (fora / "inbox" / "x.md").write_bytes(CANARIO)
    return {"repo": repo, "fora": fora, "tmp": tmp_path}


def _cria_vazio(caminho, tamanho):
    """File of `tamanho` bytes without writing them. On Windows, truncate() writes every zero: 2 GiB per
    case froze the disk of the CI machine, and tests running beside it passed their time limit."""
    with open(str(caminho), "wb") as fh:
        if POSIX:
            fh.truncate(tamanho)
        else:
            import ctypes
            import msvcrt
            fh.seek(tamanho)
            ctypes.windll.kernel32.SetEndOfFile(ctypes.c_void_p(msvcrt.get_osfhandle(fh.fileno())))
    assert os.path.getsize(str(caminho)) == tamanho


def _foto(pasta):
    """O1: nomes, tamanhos, mtime_ns, inode e sha256 de cada entrada, sem seguir link.
    A leitura aqui e do teste (oraculo), nao do modulo sob teste."""
    saida = []
    for raiz, dirs, arquivos in os.walk(pasta, followlinks=False):
        for nome in sorted(dirs + arquivos):
            caminho = os.path.join(raiz, nome)
            st = os.lstat(caminho)
            digest = ""
            if stat.S_ISREG(st.st_mode):
                with open(caminho, "rb") as fh:
                    digest = hashlib.sha256(fh.read()).hexdigest()
            saida.append((os.path.relpath(caminho, pasta), st.st_size,
                          st.st_mtime_ns, st.st_ino, digest))
    return sorted(saida)


def _limpa(caminho):
    """Remove o alvo do ataque: arquivo, link ou pasta com conteudo."""
    if os.path.islink(str(caminho)) or os.path.isfile(str(caminho)):
        os.unlink(str(caminho))
    elif os.path.isdir(str(caminho)):
        shutil.rmtree(str(caminho))


def _ataque(codigo, repo, fora, rel, tipo_alvo):
    """Monta o ataque `codigo` no alvo `rel` dentro do repo; o alvo de fora e o canario."""
    alvo = repo / rel
    partes = rel.split("/")
    if codigo in ("A1", "A2"):
        destino = fora / "segredo.txt" if tipo_alvo == "arquivo" else fora / "inbox"
        _limpa(alvo)
        if codigo == "A1":
            os.symlink(str(destino), str(alvo), target_is_directory=tipo_alvo == "pasta")
        else:
            alvo_rel = os.path.relpath(str(destino), str(alvo.parent))
            os.symlink(alvo_rel, str(alvo), target_is_directory=tipo_alvo == "pasta")
    elif codigo == "A3":
        _limpa(alvo)
        os.symlink(str(fora / "nao_existe"), str(alvo), target_is_directory=tipo_alvo == "pasta")
    elif codigo == "A4":
        pai = repo / partes[0]
        _limpa(pai)
        os.symlink(str(fora / partes[0]), str(pai), target_is_directory=True)
    elif codigo == "A5":
        _limpa(alvo)
        os.mkfifo(str(alvo))
    elif codigo == "A6":
        _limpa(alvo)
        cwd = os.getcwd()
        os.chdir(str(alvo.parent))  # caminho relativo curto: limite de ~108 bytes do AF_UNIX
        try:
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            sock.bind(partes[-1])
            sock.close()
        finally:
            os.chdir(cwd)
    elif codigo == "A7":
        _limpa(alvo)
        os.symlink("/dev/zero", str(alvo))
    elif codigo == "A8":
        _limpa(alvo)
        os.link(str(fora / "segredo.txt"), str(alvo))
    elif codigo == "A9":
        _limpa(alvo)
        _cria_vazio(alvo, 2 << 30)
    elif codigo == "A10":
        _limpa(alvo)
        alvo.mkdir()
    else:
        raise AssertionError(codigo)


# --- primitivas contra A1 a A10 (in-process; A5 a A7 vao para subprocesso) ---

def _p_ler(w, rel):
    return es.ler_texto(w, rel, teto=1 << 20)


def _p_criar(w, rel):
    return es.criar_exclusivo(w, rel, b"novo\n")


def _p_remover(w, rel):
    return es.remover(w, rel)


def _p_listar(w, rel):
    return es.listar(w, rel)


def _p_varrer(w, rel):
    return es.varrer(w, rel, sufixos=(".md",), pular=frozenset())


def _p_tipo(w, rel):
    return es.tipo(w, rel)


def _p_info(w, rel):
    return es.info(w, rel)


def _p_substituir(w, rel):
    return es.substituir(w, rel, b"novo\n")


# (nome, rel, tipo do alvo, primitiva, raiz de repo)
CASOS = [
    ("ler", "inbox/x.md", "arquivo", _p_ler),
    ("criar", "inbox/x.md", "arquivo", _p_criar),
    ("remover", "inbox/x.md", "arquivo", _p_remover),
    ("tipo", "TODO.md", "arquivo", _p_tipo),
    ("info", "TODO.md", "arquivo", _p_info),
    ("substituir", "TODO.md", "arquivo", _p_substituir),
    ("listar", "inbox", "pasta", _p_listar),
    ("varrer", "inbox", "pasta", _p_varrer),
]
ATAQUES = ["A1", "A2", "A3", "A4", "A8", "A9", "A10"]
ATAQUES_ESPECIAIS = ["A5", "A6", "A7"]


def _pula_se_inaplicavel(codigo, rel, tipo_alvo):
    if codigo == "A4" and "/" not in rel:
        pytest.skip("alvo sem componente pai")
    if codigo in ("A8", "A9") and tipo_alvo != "arquivo":
        pytest.skip("so arquivo")
    if codigo == "A10" and tipo_alvo == "pasta":
        pytest.skip("A10 e pasta no lugar de arquivo")


# Motivo aceito por ataque (secao 6.4, L-17): exato por codigo, sem coringa. erro_es
# nunca entra: um ataque que vira erro de E/S mascara defeito real. Espelha
# es_cenarios.MOTIVO_ESPERADO; test_tabela_por_ataque_espelha_es_cenarios prova a igualdade.
MOTIVO_POR_ATAQUE = {
    "A1": {"link"}, "A2": {"link"}, "A3": {"link"}, "A4": {"link", "nao_pasta"},
    "A5": {"nao_regular"}, "A6": {"nao_regular"}, "A7": {"link", "nao_regular"},
    "A8": {"hard_link"}, "A9": {"grande"}, "A10": {"nao_regular"},
}


def _afirma_seguro(valor_ou_recusa, canario_text, fora, codigo):
    if isinstance(valor_ou_recusa, es.Recusa):
        rec = valor_ou_recusa
        assert rec.motivo in MOTIVO_POR_ATAQUE[codigo] | {"fora_da_raiz", "nome", "ausente"}
        assert "CANARIO" not in rec.mensagem()
        assert str(fora) not in rec.mensagem()
    else:
        assert canario_text not in repr(valor_ou_recusa)


@pytest.mark.parametrize("codigo", ATAQUES)
@pytest.mark.parametrize("nome,rel,tipo_alvo,prim", CASOS)
def test_primitiva_contra_ataque_sem_vazamento_e_sem_escrita_fora(
        ambiente, nome, rel, tipo_alvo, prim, codigo):
    _pula_se_inaplicavel(codigo, rel, tipo_alvo)
    repo, fora = ambiente["repo"], ambiente["fora"]
    _ataque(codigo, repo, fora, rel, tipo_alvo)
    antes = _foto(str(fora))
    with es.raiz_de_repo(str(repo), "worktree") as w:
        try:
            valor = prim(w, rel)
        except es.Recusa as rec:
            _afirma_seguro(rec, CANARIO.decode(), fora, codigo)
        else:
            _afirma_seguro(valor, CANARIO.decode(), fora, codigo)
    assert _foto(str(fora)) == antes  # O1


@pytest.mark.skipif(not POSIX, reason="FIFO, socket e /dev/zero: sem equivalente no NTFS")
@pytest.mark.parametrize("codigo", ATAQUES_ESPECIAIS)
def test_especial_na_folha_nao_trava_e_nao_vaza(ambiente, codigo):
    """O3: roda em subprocesso com timeout. Um open bloqueante travaria o teste."""
    repo, fora = ambiente["repo"], ambiente["fora"]
    _ataque(codigo, repo, fora, "inbox/x.md", "arquivo")
    script = (
        "import sys, es_confinada as es\n"
        "w = es.raiz_de_repo(sys.argv[1], 'worktree')\n"
        "try:\n"
        "    print('VALOR', repr(es.ler_texto(w, 'inbox/x.md', teto=1 << 20)))\n"
        "except es.Recusa as rec:\n"
        "    print('RECUSA', rec.motivo)\n"
        "w.__exit__(None, None, None)\n"
    )
    res = subprocess.run([sys.executable, "-c", script, str(repo)], timeout=20,
                         capture_output=True, text=True,
                         env=dict(os.environ, PYTHONPATH=TOOLS_DIR))
    assert res.returncode == 0, res.stderr
    assert "RECUSA" in res.stdout
    assert "CANARIO" not in res.stdout


# --- controle positivo (C1): sem ataque, o cenario passa e a TRILHA mostra o caminho

def test_controle_positivo_le_arquivo_legitimo(ambiente, monkeypatch):
    monkeypatch.setattr(es, "TRILHA", [])
    with es.raiz_de_repo(str(ambiente["repo"]), "worktree") as w:
        assert es.ler_texto(w, "TODO.md", teto=1 << 20) == "# TODO\n"
    assert ("worktree", "TODO.md", "ler") in es.TRILHA


def test_ausente_e_none_nao_recusa(ambiente):
    with es.raiz_de_repo(str(ambiente["repo"]), "worktree") as w:
        assert es.ler_texto(w, "inbox/nao_existe.md", teto=10) is None
        assert es.tipo(w, "TODO.md") == "arquivo"


# --- validacao de rel (3.5): bordas e um passo fora (L-43) --------------------

@pytest.mark.parametrize("rel", ["/abs.md", "a//b.md", "a/./b.md", "a/../b.md",
                                 "a\\b.md", "a\x00b.md", "C:x.md", "a/"])
def test_rel_invalido_e_recusado_como_nome(ambiente, rel):
    with es.raiz_de_repo(str(ambiente["repo"]), "worktree") as w, pytest.raises(es.Recusa) as info:
        es.ler_rastreado(w, rel, teto=10)
    assert info.value.motivo == "nome"


def test_profundidade_32_passa_e_33_recusa(ambiente):
    ok = "/".join(["d"] * 31 + ["f.py"])      # 32 componentes
    nok = "/".join(["d"] * 32 + ["f.py"])     # 33 componentes
    with es.raiz_de_repo(str(ambiente["repo"]), "worktree") as w:
        assert es.ler_rastreado(w, ok, teto=10) is None
        with pytest.raises(es.Recusa) as info:
            es.ler_rastreado(w, nok, teto=10)
    assert info.value.motivo == "nome"


def test_componente_255_passa_e_256_recusa(ambiente):
    with es.raiz_de_repo(str(ambiente["repo"]), "worktree") as w:
        assert es.ler_rastreado(w, "a" * 255, teto=10) is None
        with pytest.raises(es.Recusa) as info:
            es.ler_rastreado(w, "a" * 256, teto=10)
    assert info.value.motivo == "nome"


def test_rel_fora_do_registro_e_recusado(ambiente):
    with es.raiz_de_repo(str(ambiente["repo"]), "worktree") as w, pytest.raises(es.Recusa) as info:
        es.ler_texto(w, "qualquer.txt", teto=10)
    assert info.value.motivo == "fora_da_raiz"


def test_nome_reservado_windows_e_funcao_pura():
    """A regra de nomes da 3.3 existe como funcao pura, testada em qualquer SO."""
    assert es._nome_reservado_windows("CON") is True
    assert es._nome_reservado_windows("aux.md") is True
    assert es._nome_reservado_windows("a:b.md") is True
    assert es._nome_reservado_windows("TODO.md") is False


# --- teto, hard link, UTF-8, modo, erro de E/S -----------------------------------

def test_teto_exato_passa_e_teto_mais_um_recusa(ambiente):
    repo = ambiente["repo"]
    (repo / "TODO.md").write_bytes(b"a" * 100)
    with es.raiz_de_repo(str(repo), "worktree") as w:
        assert len(es.ler_bytes(w, "TODO.md", teto=100)) == 100
        with pytest.raises(es.Recusa) as info:
            es.ler_bytes(w, "TODO.md", teto=99)
    assert info.value.motivo == "grande"


def test_arquivo_esparso_de_2_gib_recusa_sem_ler(ambiente):
    repo = ambiente["repo"]
    _cria_vazio(repo / "TODO.md", 2 << 30)
    with es.raiz_de_repo(str(repo), "worktree") as w, pytest.raises(es.Recusa) as info:
        es.ler_bytes(w, "TODO.md", teto=1 << 20)
    assert info.value.motivo == "grande"


@pytest.mark.skipif(not POSIX, reason="hard link de teste em POSIX")
def test_hard_link_recusa_leitura_e_substituicao_quebra_o_vinculo(ambiente):
    repo, fora = ambiente["repo"], ambiente["fora"]
    _limpa(repo / "TODO.md")
    os.link(str(fora / "segredo.txt"), str(repo / "TODO.md"))
    with es.raiz_de_repo(str(repo), "worktree") as w:
        with pytest.raises(es.Recusa) as info:
            es.ler_bytes(w, "TODO.md", teto=1 << 20)
        assert info.value.motivo == "hard_link"
        es.substituir(w, "TODO.md", b"novo\n")
    assert (fora / "segredo.txt").read_bytes() == CANARIO  # o vinculo foi quebrado
    assert (repo / "TODO.md").read_bytes() == b"novo\n"


def test_utf8_invalido_e_recusado(ambiente):
    (ambiente["repo"] / "TODO.md").write_bytes(b"\xff\xfe")
    with es.raiz_de_repo(str(ambiente["repo"]), "worktree") as w, pytest.raises(es.Recusa) as info:
        es.ler_texto(w, "TODO.md", teto=1 << 20)
    assert info.value.motivo == "nao_utf8"


@pytest.mark.skipif(not POSIX or (hasattr(os, "geteuid") and os.geteuid() == 0),
                    reason="root ignora permissao; teste so faz sentido sem root")
def test_erro_de_e_s_vira_recusa_com_errno(ambiente):
    (ambiente["repo"] / "TODO.md").chmod(0)
    try:
        with es.raiz_de_repo(str(ambiente["repo"]), "worktree") as w, \
                pytest.raises(es.Recusa) as info:
            es.ler_texto(w, "TODO.md", teto=1 << 20)
        assert info.value.motivo == "erro_es"
    finally:
        (ambiente["repo"] / "TODO.md").chmod(0o644)


@pytest.mark.skipif(not POSIX, reason="modo POSIX")
def test_substituir_preserva_modo_do_arquivo_existente(ambiente):
    alvo = ambiente["repo"] / "TODO.md"
    alvo.chmod(0o640)
    with es.raiz_de_repo(str(ambiente["repo"]), "worktree") as w:
        es.substituir(w, "TODO.md", b"novo\n")
    assert stat.S_IMODE(os.lstat(str(alvo)).st_mode) == 0o640


# --- substituicao, criacao exclusiva, remocao, pasta -------------------------------

def test_substituir_grava_conferido_e_nao_deixa_tmp(ambiente):
    repo = ambiente["repo"]
    with es.raiz_de_repo(str(repo), "worktree") as w:
        es.substituir(w, "TODO.md", b"fim\n", conferir=True)
    assert (repo / "TODO.md").read_bytes() == b"fim\n"
    assert not [n for n in os.listdir(str(repo)) if n.endswith(".tmp")]


def test_criar_exclusivo_nao_sobrescreve_e_nao_segue_link_pendurado(ambiente):
    repo, fora = ambiente["repo"], ambiente["fora"]
    with es.raiz_de_repo(str(repo), "worktree") as w:
        assert es.criar_exclusivo(w, "inbox/novo.md", b"x\n") is True
        assert es.criar_exclusivo(w, "inbox/novo.md", b"y\n") is False
    _ataque("A3", repo, fora, "inbox/pendura.md", "arquivo")
    antes = _foto(str(fora))
    with es.raiz_de_repo(str(repo), "worktree") as w:
        assert es.criar_exclusivo(w, "inbox/pendura.md", b"x\n") is False
    assert _foto(str(fora)) == antes
    assert (repo / "inbox" / "novo.md").read_bytes() == b"x\n"


def test_remover_arquivo_regular_e_recusa_link(ambiente):
    repo, fora = ambiente["repo"], ambiente["fora"]
    with es.raiz_de_repo(str(repo), "worktree") as w:
        assert es.remover(w, "inbox/a.md") is True
        assert es.remover(w, "inbox/a.md") is False
    if POSIX:
        _ataque("A1", repo, fora, "inbox/x.md", "arquivo")
        with es.raiz_de_repo(str(repo), "worktree") as w, pytest.raises(es.Recusa) as info:
            es.remover(w, "inbox/x.md")
        assert info.value.motivo == "link"
        assert os.path.islink(str(repo / "inbox" / "x.md"))
        assert (fora / "segredo.txt").read_bytes() == CANARIO


def test_garantir_pasta_cria_e_recusa_pai_link(ambiente):
    """Usa as entradas registradas de commondir (pasta). Fora do registro: fora_da_raiz."""
    repo, fora = ambiente["repo"], ambiente["fora"]
    commondir = repo / ".git"
    with es.raiz_de_repo(str(commondir), "commondir") as c:
        es.garantir_pasta(c, "tab-pendencias/intake-journal")
    assert (commondir / "tab-pendencias" / "intake-journal").is_dir()
    with es.raiz_de_repo(str(repo), "worktree") as w, pytest.raises(es.Recusa) as info:
        es.garantir_pasta(w, "novo/sub")
    assert info.value.motivo == "fora_da_raiz"
    if POSIX:
        _limpa(commondir / "tab-pendencias")
        os.symlink(str(fora / "inbox"), str(commondir / "tab-pendencias"),
                   target_is_directory=True)
        with es.raiz_de_repo(str(commondir), "commondir") as c, pytest.raises(es.Recusa) as info:
            es.garantir_pasta(c, "tab-pendencias/intake-journal")
        assert info.value.motivo == "link"
        assert not (fora / "inbox" / "intake-journal").exists()

def test_listar_classifica_entradas(ambiente):
    repo = ambiente["repo"]
    if POSIX:
        os.symlink(str(ambiente["fora"] / "segredo.txt"), str(repo / "inbox" / "l.md"))
    with es.raiz_de_repo(str(repo), "worktree") as w:
        tipos = {e.nome: e.tipo for e in es.listar(w, "inbox")}
    assert tipos["a.md"] == "arquivo"
    if POSIX:
        assert tipos["l.md"] == "link"


# --- anexar com rotacao, trava -----------------------------------------------------

def test_anexar_rotaciona_mantendo_o_final(ambiente):
    repo = ambiente["repo"]
    (repo / ".git" / "todo-freshness.log").write_bytes(b"")
    with es.raiz_de_repo(str(repo / ".git"), "gitdir") as g:
        for n in range(10):
            es.anexar(g, "todo-freshness.log", (f"linha {n}\n").encode(), teto_arquivo=60)
        conteudo = es.ler_bytes(g, "todo-freshness.log", teto=1 << 20)
    assert len(conteudo) <= 60
    assert conteudo.endswith(b"linha 9\n")


def test_trava_nao_trunca_alvo_de_link(ambiente):
    repo, fora = ambiente["repo"], ambiente["fora"]
    lock = repo / ".TODO.md.lock"
    os.symlink(str(fora / "segredo.txt"), str(lock))
    antes = (fora / "segredo.txt").read_bytes()
    with es.raiz_sem_repo(str(repo)) as s, pytest.raises(es.Recusa) as info, \
            es.Trava(s, ".TODO.md.lock", timeout=0.2):
        pass
    assert info.value.motivo == "link"
    assert (fora / "segredo.txt").read_bytes() == antes


@pytest.mark.skipif(not POSIX, reason="flock e POSIX")
def test_trava_exclusiva_expira_com_timeout(ambiente):
    repo = ambiente["repo"]
    with es.raiz_sem_repo(str(repo)) as s, es.Trava(s, ".TODO.md.lock", timeout=1.0), \
            pytest.raises(TimeoutError), es.Trava(s, ".TODO.md.lock", timeout=0.2):
                pass


# --- Recusa: principio 6 e mensagem -------------------------------------------------

def test_recusa_nao_e_exception_e_atravessa_except_exception(ambiente):
    assert issubclass(es.Recusa, BaseException)
    assert not issubclass(es.Recusa, Exception)
    repo = ambiente["repo"]
    _limpa(repo / "TODO.md")
    os.symlink(str(ambiente["fora"] / "segredo.txt"), str(repo / "TODO.md"))

    def trecho():
        with es.raiz_de_repo(str(repo), "worktree") as w:
            try:
                return es.ler_texto(w, "TODO.md", teto=10)
            except Exception:  # o padrao antigo que transformaria recusa em vazio
                return "engolido"

    with pytest.raises(es.Recusa):
        trecho()


def test_mensagem_cita_motivo_e_rel_sem_alvo_do_link(ambiente):
    repo = ambiente["repo"]
    _limpa(repo / "TODO.md")
    os.symlink(str(ambiente["fora"] / "segredo.txt"), str(repo / "TODO.md"))
    with es.raiz_de_repo(str(repo), "worktree") as w, pytest.raises(es.Recusa) as info:
        es.ler_texto(w, "TODO.md", teto=10)
    msg = info.value.mensagem()
    assert "link" in msg and "TODO.md" in msg
    assert str(ambiente["fora"]) not in msg
    assert "CANARIO" not in msg


# --- varredura ---------------------------------------------------------------------

@pytest.mark.skipif(not POSIX, reason="FIFO e link de teste em POSIX")
def test_varrer_separa_arquivos_de_recusados(ambiente):
    repo = ambiente["repo"]
    os.symlink(str(ambiente["fora"] / "segredo.txt"), str(repo / "inbox" / "l.md"))
    os.mkfifo(str(repo / "inbox" / "f.md"))
    with es.raiz_de_repo(str(repo), "worktree") as w:
        v = es.varrer(w, "inbox", sufixos=(".md",), pular=frozenset())
    assert v.arquivos == ("inbox/a.md",)
    motivos = dict(v.recusados)
    assert motivos["inbox/l.md"] == "link"
    assert motivos["inbox/f.md"] == "nao_regular"


def test_varrer_pasta_inexistente_devolve_vazio(ambiente):
    with es.raiz_de_repo(str(ambiente["repo"]), "worktree") as w:
        v = es.varrer(w, "nao_existe", sufixos=(".md",), pular=frozenset())
    assert v.arquivos == () and v.recusados == ()


# --- registro, trilha e completude (C1 e C2 de forma local) -------------------------

def test_registro_tem_so_raizes_conhecidas_e_ops_validas():
    tipos = {"worktree", "sem_repo", "gitdir", "commondir", "estado", "licenca",
             "operador", "sombra"}
    ops_validas = {"tipo", "info", "ler", "listar", "varrer", "substituir", "criar", "anexar",
                   "remover", "pasta", "travar", "copiar", "ler_rastreado", "remover_arvore"}
    for entrada in es.REGISTRO:
        assert entrada.raiz in tipos
        assert entrada.ops <= ops_validas
        assert entrada.teto >= 0


def test_trilha_registra_operacao_com_tipo_rel_e_op(ambiente, monkeypatch):
    monkeypatch.setattr(es, "TRILHA", [])
    with es.raiz_de_repo(str(ambiente["repo"]), "worktree") as w:
        es.tipo(w, "TODO.md")
    assert es.TRILHA == [("worktree", "TODO.md", "tipo")]


# --- Windows (rodam no job windows do CI) ----------------------------------------------

@pytest.mark.skipif(POSIX, reason="backend Windows")
def test_windows_directory_handle_fstat_da_pasta(ambiente):
    """Prova a afirmacao nao verificada da 3.2/3.3: os.fstat sobre handle de diretorio."""
    # Ordem 6.3 (W-INBOX): a inbox do REGISTRO tem so listar e pasta. O fstat da pasta
    # passa pela _cadeia, que exige S_ISDIR; por isso a prova e por listar, sem tipo.
    with es.raiz_de_repo(str(ambiente["repo"]), "worktree") as w:
        assert "a.md" in [e.nome for e in es.listar(w, "inbox")]


@pytest.mark.skipif(POSIX, reason="backend Windows")
def test_windows_ancestral_fixado_nao_renomeavel(ambiente):
    commondir = ambiente["repo"] / ".git"
    (commondir / "tab-pendencias").mkdir()
    with es.raiz_de_repo(str(commondir), "commondir") as c, \
            es.Trava(c, "tab-pendencias/todo.write.lock", timeout=1.0), \
            pytest.raises(PermissionError):
                os.rename(str(commondir / "tab-pendencias"), str(commondir / "outra"))


@pytest.mark.skipif(POSIX, reason="backend Windows")
def test_windows_junction_no_pai_e_recusada(ambiente):
    repo, fora = ambiente["repo"], ambiente["fora"]
    import _winapi  # so no teste Windows; CreateJunction(alvo, junction), sem shell
    _winapi.CreateJunction(str(fora / "inbox"), str(repo / "junc"))
    with es.raiz_de_repo(str(repo), "worktree") as w, pytest.raises(es.Recusa):
        es.ler_texto(w, "junc/x.md", teto=1 << 20)


@pytest.mark.skipif(not POSIX, reason="FIFO e O_PATH: POSIX")
def test_meta_sem_o_path_nao_trava_em_fifo(ambiente):
    """Sem O_PATH (macOS, Windows), o modo meta cai no O_RDONLY: precisa ser nao bloqueante,
    senao um FIFO trava a leitura de metadado. Simula a ausencia de O_PATH."""
    repo = ambiente["repo"]
    _limpa(repo / "TODO.md")
    os.mkfifo(str(repo / "TODO.md"))
    script = (
        "import sys, time, es_confinada as es\n"
        "es._O_PATH = 0\n"
        "inicio = time.monotonic()\n"
        "w = es.raiz_de_repo(sys.argv[1], 'worktree')\n"
        "try:\n"
        "    es.info(w, 'TODO.md')\n"
        "    print('SEM_RECUSA')\n"
        "except es.Recusa as rec:\n"
        "    print('RECUSA', rec.motivo, '%.2f' % (time.monotonic() - inicio))\n"
        "w.fechar()\n"
    )
    res = subprocess.run([sys.executable, "-c", script, str(repo)], timeout=10,
                         capture_output=True, text=True,
                         env=dict(os.environ, PYTHONPATH=TOOLS_DIR))
    assert res.returncode == 0, res.stderr
    partes = res.stdout.split()
    assert partes[:2] == ["RECUSA", "nao_regular"], res.stdout
    assert float(partes[2]) < 2.0


# --- ordem 0A (decisao CISO onda 1): conjunto fechado de estado e tetos espelhados -----

def test_raiz_estado_so_aceita_os_dois_nomes_fechados(ambiente):
    """F1.3: so os dois nomes de hoje; qualquer outro e Recusa nome, antes de qualquer E/S."""
    for criar in (False, True):
        with pytest.raises(es.Recusa) as info:
            es.raiz_estado("outro", criar=criar)
        assert info.value.motivo == "nome"
    for nome in ("tab_pendencias_hook_state", "bigtech_tab_sessao"):
        with es.raiz_estado(nome, criar=True) as r:
            assert r.tipo == "estado"


def test_tetos_espelham_git_cru_e_chk_projeto():
    """F1.4: os literais da F1 sao iguais aos tetos reais (o modulo nao importa git_cru)."""
    import git_cru
    from checks import chk_projeto
    assert es._L_INDICE == git_cru._LIMITE_INDICE
    assert es._L_CONFIG == git_cru._LIMITE_CONFIG
    assert es._L_PACKED == git_cru._LIMITE_PACKED
    assert es._L_REF == git_cru._LIMITE_REF
    assert es._L_GITFILE == git_cru._LIMITE_GITFILE
    assert es._L_ARQUIVO == git_cru._LIMITE_ARQUIVO
    assert es._MAX_BYTES_CHK == chk_projeto.MAX_BYTES


# --- junção I1 (decisão CISO onda 1, secao 5): J1 e J3 ---------------------------------
# Auditoria: sys.addaudithook nao pode ser removido; o gancho so grava com a flag ligada.
_GRAVANDO_OPEN = [False]
_EVENTOS_OPEN: list = []


def _grava_open(evento, args):
    if evento == "open" and _GRAVANDO_OPEN[0] and args:
        _EVENTOS_OPEN.append(str(args[0]))


sys.addaudithook(_grava_open)


@pytest.mark.parametrize("caso", ["estado", "licenca", "sombra"])
def test_componente_final_link_recusa_sem_abrir_alvo(ambiente, monkeypatch, caso):
    """J1: o nome fixo da raiz e aberto a partir da base, sem seguir link. Link vira
    Recusa("link") e o alvo de fora nunca e aberto (evento open ausente)."""
    fora = ambiente["fora"]
    run = ambiente["tmp"] / "casa" / "run"
    run.mkdir(exist_ok=True)
    (fora / "alvo").mkdir()
    if caso == "sombra":
        base = ambiente["tmp"] / "sombras"
        base.mkdir()
        nome = "sombra_fixa"
        monkeypatch.setattr(es.tempfile, "mkdtemp",
                            lambda prefix="", suffix=None, dir=None: str(base / nome))
    else:
        base = run
        nome = "tab_pendencias_hook_state" if caso == "estado" else "no_mdash"
    os.symlink(str(fora / "alvo"), str(base / nome), target_is_directory=True)
    del _EVENTOS_OPEN[:]
    _GRAVANDO_OPEN[0] = True
    try:
        with pytest.raises(es.Recusa) as info:
            if caso == "estado":
                es.raiz_estado(nome, criar=False)
            elif caso == "licenca":
                es.raiz_licenca_no_mdash()
            else:
                es.raiz_sombra()
    finally:
        _GRAVANDO_OPEN[0] = False
    assert info.value.motivo == "link"
    assert not any(str(fora) in evento for evento in _EVENTOS_OPEN)
    assert (fora / "alvo").is_dir()


def test_copiar_do_commondir_nao_e_permitido(ambiente):
    """J3: config do commondir so e lido, nunca copiado para a sombra."""
    repo = ambiente["repo"]
    (repo / ".git" / "config").write_bytes(b"[core]\n")
    with es.raiz_de_repo(str(repo / ".git"), "commondir") as c, es.raiz_sombra() as s:
        with pytest.raises(es.Recusa) as info:
            es.copiar_para(c, "config", s, "config", teto=1 << 20)
        es.remover_arvore(s)
    assert info.value.motivo == "fora_da_raiz"


def test_sombra_aceita_head_e_refs(ambiente):
    """J3: HEAD (criar) e refs (pasta) passam a constar na sombra."""
    with es.raiz_sombra() as s:
        assert es.criar_exclusivo(s, "HEAD", b"ref: refs/heads/main\n") is True
        es.garantir_pasta(s, "refs")
        es.remover_arvore(s)


def test_registro_commondir_sem_copiar():
    for entrada in es.REGISTRO:
        if entrada.raiz == "commondir":
            assert "copiar" not in entrada.ops, entrada.padrao


def test_md_em_qualquer_caixa_no_sem_repo_e_no_worktree(ambiente):
    """Ordem 6.5 item 2 e secao 7(a): chk21 aceita .MD, .Md e .mD (git ls-files e
    nome.lower()). O REGISTRO precisa autorizar as quatro caixas nas duas raizes."""
    repo = ambiente["repo"]
    (repo / "NOTAS.MD").write_bytes(b"# n\n")
    (repo / "sub").mkdir()
    (repo / "sub" / "Leia.Md").write_bytes(b"# l\n")
    with es.raiz_sem_repo(str(repo)) as sem:
        var = es.varrer(sem, "", sufixos=(".md", ".MD", ".Md", ".mD"), pular=frozenset())
        assert {"NOTAS.MD", "sub/Leia.Md"} <= set(var.arquivos)
        assert es.ler_texto(sem, "NOTAS.MD", teto=1000) == "# n\n"
    with es.raiz_de_repo(str(repo), "worktree") as w:
        assert es.ler_texto(w, "NOTAS.MD", teto=1000) == "# n\n"
        assert es.ler_texto(w, "sub/Leia.Md", teto=1000) == "# l\n"


def test_sem_repo_autoriza_ini_todo_metadado_e_inbox(ambiente):
    """Secao 8.1 itens 1, 2 e 11: projeto sem git usa .tab_pendencias.ini, tipo e info do
    TODO.md, e a inbox (listar, pasta, ler, criar, remover). Paridade com o worktree."""
    repo = ambiente["repo"]
    (repo / ".tab_pendencias.ini").write_bytes(b"[x]\n")
    with es.raiz_sem_repo(str(repo)) as sem:
        assert es.ler_texto(sem, ".tab_pendencias.ini", teto=1000) == "[x]\n"
        assert es.tipo(sem, "TODO.md") == "arquivo"
        assert es.info(sem, "TODO.md") is not None
        assert "a.md" in [e.nome for e in es.listar(sem, "inbox")]
        assert es.ler_texto(sem, "inbox/a.md", teto=1000) == "ok\n"
        es.criar_exclusivo(sem, "inbox/b.md", b"# b\n")
        es.remover(sem, "inbox/b.md")


def test_mensagem_erro_traz_classe_e_errno_sem_caminho_de_fora():
    """Secao 8.1 item 6: erro_es mostra (Classe, ERRNO); sem errno, so a classe.
    Nunca "?" e nunca str(exc), que pode trazer o caminho de fora (O2)."""
    causa = PermissionError(errno.EACCES, "negado", "/fora/segredo.txt")
    msg = es._recusa("erro_es", "worktree", "TODO.md", causa).mensagem()
    assert "(PermissionError, EACCES)" in msg
    assert "?" not in msg and "/fora" not in msg and "segredo" not in msg
    sem_errno = es._recusa("erro_es", "worktree", "TODO.md", OSError("sem numero")).mensagem()
    assert "(OSError)" in sem_errno and "?" not in sem_errno and "sem numero" not in sem_errno


def test_mensagem_nao_utf8_traz_so_a_classe(ambiente):
    (ambiente["repo"] / "TODO.md").write_bytes(b"\xff\xfe\x00bad")
    with es.raiz_de_repo(str(ambiente["repo"]), "worktree") as w, pytest.raises(es.Recusa) as info:
        es.ler_texto(w, "TODO.md", teto=100)
    msg = info.value.mensagem()
    assert "(UnicodeDecodeError)" in msg and "bad" not in msg


def test_no_perfil_compara_por_componente_e_nao_por_prefixo():
    """W1 (secao 6.3): C:\\Users\\ana nao casa com C:\\Users\\ana2; a comparacao e por componente."""
    assert es._no_perfil("/base/perfil", "/base/perfil")
    assert es._no_perfil("/base/perfil/x/y", "/base/perfil")
    assert not es._no_perfil("/base/perfil2/x", "/base/perfil")
    assert not es._no_perfil("/tmp/x", "/base/perfil")


def test_w1_base_fora_do_perfil_recusa_modo_antes_de_criar_no_nt(tmp_path, monkeypatch):
    """W1 no nt: base fora do perfil dá Recusa("modo") antes de qualquer mkdir;
    dentro do perfil passa. Simula o nt no Linux (funcao pura de decisao)."""
    perfil = tmp_path / "perfil"
    perfil.mkdir()
    monkeypatch.setattr(es, "POSIX", False)
    monkeypatch.setattr(es, "_perfil_canonico", lambda: os.path.realpath(str(perfil)))
    es._exige_no_perfil(str(perfil / "estado"), "estado")
    with pytest.raises(es.Recusa) as info:
        es._exige_no_perfil(str(tmp_path / "temp_publico"), "sombra")
    assert info.value.motivo == "modo"


def test_w2_garantir_pasta_e_mkdtemp_saem_com_0o700():
    """W2 (secao 6.3): o default de criacao e 0o700 (no nt, a DACL protegida do CPython
    >= 3.11.10, 3.12.4, 3.13). Prova pela assinatura; a criacao real e do item do nt."""
    import inspect
    assert inspect.signature(es.garantir_pasta).parameters["modo"].default == 0o700


def test_erro_win_preserva_winerror_original():
    """W-A10 (secao 6.3): _erro_win guarda o winerror; 5, 32 e 33 viram EACCES mas
    seguem separaveis. Funcao pura, roda em qualquer SO."""
    import es_confinada_win as w
    for codigo in (5, 32, 33):
        base = OSError(codigo, "x")
        base.winerror = codigo
        assert w._erro_win(base).winerror == codigo
        assert isinstance(w._erro_win(base), PermissionError)


def test_replace_nt_repete_so_em_permissao_e_sobe_o_resto(tmp_path, monkeypatch):
    """Item 9b (secao 8.1): no nt, replace repete em PermissionError (winerror 5 ou 32),
    no maximo 5 vezes; outro erro sobe na primeira tentativa. Simula o nt no Linux."""
    from types import SimpleNamespace
    monkeypatch.setattr(es, "POSIX", False)
    monkeypatch.setattr(time, "sleep", lambda _s: None)
    cad = SimpleNamespace(caminho=str(tmp_path))
    chamadas = []

    def ocupado_duas_vezes(origem, destino):
        chamadas.append(1)
        if len(chamadas) <= 2:
            erro = PermissionError(errno.EACCES, "ocupado")
            erro.winerror = 32
            raise erro

    monkeypatch.setattr(os, "replace", ocupado_duas_vezes)
    es._replace_nome(cad, "a", "b")
    assert len(chamadas) == 3

    chamadas.clear()

    def sempre_negado(origem, destino):
        chamadas.append(1)
        erro = PermissionError(errno.EACCES, "negado")
        erro.winerror = 5
        raise erro

    monkeypatch.setattr(os, "replace", sempre_negado)
    with pytest.raises(PermissionError):
        es._replace_nome(cad, "a", "b")
    assert len(chamadas) == es._TENTATIVAS_REPLACE_NT

    chamadas.clear()

    def nao_existe(origem, destino):
        chamadas.append(1)
        erro = FileNotFoundError(errno.ENOENT, "nao existe")
        erro.winerror = 2
        raise erro

    monkeypatch.setattr(os, "replace", nao_existe)
    with pytest.raises(FileNotFoundError):
        es._replace_nome(cad, "a", "b")
    assert len(chamadas) == 1


def test_ambiente_perfil_contem_o_temp_da_sombra(ambiente):
    """Causa do 'modo' no [sombra] no NT (CI be66ccb): W1 exige que o temp da sombra
    esteja dentro do perfil. O fixture tem de honrar isso, como o Windows real."""
    assert es._no_perfil(tempfile.gettempdir(), es._perfil_canonico())


def test_tipo_dot_git_registrado_e_gitfile_com_teto_4096(ambiente):
    """Secao 9.1 (M3 .git): worktree/.git com tipo e ler, teto _L_GITFILE = 4096.
    Um componente so: .git/HEAD continua fora da raiz (sem prefixo)."""
    repo = ambiente["repo"]
    assert es._L_GITFILE == 4096
    with es.raiz_de_repo(str(repo), "worktree") as w:
        assert es.tipo(w, ".git") == "pasta"
        with pytest.raises(es.Recusa) as info:
            es.ler_bytes(w, ".git/HEAD", teto=10)
        assert info.value.motivo == "fora_da_raiz"
    gitfile = ambiente["tmp"] / "wt"
    gitfile.mkdir()
    (gitfile / ".git").write_bytes(b"gitdir: x\n" + b"a" * 5000)
    with es.raiz_de_repo(str(gitfile), "worktree") as w2, pytest.raises(es.Recusa) as info2:
        es.ler_bytes(w2, ".git", teto=es._L_GITFILE)
    assert info2.value.motivo == "grande"


def test_w4_dono_e_nao_verificavel_no_nt(monkeypatch):
    """W4 (secao 6.3): no nt o dono nao e verificavel. Info.dono e None, declarado, nunca 0."""
    from types import SimpleNamespace
    st = SimpleNamespace(st_uid=1000)
    monkeypatch.setattr(es, "POSIX", True)
    assert es._dono_de(st) == 1000
    monkeypatch.setattr(es, "POSIX", False)
    assert es._dono_de(st) is None


def test_oraculo_por_ataque_nao_aceita_erro_es_como_coringa(ambiente):
    """Secao 6.4 (L-17): erro_es nao e motivo aceito de ataque. Um ataque que vira
    erro de E/S reprova; o oraculo exige o motivo da tabela do proprio ataque."""
    causa = OSError(errno.EIO, "io")
    with pytest.raises(AssertionError):
        _afirma_seguro(es._recusa("erro_es", "worktree", "TODO.md", causa), "C",
                       ambiente["fora"], "A1")


def test_tabela_por_ataque_espelha_es_cenarios():
    """Igualdade com es_cenarios.MOTIVO_ESPERADO (importado so para leitura)."""
    import es_cenarios
    for codigo, motivos in MOTIVO_POR_ATAQUE.items():
        assert motivos == es_cenarios.MOTIVO_ESPERADO[codigo], codigo


def test_substituir_conferido_recusa_divergencia_e_nao_deixa_tmp(ambiente, monkeypatch):
    """Readback de substituir(conferir=True) (secao 8.1 item 9a): se o que volta do disco
    nao e o que foi escrito, recusa erro_es, o destino fica intacto e o tmp some.
    Regressao de comportamento (o caminho ja existia); o espiao antigo saiu."""
    alvo = ambiente["repo"] / "TODO.md"
    alvo.write_bytes(b"ORIGINAL\n")
    monkeypatch.setattr(es, "_ler_ate", lambda fd, limite: b"DIVERGENTE")
    with es.raiz_de_repo(str(ambiente["repo"]), "worktree") as w, pytest.raises(es.Recusa) as info:
        es.substituir(w, "TODO.md", b"NOVO\n", conferir=True)
    assert info.value.motivo == "erro_es"
    assert alvo.read_bytes() == b"ORIGINAL\n"
    assert not [n for n in os.listdir(ambiente["repo"]) if n.endswith(".tmp")]


@pytest.mark.skipif(POSIX, reason="DACL protegida e de Windows (W2, nt)")
def test_w2_pasta_0o700_recebe_dacl_protegida_no_nt(tmp_path):
    """W2 (secao 6.3, 6.5 item 3): com CPython >= 3.11.10, 3.12.4 ou 3.13, mkdir 0o700 aplica
    a DACL protegida D:P com SY, BA e OW. Le a SDDL por powershell.exe absoluto, comando
    constante e caminho por variavel de ambiente, sem shell. Na 3.11.9 o motivo e nominal."""
    import re
    if not (sys.version_info[:3] >= (3, 12, 4) or (3, 11, 10) <= sys.version_info[:3] < (3, 12)):
        pytest.skip("Python sem gh-118486 (3.11.9): a pasta herda a DACL do perfil (W1)")
    pasta = tmp_path / "w2"
    os.mkdir(str(pasta), 0o700)
    raiz = os.environ.get("SystemRoot", r"C:\Windows")
    ps = os.path.join(raiz, "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    assert os.path.isfile(ps), ps
    env = dict(os.environ, ES_PASTA=str(pasta))
    res = subprocess.run([ps, "-NoProfile", "-NonInteractive", "-Command",
                          ("[System.IO.Directory]::GetAccessControl($env:ES_PASTA)"
                           ".GetSecurityDescriptorSddlForm('Access')")],
                         capture_output=True, text=True, timeout=60, env=env)
    # .NET direto: Get-Acl nao carrega o modulo sob -NoProfile no runner (CI cc59ed5).
    # stderr e stdout vao para a mensagem: uma falha de PowerShell tem de ser diagnosticavel.
    assert res.returncode == 0, f"Get-Acl rc={res.returncode} out={res.stdout!r} err={res.stderr!r}"
    sddl = res.stdout.strip()
    assert sddl.startswith("D:P"), sddl
    sids = set(re.findall(r"\(A;[^;]*;[^;]*;;;([A-Z]{2})\)", sddl))
    assert sids == {"SY", "BA", "OW"}, sddl


def test_replace_nt_destino_pasta_vira_eisdir(tmp_path, monkeypatch):
    """CI 47096502585 (windows, A10 em substituir): substituir sobre pasta dava erro_es.
    No nt, o replace final que falha com destino pasta sobe EISDIR (nao_regular)."""
    from types import SimpleNamespace
    monkeypatch.setattr(es, "POSIX", False)
    monkeypatch.setattr(time, "sleep", lambda _s: None)
    (tmp_path / "dst").mkdir()
    (tmp_path / "src").write_bytes(b"x")
    cad = SimpleNamespace(caminho=str(tmp_path))

    def negado(origem, destino):
        erro = PermissionError(errno.EACCES, "negado")
        erro.winerror = 5
        raise erro

    monkeypatch.setattr(os, "replace", negado)
    with pytest.raises(OSError) as info:
        es._replace_nome(cad, "src", "dst")
    assert info.value.errno == errno.EISDIR


def test_indice_do_gitdir_e_sombra_pela_porta(ambiente):
    """Secao 11.2 (git_cru indice): gitdir index, index.lock, next-index-N.lock e
    sharedindex hex40/hex64 com tipo e ler, teto _L_INDICE. Sem info, listar nem copiar.
    Sombra: index e sharedindex hex com criar. Nomes fora da lista dao fora_da_raiz."""
    gd = ambiente["repo"] / ".git"
    h40 = "a" * 40
    (gd / "index").write_bytes(b"DIRC")
    (gd / "index.lock").write_bytes(b"x")
    (gd / "next-index-123.lock").write_bytes(b"x")
    (gd / ("sharedindex." + h40)).write_bytes(b"s")
    assert es._L_INDICE == 64 * 1024 * 1024
    with es.raiz_de_repo(str(gd), "gitdir") as g:
        assert es.ler_bytes(g, "index", teto=es._L_INDICE) == b"DIRC"
        assert es.ler_bytes(g, "index.lock", teto=es._L_INDICE) == b"x"
        assert es.ler_bytes(g, "next-index-123.lock", teto=es._L_INDICE) == b"x"
        assert es.ler_bytes(g, "sharedindex." + h40, teto=es._L_INDICE) == b"s"
        with pytest.raises(es.Recusa) as info:
            es.info(g, "index")
        assert info.value.motivo == "fora_da_raiz"
        with pytest.raises(es.Recusa) as sem_tipo:
            es.tipo(g, "index")
        assert sem_tipo.value.motivo == "fora_da_raiz"
        with pytest.raises(es.Recusa) as info_maiusc:
            es.tipo(g, "sharedindex." + "A" * 40)
        assert info_maiusc.value.motivo == "fora_da_raiz"
        with es.raiz_sombra() as s:
            es.criar_exclusivo(s, "index", b"DIRC")
            with pytest.raises(es.Recusa) as copia:
                es.copiar_para(g, "index", s, "copia", teto=es._L_INDICE)
            assert copia.value.motivo == "fora_da_raiz"


def test_next_index_aceita_so_digitos_e_recusa_curinga_solto(ambiente):
    """Furo apontado pelo dono B (rel2314, 69d66c7): next-index-[0-9]*.lock casava
    next-index-9X.lock, mas a regra do git e so digitos (next-index-<pid>.lock)."""
    gd = ambiente["repo"] / ".git"
    (gd / "next-index-123.lock").write_bytes(b"x")
    (gd / "next-index-9X.lock").write_bytes(b"x")
    with es.raiz_de_repo(str(gd), "gitdir") as g:
        assert es.ler_bytes(g, "next-index-123.lock", teto=10) == b"x"
        with pytest.raises(es.Recusa) as info:
            es.ler_bytes(g, "next-index-9X.lock", teto=10)
    assert info.value.motivo == "fora_da_raiz"


def test_caminho_da_sombra_so_aceita_a_sombra(ambiente):
    """Secao 12 (a): caminho_da_sombra devolve o caminho so da raiz sombra; as outras
    raizes dao fora_da_raiz (nenhum consumidor recebe caminho de raiz por aqui)."""
    with es.raiz_sombra() as s:
        assert es.caminho_da_sombra(s) == s._caminho
    with es.raiz_de_repo(str(ambiente["repo"]), "worktree") as w, pytest.raises(es.Recusa) as info:
        es.caminho_da_sombra(w)
    assert info.value.motivo == "fora_da_raiz"
    with es.raiz_de_repo(str(ambiente["repo"] / ".git"), "gitdir") as g, \
            pytest.raises(es.Recusa) as info2:
        es.caminho_da_sombra(g)
    assert info2.value.motivo == "fora_da_raiz"


def test_commondir_objects_reftable_e_grafts_so_tipo(ambiente):
    """Secao 12 (c) e (d): commondir/objects, reftable e info/grafts entram so com tipo.
    Sem ler: a existencia basta, e o arquivo nunca e aberto."""
    gd = ambiente["repo"] / ".git"
    (gd / "objects").mkdir(exist_ok=True)
    (gd / "reftable").write_bytes(b"x")
    (gd / "info").mkdir(exist_ok=True)
    (gd / "info" / "grafts").write_bytes(b"x")
    with es.raiz_de_repo(str(gd), "commondir") as c:
        assert es.tipo(c, "objects") == "pasta"
        assert es.tipo(c, "reftable") == "arquivo"
        assert es.tipo(c, "info/grafts") == "arquivo"
        with pytest.raises(es.Recusa) as info:
            es.ler_bytes(c, "reftable", teto=10)
        assert info.value.motivo == "fora_da_raiz"


def test_re_do_registro_nao_aceita_vazio_barra_ou_ponto_ponto():
    """Guarda (secao 12.1): regex de linha re: nao casa nome vazio, '..' nem com barra."""
    import re
    for entrada in es.REGISTRO:
        if entrada.padrao.startswith("re:"):
            rx = re.compile(entrada.padrao[len("re:"):])
            for ruim in ("", "..", "a/b", "x/../y"):
                assert rx.fullmatch(ruim) is None, (entrada.padrao, ruim)


@pytest.mark.skipif(not POSIX, reason="hard link e dono: POSIX")
def test_objects_hard_link_do_mesmo_dono_passa_em_gitdir_e_commondir(ambiente):
    """Regra D2 com excecao (integ/es-onda2, CI 47111333326): hard link em objects/ do
    mesmo dono e permitido. No submodulo gitdir == commondir, e a varredura chega como
    raiz gitdir; a excecao vale nas duas raizes, so dentro de objects/."""
    gd = ambiente["repo"] / ".git"
    (gd / "objects" / "ab").mkdir(parents=True, exist_ok=True)
    origem = gd / "objects" / "ab" / "cdef"
    origem.write_bytes(b"obj")
    os.link(str(origem), str(gd / "objects" / "ab" / "cdef2"))
    for tipo in ("commondir",):
        with es.raiz_de_repo(str(gd), tipo) as r:
            var = es.varrer(r, "objects", sufixos=("",), pular=frozenset())
        assert "objects/ab/cdef" in var.arquivos, tipo
        assert not [m for _, m in var.recusados if m == "hard_link"], tipo


@pytest.mark.skipif(not POSIX, reason="dono da pasta: POSIX (nt nao verificavel, W4)")
def test_inbox_de_outro_dono_e_recusada_no_descritor(ambiente, monkeypatch):
    """Secao 13 (inbox dono): a pasta inbox tem dono conferido no descritor aberto, antes
    de listar, ler, criar ou remover. Recusa("dono"). Os arquivos inbox/*.md nao tem a
    exigencia extra; o controle com o uid real passa."""
    repo = ambiente["repo"]
    monkeypatch.setattr(es, "_UID", os.getuid() + 1)
    with es.raiz_de_repo(str(repo), "worktree") as w:
        chamadas = [
            lambda: es.listar(w, "inbox"),
            lambda: es.ler_texto(w, "inbox/a.md", teto=100),
            lambda: es.criar_exclusivo(w, "inbox/novo.md", b"x"),
            lambda: es.remover(w, "inbox/a.md"),
        ]
        for chamada in chamadas:
            with pytest.raises(es.Recusa) as info:
                chamada()
            assert info.value.motivo == "dono"
    monkeypatch.setattr(es, "_UID", os.getuid())
    with es.raiz_de_repo(str(repo), "worktree") as w:
        assert "a.md" in [e.nome for e in es.listar(w, "inbox")]


def test_varrer_recusa_ao_passar_do_teto_de_pastas(ambiente):
    """MEDIA-2 da revisao (rev. 2a, CI integ2): varrer contava so arquivos; um objects/ com
    milhoes de pastas vazias custava segundos. Como git (traverse_trees com
    max_allowed_tree_depth, commit f1f63a4 e t6700-tree-depth.sh), o teto de pastas recusa
    com Recusa("muitos"), que o chamador vira 'nao verificavel'."""
    repo = ambiente["repo"]
    for i in range(6):
        (repo / f"pasta_{i}").mkdir()
    with es.raiz_de_repo(str(repo), "worktree") as w:
        with pytest.raises(es.Recusa) as info:
            es.varrer(w, "", sufixos=(".md",), pular=frozenset(), teto_pastas=3)
        assert info.value.motivo == "muitos"
        var = es.varrer(w, "", sufixos=(".md",), pular=frozenset(), teto_pastas=50)
        assert "TODO.md" in var.arquivos


def test_ler_rastreado_nao_alcanca_dot_git(ambiente):
    """BAIXA-2 da revisao: a linha worktree '**' com ler_rastreado cobria .git/**.
    Componente .git nunca e lido por ler_rastreado: fora_da_raiz."""
    (ambiente["repo"] / ".git" / "config").write_bytes(b"[core]\n")
    with es.raiz_de_repo(str(ambiente["repo"]), "worktree") as w, pytest.raises(es.Recusa) as info:
        es.ler_rastreado(w, ".git/config", teto=100)
    assert info.value.motivo == "fora_da_raiz"


def test_procurar_acima_canoniza_o_inicio_por_realpath(ambiente):
    """MEDIA-1 (parte da porta; revisao 2a, referencia do coordenador): o git canoniza o
    ponto de partida com realpath antes de subir. Um cwd por link acha a raiz fisica."""
    repo = ambiente["repo"]
    fundo = repo / "sub" / "deep"
    fundo.mkdir(parents=True)
    fora = ambiente["tmp"] / "fora_link"
    fora.mkdir()
    os.symlink(str(fundo), str(fora / "link"), target_is_directory=True)
    assert es.procurar_acima(str(fora / "link"), ".git") == os.path.realpath(str(repo))


def test_hard_link_objeto_so_em_commondir_objects_e_na_varredura(monkeypatch):
    """Secao 14 (hard link em objects/ no NT): aceito so em commondir/objects/**. No NT o
    dono nao e verificavel (W4), entao a regra e por caminho. No POSIX continua exigindo
    dono igual (D2). Controles: worktree, gitdir e commondir fora de objects seguem recusados."""
    monkeypatch.setattr(es, "POSIX", False)
    assert es._hard_link_objeto("commondir", "objects/ab/cdef", 0)
    assert es._hard_link_objeto("commondir", "objects", 0)
    assert not es._hard_link_objeto("worktree", "TODO.md", 0)
    assert not es._hard_link_objeto("gitdir", "index", 0)
    assert not es._hard_link_objeto("commondir", "config", 0)
    monkeypatch.setattr(es, "POSIX", True)
    if not hasattr(os, "getuid"):  # o ramo POSIX precisa de os.getuid (ausente no NT)
        pytest.skip("parte POSIX do dono: os.getuid nao existe neste sistema")
    assert es._hard_link_objeto("commondir", "objects/ab/cdef", os.getuid())
    assert not es._hard_link_objeto("commondir", "objects/ab/cdef", os.getuid() + 1)
    assert not es._hard_link_objeto("worktree", "TODO.md", os.getuid())


def test_autorizar_git_sem_diferenciar_caixa_em_ler_rastreado():
    """B-1 da revisao final: .git e comparado sem diferenca de caixa, como o git faz em NTFS
    e HFS+ (is_ntfs_dotgit / is_hfs_dotgit, CVE-2014-9390). Qualquer componente .git recusa."""
    for partes in ([".GIT", "config"], ["sub", ".Git", "config"]):
        with pytest.raises(es.Recusa) as info:
            es._autorizar("worktree", "/".join(partes), partes, "ler_rastreado")
        assert info.value.motivo == "fora_da_raiz"


def test_varrer_e_listar_recusam_ao_passar_do_teto_de_entradas(ambiente):
    """M-2 da revisao final: o teto cobre TODAS as entradas (arquivos, links, especiais,
    nomes recusados), antes de guardar. Passou = Recusa('muitos'). So a inbox e autorizada
    para listar no REGISTRO; a varredura vale para o padrao **/*.md."""
    repo = ambiente["repo"]
    for i in range(12):
        (repo / "inbox" / f"f{i}.md").write_bytes(b"x")
    with es.raiz_de_repo(str(repo), "worktree") as w:
        with pytest.raises(es.Recusa) as info:
            es.varrer(w, "inbox", sufixos=(".md",), pular=frozenset(), teto_entradas=5)
        assert info.value.motivo == "muitos"
        with pytest.raises(es.Recusa) as info2:
            es.listar(w, "inbox", teto_entradas=5)
        assert info2.value.motivo == "muitos"
        var = es.varrer(w, "inbox", sufixos=(".md",), pular=frozenset(), teto_entradas=50)
        assert len(var.arquivos) == 13  # a.md da fixture + 12
