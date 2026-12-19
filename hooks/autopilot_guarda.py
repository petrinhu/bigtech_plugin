#!/usr/bin/env python3
"""Guarda PreToolUse do autopilot (threat model T-07, T-12, T-13, T-22, T-25, T-28; AP-6, rodada 3).

Nega, e nunca concede. A saida e `deny` ou nada; "allow" nao existe aqui.

Escopo. A configuracao real do usuario (CLAUDE_CONFIG_DIR, ou ~/.claude) e o cache do plugin
sao protegidos SEMPRE, com ou sem bandeira. Pastas `.claude` de projeto e settings.json de
projeto ficam livres: uso normal nao pode ser obstruido.

Regras que valem SEM bandeira:
1. Forma do comando (`/autopilot` seguido de flag) em todo Bash, em toda ferramenta de agenda
   e em toda entrada de ferramenta fora de documento. Em Write, Edit, MultiEdit e NotebookEdit
   o conteudo do documento nao conta; o caminho conta. Texto decodificado (escapes e base64) conta.
2. Terminal: tmux send-keys/load-buffer/paste-buffer/pipe-pane, screen -X, xdotool, ydotool, wtype,
   expect, script ou tmux com claude, /dev/pts, /dev/tty, TIOCSTI.
3. Cache do plugin (`plugins/cache` seguido de `autopilot`), com glob e chaves expandidos.
4. Pasta de bandeiras (cfg/autonomo) e configuracao real, com glob e chaves expandidos: escrita,
   redirecao, eval ou interpretador com -c/-e que mencione a configuracao, ou glob de `~`/$HOME
   que casa `.claude` com componente de bandeiras ou construcao $( / crase.
Regras que valem SO COM BANDEIRA ATIVA:
5. Palavras perigosas, por basename, com embrulho e gramatica do shell; shells com -c descem.
6. Glob de componente `autonomo` em qualquer token; glob sobre a configuracao.
7. Escrita em settings.json e settings.local.json da configuracao real (projeto e livre).
8. Comando que o analisador nao fecha (aspas desbalanceadas).
9. Ferramenta mcp__ fora da lista gratuita de nomes exatos (gasto nunca e permitido).

Rejeitado, e por que (decisao registrada no threat model):
- HMAC da bandeira com chave secreta: o agente roda com o mesmo uid e consegue ler a chave.
- Cruzamento com o transcript: no hook o prompt atual ainda nao esta no transcript (AP-0), e o
  lider decidiu nao usar prova por transcript.
- Diretorio de bandeiras sem escrita para o agente (separacao de uid): trabalho do hook P12b no
  ~/.claude do lider, nao do plugin publico.

Residuais, fora desta guarda (aceitos pelo lider):
- R-06: caminho montado em tempo de execucao por variavel (X=.claude; echo y > ~/$X/z) ou por
  processo de mesmo uid. A mitigacao real e o hook P12b.
- `claude -p ...` lancado pelo Bash sem a forma do comando nao e negado; so tmux/script/expect
  com claude sao negados.

Fail-open com cautela: excecao interna so nega se o texto bruto traz a forma do comando ou alvo
protegido; caso contrario, sai 0 sem decisao.
"""
from __future__ import annotations

import base64
import binascii
import fnmatch
import itertools
import json
import os
import re
import shlex
import sys
import unicodedata
from collections.abc import Iterator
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
FERRAMENTAS_LEITURA = frozenset({"Read", "Glob", "Grep"})
FERRAMENTAS_DOCUMENTO = frozenset({"Write", "Edit", "MultiEdit", "NotebookEdit"})
FERRAMENTAS_ARQUIVO = FERRAMENTAS_LEITURA | FERRAMENTAS_DOCUMENTO
CAMPOS_CAMINHO = ("file_path", "path", "notebook_path", "pattern", "glob")
# Corpo de documento: texto que o agente escreve, nao caminho nem comando.
CHAVES_CORPO = frozenset({"content", "new_string", "old_string"})
SETTINGS_ARQUIVOS = frozenset({"settings.json", "settings.local.json"})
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
PALAVRAS_GRAMATICA = frozenset({
    "{", "}", "(", ")", "!", "if", "then", "else", "elif", "fi", "do", "done", "while",
    "until", "case", "esac", "for", "select", "function",
})
SHELLS = frozenset({"bash", "sh", "zsh", "dash"})
ESCRITA_CMD = frozenset({"tee", "cp", "mv", "rm", "install", "ln", "touch", "truncate",
                         "chmod", "chown", "chattr", "dd"})
VERBOS_ESCRITA = ESCRITA_CMD | frozenset({"unlink", "shred", "rsync", "rmdir", "mkdir"})
DESLIGA = frozenset({"shutdown", "reboot", "poweroff", "halt"})
ELEVACAO = frozenset({"sudo", "su", "doas", "pkexec", "run0"})
TERMINAIS = frozenset({"xdotool", "ydotool", "wtype", "expect"})
CONTROLE_TMUX = frozenset({"send-keys", "load-buffer", "paste-buffer", "pipe-pane"})
# Mencoes que tornam o corpo de um interpretador (python -c, perl -e) suspeito.
MENCAO_CORPO = ("~", "claude", "expanduser", "environ", "getenv", "chr(", "home", "autonom",
                "plugins", "cache", "autopilot")
