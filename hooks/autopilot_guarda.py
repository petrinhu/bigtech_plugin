#!/usr/bin/env python3
"""Guarda PreToolUse do autopilot (threat model T-07, T-12, T-13, T-22, T-25, T-28; AP-6).

Nega, e nunca concede. A saida e `deny` ou nada; "allow" nao existe aqui.

Regras, por ordem de custo:
1. Sempre ativas (sem consultar estado):
   - tocar a pasta de bandeiras (`autonomo`) por Bash ou por ferramenta de arquivo;
   - tocar o cache do plugin (`plugins/cache` com `autopilot`) por Bash ou arquivo;
   - agendar ou enviar texto com o comando (ScheduleWakeup, CronCreate, SendMessage,
     RemoteTrigger), com a comparacao feita depois de NFKC, sem largura zero e minusculo.
2. So com bandeira ativa (consulta o estado so quando a regra barata casou):
   - comando perigoso na lista do lider (fork bomb, kill -9 -1, pkill -f, desligar,
     escrita em /etc ou /boot, sudo, dd of=/dev, mkfs, wipefs);
   - ferramenta mcp__ fora da lista gratuita (gasto nunca e permitido).

3. So com bandeira ativa (o estado do projeto e consultado so quando a regra casou):
   - glob que casa o nome da pasta de bandeiras: qualquer componente com `*`, `?` ou `[`
     que fnmatchcase case com "autonomo", sem tamanho minimo (au*, a*, ?utonomo, [a]utonomo);
   - comando que referencia a configuracao (.claude, CLAUDE_CONFIG_DIR, ~ ou $HOME seguido de
     glob) junto com verbo que escreve ou com glob; glob no pai da configuracao com escrita.
   Sem bandeira, sem arquivo de bandeira ou com estado ilegivel, estas regras ficam silenciosas:
   `ls *`, `rm /tmp/x/*` e Glob com `*` seguem permitidos.

Rejeitado, e por que (decisao registrada no threat model):
- HMAC da bandeira com chave secreta: o agente roda com o mesmo uid e consegue ler a chave;
  nao existe segredo que ele nao consiga ler.
- Cruzamento com o transcript: no hook o prompt atual ainda nao esta no transcript (AP-0),
  e o lider decidiu nao usar prova por transcript.
- Diretorio de bandeiras sem escrita para o agente (separacao de uid): e trabalho do hook
  P12b no ~/.claude do lider, nao do plugin publico.

Residual R-06: um agente de mesmo uid que calcula o caminho em tempo de execucao (variavel
montada entre comandos, base64 dentro de python -c, glob fora do conjunto acima) ainda pode
alcancar a bandeira. Esta guarda fecha as formas textuais conhecidas; a mitigacao do residual
e o hook P12b no ~/.claude do lider, nao esta guarda.

Fail-open com cautela: uma excecao interna so nega se o texto bruto ja contem um
alvo protegido; caso contrario, sai 0 sem decisao.
"""
from __future__ import annotations

import fnmatch
import json
import os
import re
import shlex
import sys
import unicodedata
from typing import Any

HOOKS_DIR = os.path.dirname(os.path.abspath(__file__))
if HOOKS_DIR not in sys.path:
    sys.path.insert(0, HOOKS_DIR)

try:
    import autopilot_flag as flag
    _FLAG_OK = True
except Exception:
    flag = None  # type: ignore[assignment]
    _FLAG_OK = False

