"""Politica da guarda (decisoes do lider, contrato flag-v2 rev 4): elevacao, MCP fechado, gh repo delete.

Tabela MCP: nomes exatos de 5.3 do contrato, prefixo incluso, casamento por igualdade.
Cada classe de entrada tem teste: leitura GitHub, escrita GitHub, nome inventado, Firecrawl
gratuito e cobravel, PubMed gratuito e desconhecido. Nada aqui concede: a saida e deny ou nada.
"""
from __future__ import annotations

import autopilot_guarda as guarda
import pytest

GITHUB_LEITURA = ['actions_get', 'actions_list', 'get_code_scanning_alert', 'get_commit', 'get_dependabot_alert', 'get_discussion', 'get_discussion_comments', 'get_file_contents', 'get_gist', 'get_global_security_advisory', 'get_job_logs', 'get_label', 'get_latest_release', 'get_me', 'get_notification_details', 'get_release_by_tag', 'get_repository_tree', 'get_secret_scanning_alert', 'get_tag', 'get_team_members', 'get_teams', 'issue_read', 'list_branches', 'list_code_scanning_alerts', 'list_commits', 'list_dependabot_alerts', 'list_discussion_categories', 'list_discussions', 'list_gists', 'list_global_security_advisories', 'list_issue_types', 'list_issues', 'list_label', 'list_notifications', 'list_org_repository_security_advisories', 'list_pull_requests', 'list_releases', 'list_repository_collaborators', 'list_repository_security_advisories', 'list_secret_scanning_alerts', 'list_starred_repositories', 'list_tags', 'projects_get', 'projects_list', 'pull_request_read', 'search_code', 'search_commits', 'search_issues', 'search_orgs', 'search_pull_requests', 'search_repositories', 'search_users']
FIRECRAWL_LIVRE = ['alexandria_library_search', 'firecrawl_find_tools', 'firecrawl_gov_search']
PUBMED_LIVRE = ['convert_article_ids', 'find_related_articles', 'get_article_metadata', 'get_copyright_status', 'get_full_text_article', 'lookup_article_by_citation', 'search_articles']


@pytest.fixture
def ativa(monkeypatch):
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd: True)


def _bash(comando: str) -> dict:
    return {"tool_name": "Bash", "tool_input": {"command": comando}, "cwd": "/proj"}


def _negou(saida) -> bool:
    return isinstance(saida, dict) and saida["hookSpecificOutput"]["permissionDecision"] == "deny"


def _mcp(nome: str) -> dict:
    return {"tool_name": nome, "tool_input": {}, "cwd": "/p"}


def test_tabela_tem_os_nomes_do_contrato():
    tabela = dict(guarda.MCP_LIVRE_TABELA)
    assert len(tabela["mcp__github__"]) == 52
    assert len(tabela["mcp__claude_ai_Firecrawl__"]) == 3
    assert len(tabela["mcp__claude_ai_PubMed__"]) == 7
    assert tabela["mcp__github__"] == frozenset(GITHUB_LEITURA)
    assert tabela["mcp__claude_ai_Firecrawl__"] == frozenset(FIRECRAWL_LIVRE)
    assert tabela["mcp__claude_ai_PubMed__"] == frozenset(PUBMED_LIVRE)


@pytest.mark.parametrize("nome", ["mcp__github__get_me", "mcp__github__list_issues",
                                  "mcp__github__search_code", "mcp__github__issue_read",
                                  "mcp__github__projects_list", "mcp__github__actions_list"])
def test_classe_github_leitura_exata_passa(ativa, nome):
    assert guarda.decide(_mcp(nome), config_dir="/c") is None


@pytest.mark.parametrize("nome", ["mcp__claude_ai_Firecrawl__alexandria_library_search",
                                  "mcp__claude_ai_Firecrawl__firecrawl_find_tools",
                                  "mcp__claude_ai_Firecrawl__firecrawl_gov_search"])
def test_classe_firecrawl_gratuito_exato_passa(ativa, nome):
    assert guarda.decide(_mcp(nome), config_dir="/c") is None


@pytest.mark.parametrize("nome", ["mcp__claude_ai_PubMed__search_articles",
                                  "mcp__claude_ai_PubMed__get_article_metadata",
                                  "mcp__claude_ai_PubMed__get_full_text_article"])
def test_classe_pubmed_gratuito_exato_passa(ativa, nome):
    assert guarda.decide(_mcp(nome), config_dir="/c") is None


@pytest.mark.parametrize("nome", [
    "mcp__github__create_issue",          # escrita GitHub
    "mcp__github__merge_pull_request",    # escrita GitHub
    "mcp__github__issue_write",           # escrita GitHub com nome proprio
    "mcp__github__actions_run_trigger",   # dispara workflow (escrita)
    "mcp__github__get_secret_x",          # inventado, prefixo de leitura, fora da tabela
    "mcp__github__search_code_write",     # sufixo colado a nome da tabela
    "mcp__claude_ai_Firecrawl__firecrawl_scrape",      # cobravel
    "mcp__claude_ai_Firecrawl__firecrawl_search",      # cobravel
    "mcp__claude_ai_Firecrawl__firecrawl_agent",       # cobravel
    "mcp__claude_ai_PubMed__get_secret",  # inventado em servidor livre
    "mcp__desconhecido__qualquer",        # servidor fora da tabela
    "mcp__plugin_hostinger_hostinger__hosting_websites_create",
])
def test_escrita_cobravel_inventada_ou_desconhecida_e_negada(ativa, nome):
    assert _negou(guarda.decide(_mcp(nome), config_dir="/c")), nome


def test_nome_da_tabela_em_outro_servidor_nao_passa(ativa):
    # get_me existe na tabela, mas so sob mcp__github__; outro servidor com o mesmo nome e negado.
    assert _negou(guarda.decide(_mcp("mcp__outro__get_me"), config_dir="/c"))
    assert guarda._mcp_livre("mcp__github__get_me") is True
    assert guarda._mcp_livre("mcp__outro__get_me") is False


def test_mcp_sem_bandeira_nao_e_negado_pela_politica(monkeypatch):
    monkeypatch.setattr(guarda, "_bandeira_ativa", lambda cwd: False)
    assert guarda.decide(_mcp("mcp__github__create_issue"), config_dir="/c") is None


@pytest.mark.parametrize("comando", ["su -", "su root -c ls", "doas ls", "pkexec ls", "run0 ls",
                                     "env X=1 doas ls", "nice -n 3 pkexec ls", "sudo -u x ls",
                                     "timeout 5 doas ls", "time su"])
def test_elevacao_com_bandeira_ativa_e_negada(ativa, comando):
    assert _negou(guarda.decide(_bash(comando), config_dir="/cfg")), comando


def test_gh_repo_delete_nao_e_perigoso_da_lista(ativa):
    # Decisao do lider: e data-delete (classe do yolo), nao a lista perigosa da guarda.
    assert guarda.decide(_bash("gh repo delete dono/repo --yes"), config_dir="/cfg") is None