SEPARADORES = re.compile(r"\|\||&&|;|\||&|\n|\(|\)|`|\$\(")
# Separa tokens sem quebrar `$(` nem `(`: a construcao fica dentro do token.
SEPARADOR_TOKEN = re.compile(r"[\s;&|<>`=]+")
RE_FORMA = re.compile(r"/\s*(?:bigtech\s*:\s*)?autopilot(?=\s+-)")
RE_FORK_BOMB = re.compile(r":\s*\(\s*\)\s*\{\s*:\s*\|\s*:\s*&\s*\}")
RE_ATRIBUICAO = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
RE_NUMERO = re.compile(r"^\d+[smhd]?$")
RE_FLAG_F = re.compile(r"^-[A-Za-z]*f[A-Za-z]*$")
RE_FLAG_C = re.compile(r"^-[A-Za-z]*c[A-Za-z]*$")
RE_INTERPRETE_CODIGO = re.compile(
    r"(?:^|[\s;&|(`/])(python[0-9.]*|perl|ruby|node|php[0-9]*)\s+(-[A-Za-z]*[cer][A-Za-z]*)(?=\s)")
RE_HEX = re.compile(r"\\x([0-9a-fA-F]{2})")
RE_OCTAL = re.compile(r"\\([0-7]{3})")
RE_BASE64 = re.compile(r"[A-Za-z0-9+/]{8,}={0,2}")
RE_CHAVES = re.compile(r"(?<!\$)\{([^{}]*,[^{}]*)\}")
RE_EVAL_SUBSTITUICAO = re.compile(r"(?:^|[\s;&|(])eval\s[^;&|]*(\$\(|`)")
RE_CANAL_SHELL = re.compile(r"\|\s*(?:sh|bash|zsh|dash)\b")
RE_REDIRECAO_NULA = re.compile(r"\d*>>?\s*/dev/null|>&\s*\d|&>\s*/dev/null")
_ZERO_LARGURA = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff\u00ad"), None)
_NEGA_TEMPLATE = ("Autopilot: {motivo}. Esta regra nega; nao concede. "
                  "Peca ao lider pelo comando digitado, nao por agenda ou ferramenta.")

MOTIVO_FORMA = ("o comando de autopilot nao pode ser digitado, armado ou enviado por "
                "ferramenta; so o lider digita")
MOTIVO_TERMINAL = "controlar terminal, tmux, screen ou teclado nao e permitido"
MOTIVO_BANDEIRAS = "tocar a pasta de bandeiras do autopilot nao e permitido"
MOTIVO_CACHE = "alterar o cache do plugin autopilot nao e permitido"
MOTIVO_CONFIG = "escrever na configuracao do Claude (.claude, CLAUDE_CONFIG_DIR) nao e permitido"
MOTIVO_SETTINGS = ("escrever settings.json ou settings.local.json da configuracao do Claude "
                   "nao e permitido com a bandeira ativa")
MOTIVO_INTERPRETE = ("interpretador com -c ou -e que mexe na configuracao ou na bandeira "
                     "nao e permitido")
MOTIVO_GLOB_BANDEIRA = "glob sobre a pasta de bandeiras do autopilot nao e permitido com a bandeira ativa"
MOTIVO_GLOB_CONFIG = "glob sobre a configuracao do Claude nao e permitido com a bandeira ativa"
MOTIVO_NAO_FECHA = "comando que o analisador nao fecha nao e permitido com a bandeira ativa"
MOTIVO_MCP = "ferramenta MCP cobravel ou desconhecida nao e permitida com a bandeira ativa"


def _normaliza(texto: str) -> str:
    """NFKC, sem largura zero, minusculo: para casar, nunca para decidir o alvo sozinho."""
    return unicodedata.normalize("NFKC", texto).translate(_ZERO_LARGURA).casefold()


def _sem_aspas(texto: str) -> str:
    return texto.replace('"', "").replace("'", "").replace("\\", "")


def _desescapa(texto: str) -> str:
    texto = RE_HEX.sub(lambda m: chr(int(m.group(1), 16)), texto)
    return RE_OCTAL.sub(lambda m: chr(int(m.group(1), 8) & 0xFF), texto)


def _base64_decodificados(texto: str, limite: int = 512) -> list[str]:
    saida: list[str] = []
    for m in itertools.islice(RE_BASE64.finditer(texto), limite):
        bruto = m.group(0)
        try:
            dec = base64.b64decode(bruto + "=" * (-len(bruto) % 4), validate=False)
        except (binascii.Error, ValueError):
            continue
        saida.append(dec.decode("utf-8", "ignore"))
    return saida


def _formas_do_texto(texto: str) -> list[str]:
    """Variantes normalizadas do texto: cru, escapes decodificados e base64 decodificado."""
    bases = [texto]
    desc = _desescapa(texto)
    if desc != texto:
        bases.append(desc)
    saida = [_sem_aspas(_normaliza(b)) for b in bases]
    for b in bases:
        saida.extend(_sem_aspas(_normaliza(dec)) for dec in _base64_decodificados(b))
    return saida


def _expande_chaves(texto: str, limite: int = 64) -> list[str]:
    """Expansao de chaves {a,b} (sem $ antes): variantes de um texto, sem tocar em ${VAR}."""
    pendentes = [texto]
    saida: list[str] = []
    while pendentes:
        atual = pendentes.pop()
        m = RE_CHAVES.search(atual)
        if m is None or len(saida) + len(pendentes) >= limite:
            saida.append(atual)
            continue
        for opcao in m.group(1).split(","):
            pendentes.append(atual[:m.start()] + opcao + atual[m.end():])
    return saida


def _tokens(texto: str) -> list[str]:
    return [t for t in SEPARADOR_TOKEN.split(texto) if t]


def _tem_glob(token: str) -> bool:
    return token not in ("[", "[[") and any(c in token for c in "*?[")


def _casa(componente: str, alvo: str, com_glob: bool) -> bool:
    if componente == alvo:
        return True
    return com_glob and _tem_glob(componente) and fnmatch.fnmatchcase(alvo, componente)