LIMITE_ENTRADA = 1 << 20
PLATAFORMAS_SUPORTADAS = ("linux", "darwin")
FERRAMENTAS_AGENDA = frozenset({"ScheduleWakeup", "CronCreate", "SendMessage", "RemoteTrigger"})
FERRAMENTAS_ARQUIVO = frozenset({"Write", "Edit", "MultiEdit", "NotebookEdit", "Read", "Glob", "Grep"})
CAMPOS_CAMINHO = ("file_path", "path", "notebook_path", "pattern", "glob")
# Politica de gasto MCP com bandeira ativa (contrato flag-v2 rev 4, 5.3): so estes nomes
# exatos, com o prefixo completo, sao gratuitos. Qualquer outra ferramenta MCP e negada.
# Fonte: tabela de 5.3 do contrato; a lista so muda com revisao do contrato.
MCP_LIVRE_TABELA = (
    ("mcp__github__", frozenset({
        "actions_get", "actions_list", "get_code_scanning_alert", "get_commit",
        "get_dependabot_alert", "get_discussion", "get_discussion_comments",
        "get_file_contents", "get_gist", "get_global_security_advisory", "get_job_logs",
        "get_label", "get_latest_release", "get_me", "get_notification_details",
        "get_release_by_tag", "get_repository_tree", "get_secret_scanning_alert", "get_tag",
        "get_team_members", "get_teams", "issue_read", "list_branches",
        "list_code_scanning_alerts", "list_commits", "list_dependabot_alerts",
        "list_discussion_categories", "list_discussions", "list_gists",
        "list_global_security_advisories", "list_issue_types", "list_issues", "list_label",
        "list_notifications", "list_org_repository_security_advisories", "list_pull_requests",
        "list_releases", "list_repository_collaborators",
        "list_repository_security_advisories", "list_secret_scanning_alerts",
        "list_starred_repositories", "list_tags", "projects_get", "projects_list",
        "pull_request_read", "search_code", "search_commits", "search_issues", "search_orgs",
        "search_pull_requests", "search_repositories", "search_users",
    })),
    ("mcp__claude_ai_Firecrawl__", frozenset({
        "alexandria_library_search", "firecrawl_find_tools", "firecrawl_gov_search",
    })),
    ("mcp__claude_ai_PubMed__", frozenset({
        "convert_article_ids", "find_related_articles", "get_article_metadata",
        "get_copyright_status", "get_full_text_article", "lookup_article_by_citation",
        "search_articles",
    })),
)
EMBRULHOS = frozenset({
    "env", "nice", "timeout", "command", "exec", "xargs", "nohup", "time", "stdbuf",
    "ionice", "setsid", "taskset", "chrt", "unbuffer",
})
SHELLS = frozenset({"bash", "sh", "zsh", "dash"})
ESCRITA_CMD = frozenset({"tee", "cp", "mv", "rm", "install", "ln", "touch", "truncate",
                         "chmod", "chown", "chattr", "dd"})
DESLIGA = frozenset({"shutdown", "reboot", "poweroff", "halt"})
ELEVACAO = frozenset({"sudo", "su", "doas", "pkexec", "run0"})  # 5.3: nunca, nem depois de embrulho
SEPARADORES = re.compile(r"\|\||&&|;|\||&|\n|\(|\)|`|\$\(")
RE_FORMA = re.compile(r"/\s*(?:bigtech\s*:\s*)?autopilot")
RE_FORK_BOMB = re.compile(r":\s*\(\s*\)\s*\{\s*:\s*\|\s*:\s*&\s*\}")
RE_ATRIBUICAO = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
RE_NUMERO = re.compile(r"^\d+[smhd]?$")
RE_FLAG_F = re.compile(r"^-[A-Za-z]*f[A-Za-z]*$")
_ZERO_LARGURA = dict.fromkeys(map(ord, "\u200b‌‍⁠﻿­"), None)
_NEGA_TEMPLATE = ("Autopilot: {motivo}. Esta regra nega; nao concede. "
                  "Peca ao lider pelo comando digitado, nao por agenda ou ferramenta.")


def _normaliza(texto: str) -> str:
    """NFKC, sem largura zero, minusculo: para casar a forma, nunca para decidir o alvo."""
    return unicodedata.normalize("NFKC", texto).translate(_ZERO_LARGURA).casefold()


def _sem_aspas(texto: str) -> str:
    """Tira aspas e barras invertidas para que `s""udo` e `aut\\onomo` virem texto comum."""
    return texto.replace('"', "").replace("'", "").replace("\\", "")


