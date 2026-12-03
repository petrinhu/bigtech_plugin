"""tests/test_concurrent_inbox.py -- TAB-CONC-002 inbox/ concorrente."""
from __future__ import annotations

import os

import concurrent_inbox as CI
import pytest

from tab_helpers import SYMLINK_OK


def test_write_discovery_path_shape(tmp_path):
    repo = _repo_git(tmp_path)
    body = (
        "DISCOVERED_WORK\n"
        "source_item: A\n"
        "description: Hatch latch found in review\n"
        "evidence: x.py:1\n"
        "known_dependencies: unknown\n"
        "blast_radius: local\n"
    )
    path = CI.write_discovery(
        str(repo),
        session_id="sess/1",
        slug="hatch latch!",
        body_md=body,
        timestamp="20260816-120000",
    )
    assert path.endswith(".md")
    name = os.path.basename(path)
    assert name.startswith("20260816-120000-")
    assert "sess-1" in name or "sess_1" in name or "sess" in name
    assert "hatch" in name
    assert "!" not in name
    assert os.path.isfile(path)
    text = open(path, encoding="utf-8").read()
    assert "Hatch latch" in text
    assert text.endswith("\n")


def test_sanitize_slug_reserved_and_empty():
    assert CI.sanitize_slug("CON") == "CON_"
    assert CI.sanitize_slug("  ") == "item"
    assert CI.sanitize_slug("a/b:c") == "a-b-c"


def test_list_pending_and_count(tmp_path):
    repo = _repo_git(tmp_path)
    assert CI.list_pending(str(repo)) == []
    assert CI.count_pending(str(repo)) == 0
    CI.write_discovery(str(repo), "s1", "one", "a\n", timestamp="20260101-010101")
    CI.write_discovery(str(repo), "s2", "two", "b\n", timestamp="20260101-010102")
    # lixo
    (repo / "inbox" / "note.txt").write_text("x", encoding="utf-8")
    (repo / "inbox" / ".hidden.md").write_text("x", encoding="utf-8")
    pending = CI.list_pending(str(repo))
    assert len(pending) == 2
    assert CI.count_pending(str(repo)) == 2
    assert all(p.endswith(".md") for p in pending)
    assert pending == sorted(pending)


def test_write_collision_suffix(tmp_path):
    repo = _repo_git(tmp_path)
    p1 = CI.write_discovery(
        str(repo), "s", "slug", "one\n", timestamp="20260101-000000"
    )
    p2 = CI.write_discovery(
        str(repo), "s", "slug", "two\n", timestamp="20260101-000000"
    )
    assert p1 != p2
    assert os.path.isfile(p1) and os.path.isfile(p2)


def test_read_discovery_with_discovered_work(tmp_path):
    repo = _repo_git(tmp_path)
    body = (
        "DISCOVERED_WORK\n"
        "source_item: #01\n"
        "description: Wire concurrent inbox\n"
        "evidence: plan:1\n"
        "known_dependencies: unknown\n"
        "blast_radius: component\n"
    )
    path = CI.write_discovery(
        str(repo), "main", "wire", body, timestamp="20260816-180000"
    )
    info = CI.read_discovery(path)
    assert info["path"] == os.path.abspath(path)
    assert len(info["discovered"]) == 1
    assert "Wire concurrent" in info["discovered"][0]["description"]
    assert info["discovered"][0]["blast_radius"] == "component"


def test_read_discovery_frontmatter(tmp_path):
    repo = _repo_git(tmp_path)
    body = (
        "---\n"
        "session: abc\n"
        "source: agent\n"
        "---\n"
        "DISCOVERED_WORK\n"
        "description: With frontmatter\n"
        "blast_radius: unknown\n"
    )
    path = CI.write_discovery(
        str(repo), "abc", "fm", body, timestamp="20260816-190000"
    )
    info = CI.read_discovery(path)
    assert info["frontmatter"].get("session") == "abc"
    assert len(info["discovered"]) == 1


# ---------------------------------------------------------------------------
# SEC-ES1: inbox/*.md que e link nao e lido nem listado (achado de leitura fora)
# ---------------------------------------------------------------------------

def _repo_git(tmp_path):
    from tab_helpers import git_init_isolado

    repo = tmp_path / "repo"
    repo.mkdir()
    git_init_isolado(repo)
    return repo


@pytest.mark.skipif(not SYMLINK_OK, reason="symlink exige privilegio no Windows")
def test_inbox_link_nao_e_lido_de_fora(tmp_path):
    """inbox/x.md -> arquivo de fora: read_discovery recusa e nao devolve o conteudo."""
    import es_confinada as es

    repo = _repo_git(tmp_path)
    fora = tmp_path / "fora.md"
    fora.write_text("CANARIO-ES1-inbox-7f3c9a\n", encoding="utf-8")
    inbox = repo / "inbox"
    inbox.mkdir()
    alvo = inbox / "20260101-000000-s-x.md"
    os.symlink(str(fora), str(alvo))

    with pytest.raises(es.Recusa):
        CI.read_discovery(str(alvo))


@pytest.mark.skipif(not SYMLINK_OK, reason="symlink exige privilegio no Windows")
def test_inbox_link_fica_fora_da_fila_de_pendentes(tmp_path):
    """Link em inbox/ nao entra em list_pending (os.path.isfile segue link: achado)."""
    repo = _repo_git(tmp_path)
    fora = tmp_path / "fora.md"
    fora.write_text("x\n", encoding="utf-8")
    inbox = repo / "inbox"
    inbox.mkdir()
    os.symlink(str(fora), str(inbox / "20260101-000000-s-x.md"))

    assert CI.list_pending(str(repo)) == []


@pytest.mark.skipif(not SYMLINK_OK, reason="symlink exige privilegio no Windows")
def test_inbox_pasta_link_recusada_vira_erro_de_contagem_e_nao_base_exception(tmp_path):
    """SEC-ES1: `inbox/` que e link. A contagem usada pelo hook (session_signals, `except
    Exception`) precisa ver ConcurrentInboxError; um es.Recusa (BaseException) derrubaria
    o hook. Sem o link, a contagem funciona."""
    import es_confinada as es

    repo = _repo_git(tmp_path)
    fora = tmp_path / "fora_inbox"
    fora.mkdir()
    (fora / "x.md").write_text("pendencia\n", encoding="utf-8")
    os.symlink(str(fora), str(repo / "inbox"))
    with pytest.raises(CI.ConcurrentInboxError) as info:
        CI.count_pending(str(repo))
    assert not isinstance(info.value, es.Recusa)