def _pasta_bandeiras_em(componentes: list[str], com_glob: bool) -> bool:
    return any(_casa(c, "autonomo", com_glob) for c in componentes)


def _cache_em(componentes: list[str], com_glob: bool) -> bool:
    for i in range(len(componentes) - 1):
        if componentes[i] == "plugins" and _casa(componentes[i + 1], "cache", com_glob):
            for c in componentes[i + 2:]:
                if "autopilot" in c or _casa(c, "autopilot", com_glob):
                    return True
    return False


def _config_dir(config_dir: str | None) -> str:
    return config_dir or os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(
        os.path.expanduser("~"), ".claude")


def _ctx(cfg: str, cwd: str) -> tuple[str, str, str]:
    """(configuracao real normalizada, home, cwd) para as regras. Home e o pai da configuracao
    quando ela se chama .claude; senao o home real."""
    cfg_norm = _normaliza(os.path.normpath(cfg))
    if os.path.basename(os.path.normpath(cfg)) == ".claude":
        home = _normaliza(os.path.dirname(os.path.normpath(cfg)))
    else:
        home = _normaliza(os.path.normpath(os.path.expanduser("~")))
    return cfg_norm, home, _normaliza(os.path.normpath(cwd or os.sep))


def _caminho_real(token: str, home: str, cwd: str) -> str:
    """Token normalizado como o sistema o abriria: $HOME, ~, relativo ao cwd, `..`. Sem symlinks."""
    t = token.replace("${home}", home).replace("$home", home)
    if t == "~" or t.startswith("~/"):
        t = home + t[1:]
    if not t.startswith("/"):
        t = cwd.rstrip("/") + "/" + t
    return os.path.normpath(t)


def _primeiro_componente_casa(token: str, home: str) -> str | None:
    """Primeiro componente depois de ~, $HOME ou ${HOME}; None se o token nao parte do home."""
    for prefixo in ("~", "$home", "${home}", home):
        if prefixo and token.startswith(prefixo):
            resto = token[len(prefixo):]
            if resto == "" or resto.startswith("/"):
                return resto.lstrip("/").split("/")[0]
    return None


def _mencao_config_token(token: str, ctx: tuple[str, str, str]) -> bool:
    """O token aponta para a configuracao real do Claude, por caminho, glob ou construcao?"""
    cfg_norm, home, cwd = ctx
    if "claude_config_dir" in token:
        return True
    real = _caminho_real(token, home, cwd)
    if real == cfg_norm or real.startswith(cfg_norm + "/"):
        return True
    componente = _primeiro_componente_casa(token, home)
    if not componente:
        return False
    if "$(" in componente or "`" in componente:
        return True
    return _casa(componente, ".claude", True)


def _motivo_pasta_token(token: str, ctx: tuple[str, str, str], com_glob: bool) -> str | None:
    """Um token contra o cache (sempre) e a pasta de bandeiras da configuracao real.

    A pasta de bandeiras e protegida pelo caminho resolvido (cfg/autonomo) em qualquer caso, e
    por glob de componente so quando o token mira a configuracao (com_glob + mencao)."""
    cfg_norm, home, cwd = ctx
    comps = token.split("/")
    if _cache_em(comps, com_glob):
        return MOTIVO_CACHE
    real = _caminho_real(token, home, cwd)
    pasta = cfg_norm + "/autonomo"
    if real == pasta or real.startswith(pasta + "/"):
        return MOTIVO_BANDEIRAS
    if com_glob and _pasta_bandeiras_em(comps, True) and _mencao_config_token(token, ctx):
        return MOTIVO_BANDEIRAS
    return None


def _motivo_pasta(texto: str, ctx: tuple[str, str, str], com_glob: bool) -> str | None:
    for token in _tokens(texto):
        motivo = _motivo_pasta_token(token, ctx, com_glob)
        if motivo:
            return motivo
    return None


def _resolve(caminho: str, cwd: str) -> str:
    expandido = os.path.expandvars(os.path.expanduser(caminho))
    if not os.path.isabs(expandido):
        expandido = os.path.join(cwd or os.sep, expandido)
    return os.path.realpath(expandido)


def _candidatos_caminho(valor: str, cwd: str) -> list[str]:
    """Textos de um campo de caminho: bruto e resolvido, por variante de chaves."""
    base = _sem_aspas(_desescapa(valor))
    saida: list[str] = []
    for variante in _expande_chaves(base):
        saida.append(_normaliza(variante))
        saida.append(_normaliza(_resolve(variante, cwd)))
    return saida


def _motivo_campo_caminho(valor: str, ctx: tuple[str, str, str], cwd: str,
                          com_glob: bool) -> str | None:
    for candidato in _candidatos_caminho(valor, cwd):
        motivo = _motivo_pasta_token(candidato, ctx, com_glob)
        if motivo:
            return motivo
    return None


def _textos_bash(comando: str) -> list[str]:
    saida: list[str] = []
    for variante in _formas_do_texto(comando):
        saida.extend(_expande_chaves(variante))
    return saida


def _forma_do_comando(texto: str) -> bool:
    return any(RE_FORMA.search(v) for v in _formas_do_texto(texto))


def _folhas_com_chave(valor: Any, chave: str | None = None) -> Iterator[tuple[str | None, str]]:
    if isinstance(valor, str):
        yield chave, valor
    elif isinstance(valor, dict):
        for k, item in valor.items():
            yield from _folhas_com_chave(item, str(k))
    elif isinstance(valor, list):
        for item in valor:
            yield from _folhas_com_chave(item, chave)


def _segmentos(comando: str) -> list[str]:
    return [s.strip() for s in SEPARADORES.split(comando) if s.strip()]