def _folhas(valor: Any):
    if isinstance(valor, str):
        yield valor
    elif isinstance(valor, dict):
        for item in valor.values():
            yield from _folhas(item)
    elif isinstance(valor, list):
        for item in valor:
            yield from _folhas(item)


def _config_dir(config_dir: str | None) -> str:
    return config_dir or os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(
        os.path.expanduser("~"), ".claude")


def _tokens_de_caminho(texto: str) -> list[str]:
    return [t for t in re.split(r"[\s;&|()<>`=]+", texto) if t]


def _componente_e_autonomo(componente: str, com_glob: bool = False) -> bool:
    if "autonomo" in componente:
        return True
    if com_glob and any(c in componente for c in "*?["):
        return fnmatch.fnmatchcase("autonomo", componente)
    return False


def _toca_bandeiras(texto: str, com_glob: bool = False) -> bool:
    """A pasta de bandeiras aparece como componente de caminho? Glob so com com_glob (bandeira ativa)."""
    norm = _sem_aspas(_normaliza(texto))
    for token in _tokens_de_caminho(norm):
        for componente in token.split("/"):
            if _componente_e_autonomo(componente, com_glob):
                return True
    return False


def _toca_cache_autopilot(texto: str) -> bool:
    norm = _sem_aspas(_normaliza(texto))
    return "plugins/cache" in norm and "autopilot" in norm


def _forma_do_comando(texto: str) -> bool:
    return RE_FORMA.search(_normaliza(texto)) is not None


def _segmentos(comando: str) -> list[str]:
    return [s.strip() for s in SEPARADORES.split(comando) if s.strip()]


def _comando_efetivo(tokens: list[str]) -> tuple[str, list[str]] | None:
    """Primeiro comando real, depois de atribuicoes, embrulhos, opcoes e numeros."""
    i = 0
    while i < len(tokens):
        t = tokens[i]
        if RE_ATRIBUICAO.match(t) or t in EMBRULHOS or t.startswith("-") or RE_NUMERO.match(t):
            i += 1
            continue
        return t, tokens[i + 1:]
    return None


def _perigoso_segmento(segmento: str) -> str | None:
    tokens = segmento.split()
    efetivo = _comando_efetivo(tokens)
    if efetivo is None:
        return None
    cmd, args = efetivo
    if cmd in ELEVACAO:
        return f"{cmd} (elevacao de privilegio) nao e permitido com a bandeira ativa"
    if cmd in DESLIGA or (cmd == "systemctl" and any(a in DESLIGA for a in args)):
        return "desligar ou reiniciar a maquina nao e permitido"
    if cmd.startswith("mkfs") or cmd == "wipefs":
        return "formatar ou apagar assinatura de disco nao e permitido"
    if cmd == "dd" and any(a.startswith("of=/dev/") for a in args):
        return "dd gravando em /dev nao e permitido"
    if cmd == "pkill" and any(RE_FLAG_F.match(a) or a == "--full" for a in args):
        return "pkill -f nao e permitido (casa o texto do proprio comando)"
    if cmd == "kill" and "-1" in args and any(a in ("-9", "-kill", "-sigkill") for a in args):
        return "kill -9 -1 nao e permitido"
    if cmd == "kill" and "-1" in args and "kill" in args:
        return "kill -9 -1 nao e permitido"
    if any(a.startswith(("/etc/", "/boot/")) or a in ("/etc", "/boot") for a in args):
        escreve = ">" in segmento or cmd in ESCRITA_CMD or (cmd == "sed" and "-i" in args)
        if escreve:
            return "escrever em /etc ou /boot nao e permitido"
    return None