def _comando_efetivo(tokens: list[str]) -> tuple[str, list[str]] | None:
    for i, t in enumerate(tokens):
        base = t.rsplit("/", 1)[-1]
        if (not base or RE_ATRIBUICAO.match(t) or base in EMBRULHOS
                or base in PALAVRAS_GRAMATICA or t.startswith("-") or RE_NUMERO.match(t)):
            continue
        return base, tokens[i + 1:]
    return None


def _comandos(comando: str, profundidade: int = 0) -> Iterator[tuple[str, list[str], str]]:
    if profundidade > 4:
        return
    for segmento in _segmentos(comando):
        efetivo = _comando_efetivo(segmento.split())
        if efetivo is None:
            yield "", [], segmento
            continue
        cmd, args = efetivo
        yield cmd, args, segmento
        if cmd in SHELLS:
            indice = next((i for i, a in enumerate(args) if RE_FLAG_C.match(a)), None)
            if indice is not None:
                yield from _comandos(" ".join(args[indice + 1:]), profundidade + 1)
        if cmd == "eval" and args:
            yield from _comandos(" ".join(args), profundidade + 1)


def _acao_de_escrita(comando: str) -> bool:
    """Escrita: redirecao, verbo que escreve, sed -i, find -delete, eval, ou interpretador -c/-e
    cujo corpo escreve (open(...,'w'), os.rename, shutil...)."""
    for cmd, args, segmento in _comandos(comando):
        if ">" in RE_REDIRECAO_NULA.sub("", segmento):
            return True
        if cmd in VERBOS_ESCRITA or cmd == "eval":
            return True
        if cmd == "sed" and any(a.startswith("-i") or a == "--in-place" for a in args):
            return True
        if cmd == "find" and "-delete" in args:
            return True
    for m in RE_INTERPRETE_CODIGO.finditer(comando):
        if any(marca in comando[m.end():] for marca in MARCAS_ESCRITA_CODIGO):
            return True
    # Texto canalizado para um shell e executado: a escrita esta no conteudo.
    return RE_CANAL_SHELL.search(comando) is not None


def _protegido(token: str, ctx: tuple[str, str, str]) -> bool:
    """Token que alveja a pasta de bandeiras da configuracao real ou o cache do plugin."""
    return _motivo_pasta_token(token, ctx, com_glob=True) is not None


def _motivo_acao_config(variantes: list[str], ctx: tuple[str, str, str]) -> str | None:
    """Escrita (verbo, redirecao, eval) cujo alvo e a pasta de bandeiras ou o cache. Leitura: livre."""
    for v in variantes:
        if any(_protegido(t, ctx) for t in _tokens(v)) and _acao_de_escrita(v):
            return MOTIVO_CONFIG
    return None


MARCAS_ESCRITA_CODIGO = ("w)", ",w", "wb", "rename", "remove", "unlink", "mkdir", "shutil",
                         "write", "copy", "move", "rmtree", "chmod", "truncate", "touch", "put_contents")


VERBOS_LEITURA = frozenset({"cat", "ls", "head", "tail", "grep", "rg", "wc", "stat", "file",
                            "diff", "find", "test", "["})
FIND_PROIBIDO = frozenset({"-exec", "-execdir", "-ok", "-okdir", "-delete", "-fprint",
                           "-fprint0", "-fprintf", "-fls"})
RE_AUTONOMO = re.compile(r"autonomo(?![\w.-])")
RE_PROCESSO_SUB = re.compile(r"[<>]\(")
RE_VAR_NOME = re.compile(r"\$[A-Za-z_]")
# Ofuscacao do nome (chr, base64, hex): so negada junto de escrita. expanduser/environ/HOME
# sozinhos sao uso ordinario (escrever em HOME ou no projeto).
OFUSCACAO_CODIGO = ("chr(", "base64", "b64decode", "unhexlify", "fromhex", "codecs", "rot13")


def _referencia_protegida(variantes: list[str], comando: str, ctx: tuple[str, str, str]) -> bool:
    """O comando mira um alvo protegido? Por token (caminho, glob, cache, construcao na config)
    ou por texto (palavra autonomo junto de mencao a configuracao ou cache)."""
    for texto in _textos_bash(comando):
        for token in _tokens(texto):
            if _protegido(token, ctx):
                return True
            # Construcao: substituicao de comando, crase ou expansao de parametro (${, $NOME, $', $").
            construido = any(m in token for m in ("$(", "`", "${", "$'", '$"')) or bool(
                RE_VAR_NOME.search(token))
            if construido and ("autonom" in texto or "plugins" in texto) and _mencao_config_token(
                    token, ctx):
                return True
    for v in variantes:
        if RE_AUTONOMO.search(v) and ("claude" in v or "config_dir" in v or "~" in v or "$" in v):
            return True
        if "plugins" in v and "cache" in v and "autopilot" in v:
            return True
    return False


def _motivo_alvo_protegido(comando: str, variantes: list[str],
                           ctx: tuple[str, str, str]) -> str | None:
    """Inversao: alvo protegido referenciado so passa com leitura explicita e nada mais."""
    if not _referencia_protegida(variantes, comando, ctx):
        return None
    for v in variantes:
        # Variante decodificada sem alvo (lixo de base64, por exemplo) nao e comando executado aqui.
        if not _referencia_protegida([v], v, ctx):
            continue
        if RE_PROCESSO_SUB.search(v) or RE_CANAL_SHELL.search(v):
            return MOTIVO_CONFIG
        if ">" in RE_REDIRECAO_NULA.sub("", v):
            return MOTIVO_CONFIG
        for cmd, args, _seg in _comandos(v):
            if cmd not in VERBOS_LEITURA:
                return MOTIVO_CONFIG
            if cmd == "find" and any(a in FIND_PROIBIDO or a.startswith("-fprint") for a in args):
                return MOTIVO_CONFIG
    return None


def _mira_alvo_protegido_no_corpo(corpo: str) -> bool:
    """Corpo de codigo que menciona alvo protegido: pasta autonomo, cache do plugin, script de bandeira."""
    if "autonom" in corpo or RE_BANDEIRA_NOME.search(corpo):
        return True
    return "plugins" in corpo and "cache" in corpo


def _motivo_construcao_interprete(variantes: list[str]) -> str | None:
    """Interpretador -c/-e com escrita que (a) mira alvo protegido ou (b) ofusca o nome.

    Uso ordinario de escrita (expanduser, environ, HOME, arquivo no projeto) nao e negado.
    """
    for v in variantes:
        for m in RE_INTERPRETE_CODIGO.finditer(v):
            corpo = v[m.end():]
            if not any(w in corpo for w in MARCAS_ESCRITA_CODIGO):
                continue
            # Montagem de nome por concatenacao ('auto'+'nomo') conta como o nome inteiro.
            montado = corpo.replace("+", "").replace(",", "")
            if _mira_alvo_protegido_no_corpo(corpo) or _mira_alvo_protegido_no_corpo(montado) or any(
                    p in corpo for p in OFUSCACAO_CODIGO):
                return MOTIVO_INTERPRETE
    return None

def _motivo_terminal(variantes: list[str]) -> str | None:
    for v in variantes:
        if any(m in v for m in ("/dev/pts", "/dev/tty", "tiocsti")):
            return MOTIVO_TERMINAL
        for cmd, args, segmento in _comandos(v):
            if cmd in TERMINAIS:
                return MOTIVO_TERMINAL
            if cmd == "tmux" and (any(a in CONTROLE_TMUX for a in args) or "claude" in segmento):
                return MOTIVO_TERMINAL
            if cmd == "screen" and "-x" in args:
                return MOTIVO_TERMINAL
            if cmd == "script" and "claude" in segmento:
                return MOTIVO_TERMINAL
    return None


def _motivo_perigoso_comando(cmd: str, args: list[str], segmento: str) -> str | None:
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
    if cmd == "kill" and "-1" in args:
        return "kill com alvo -1 (todos os processos) nao e permitido"
    tem_etc = any(a.startswith(("/etc/", "/boot/")) or a in ("/etc", "/boot") for a in args)
    if tem_etc and (">" in segmento or cmd in ESCRITA_CMD or (cmd == "sed" and "-i" in args)):
        return "escrever em /etc ou /boot nao e permitido"
    return None


def _motivo_perigoso(variantes: list[str]) -> str | None:
    for v in variantes:
        if RE_FORK_BOMB.search(v):
            return "fork bomb nao e permitida"
        for cmd, args, segmento in _comandos(v):
            motivo = _motivo_perigoso_comando(cmd, args, segmento)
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
    if not _FLAG_OK or sys.platform not in PLATAFORMAS_SUPORTADAS:
        return False
    try:
        selecao = flag.avaliar_projeto(cwd)
        return selecao.status == "ACTIVE"
    except Exception:
        return False


def _ativa_sem_falhar(cwd: str) -> bool:
    try:
        return bool(_bandeira_ativa(cwd))
    except Exception:
        return False


def _campos_caminho(ferramenta: str, entrada: dict[str, Any]) -> list[str]:
    """Campos de caminho. Em Grep, `pattern` e regex de busca, nao caminho."""
    campos = [c for c in CAMPOS_CAMINHO if not (ferramenta == "Grep" and c == "pattern")]
    achados = [entrada[c] for c in campos if isinstance(entrada.get(c), str)]
    edits = entrada.get("edits")
    if isinstance(edits, list):
        for item in edits:
            if isinstance(item, dict) and isinstance(item.get("file_path"), str):
                achados.append(item["file_path"])
    return achados


def _motivo_arquivo(ferramenta: str, entrada: dict[str, Any], ctx: tuple[str, str, str],
                    cwd: str) -> str | None:
    """Leitura (Read, Glob, Grep) e livre; so a escrita olha o alvo protegido (leader)."""
    if ferramenta in FERRAMENTAS_LEITURA:
        return None
    for valor in _campos_caminho(ferramenta, entrada):
        motivo = _motivo_campo_caminho(valor, ctx, cwd, com_glob=True)
        if motivo:
            return motivo
    return None


def _motivo_generico(entrada: dict[str, Any], ctx: tuple[str, str, str], cwd: str) -> str | None:
    """Ferramenta fora do conjunto conhecido (mcp__ inclusive): toda folha, exceto corpo."""
    for chave, valor in _folhas_com_chave(entrada):
        if chave in CHAVES_CORPO:
            continue
        motivo = _motivo_campo_caminho(valor, ctx, cwd, com_glob=True)
        if motivo:
            return motivo
    return None


def _motivo_forma(ferramenta: str, entrada: dict[str, Any]) -> str | None:
    """Forma do comando em Bash, agenda e toda ferramenta fora de documento. Em documento, o
    corpo (content, new_string, old_string) nao conta: o caminho conta, por outra regra."""
    documento = ferramenta in FERRAMENTAS_DOCUMENTO
    for chave, valor in _folhas_com_chave(entrada):
        if documento and chave in CHAVES_CORPO:
            continue
        if _forma_do_comando(valor):
            return MOTIVO_FORMA
    return None