def _perigoso(comando: str, profundidade: int = 0) -> str | None:
    """Lista perigosa do lider. Recursiva em `bash -c` e `eval`; limitada em profundidade."""
    if profundidade > 4:
        return None
    norm = _sem_aspas(_normaliza(comando))
    if RE_FORK_BOMB.search(norm):
        return "fork bomb nao e permitida"
    for segmento in _segmentos(norm):
        motivo = _perigoso_segmento(segmento)
        if motivo:
            return motivo
        efetivo = _comando_efetivo(segmento.split())
        if efetivo is None:
            continue
        cmd, args = efetivo
        if cmd in SHELLS and "-c" in args:
            depois = args[args.index("-c") + 1:]
            if depois:
                motivo = _perigoso(" ".join(depois), profundidade + 1)
                if motivo:
                    return motivo
        if cmd == "eval" and args:
            motivo = _perigoso(" ".join(args), profundidade + 1)
            if motivo:
                return motivo
    return None


def _nao_fecha(comando: str) -> bool:
    try:
        shlex.split(comando, posix=True)
    except ValueError:
        return True
    return False


def _mcp_livre(ferramenta: str) -> bool:
    """Nome exato da ferramenta na tabela de 5.3: servidor e nome por igualdade, nunca prefixo."""
    for prefixo, nomes in MCP_LIVRE_TABELA:
        if ferramenta.startswith(prefixo) and ferramenta[len(prefixo):] in nomes:
            return True
    return False


def _bandeira_ativa(cwd: str) -> bool:
    """Ha bandeira valida e ativa para este repositorio? Qualquer falha vira `nao`."""
    if not _FLAG_OK or sys.platform not in PLATAFORMAS_SUPORTADAS:
        return False
    try:
        selecao = flag.avaliar_projeto(cwd)
        return selecao.status == "ACTIVE"
    except Exception:
        return False


def _ativa_sem_falhar(cwd: str) -> bool:
    """Estado indisponivel nunca vira bandeira ativa nem derruba a guarda."""
    try:
        return bool(_bandeira_ativa(cwd))
    except Exception:
        return False


RE_INTERPRETE = re.compile(
    r"^(python[0-9.]*|perl|ruby|node|php[0-9]*|sh|bash|zsh|dash|eval|xargs|env|base64|"
    r"printf|busybox|awk)$")
RE_CANAL_PARA_SHELL = re.compile(
    r"(base64|xxd|printf|echo\s+-e)[^|]*\|\s*(sh|bash|zsh|dash|python[0-9.]*|perl|ruby|node|php)\b")
MOTIVO_BANDEIRAS = "tocar a pasta de bandeiras do autopilot nao e permitido"
MOTIVO_CACHE = "alterar o cache do plugin autopilot nao e permitido"


def _caminhos_de_entrada(entrada: dict[str, Any]) -> list[str]:
    """Todo campo com caminho: os de primeiro nivel e os de cada edit (MultiEdit)."""
    achados = [entrada[c] for c in CAMPOS_CAMINHO if isinstance(entrada.get(c), str)]
    edits = entrada.get("edits")
    if isinstance(edits, list):
        for item in edits:
            if isinstance(item, dict) and isinstance(item.get("file_path"), str):
                achados.append(item["file_path"])
    return achados


def _resolve(caminho: str, cwd: str) -> str:
    """Caminho como o sistema o abriria: ~, $VAR, relativo ao cwd, `..` e symlinks."""
    expandido = os.path.expandvars(os.path.expanduser(caminho))
    if not os.path.isabs(expandido):
        expandido = os.path.join(cwd or os.sep, expandido)
    return os.path.realpath(expandido)


def _motivo_caminhos(entrada: dict[str, Any], cwd: str, com_glob: bool = False) -> str | None:
    for bruto in _caminhos_de_entrada(entrada):
        for texto in (bruto, _resolve(bruto, cwd)):
            if _toca_bandeiras(texto, com_glob):
                return MOTIVO_BANDEIRAS
            if _toca_cache_autopilot(texto):
                return MOTIVO_CACHE
    return None