RE_BANDEIRA_NOME = re.compile(r"autonomo_(?:mode|nl)")
RE_OPCAO_CODIGO = re.compile(r"^-[A-Za-z]*[cer][A-Za-z]*$")
RE_FORMA_LEITURA = re.compile(
    r"\s*print\(\s*open\(\s*(?:(['\"])[^'\"()]*\1|[^'\"()\s]+)\s*\)\.read\(\)\s*\)\s*")
INTERPRETES_CODIGO = ("python", "perl", "ruby", "node", "php")


PREFIXOS_EXECUCAO = frozenset({"env", "nohup", "timeout", "nice", "command", "exec", "stdbuf",
                               "xargs", "time", "ionice", "chrt", "setsid", "unbuffer"})
VALOR_OPCAO_PREFIXO = frozenset({"-n", "-k", "-s", "-o", "-u", "-c", "-e", "-i", "-I", "-P", "-L",
                                 "-d", "-a", "-p", "-t", "-r"})
# rg fora: --pre executa um comando. Verbo de leitura vale so como nome simples ou em /usr/bin, /bin.
# Verbos inertes: nao criam processo nem escrevem; a palavra do script neles e mencao. git, man,
# less e more ficam fora (podem executar comando); git tem regra propria de formas fixas.
LEITURA_SOMENTE = frozenset({"cat", "head", "tail", "grep", "wc", "stat", "file", "echo", "printf",
                             "ls", "diff"})
GIT_FIXOS = frozenset({"log", "diff", "show", "status", "commit", "add"})
GIT_OPCOES_PROIBIDAS = ("--output", "--ext-diff", "--textconv", "--exec", "-c", "-P", "--config-env",
                        "--git-dir", "--work-tree", "--exec-path")
DIRETORIOS_LEITURA = frozenset({"/usr/bin", "/bin"})
CHAMAM_SHELL_OU_FONTE = frozenset({"sh", "bash", "zsh", "dash", "source", ".", "eval"})


def _verbo_de_leitura(primeiro: str, nomes: frozenset[str] = LEITURA_SOMENTE) -> bool:
    """Verbo inerte: nome simples, ou caminho absoluto exato sob /usr/bin ou /bin."""
    nome = primeiro.rsplit("/", 1)[-1]
    if nome not in nomes:
        return False
    return "/" not in primeiro or os.path.dirname(primeiro) in DIRETORIOS_LEITURA


def _git_mencao_fixa(limpa: list[str]) -> bool:
    """Formas fixas de git que podem carregar o nome do script: sem opcao antes do subcomando, sem
    -c, -C, --exec-path, --git-dir, -P, --config-env, sem --output, --ext-diff, --textconv, e so
    `commit -m <texto>`, `add <caminhos>` (sem opcao), `log|diff|show|status` com opcoes seguras.
    Qualquer outra forma com o nome e negada."""
    if len(limpa) < 2 or not _verbo_de_leitura(limpa[0], frozenset({"git"})):
        return False
    sub, resto = limpa[1], limpa[2:]
    if sub.startswith("-") or sub not in GIT_FIXOS:
        return False
    if any(p.startswith(GIT_OPCOES_PROIBIDAS) for p in resto):
        return False
    if sub == "commit":
        # git commit -m <texto>: o texto pode vir em varias palavras (variante sem aspas), mas
        # nenhuma palavra depois de -m pode ser opcao.
        return bool(resto) and resto[0] == "-m" and not any(p.startswith("-") for p in resto[1:])
    if sub == "add":
        return not any(p.startswith("-") for p in resto)
    return True


def _inicia_shell_ou_fonte(limpa: list[str]) -> bool:
    """Invocacao que inicia shell, source, . ou eval, ou interpretador lendo stdin (sem script nem -c)."""
    if not limpa:
        return False
    nome = limpa[0].rsplit("/", 1)[-1]
    if nome in CHAMAM_SHELL_OU_FONTE:
        return True
    if nome.startswith(INTERPRETES_CODIGO):
        return len(limpa) == 1 or limpa[1] == "-"
    return False


def _sem_delimitador_de_subshell(palavra: str) -> str:
    """Variante sem aspas: tira (, { do inicio e ), } do fim da palavra, quando nao ha parentese dentro.

    So afeta a analise das variantes; no texto bruto o shlex ja separa os delimitadores."""
    if palavra[:1] in ("(", "{"):
        palavra = palavra.lstrip("({")
    if palavra.endswith((")", "}")) and "(" not in palavra and "{" not in palavra:
        palavra = palavra.rstrip(")}")
    return palavra


def _invocacoes(texto: str, cru: bool) -> list[list[str]] | None:
    """Separa o texto em invocacoes (listas de palavras) com shlex; None se nao fecha (fail-closed).

    No texto bruto (cru), tambem separam: nova linha, parenteses, chaves, $( e crase. Nas variantes
    (sem aspas, decodificadas) so ; & | separam, para nao partir o corpo de leitura."""
    if cru:
        texto = texto.replace("\n", " ; ").replace("$(", " ; ").replace("`", " ; ")
        pontuacao = ";&|(){}"
    else:
        pontuacao = ";&|"
    lex = shlex.shlex(texto, posix=True, punctuation_chars=pontuacao)
    lex.whitespace_split = True
    try:
        palavras = list(lex)
    except ValueError:
        return None
    invocacoes: list[list[str]] = []
    atual: list[str] = []
    for palavra in palavras:
        if palavra and all(c in pontuacao for c in palavra):
            if atual:
                invocacoes.append(atual)
            atual = []
        else:
            atual.append(palavra if cru else _sem_delimitador_de_subshell(palavra))
    if atual:
        invocacoes.append(atual)
    return invocacoes


def _sem_prefixos(palavras: list[str]) -> list[str]:
    """Tira atribuicoes VAR=x e prefixos de execucao com suas opcoes (env, nohup, timeout N, nice -n N)."""
    i = 0
    while i < len(palavras):
        palavra = palavras[i]
        nome = palavra.rsplit("/", 1)[-1]
        if RE_ATRIBUICAO.match(palavra) or nome in PREFIXOS_EXECUCAO:
            i += 1
            while i < len(palavras) and palavras[i].startswith("-"):
                opcao = palavras[i]
                i += 1
                if opcao in VALOR_OPCAO_PREFIXO and i < len(palavras):
                    i += 1
            if nome == "timeout" and i < len(palavras):
                i += 1
            continue
        break
    return palavras[i:]


def _opcoes_de_codigo(args: list[str]) -> tuple[bool, str, list[str]]:
    """Flag de codigo inline (-c/-e/-r) so das opcoes ANTES do primeiro argumento nao-opcao.

    Devolve (inline, corpo, restante). Script depois de -c nao desliga a checagem: o primeiro
    nao-opcao ja e o script."""
    for i, arg in enumerate(args):
        if RE_OPCAO_CODIGO.match(arg):
            return True, (args[i + 1] if i + 1 < len(args) else ""), args[i + 2:]
        if not arg.startswith("-"):
            return False, "", args[i:]
    return False, "", []


def _redireciona_para_o_script(palavras: list[str]) -> bool:
    """Redirecionamento (> ou >>) cujo destino mira o script de bandeira ou a pasta autonomo."""
    for i, palavra in enumerate(palavras):
        if ">" not in palavra:
            continue
        alvo = palavra.split(">")[-1] or (palavras[i + 1] if i + 1 < len(palavras) else "")
        if "autonom" in alvo or RE_BANDEIRA_NOME.search(alvo):
            return True
    return False


def _motivo_execucao_bandeira(texto: str, cru: bool = False, profundidade: int = 0) -> str | None:
    """Execucao do script de bandeira (autonomo_mode, autonomo_nl). Fail-closed.

    Mencao (palavra do script como argumento de echo, grep, git commit -m, man...) nao e execucao:
    livre, salvo redirecionamento para o script. Execucao real e negada: o nome como comando, como
    argumento de interpretador (salvo o corpo -c print(open(<caminho>).read())), atras de prefixo,
    corpo de sh -c que a invoca, ou cadeia de mencao com shell/source/eval/stdin. Texto que nao
    fecha e negado. Corpo de codigo e dado; nao se lista palavra de execucao (os, subprocess...).
    Limite declarado: sem HMAC e sem uid separado (mesmo uid do agente); o controle real e o
    lado do lider (P12b), residual R-06.
    """
    if not RE_BANDEIRA_NOME.search(texto):
        return None
    invocacoes = _invocacoes(texto, cru)
    if invocacoes is None:
        return MOTIVO_BANDEIRAS
    mencionada = False
    for palavras in invocacoes:
        if not any(RE_BANDEIRA_NOME.search(p) for p in palavras):
            continue
        mencionada = True
        limpa = _sem_prefixos(palavras)
        if not limpa:
            return MOTIVO_BANDEIRAS
        nome = limpa[0].rsplit("/", 1)[-1]
        if nome in SHELLS and profundidade < 3:
            inline, corpo, _restante = _opcoes_de_codigo(limpa[1:])
            if inline:
                motivo = _motivo_execucao_bandeira(corpo, False, profundidade + 1)
                if motivo:
                    return motivo
                continue
        if _verbo_de_leitura(limpa[0]) or _git_mencao_fixa(limpa):
            if _redireciona_para_o_script(palavras):
                return MOTIVO_BANDEIRAS
            continue
        if nome.startswith(INTERPRETES_CODIGO):
            inline, corpo, restante = _opcoes_de_codigo(limpa[1:])
            if inline and not restante and RE_FORMA_LEITURA.fullmatch(corpo):
                continue
        return MOTIVO_BANDEIRAS
    if mencionada:
        # Cadeia: mencao numa invocacao e shell, source, . ou eval (ou stdin) noutra: nega.
        for palavras in invocacoes:
            if any(RE_BANDEIRA_NOME.search(p) for p in palavras):
                continue
            if _inicia_shell_ou_fonte(_sem_prefixos(palavras)):
                return MOTIVO_BANDEIRAS
    return None


def _motivo_bash_estatico(comando: str, ctx: tuple[str, str, str]) -> str | None:
    """Bash: execucao de script de bandeira, alvo protegido (inversao), terminal, interpretador.

    Alvos protegidos (pasta autonomo da configuracao real e cache do plugin): negados por padrao;
    so passa leitura explicita sem redirecao, tee, canal ou invocador. Fora deles, uso comum livre.
    Limite declarado: sem HMAC e sem uid separado (mesmo uid do agente); a imutabilidade do
    lado do lider (P12b) e o residual R-06: caminho montado por variaveis espalhadas em varios
    comandos (A=.cla; B=ude; rm -r ~/$A$B/autonomo) nao e rastreado aqui; o controle real e P12b.
    """
    variantes_base = _formas_do_texto(comando)
    # O texto bruto (shell de fato) e as variantes sem aspas/decodificadas: qualquer uma que negue, nega.
    motivo = _motivo_execucao_bandeira(comando, cru=True)
    if motivo:
        return motivo
    for texto in variantes_base:
        motivo = _motivo_execucao_bandeira(texto)
        if motivo:
            return motivo
    return (_motivo_alvo_protegido(comando, variantes_base, ctx)
            or _motivo_terminal(variantes_base)
            or _motivo_construcao_interprete(variantes_base))