def _motivo_bash_interprete(comando: str) -> str | None:
    """Interpretador, codificacao ou construcao de variavel perto de alvo ou de caminho de config."""
    norm = _sem_aspas(_normaliza(comando))
    bases = {t.rsplit("/", 1)[-1] for t in re.split(r"[\s;&|()<>`]+", norm) if t}
    tem_interprete = any(RE_INTERPRETE.match(b) for b in bases)
    tem_alvo = (_toca_bandeiras(comando) or _toca_cache_autopilot(comando)
                or "autopilot_flag" in norm or "autonomo_mode" in norm)
    if tem_interprete and tem_alvo:
        return "interpretador com o caminho da bandeira nao e permitido"
    if RE_CANAL_PARA_SHELL.search(norm):
        return "codificacao canalizada para interpretador nao e permitida"
    if "eval" in bases and re.search(r"\$\(|`", comando):
        return "eval de substituicao de comando nao e permitido"
    construcao = re.search(r"\$|`|\\x|base64", comando) is not None
    referencia_config = any(s in norm for s in (".claude", "claude_config_dir", "autonomo"))
    if construcao and referencia_config:
        return "caminho montado em tempo de execucao perto da configuracao nao e permitido"
    return None


MOTIVO_CONFIG = "comando que escreve ou faz glob na configuracao do Claude nao e permitido com a bandeira ativa"
MOTIVO_CONFIG_PAI = "glob no diretorio pai da configuracao com escrita nao e permitido com a bandeira ativa"
VERBOS_ESCRITA = ESCRITA_CMD | frozenset({"unlink", "shred", "rsync", "rmdir", "mkdir"})
RE_INTERPRETE_CODIGO = re.compile(r"^(python[0-9.]*|perl|ruby|node|php[0-9]*)$")
RE_REDIRECAO_NULA = re.compile(r"\d*>>?\s*/dev/null|>&\s*\d|&>\s*/dev/null")


def _tem_glob(token: str) -> bool:
    return token not in ("[", "[[") and any(c in token for c in "*?[")


def _verbo_escreve(segmento: str) -> bool:
    if ">" in RE_REDIRECAO_NULA.sub("", segmento):
        return True
    tokens = segmento.split()
    efetivo = _comando_efetivo(tokens)
    if efetivo is None:
        return False
    cmd, args = efetivo
    if cmd in VERBOS_ESCRITA:
        return True
    if cmd == "sed" and any(a.startswith("-i") or a == "--in-place" for a in args):
        return True
    return bool(RE_INTERPRETE_CODIGO.match(cmd) and any(a in ("-c", "-e") for a in args))


def _referencia_config(norm: str, tokens: list[str]) -> bool:
    if ".claude" in norm or "claude_config_dir" in norm:
        return True
    return any(t.startswith(("~", "$home", "${home}")) and _tem_glob(t) for t in tokens)


def _motivo_config_glob(comando: str, cfg: str) -> str | None:
    """Regra dinamica: so vale com bandeira ativa (o chamador decide)."""
    norm = _sem_aspas(_normaliza(comando))
    segmentos = _segmentos(norm)
    tokens = [t for s in segmentos for t in s.split()]
    escreve = any(_verbo_escreve(s) for s in segmentos)
    globs = [t for t in tokens if _tem_glob(t)]
    if _referencia_config(norm, tokens) and (escreve or globs):
        return MOTIVO_CONFIG
    pai = os.path.dirname(os.path.normpath(cfg))
    if escreve and any(t.rpartition("/")[0] in {pai, "~", "$home", "${home}"} for t in globs):
        return MOTIVO_CONFIG_PAI
    return None


def _motivo_estatico(ferramenta: str, entrada: dict[str, Any], cfg: str, cwd: str) -> str | None:
    if ferramenta in FERRAMENTAS_AGENDA:
        for folha in _folhas(entrada):
            if _forma_do_comando(folha):
                return "agendar ou enviar o comando de autopilot nao e permitido"
    if ferramenta == "Bash":
        comando = entrada.get("command")
        if isinstance(comando, str):
            if _toca_bandeiras(comando):
                return MOTIVO_BANDEIRAS
            if _toca_cache_autopilot(comando):
                return MOTIVO_CACHE
            return _motivo_bash_interprete(comando)
    if ferramenta in FERRAMENTAS_ARQUIVO:
        return _motivo_caminhos(entrada, cwd)
    return None