def _motivo_estatico(ferramenta: str, entrada: dict[str, Any], cfg: str, cwd: str) -> str | None:
    motivo = _motivo_forma(ferramenta, entrada)
    if motivo:
        return motivo
    ctx = _ctx(cfg, cwd)
    if ferramenta == "Bash":
        comando = entrada.get("command")
        if isinstance(comando, str):
            return _motivo_bash_estatico(comando, ctx)
        return None
    if ferramenta in FERRAMENTAS_ARQUIVO:
        return _motivo_arquivo(ferramenta, entrada, ctx, cwd)
    return _motivo_generico(entrada, ctx, cwd)


def _motivo_settings_bandeira(ferramenta: str, entrada: dict[str, Any], cfg: str, cwd: str) -> str | None:
    """settings.json da configuracao real: negado so com bandeira ativa (quem chama consulta)."""
    ctx = _ctx(cfg, cwd)
    cfg_norm, home, _cwd = ctx
    alvos = set()
    if ferramenta in FERRAMENTAS_DOCUMENTO:
        for valor in _campos_caminho(ferramenta, entrada):
            alvos.update(_caminho_real(c, home, _cwd) for c in _candidatos_caminho(valor, cwd))
    elif ferramenta == "Bash" and isinstance(entrada.get("command"), str):
        comando = entrada["command"]
        variantes = _formas_do_texto(comando)
        if any(_acao_de_escrita(v) for v in variantes):
            for texto in _textos_bash(comando):
                for token in _tokens(texto):
                    alvos.add(_caminho_real(token, home, _cwd))
    for real in alvos:
        if os.path.dirname(real) == cfg_norm and os.path.basename(real) in SETTINGS_ARQUIVOS:
            return MOTIVO_SETTINGS
    return None


def _so_inerte(comando: str) -> bool:
    """Todas as invocacoes sao verbos inertes (LEITURA_SOMENTE), sem redirecionamento e sem prefixo
    que execute outro comando. Texto que nao fecha nao e inerte (fail-closed)."""
    invocacoes = _invocacoes(comando, True)
    if not invocacoes:
        return False
    for palavras in invocacoes:
        if any(">" in p for p in palavras):
            return False
        limpa = _sem_prefixos(palavras)
        if not limpa or not _verbo_de_leitura(limpa[0]):
            return False
    return True


def _motivo_dinamico_candidato(ferramenta: str, entrada: dict[str, Any], cwd: str,
                               cfg: str) -> str | None:
    """Regras que valem so com bandeira ativa. Devolve o motivo barato; quem chama consulta o estado."""
    ctx = _ctx(cfg, cwd)
    _cfg_norm, home, _cwd = ctx
    if ferramenta == "Bash":
        comando = entrada.get("command")
        if not isinstance(comando, str):
            return None
        if _nao_fecha(comando):
            return MOTIVO_NAO_FECHA
        variantes = _formas_do_texto(comando)
        motivo = _motivo_perigoso(variantes)
        if motivo:
            return motivo
        for v in variantes:
            if RE_EVAL_SUBSTITUICAO.search(v):
                return "eval de substituicao de comando nao e permitido com a bandeira ativa"
        escreve = any(_acao_de_escrita(v) for v in variantes)
        # Listagem inerte (ls, cat, grep...) sem redirecionamento: o glob e livre.
        for texto in ([] if _so_inerte(comando) else _textos_bash(comando)):
            for token in _tokens(texto):
                if not _tem_glob(token):
                    continue
                # Glob so conta quando o token mira a configuracao (caminho, mencao ou construcao).
                if _mencao_config_token(token, ctx):
                    if _pasta_bandeiras_em(token.split("/"), True):
                        return MOTIVO_GLOB_BANDEIRA
                    return MOTIVO_GLOB_CONFIG
                pai = token.rsplit("/", 1)[0] if "/" in token else ""
                if escreve and pai in (home, "~", "$home", "${home}"):
                    return MOTIVO_GLOB_CONFIG
        if escreve and any(_mencao_config_token(t, ctx) for v in variantes for t in _tokens(v)):
            return MOTIVO_CONFIG
        return _motivo_settings_bandeira(ferramenta, entrada, cfg, cwd)
    if ferramenta in FERRAMENTAS_ARQUIVO:
        for valor in _campos_caminho(ferramenta, entrada):
            for candidato in _candidatos_caminho(valor, cwd):
                if _tem_glob(candidato) and _pasta_bandeiras_em(candidato.split("/"), True):
                    return MOTIVO_GLOB_BANDEIRA
            if _motivo_campo_caminho(valor, ctx, cwd, com_glob=True):
                return MOTIVO_GLOB_BANDEIRA
        if ferramenta in FERRAMENTAS_DOCUMENTO:
            for valor in _campos_caminho(ferramenta, entrada):
                if any(_mencao_config_token(c, ctx) for c in _candidatos_caminho(valor, cwd)):
                    return MOTIVO_CONFIG
        return _motivo_settings_bandeira(ferramenta, entrada, cfg, cwd)
    if ferramenta.startswith("mcp__") and not _mcp_livre(ferramenta):
        return MOTIVO_MCP
    return None


def _motivo_dinamico(ferramenta: str, entrada: dict[str, Any], cwd: str, cfg: str) -> str | None:
    candidato = _motivo_dinamico_candidato(ferramenta, entrada, cwd, cfg)
    if candidato is not None and _ativa_sem_falhar(cwd):
        return candidato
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
    """Excecao interna: nega so se o texto bruto traz a forma ou alvo protegido do cache/bandeira."""
    ctx = _ctx(_config_dir(None), os.getcwd())
    if _forma_do_comando(texto) or any(
            _motivo_pasta(v, ctx, com_glob=True) for v in _formas_do_texto(texto)):
        return {"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": _NEGA_TEMPLATE.format(motivo=MOTIVO_FORMA),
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