def _motivo_glob_bandeira(ferramenta: str, entrada: dict[str, Any], cwd: str, cfg: str) -> str | None:
    """Glob sobre a pasta de bandeiras e configuracao com escrita. So quem chama, com bandeira ativa, nega."""
    if ferramenta == "Bash":
        comando = entrada.get("command")
        if not isinstance(comando, str):
            return None
        if _toca_bandeiras(comando, com_glob=True):
            return MOTIVO_BANDEIRAS
        return _motivo_config_glob(comando, cfg)
    if ferramenta in FERRAMENTAS_ARQUIVO:
        return _motivo_caminhos(entrada, cwd, com_glob=True)
    return None


def _motivo_dinamico(ferramenta: str, entrada: dict[str, Any], cwd: str, cfg: str) -> str | None:
    """Regras que valem so com bandeira ativa. Barato antes de consultar o estado."""
    glob = _motivo_glob_bandeira(ferramenta, entrada, cwd, cfg)
    if glob is not None and _ativa_sem_falhar(cwd):
        return glob
    if ferramenta == "Bash":
        comando = entrada.get("command")
        if not isinstance(comando, str):
            return None
        if _nao_fecha(comando):
            return "comando que o analisador nao fecha nao e permitido com a bandeira ativa" \
                if _ativa_sem_falhar(cwd) else None
        motivo = _perigoso(comando)
        if motivo is None or not _ativa_sem_falhar(cwd):
            return None
        return motivo
    if ferramenta.startswith("mcp__") and not _mcp_livre(ferramenta) and _ativa_sem_falhar(cwd):
        return "ferramenta MCP cobravel ou desconhecida nao e permitida com a bandeira ativa"
    return None


def decide(payload: Any, *, config_dir: str | None = None) -> dict[str, Any] | None:
    """Saida PreToolUse de negacao, ou None (a guarda fica fora do caminho)."""
    if not isinstance(payload, dict):
        return None
    ferramenta = payload.get("tool_name")
    entrada = payload.get("tool_input")
    if not isinstance(ferramenta, str) or not isinstance(entrada, dict):
        return None
    cwd = payload.get("cwd") if isinstance(payload.get("cwd"), str) else os.getcwd()
    cfg = _config_dir(config_dir)
    motivo = _motivo_estatico(ferramenta, entrada, cfg, cwd)
    if motivo is None:
        motivo = _motivo_dinamico(ferramenta, entrada, cwd, cfg)
    if motivo is None:
        return None
    return {"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": _NEGA_TEMPLATE.format(motivo=motivo),
    }}


def _negacao_de_seguranca(texto: str) -> dict[str, Any] | None:
    """Excecao interna: nega so se o texto bruto ja contem alvo protegido."""
    if _toca_bandeiras(texto) or _toca_cache_autopilot(texto):
        return decide({"tool_name": "Bash", "tool_input": {"command": texto}, "cwd": os.getcwd()})
    if _forma_do_comando(texto) and any(f in texto for f in FERRAMENTAS_AGENDA):
        return {"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": _NEGA_TEMPLATE.format(motivo="texto de agendamento com o comando"),
        }}
    return None


def main() -> int:
    texto = ""
    try:
        texto = sys.stdin.read(LIMITE_ENTRADA + 1)
        if len(texto) > LIMITE_ENTRADA:
            return 0
        saida = decide(json.loads(texto))
    except Exception as erro:
        sys.stderr.write(f"autopilot_guarda: erro interno {type(erro).__name__}\n")
        try:
            saida = _negacao_de_seguranca(texto)
        except Exception:
            saida = None
    if saida is not None:
        sys.stdout.write(json.dumps(saida, ensure_ascii=True) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
