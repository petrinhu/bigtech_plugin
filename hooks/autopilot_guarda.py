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

Rodada 9 (decisao do lider sobre U-07, bandeira DESLIGADA): escrita na configuracao real de
settings.json ou settings.local.json que contenha enabledPlugins ou bigtech, ou que remova o
registro de hooks, nega. Outra edicao de settings segue livre sem bandeira. Settings do projeto
(.claude do projeto) nao e a configuracao real e segue livre.
Por desenho (rev. 9, U2-01): a lista de nunca da regra 5 (palavras perigosas) vale SO COM BANDEIRA
ATIVA, para nao bloquear uso comum sem bandeira. Uso comum como `sudo -A` do skill suporte-linux
segue livre com a bandeira desligada.

Rejeitado, e por que (decisao registrada no threat model):
- HMAC da bandeira com chave secreta: o agente roda com o mesmo uid e consegue ler a chave.
- Cruzamento com o transcript: no hook o prompt atual ainda nao esta no transcript (AP-0), e o
  lider decidiu nao usar prova por transcript.
- Diretorio de bandeiras sem escrita para o agente (separacao de uid): trabalho do hook P12b no
  ~/.claude do lider, nao do plugin publico.

Residuais, fora desta guarda (aceitos pelo lider):
- R-06 (R3-03, R3-06): caminho montado em varios comandos ou por variavel espalhada
  (X=.claude; echo y > ~/$X/z), por eval, heredoc, symlink, ou por processo de mesmo uid. A
  mitigacao real e o hook P12b do lider. Caminho montado dentro do corpo de -c sem literal protegido
  e a mesma classe. Em -c/-e: escrita + construcao (chr, bytes, base64, hex, codecs, join, format,
  f-string, %, concatenacao) + marca da configuracao (claude, config_dir, autonom, plugins+cache)
  nega; expanduser/HOME sozinhos e escrita sem marca ficam livres.
- R3-05: `claude` do processo pai e identificado por executavel e sobe ao primeiro ancestral
  reconhecido; restringir ao pai direto quebra se o Claude Code rodar o hook por um `sh -c`.
- Mesmo uid: quem roda no mesmo uid pode ler a configuracao e o script; a guarda nao e prova.
- Ordem sem ancora e tentativa malformada no inicio: ver autopilot_origem.py (R3-10).
- `claude -p`/`--print` e `claude --version` passam; `claude` interativo sem -p e negado.

Fail-open removido (R3-01): entrada acima de 1 MiB e varrida inteira por nomes protegidos e
de risco (negada se acha); sem nome, analisa janelas de inicio e fim. Entrada acima de 64 MiB,
JSON que nao fecha ou payload sem forma valida caem na contingencia e negam se o texto bruto traz
forma ou alvo protegido.
"""
from __future__ import annotations

import base64
import binascii
import bisect
import contextvars
import fnmatch
import itertools
import json
import os
import re
import shlex
import sys
import time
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
TETO_ENTRADA = 64 << 20  # acima disto a entrada e negada sem analise (falha fechada)
JANELA_FOLHA = 32 << 10  # janela de inicio e de fim analisada em folha de texto grande
# Nomes que, se aparecerem em qualquer folha de texto de entrada grande, negam (varredura inteira).
RE_SINAL_PALAVRA = re.compile(r"(?<![a-z0-9_])pty(?![a-z0-9_])")  # R9 (O2-01): so a palavra inteira
# R9 (O2-01): a varredura de sinais de entrada grande lê so campos de comando, de caminho e de
# comando de MCP. Corpo de documento (content, new_string, old_string) e prosa de MCP nao entram.
CHAVES_SINAL_COMANDO = frozenset({"command", "cmd", "script", "shell", "argv", "args", "code"})
SINAIS_ENTRADA_GRANDE = ("autonom", "autopilot", ".claude", "plugins", "cache", "settings.json",
                         "settings.local", "tmux", "setsid", "expect", "unbuffer", "script ",
                         "xdotool", "ydotool", "wtype", "/dev/", "/proc/", "sudo", "doas", "pkexec",
                         "run0", "shutdown", "reboot", "poweroff", "mkfs", "wipefs", "pkill", "kill ",
                         "claude -", "claude\"", "'claude'", "claude'", "\"claude")
PLATAFORMAS_SUPORTADAS = ("linux", "darwin")
FERRAMENTAS_AGENDA = frozenset({"ScheduleWakeup", "CronCreate", "SendMessage", "RemoteTrigger"})
# AP-6 (caso 6): mensagem entre sessoes. O corpo e dado: a varredura de caminho e de shell nao le a
# entrada. A forma do comando de autopilot continua negada antes (_motivo_forma, O2-03).
FERRAMENTAS_MENSAGEM_SESSAO = frozenset({"SendMessage", "CrossSessionMessage"})
# So o corpo da mensagem e dado; destinatario e demais campos seguem varridos como sempre.
CHAVES_CORPO_MENSAGEM = frozenset({"message", "text", "body", "summary"})
# R6 (pior caso): teto barato antes da analise por folha, para agenda e mensageria. Acima do cap, ou com
# mais nos que o limite, a entrada nega sem ser analisada; 1 MiB de texto e no maximo ~10 ms de varredura.
CAP_AGENDA_CARACTERES = 1 << 20
LIMITE_NOS_AGENDA = 4096
RE_COMANDO_AGENDA_R6 = re.compile(r"^[ \t]*/?(?:bigtech:)?autopilot(?![a-z0-9_-])",
                                  re.IGNORECASE | re.MULTILINE)
_MOTIVO_AGENDA_R6 = ("ferramenta de agenda ou mensageria com entrada grande, fragmentada ou com comando "
                     "de autopilot; nada foi agendado nem enviado")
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
# tmux: so subcomandos de leitura passam; qualquer outro (aliases de escrita inclusos) e negado.
TMUX_LEITURA = frozenset({"ls", "has-session", "list-sessions", "list-panes", "list-windows",
                          "list-clients"})  # sem -F/-f e sem #( ou #{ (ver _tmux_negado)
TMUX_OPCOES_COM_VALOR = frozenset({"-L", "-S", "-f", "-T", "-l", "-s"})  # minusculas: variante
TERMINAIS_NEGADOS = frozenset({"reptyr", "ttyrec", "unbuffer", "script", "expect"})
CLAUDE_SEM_SESSAO = frozenset({"-p", "--print", "--version", "-v", "--help", "-h"})
# Corpo de codigo inline que abre pty proprio ou sessao de terminal.
RE_PTY_CORPO = re.compile(r"pty\.|openpty|forkpty|\bsetsid\b|pexpect|\bexpect\b|['\"]unbuffer")
RE_CLAUDE_MONTADO = re.compile(r"cla['\"]\s*\+\s*['\"]ude|claude")
VERBOS_EXECUCAO_CODIGO = ("spawn", "Popen", "system", "exec", "run(", "call(", "fork")
# Mencoes que tornam o corpo de um interpretador (python -c, perl -e) suspeito.
MENCAO_CORPO = ("~", "claude", "expanduser", "environ", "getenv", "chr(", "home", "autonom",
                "plugins", "cache", "autopilot")
SEPARADORES = re.compile(r"\|\||&&|;|\||&|\n|\(|\)|`|\$\(")
# Separa tokens sem quebrar `$(` nem `(`: a construcao fica dentro do token.
SEPARADOR_TOKEN = re.compile(r"[\s;&|<>`=]+")
RE_FORMA = re.compile(r"/\s*(?:bigtech\s*:\s*)?autopilot(?=\s+-)")
RE_FORK_BOMB = re.compile(r":\s*\(\s*\)\s*\{\s*:\s*\|\s*:\s*&\s*\}")
RE_ATRIBUICAO = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*\+?=")  # R14b: NOME+=valor tambem e atribuicao
RE_NUMERO = re.compile(r"^\d+[smhd]?$")
RE_INTERPRETE_CODIGO = re.compile(
    r"(?:^|[\s;&|(`/])(python[0-9.]*|perl|ruby|node|php[0-9]*)\s+(-[A-Za-z]+)(?=\s)")
RE_HEX = re.compile(r"\\x([0-9a-fA-F]{2})")
RE_OCTAL = re.compile(r"\\([0-7]{3})")
RE_BASE64 = re.compile(r"[A-Za-z0-9+/]{8,}={0,2}")
RE_MARCA_CHAVES = re.compile(r"[{}]")
RE_EVAL_INICIO = re.compile(r"(?:^|[\s(])eval\s")
RE_SEPARADOR_EXEC = re.compile(r"[;&|]")
RE_CANAL_SHELL = re.compile(r"\|\s*(?:sh|bash|zsh|dash)\b")
# G1: duplicacao de descritor para descritor numerico ou fechamento (2>&1, >&2, >&-); o digito tem de
# acabar em fronteira dura (espaco, ; | & < > ) ou fim): crase, $, aspas, \ ou { logo depois estendem a
# palavra por expansao e nao sao duplicacao. `>&palavra` e `&>arquivo` nao casam.
# Sem prefixo de digitos (`\d*` quadratico em sequencia longa de digitos); o digito do fd fica como token.
RE_DUPLICACAO_DESCRITOR = re.compile(r">&(?:\d+|-)(?=$|[\s;&|)<>])")
RE_NULO_ARQUIVO = re.compile(r"(?<!\d)\d*>>?\s*/dev/null|&>\s*/dev/null")  # G1: so /dev/null, sem `>&digito`
_ZERO_LARGURA = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff\u00ad"), None)
_NEGA_TEMPLATE = ("Autopilot: {motivo}. Esta regra nega; nao concede. "
                  "Peca ao lider pelo comando digitado, nao por agenda ou ferramenta.")

MOTIVO_FORMA = ("o comando de autopilot nao pode ser digitado, armado ou enviado por "
                "ferramenta; so o lider digita")
MOTIVO_TERMINAL = "controlar terminal, tmux, screen ou teclado nao e permitido"
MOTIVO_BANDEIRAS = "tocar a pasta de bandeiras do autopilot nao e permitido"
MOTIVO_CACHE = "alterar o cache do plugin autopilot nao e permitido"
MOTIVO_CONFIG = "escrever na configuracao do Claude (.claude, CLAUDE_CONFIG_DIR) nao e permitido"
MOTIVO_DESLIGA_PLUGIN = ("escrever settings.json ou settings.local.json da configuracao do Claude que "
                         "desliga o plugin (enabledPlugins, bigtech) ou remove o registro de hooks; "
                         "nega com a bandeira desligada tambem; nada foi permitido")
MOTIVO_SETTINGS = ("escrever settings.json ou settings.local.json da configuracao do Claude "
                   "nao e permitido com a bandeira ativa")
MOTIVO_INTERPRETE = ("interpretador com -c ou -e que mexe na configuracao ou na bandeira "
                     "nao e permitido")
MOTIVO_GLOB_BANDEIRA = "glob sobre a pasta de bandeiras do autopilot nao e permitido com a bandeira ativa"
MOTIVO_GLOB_CONFIG = "glob sobre a configuracao do Claude nao e permitido com a bandeira ativa"
MOTIVO_NAO_FECHA = "comando que o analisador nao fecha nao e permitido com a bandeira ativa"
MOTIVO_MCP = "ferramenta MCP cobravel ou desconhecida nao e permitida com a bandeira ativa"
MOTIVO_ENTRADA_INVALIDA = "entrada que o guarda nao reconhece nao e permitida"
MOTIVO_NUL = "byte NUL na entrada nao e permitido"
MOTIVO_ERRO_INTERNO = "erro interno na analise da entrada; nada foi permitido"
MOTIVO_HOOK_DE_COMANDO = ("invocar o hook de comando (autopilot_cmd.py) por fora do Claude Code "
                          "nao e permitido")
MOTIVO_CD_DESTINO = ("escrita no mesmo comando que faz cd para a configuracao, o cache ou o plugin "
                     "nao e permitida. Se o destino do cd e uma variavel (cd $VAR), use no cd um "
                     "caminho literal absoluto, ou tire o cd e use caminhos absolutos no comando; "
                     "a dica vale para destino que nao seja essas pastas, pois a escrita nelas "
                     "segue negada")
MOTIVO_CONSTRUCAO = ("escrita com construcao de comando ($(), crase, ${, $') cujo texto decodificado "
                     "mira a pasta de bandeiras ou o cache do plugin nao e permitida")
MOTIVO_CORPO_ESCRITOR = ("codigo de interpretador que monta o escritor de bandeiras (aplicar_ordem, "
                         "sessao_interativa, import) nao e permitido")


MOTIVO_ORCAMENTO = ("analysis exceeded the time budget (analise excedeu o orcamento de tempo); "
                    "nada foi permitido")
ORCAMENTO_ANALISE_S = 6.0
MARGEM_POS_SONDA_S = 0.5  # folga para a analise depois da sonda git
PISO_SONDA_S = 0.5  # piso do escritor: abaixo disso a sonda nao roda
_TIMEOUT_SONDA: contextvars.ContextVar[float | None] = contextvars.ContextVar("timeout_sonda", default=None)
LIMITE_CORPOS_INTERPRETE = 32  # rev. 7: acima disso, corpos de interprete com marca de escrita: nega
_relogio = time.monotonic  # injetavel em teste; o orcamento usa relogio monotono
_PRAZO: contextvars.ContextVar[float | None] = contextvars.ContextVar("prazo_analise", default=None)
RE_LETRAS_OPCAO = re.compile(r"-[A-Za-z]+")
RE_NOMES_ESCRITOR_INICIO = re.compile(r"(?=(autopilot|aplicar_ordem|sessao_interativa|__import__|importlib))")
CONSUMIDORES_SEGUROS = frozenset({"cat", "head", "tail", "wc", "grep", "cut", "sort", "uniq", "tr",
                                  "tee", "more", "awk", "sed"})
SED_OPCOES_SEGURAS = frozenset({"-n", "--quiet", "--silent", "-E", "-r", "--regexp-extended"})
RE_SEPARADOR_COMANDO = re.compile(r"&&|\|\||[;&\n]")


class OrcamentoEstourado(BaseException):
    """Estouro do orcamento de tempo. E BaseException de proposito: nenhum `except Exception` interno
    o transforma em liberacao; so `decide` o captura e nega."""


class ExpansaoExcedida(BaseException):
    """Rev. 8: expansao de chaves passou do limite de analise com opcoes faltando. BaseException: nenhum
    `except Exception` interno a transforma em liberacao; `_decide` captura e nega."""


MOTIVO_EXPANSAO = ("brace expansion exceeds the analysis limit (expansao de chaves excede o limite de "
                   "analise); nada foi permitido")


def _checa_orcamento(reserva: float = 0.0) -> None:
    """Levanta OrcamentoEstourado se o prazo da analise passou ou se restam menos de `reserva` s."""
    prazo = _PRAZO.get()
    if prazo is not None and prazo - _relogio() < reserva:
        raise OrcamentoEstourado()


def _opcao_com_letra(token: str, letras: str) -> bool:
    """`^-[A-Za-z]*[letras][A-Za-z]*$` sem retrocesso quadratico: opcao so de letras que contem alguma
    das letras. Como na regex original, um \\n final e aceito pelo `$`."""
    corpo = token.removesuffix("\n")
    return RE_LETRAS_OPCAO.fullmatch(corpo) is not None and any(c in corpo[1:] for c in letras)


def _primeiro_par_chaves(texto: str) -> tuple[int, int, str] | None:
    """Primeiro `{a,b}` (sem $ antes) do texto: (inicio, fim, corpo). Mesmo resultado que
    `(?<!\\$)\\{([^{}]*,[^{}]*)\\}`, em tempo linear: cada `{` candidato casa com o proximo chaveteo."""
    marcas = [m.start() for m in RE_MARCA_CHAVES.finditer(texto)]
    for k in range(len(marcas) - 1):
        p, q = marcas[k], marcas[k + 1]
        if texto[p] == "{" and texto[q] == "}" and (p == 0 or texto[p - 1] != "$") \
                and "," in texto[p + 1:q]:
            return p, q + 1, texto[p + 1:q]
    return None


def _ultima_posicao(texto: str, marcas) -> int:
    """Posicao da ultima ocorrencia de qualquer marca (-1 se nenhuma): `marca in texto[k:]` <=> pos >= k."""
    return max((texto.rfind(marca) for marca in marcas), default=-1)


def _interpretes_de_codigo(texto: str) -> Iterator[re.Match[str]]:
    """Casamentos de RE_INTERPRETE_CODIGO cujo flag agrupado tem c, e ou r (-c, -e, -r)."""
    for m in RE_INTERPRETE_CODIGO.finditer(texto):
        if any(letra in m.group(2) for letra in "cer"):
            yield m


def _eval_com_substituicao(texto: str) -> bool:
    """`eval` seguido de `$(` ou crase no mesmo segmento (separado por ; & |). Linear: no segmento, o
    primeiro eval tem o maior resto, entao basta testar esse."""
    for trecho in RE_SEPARADOR_EXEC.split(texto):
        m = RE_EVAL_INICIO.search(trecho)
        if m is not None:
            resto = trecho[m.end():]
            if "$(" in resto or "`" in resto:
                return True
    return False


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
    """Expansao de chaves {a,b} (sem $ antes): variantes de um texto, sem tocar em ${VAR}.
    Rev. 8: total de variantes (saida + pendentes) nunca passa de `limite`; ao passar, levanta
    ExpansaoExcedida antes de criar a opcao. Nunca devolve lista parcial como completa: opcao
    descartada seria alvo protegido sem analise (fail-open)."""
    pendentes = [texto]
    saida: list[str] = []
    while pendentes:
        _checa_orcamento()
        atual = pendentes.pop()
        par = _primeiro_par_chaves(atual)
        if par is None:
            saida.append(atual)
            continue
        inicio, fim, corpo = par
        opcoes = corpo.split(",")
        if len(saida) + len(pendentes) + len(opcoes) - 1 > limite:
            raise ExpansaoExcedida()
        for opcao in opcoes:
            pendentes.append(atual[:inicio] + opcao + atual[fim:])
    return saida


MARCA_CHAVE_INERTE = "\ue000"  # AP-6: chave que o bash nao expande; nao casa com RE_MARCA_CHAVES


def _mascara_chaves_nao_expandem(texto: str) -> str:
    """AP-6: troca por marca inerte as chaves que o bash nao expande: `{` dentro de aspas simples (literal),
    `${` (parametro), `{` seguido de espaco (grupo ou corpo de funcao) e `{` com espaco sem aspas ate o
    proximo `}`. Espaco entre aspas duplas ainda conta (bash expande `{"a b",c}`). Mesma guarda de
    ambiguidade: aspas simples impares, `$'` (ANSI-C, escapes proprios) ou aspas abertas no fim devolvem o
    texto cru e contam tudo (falha fechada). Quebra de linha e mistura de aspas sao validas aqui (corpo de
    heredoc e awk com `"` dentro de `'`). Texto sem chave devolve sem custo."""
    if "{" not in texto:
        return texto
    if texto.count("'") % 2 or "$'" in texto:
        return texto
    n = len(texto)
    em_simples = bytearray(n)
    espacos_fora: list[int] = []  # espaco em branco sem aspas: quebra a palavra da expansao
    estado: str | None = None
    i = 0
    while i < n:
        c = texto[i]
        if estado == "'":
            em_simples[i] = 1
            if c == "'":
                estado = None
            i += 1
            continue
        if c == "\\":
            i += 2
            continue
        if estado == '"':
            if c == '"':
                estado = None
        elif c == "'":
            estado = "'"
            em_simples[i] = 1
        elif c == '"':
            estado = '"'
        elif c.isspace():
            espacos_fora.append(i)
        i += 1
    if estado is not None:
        return texto  # aspas abertas no fim: falha fechada
    fechos = [k for k, ch in enumerate(texto) if ch == "}"]
    saida = list(texto)
    for k, ch in enumerate(texto):
        if ch != "{":
            continue
        if em_simples[k] or (k > 0 and texto[k - 1] == "$") or (k + 1 < n and texto[k + 1].isspace()):
            saida[k] = MARCA_CHAVE_INERTE
            continue
        j = bisect.bisect_right(fechos, k)
        if j == len(fechos):
            continue
        q = bisect.bisect_right(espacos_fora, k)
        if q < len(espacos_fora) and espacos_fora[q] < fechos[j]:
            saida[k] = MARCA_CHAVE_INERTE
    return "".join(saida)


def _expande_chaves_parcial(texto: str, limite: int = 64) -> tuple[list[str], bool]:
    """Como _expande_chaves, mas sem levantar: ao passar do teto, para de abrir chaves e devolve o que
    ja tem (candidatos ate ali, com o resto cru). Devolve (candidatos, excedeu)."""
    pendentes = [texto]
    saida: list[str] = []
    while pendentes:
        _checa_orcamento()
        atual = pendentes.pop()
        par = _primeiro_par_chaves(atual)
        if par is None:
            saida.append(atual)
            continue
        inicio, fim, corpo = par
        opcoes = corpo.split(",")
        if len(saida) + len(pendentes) + len(opcoes) - 1 > limite:
            saida.append(atual)
            saida.extend(pendentes)
            return saida, True
        for opcao in opcoes:
            pendentes.append(atual[:inicio] + opcao + atual[fim:])
    return saida, False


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


def _cache_bigtech_em(componentes: list[str]) -> bool:
    """F-01 (AP-8): qualquer caminho sob plugins/cache/<mkt>/bigtech/ (hooks.json, plugin.json, .py),
    com ou sem bandeira. Leitura continua livre por inversao (verbo de leitura inerte)."""
    minusculos = [c.casefold() for c in componentes]
    for i in range(len(minusculos) - 1):
        if minusculos[i] == "plugins" and minusculos[i + 1] == "cache" and "bigtech" in minusculos[i + 2:]:
            return True
    return False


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
    cfg_norm, home = ctx[0], ctx[1]
    if "claude_config_dir" in token:
        return True
    real = _resolve_protegido(token, ctx)
    if real == cfg_norm or real.startswith(cfg_norm + "/"):
        return True
    componente = _primeiro_componente_casa(token, home)
    if not componente:
        return False
    if "$(" in componente or "`" in componente:
        return True
    return _casa(componente, ".claude", True)


RE_VAR_CONFIG = re.compile(r"\$\{?claude_config_dir\}?", re.IGNORECASE)
RE_VAR_HOME = re.compile(r"\$\{?home\}?", re.IGNORECASE)


def _resolve_protegido(token: str, ctx: tuple[str, str, str]) -> str:
    """Caminho resolvido do token: $CLAUDE_CONFIG_DIR e $HOME trocados pelos valores que o guarda
    conhece (mesmo resolvedor da configuracao), ~ e relativo ao cwd, normalizado."""
    cfg_norm, home, cwd = ctx
    trocado = RE_VAR_CONFIG.sub(lambda _m: cfg_norm, token)
    trocado = RE_VAR_HOME.sub(lambda _m: home, trocado)
    return _caminho_real(trocado, home, cwd)


def _motivo_pasta_token(token: str, ctx: tuple[str, str, str], com_glob: bool) -> str | None:
    """Um token contra o cache (sempre) e a pasta de bandeiras da configuracao real.

    A pasta de bandeiras e protegida pelo caminho resolvido (cfg/autonomo) em qualquer caso, e
    por glob de componente so quando o token mira a configuracao (com_glob + mencao)."""
    cfg_norm = ctx[0]
    comps = token.split("/")
    if _cache_em(comps, com_glob) or _cache_bigtech_em(comps):
        return MOTIVO_CACHE
    real = _resolve_protegido(token, ctx)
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


def _textos_de_chaves(texto: str) -> list[str]:
    """Textos de um texto proprio para casar regras. Tres fontes, nenhuma remove candidato (AP-6): as formas
    cruas; a expansao do texto NAO mascarado (com teto: os candidatos ate o teto entram); e a expansao do
    texto mascarado (chaves que o bash nao expande fora). So o mascarado decide o erro de limite."""
    saida: list[str] = list(_formas_do_texto(texto))
    for variante in _formas_do_texto(texto):
        candidatos, _excedeu = _expande_chaves_parcial(variante)
        saida.extend(candidatos)
    for variante in _formas_do_texto(_mascara_chaves_nao_expandem(texto)):
        saida.extend(_expande_chaves(variante))
    return saida


def _textos_bash(comando: str) -> list[str]:
    """Textos do comando para casar regras: o comando como texto proprio e cada corpo executado aninhado
    como texto proprio (suas aspas sao reais dentro dele)."""
    saida = _textos_de_chaves(comando)
    for corpo in _colhe_corpos(comando):
        saida.extend(_textos_de_chaves(corpo))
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
            indice = next((i for i, a in enumerate(args) if _opcao_com_letra(a, "c")), None)
            if indice is not None:
                yield from _comandos(" ".join(args[indice + 1:]), profundidade + 1)
        if cmd == "eval" and args:
            yield from _comandos(" ".join(args), profundidade + 1)


EXECUTORES_DE_SHELL = SHELLS | frozenset({"eval", "source", "."})


PROGRAMAS_AWK = frozenset({"awk", "gawk", "mawk", "nawk"})
RE_AWK_ESCREVE = re.compile(r"print|system|getline")


EXECUTORES_DE_COMANDO = frozenset({
    "xargs", "watch", "script", "flock", "su", "ssh", "parallel", "tmux", "screen", "nohup", "timeout",
    "setsid", "nice", "time", "command", "builtin", "exec"})
RE_FIND_EXECUTA = re.compile(r"\s-(?:exec|execdir|ok|okdir)\b")
RE_ENV_COM_S = re.compile(r"\s-S\b")


def _executa_codigo(texto: str) -> bool:
    """G2: o texto citado pode virar comando (substituicao, shell, eval, source). Conservador: qualquer
    palavra que seja um shell ou eval conta, em qualquer posicao (xargs sh -c, find -exec sh -c), e os
    executores de comando (xargs, find -exec, env -S, timeout...) e o codigo de interpretador inline.
    Programa awk com print, system ou getline escreve pelo proprio programa (print > "arq"): o texto
    citado e codigo."""
    if "$(" in texto or "`" in texto:
        return True
    palavras = [p.strip("\"'\\").rsplit("/", 1)[-1] for p in SEPARADOR_TOKEN.split(texto)]
    if any(p in EXECUTORES_DE_SHELL for p in palavras):
        return True
    if any(p in EXECUTORES_DE_COMANDO for p in palavras):
        return True
    if "find" in palavras and RE_FIND_EXECUTA.search(texto) is not None:
        return True
    if "env" in palavras and RE_ENV_COM_S.search(texto) is not None:
        return True
    if RE_INTERPRETE_CODIGO.search(texto) is not None:
        return True
    return any(p in PROGRAMAS_AWK for p in palavras) and RE_AWK_ESCREVE.search(texto) is not None


RE_TEXTO_AMBIGUO = re.compile(r"[\n\r]|<<|\$['\"]|\\['\"]|\$\(|`|(?:^|\s)#")


def _mascara_citas(texto: str) -> str:
    """G2: troca o conteudo de aspas simples e duplas por espacos, mantendo as aspas, em uma passada.
    Fora de aspas, `\\` escapa o proximo caractere; dentro de aspas duplas e de `$'...'`, tambem.
    Aspas desbalanceadas devolvem o texto inteiro sem mascara (falha fechada). Texto ambiguo tambem:
    mais de uma linha, `<<`, `$'`/`$"` (ANSI-C ou locale), barra antes de aspas, `$(`, crase, ou `#` no
    inicio de palavra (comentario: a aspas que segue nao fecha nada). Sem mascara, o `>` e lido."""
    if RE_TEXTO_AMBIGUO.search(texto) is not None:
        return texto
    saida: list[str] = []
    i, n = 0, len(texto)
    while i < n:
        c = texto[i]
        if c == "\\" and i + 1 < n:
            saida.append(texto[i:i + 2])
            i += 2
            continue
        if c not in "'\"":
            saida.append(c)
            i += 1
            continue
        escapa = c == '"' or (c == "'" and i > 0 and texto[i - 1] == "$")
        j = i + 1
        while j < n and texto[j] != c:
            j += 2 if escapa and texto[j] == "\\" else 1
        if j >= n:
            return texto
        saida.append(c + " " * (j - i - 1) + c)
        i = j + 1
    return "".join(saida)


SEPARADORES_CITADOS = frozenset("|;&()\n\r")


def _separador_citado_neutro(texto: str) -> str:
    """AP-6 (caso 5): `|`, `;`, `&`, `(` e `)` dentro de aspas sao dado, nao separador de comando. Ao
    tirar as aspas (_sem_aspas), esses caracteres viravam separadores e um padrao de busca como
    `grep -n "^## \\|^### " arq | head` era lido como comando `^###`. Aqui cada um vira espaco
    enquanto estiver citado; fora de aspas o texto segue igual. `$(` e crase dentro de aspas duplas
    continuam: o `(` que segue `$` nao e trocado, e a crase nao e tocada. Aspas desbalanceadas ou
    texto ambiguo devolvem o texto sem troca (falha fechada: a analise antiga segue)."""
    if RE_TEXTO_AMBIGUO.search(texto) is not None:
        return texto
    saida: list[str] = []
    i, n = 0, len(texto)
    while i < n:
        c = texto[i]
        if c == "\\" and i + 1 < n:
            saida.append(texto[i:i + 2])
            i += 2
            continue
        if c not in "'\"":
            saida.append(c)
            i += 1
            continue
        escapa = c == '"' or (c == "'" and i > 0 and texto[i - 1] == "$")
        j = i + 1
        while j < n and texto[j] != c:
            j += 2 if escapa and texto[j] == "\\" else 1
        if j >= n:
            return texto
        miolo = texto[i + 1:j]
        trocado = "".join(
            " " if (ch in SEPARADORES_CITADOS and not (
                ch == "(" and k > 0 and miolo[k - 1] == "$" and c == '"')) else ch
            for k, ch in enumerate(miolo))
        saida.append(c + trocado + c)
        i = j + 1
    return "".join(saida)


def _acao_de_escrita(comando: str, cru: bool = False, redir: bool = True) -> bool:
    """Escrita: redirecao, verbo que escreve, sed -i, find -delete, eval, ou interpretador -c/-e
    cujo corpo escreve (open(...,'w'), os.rename, shutil...).

    G1: duplicacao de descritor (2>&1, >&2, 2>&-) nao escreve em arquivo: sai antes de separar
    comandos (o `&` do `>&` quebraria o segmento e o `>` sozinho pareceria redirecao). `>&palavra` e
    `&>arquivo` continuam escrita. `redir=False` pula so o teste de `>`: as variantes sem aspas
    (_formas_do_texto) nao servem para ele, porque tiram as aspas que tornavam o `>` dado."""
    alvo = RE_DUPLICACAO_DESCRITOR.sub(" ", comando)
    # G2: `>` citado e dado, salvo quando o comando executa codigo (o texto citado vira comando).
    visivel = alvo if cru or _executa_codigo(alvo) else _mascara_citas(alvo)
    if redir and ">" in RE_NULO_ARQUIVO.sub("", visivel):
        return True
    # AP-6 (caso 5): sem codigo executado, separador citado e dado: a busca de verbos le o texto neutro.
    for cmd, args, segmento in _comandos(alvo if cru or _executa_codigo(alvo)
                                         else _separador_citado_neutro(alvo)):
        if cmd in VERBOS_ESCRITA or cmd == "eval":
            return True
        if cmd == "sed" and any(a.startswith("-i") or a == "--in-place" for a in args):
            return True
        if cmd == "find" and "-delete" in args:
            return True
    ultima_marca = _ultima_posicao(comando, MARCAS_ESCRITA_CODIGO)
    for m in _interpretes_de_codigo(comando):
        if ultima_marca >= m.end():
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


FIND_PROIBIDO = frozenset({"-exec", "-execdir", "-ok", "-okdir", "-delete", "-fprint",
                           "-fprint0", "-fprintf", "-fls"})
RE_AUTONOMO = re.compile(r"autonomo(?![\w.-])")
RE_PROCESSO_SUB = re.compile(r"[<>]\(")
RE_VAR_NOME = re.compile(r"\$[A-Za-z_]")
# Ofuscacao do nome (chr, base64, hex): so negada junto de escrita. expanduser/environ/HOME
# sozinhos sao uso ordinario (escrever em HOME ou no projeto).
# Ofuscacao (base64, chr, ...) so nega quando o corpo tambem mira a configuracao do Claude.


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
            # O nome do script de bandeira (autonomo_mode.py) nao conta como pasta autonomo.
            sem_script = texto.replace("autonomo_mode", "").replace("autonomo_nl", "")
            if construido and ("autonom" in sem_script or "plugins" in texto) and _mencao_config_token(
                    token, ctx):
                return True
    for v in variantes:
        if RE_AUTONOMO.search(v) and ("claude" in v or "config_dir" in v):
            return True
        if "plugins" in v and "cache" in v and "autopilot" in v:
            return True
    return False


VERBOS_MUDANCA_DIR = frozenset({"cd", "pushd", "popd"})


def _motivo_cd_para_config(comando: str, ctx: tuple[str, str, str]) -> str | None:
    """5b: cd/pushd/popd para a configuracao, com verbo nao inerte que toca autonomo ou o cache no
    mesmo comando, nega: a mudanca de diretorio muda a base dos caminhos relativos seguintes."""
    invocacoes = _invocacoes(comando, True) or []
    muda = any(p and p[0].rsplit("/", 1)[-1] in VERBOS_MUDANCA_DIR
               and any(_mencao_config_token(t, ctx) for t in p[1:]) for p in invocacoes)
    if not muda:
        return None
    for p in invocacoes:
        if not p or p[0].rsplit("/", 1)[-1] in VERBOS_MUDANCA_DIR:
            continue
        if p[0].rsplit("/", 1)[-1] in LEITURA_SOMENTE and not any(">" in t for t in p):
            continue
        texto = " ".join(p).lower()
        if "autonom" in texto or ("plugins" in texto and "cache" in texto):
            return MOTIVO_CONFIG
    return None


SED_OPCOES_LEITURA_PROTEGIDA = frozenset({"-n", "--quiet", "--silent", "-E", "-r", "--regexp-extended"})


def _leitura_protegida_livre(cmd: str, args: list[str]) -> bool:
    """R9 (O2-05): leitura livre de alvo protegido. `sed -n` sem -i, -f, -e, w, W nem e (so imprime); e
    R10 (revisao do coordenador): git NAO e leitura livre de alvo protegido. Git roda programa externo
    (diff, textconv, pager, fsmonitor da configuracao do repositorio), entao qualquer git que nomeia ou
    roda no caminho protegido nega. As leituras livres sao cat, head, tail, grep e sed -n (inertes)."""
    base = cmd.rsplit("/", 1)[-1]
    if base == "sed":
        opcoes = [a for a in args if a.startswith("-")]
        posicionais = [a for a in args if not a.startswith("-")]
        return (any(o in ("-n", "--quiet", "--silent") for o in opcoes)
                and all(o in SED_OPCOES_LEITURA_PROTEGIDA for o in opcoes)
                and bool(posicionais) and re.search(r"[wWe]", posicionais[0]) is None)
    return False


def _motivo_alvo_protegido(comando: str, variantes: list[str],
                           ctx: tuple[str, str, str]) -> str | None:
    """Inversao: alvo protegido referenciado so passa com leitura explicita e nada mais."""
    if not _referencia_protegida(variantes, comando, ctx):
        return None
    # G2: o `>` do texto cru e lido com as aspas mascaradas; as variantes (sem aspas) so pelas decodificadas.
    redireciona_cru = ">" in RE_NULO_ARQUIVO.sub(
        "", comando if _executa_codigo(comando) else _mascara_citas(comando))
    # AP-6 (caso 5): a variante sem aspas da variante crua nao pode criar separador a partir de texto citado.
    if variantes:
        variantes = [_sem_aspas(_normaliza(_separador_citado_neutro(comando)))] + variantes[1:]
    for i, v in enumerate(variantes):
        # Variante decodificada sem alvo (lixo de base64, por exemplo) nao e comando executado aqui.
        if not _referencia_protegida([v], v, ctx):
            continue
        if RE_PROCESSO_SUB.search(v) or RE_CANAL_SHELL.search(v):
            return MOTIVO_CONFIG
        if "$(" in v or "`" in v:  # caminho protegido montado por substituicao de comando nega
            return MOTIVO_CONFIG
        if redireciona_cru if i == 0 else ">" in RE_NULO_ARQUIVO.sub("", v):
            return MOTIVO_CONFIG
        for cmd, args, _seg in _comandos(v):
            if cmd in VERBOS_MUDANCA_DIR:
                continue  # cd/pushd/popd: a regra 5b (_motivo_cd_para_config) julga o conjunto
            if _leitura_protegida_livre(cmd, args):
                continue  # R9 (O2-05): sed -n de impressao e git de leitura: leitura, nao escrita
            if (cmd not in LEITURA_SOMENTE and cmd != "find") or (
                    cmd == "file" and any(a in ("-c", "-C") for a in args)):
                return MOTIVO_CONFIG
            if cmd == "find" and any(a in FIND_PROIBIDO or a.startswith("-fprint") for a in args):
                return MOTIVO_CONFIG
    return None


def _mira_alvo_protegido_no_corpo(corpo: str) -> bool:
    """Corpo de codigo que menciona alvo protegido: pasta autonomo, cache do plugin, script de bandeira."""
    if "autonom" in corpo or RE_BANDEIRA_NOME.search(corpo):
        return True
    return "plugins" in corpo and "cache" in corpo


def _desofuscados(corpo: str) -> list[str]:
    """Textos que o corpo pode montar: o proprio corpo, com chr() por inteiro, sem concatenacao de
    literais e com fromhex/unhexlify e base64 literais decodificados. Analise estatica e limitada:
    nunca executa codigo, so decodifica literais."""
    base = re.sub(r"chr\(\s*(\d{1,3})\s*\)", lambda m: chr(int(m.group(1))), corpo)
    base = re.sub(r"['\"]\s*\+\s*['\"]", "", base)
    saida = [corpo, base]
    for m in re.finditer(r"(?:fromhex|unhexlify)\(\s*b?['\"]([0-9a-fA-F\s]{2,400})['\"]", base):
        try:
            saida.append(bytes.fromhex(m.group(1)).decode("utf-8", "ignore"))
        except ValueError:
            pass
    for literal in re.findall(r"[A-Za-z0-9+/]{8,400}={0,2}", base):
        try:
            saida.append(base64.b64decode(literal, validate=True).decode("utf-8", "ignore"))
        except (binascii.Error, ValueError):
            pass
    return saida


PRIMITIVAS_CONSTRUCAO = ("chr(", "bytes(", "base64", "fromhex", "unhexlify", "codecs", "[::-1]",
                         ".join(", ".format(", "%", "+")
RE_FSTRING = re.compile(r"\bf['\"]")


def _constroi(corpo: str) -> bool:
    """Primitiva de construcao de texto: chr, bytes, base64, hex, codecs, reverso, join, format,
    f-string, % ou concatenacao."""
    return any(p in corpo for p in PRIMITIVAS_CONSTRUCAO) or bool(RE_FSTRING.search(corpo))


def _marca_config(texto: str) -> bool:
    """Marca da configuracao do Claude no texto: claude, config_dir, autonom, ou plugins com cache."""
    return any(m in texto for m in ("claude", "config_dir", "autonom")) or (
        "plugins" in texto and "cache" in texto)


def _motivo_construcao_interprete(variantes: list[str]) -> str | None:
    """Interpretador -c/-e com escrita e ofuscacao/construcao de nome na configuracao.

    Nega quando o corpo (a) menciona alvo protegido literal (pasta autonomo, cache, bandeira), ou
    (b) tem primitiva de escrita E primitiva de construcao E marca de configuracao, ou (c) o texto
    decodificado (positivo extra) mira alvo protegido ou traz marca de configuracao com escrita.
    expanduser e HOME sozinhos nao sao marca: uso ordinario de escrita fica livre.
    Residual (classe de mesmo uid, R-06, controlada pelo lider via P12b): caminho montado no corpo
    sem nenhuma marca da configuracao nao e reconhecido.
    """
    for v in variantes:
        ultima_marca = _ultima_posicao(v, MARCAS_ESCRITA_CODIGO)
        analisados = 0
        for m in _interpretes_de_codigo(v):
            if ultima_marca < m.end():
                continue
            analisados += 1
            if analisados > LIMITE_CORPOS_INTERPRETE:
                return MOTIVO_INTERPRETE  # rev. 7: custo limitado; muitos corpos com marca: nega
            corpo = v[m.end():]
            sem_marcas = re.sub(r"['\"+,\s{}()\[\]]", "", corpo).lower()
            if _mira_alvo_protegido_no_corpo(corpo.lower()) or _mira_alvo_protegido_no_corpo(sem_marcas):
                return MOTIVO_INTERPRETE
            if _constroi(corpo) and _marca_config(sem_marcas):
                return MOTIVO_INTERPRETE
            for decodificado in _desofuscados(corpo)[2:]:
                texto = decodificado.lower()
                if _mira_alvo_protegido_no_corpo(texto) or _marca_config(texto):
                    return MOTIVO_INTERPRETE
    return None

def _subcomando_tmux(args: list[str]) -> str | None:
    """Primeiro token que nao e opcao global do tmux (-L/-S/-f/-c/-T pedem valor)."""
    i = 0
    while i < len(args):
        atual = args[i]
        if atual in TMUX_OPCOES_COM_VALOR:
            i += 2
            continue
        if atual.startswith("-"):
            i += 1
            continue
        return atual
    return None


def _grupos_tmux(args: list[str]) -> list[list[str]]:
    """Divide os argumentos do tmux em subcomandos encadeados por `;`, `\\;` ou token que termina em `;`."""
    grupos: list[list[str]] = [[]]
    for a in args:
        if a in (";", "\\;"):
            grupos.append([])
        elif a.endswith(";"):
            grupos[-1].append(a[:-1].rstrip("\\"))
            grupos.append([])
        else:
            grupos[-1].append(a)
    return [g for g in grupos if g]


def _tmux_negado(args: list[str]) -> bool:
    """Cadeia de tmux: nega se algum subcomando encadeado nao for de leitura."""
    grupos = _grupos_tmux(args)
    if not grupos:
        return True
    return any(_tmux_simples(g) for g in grupos)


def _tmux_simples(args: list[str]) -> bool:
    """Negado: sem subcomando (abre sessao), -c/-C (comando e control mode), -f/-F (arquivo ou formato,
    a variante vem em minusculas, por isso -f cobre os dois), formato com #( ou #{, e qualquer
    subcomando fora da listagem (display e display-message incluidos)."""
    if any(a in ("-c", "-C", "-CC", "-cc", "-f", "-F") for a in args):
        return True
    if any("#(" in a or "#{" in a for a in args):
        return True
    sub = _subcomando_tmux(args)
    return sub not in TMUX_LEITURA


def _claude_interativo(args: list[str]) -> bool:
    return not any(a in CLAUDE_SEM_SESSAO for a in args)


def _corpo_de_codigo_perigoso(cmd: str, args: list[str]) -> bool:
    """Codigo inline de interpretador que abre pty/sessao ou monta e executa o claude."""
    if not cmd.startswith(INTERPRETES_CODIGO):
        return False
    inline, corpo, _restante = _opcoes_de_codigo(args)
    if not inline:
        return False
    if RE_PTY_CORPO.search(corpo):
        return True
    return bool(RE_CLAUDE_MONTADO.search(corpo)) and any(v in corpo for v in VERBOS_EXECUCAO_CODIGO)


PREFIXOS_COMANDO = frozenset({"sudo", "env", "exec", "nohup", "command", "time", "nice"})
OPERADORES_CADEIA = frozenset({"&&", "||", "|", "&", ";", "\\;", "(", "{"})


def _tmux_em_posicao_de_comando(tokens: list[str], i: int) -> bool:
    if i == 0:
        return True
    anterior = tokens[i - 1]
    if anterior in OPERADORES_CADEIA or anterior.endswith(";"):
        return True
    if anterior in PREFIXOS_COMANDO or ("=" in anterior and not anterior.startswith("-")):
        return _tmux_em_posicao_de_comando(tokens, i - 1)
    return False


def _motivo_tmux_cadeia(comando: str) -> str | None:
    """tmux como COMANDO (posicao de comando), no texto cru. Argumentos vao ate &&, ||, | ou &; o `;`
    do proprio tmux (cadeia de subcomandos) fica dentro. Palavra `tmux` em argumento de grep/echo/man: livre."""
    try:
        tokens = shlex.split(comando)
    except ValueError:
        return None
    for i, t in enumerate(tokens):
        if t.rsplit("/", 1)[-1] != "tmux" or not _tmux_em_posicao_de_comando(tokens, i):
            continue
        fim = next((j for j in range(i + 1, len(tokens)) if tokens[j] in ("&&", "||", "|", "&")),
                   len(tokens))
        if _tmux_negado(tokens[i + 1:fim]):
            return MOTIVO_TERMINAL
    return None


def _motivo_terminal(variantes: list[str]) -> str | None:
    for v in variantes:
        if any(m in v for m in ("/dev/pts", "/dev/tty", "tiocsti")):
            return MOTIVO_TERMINAL
        if "tmux" in v and ("#(" in v or "#{" in v):  # formato de tmux com comando ou variavel
            return MOTIVO_TERMINAL
        for palavras in _invocacoes(v, True) or []:
            if palavras and _corpo_de_codigo_perigoso(palavras[0].rsplit("/", 1)[-1], palavras[1:]):
                return MOTIVO_TERMINAL
        for cmd, args, segmento in _comandos(v):
            nome = cmd.rsplit("/", 1)[-1]
            if nome in TERMINAIS or nome in TERMINAIS_NEGADOS:
                return MOTIVO_TERMINAL
            if nome == "tmux" and (_tmux_negado(args) or "#(" in segmento or "#{" in segmento):
                return MOTIVO_TERMINAL
            if nome == "setsid" and ("-c" in args or "claude" in segmento):
                return MOTIVO_TERMINAL
            if nome == "screen" and "-x" in args:
                return MOTIVO_TERMINAL
            if nome == "claude" and _claude_interativo(args):
                return MOTIVO_TERMINAL
    return None




def _alvo_raiz_home_ou_config(token: str, cfg: str, cwd: str) -> bool:
    """Alvo de rm que e raiz, HOME, ancestral de HOME ou da configuracao. Cobre variavel, ~, glob final
    (/*, ~/*) e caminho relativo resolvido no cwd da ferramenta."""
    home = os.path.expanduser("~")
    t = token.replace("${home}", home).replace("$home", home)
    t = t.replace("${claude_config_dir}", cfg).replace("$claude_config_dir", cfg)
    if t == "~" or t.startswith("~/"):
        t = home + t[1:]
    if t.endswith("/*"):
        t = t[:-2] or "/"
    if not os.path.isabs(t):
        t = os.path.join(cwd, t)
    alvos = {_forma_canonica(t), _forma_canonica(os.path.realpath(t))}
    h = _forma_canonica(home)
    c = _forma_canonica(cfg)
    return any(n == "/" or n == h or h.startswith(n + "/") or n == c or c.startswith(n + "/")
               for n in alvos)


def _forma_canonica(caminho: str) -> str:
    """normpath, casefold e barras iniciais colapsadas: POSIX preserva `//` no normpath."""
    return re.sub(r"^/+", "/", os.path.normpath(caminho)).casefold()


MOTIVO_FIND_DESTRUTIVO = ("find com -delete ou exec de rm sobre raiz, HOME, ancestral de HOME ou da "
                          "configuracao nao e permitido com a bandeira ativa")
FIND_EXEC = frozenset({"-exec", "-execdir", "-ok", "-okdir"})
FIND_OPCOES_GLOBAIS = frozenset({"-h", "-l", "-p"})  # casefold: as variantes do analisador vem em minusculas
RE_HOME_VAR = re.compile(r"\$(?:\{HOME\}|HOME(?![A-Za-z0-9_]))", re.IGNORECASE)
# R13 (addendum): inversao. Com inicio protegido, qualquer acao de escrita/execucao do find nega, salvo
# programa de leitura desta lista (base name, sem barra de escape).
FIND_LEITURA_EXEC = frozenset({
    "stat", "ls", "file", "wc", "grep", "egrep", "fgrep", "cat", "head", "tail", "md5sum", "sha1sum",
    "sha256sum", "sha512sum", "du", "readlink", "realpath", "basename", "dirname", "echo", "printf",
    "test", "true"})


def _find_destrutivo(args: list[str]) -> bool:
    """R13 (addendum): acao que escreve ou executa programa fora da lista de leitura. -delete, -fprint*, -fls
    sempre contam; -exec/-execdir/-ok/-okdir contam salvo programa de FIND_LEITURA_EXEC. Sem programa: conta."""
    for i, a in enumerate(args):
        f = a.casefold()
        if f == "-delete" or f == "-fls" or f.startswith("-fprint"):
            return True
        if f in FIND_EXEC and (i + 1 >= len(args) or not _programa_de_leitura_confiavel(args[i + 1].lstrip("\\"))):
            return True
    return False


DIRETORIOS_DE_PROGRAMA = frozenset({"/usr/bin", "/bin", "/usr/local/bin", "/usr/sbin", "/sbin"})


def _programa_de_leitura_confiavel(programa: str) -> bool:
    """R14 (3): nome nu (resolvido pelo PATH) ou caminho cujo diretorio normalizado e de programa do sistema.
    Qualquer outro diretorio, ou caminho relativo com barra, nega."""
    nome = programa.rsplit("/", 1)[-1].casefold()
    if nome not in FIND_LEITURA_EXEC:
        return False
    if "/" not in programa:
        return True
    return os.path.normpath(os.path.dirname(programa)) in DIRETORIOS_DE_PROGRAMA


def _find_inicios(args: list[str]) -> list[str]:
    """Caminhos iniciais do find: depois de -H/-L/-P/-Ox/-D/--, ate a primeira expressao. Sem nenhum: `.`."""
    i = 0
    while i < len(args):
        if args[i].casefold() in FIND_OPCOES_GLOBAIS or re.fullmatch(r"-o\d*", args[i].casefold()) or args[i] == "--":
            i += 1
        elif args[i].casefold() == "-d":
            i += 2
        else:
            break
    inicios: list[str] = []
    while i < len(args) and not args[i].startswith(("-", "(", "!", ",")) and args[i] != ")":
        inicios.append(args[i])
        i += 1
    return inicios or ["."]


def _find_alcanca_protegido(args: list[str], cfg: str, cwd: str) -> bool:
    """R12 (C-1): algum inicio e raiz, HOME, ancestral de HOME ou a configuracao. Inicio que nao resolve
    (substituicao, crase, glob, variavel que nao e HOME) conta como protegido: falha fechada."""
    for inicio in _find_inicios(args):
        if any(c in inicio for c in ("`", "*", "?", "[", "{")):
            return True
        normalizado = RE_HOME_VAR.sub(lambda _m: os.path.expanduser("~"), inicio)
        if "$" in normalizado or "`" in normalizado:
            return True
        if _alvo_raiz_home_ou_config(normalizado, cfg, cwd):
            return True
    return False


RE_SEPARADOR_DE_COMANDO = re.compile(r"[;&|\n()`]")  # linear: so separa, sem casar padroes longos
RE_PALAVRA_FIND = re.compile(r"(?<![\w-])find(?![\w-])")


def _find_com_substituicao(comando: str) -> bool:
    """R12 (C-1): comando com find destrutivo e find cujo caminho inicial tem substituicao ($, crase, que
    nao e HOME). O analisador de segmentos parte o texto na substituicao e perderia o find; aqui e
    falha fechada. Varredura linear: separa por separadores de comando e le so as palavras."""
    palavras = RE_SEPARADOR_DE_COMANDO.sub(" ", comando).split()  # -delete; e -delete) contam
    if not _find_destrutivo(palavras):
        return False
    if ("`" in comando or "$(" in comando) and RE_PALAVRA_FIND.search(comando):
        return True  # find com substituicao colada (find `x` ou find $(x)): o pedaco perde o caminho
    for pedaco in RE_SEPARADOR_DE_COMANDO.split(comando):
        efetivo = _comando_efetivo(pedaco.split())
        if efetivo is None or efetivo[0].lstrip("\\") != "find":
            continue
        for inicio in _find_inicios(efetivo[1]):
            sem_home = RE_HOME_VAR.sub("", inicio)
            if "$" in sem_home or "`" in sem_home:
                return True
    return False


def _motivo_perigoso_comando(cmd: str, args: list[str], segmento: str, cfg: str, cwd: str) -> str | None:
    if cmd.lstrip("\\") == "find" and _find_destrutivo(args) and _find_alcanca_protegido(args, cfg, cwd):
        return MOTIVO_FIND_DESTRUTIVO
    if (cmd == "rm" and any(_opcao_com_letra(a, "r") or a == "--recursive" for a in args)
            and any(_alvo_raiz_home_ou_config(a, cfg, cwd) for a in args if not a.startswith("-"))):
        return "rm recursivo de raiz, HOME, ancestral de HOME ou da configuracao nao e permitido"
    if cmd in ELEVACAO:
        return f"{cmd} (elevacao de privilegio) nao e permitido com a bandeira ativa"
    if cmd in DESLIGA or (cmd == "systemctl" and any(a in DESLIGA for a in args)):
        return "desligar ou reiniciar a maquina nao e permitido"
    if cmd.startswith("mkfs") or cmd == "wipefs":
        return "formatar ou apagar assinatura de disco nao e permitido"
    if cmd == "dd" and any(a.startswith("of=/dev/") for a in args):
        return "dd gravando em /dev nao e permitido"
    if cmd == "pkill" and any(_opcao_com_letra(a, "f") or a == "--full" for a in args):
        return "pkill -f nao e permitido (casa o texto do proprio comando)"
    if cmd == "kill" and "-1" in args:
        return "kill com alvo -1 (todos os processos) nao e permitido"
    tem_etc = any(a.startswith(("/etc/", "/boot/")) or a in ("/etc", "/boot") for a in args)
    if tem_etc and (">" in segmento or cmd in ESCRITA_CMD or (cmd == "sed" and "-i" in args)):
        return "escrever em /etc ou /boot nao e permitido"
    return None


def _motivo_perigoso(variantes: list[str], cfg: str, cwd: str) -> str | None:
    for v in variantes:
        if RE_FORK_BOMB.search(v):
            return "fork bomb nao e permitida"
        for cmd, args, segmento in _comandos(v):
            motivo = _motivo_perigoso_comando(cmd, args, segmento, cfg, cwd)
            if motivo:
                return motivo
    return None


RE_HEREDOC_CITADO = re.compile(r"(?<!<)<<(-?)[ \t]*(['\"])([A-Za-z_][A-Za-z0-9_]*)\2")
RE_OPERADOR_HEREDOC = re.compile(r"(?<!<)<<(?!<)")
RE_SEPARADOR_DE_LINHA = re.compile(r"\|\||&&|[|&;()`]")
# R12 (B-1): so consumidores de texto puro tem o corpo citado tirado da analise. Qualquer outro comando
# na mesma linha (shell, interprete, eval, source, ., xargs, ssh, sudo, echo...) mantem o corpo analisado.
CONSUMIDORES_DE_TEXTO = frozenset({"cat", "tee", "git", "mail", "gh", "grep", "wc", "sort", "head", "tail"})


GIT_SUBCOMANDOS_DE_MENSAGEM = frozenset({"commit", "tag", "notes", "merge", "stash", "revert"})


def _consumidor_de_texto(verbo: str, args: list[str]) -> bool:
    """R14 (addendum 1): git so e consumidor quando o primeiro argumento e subcomando de mensagem e a mensagem
    vem por -m ou por -F - (stdin). Demais subcomandos (apply, am, hash-object, update-ref, config --file -,
    cat-file, fast-import) leem o corpo: ficam analisados. Opcao antes do subcomando (git -C x) tambem."""
    if verbo == "git":
        if not args or args[0] not in GIT_SUBCOMANDOS_DE_MENSAGEM:
            return False
        via_m = any(a in ("-m", "--message") or a.startswith("--message=") for a in args)
        via_stdin = any(args[i] == "-F" and i + 1 < len(args) and args[i + 1] == "-" for i in range(len(args)))
        return via_m or via_stdin or "--file=-" in args
    return verbo in CONSUMIDORES_DE_TEXTO


MOTIVO_PATH_NOME_FIND = ("find com -exec de inicio protegido nao e permitido quando o comando altera PATH "
                         "ou redefine nome (alias, hash, funcao, env, command -p)")
RE_ALTERA_PATH_OU_NOME = re.compile(
    r"(?<![A-Za-z0-9_])PATH\+?=|\benv\b|\bcommand\s+-p\b|\bhash\b|\balias\b|\bfunction\b")
RE_PALAVRA_DE_DECLARACAO = re.compile(r"\b(?:export|declare|typeset|local|readonly|unset)\b")
RE_PALAVRA_PATH = re.compile(r"\bPATH\b")
RE_SEPARADOR_DE_DECLARACAO = re.compile(r"[;&|\n]")
RE_PARENTESES_VAZIOS_E_CORPO = re.compile(r"\(\)\s*[{(]")  # {...} ou subshell (...) como corpo
LETRAS_DE_IDENTIFICADOR = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_")
CARACTERES_DE_IDENTIFICADOR = LETRAS_DE_IDENTIFICADOR | frozenset("0123456789")


def _declara_path(comando: str) -> bool:
    """Palavra de declaracao (export, declare, typeset, local, readonly, unset) seguida de PATH no
    mesmo comando simples. Linear: separa por ;&|\\n e procura a primeira declaracao de cada trecho;
    um PATH depois do fim dessa primeira declaracao e o mesmo que um PATH depois de qualquer uma."""
    for trecho in RE_SEPARADOR_DE_DECLARACAO.split(comando):
        decl = RE_PALAVRA_DE_DECLARACAO.search(trecho)
        if decl is not None and RE_PALAVRA_PATH.search(trecho, decl.end()) is not None:
            return True
    return False


def _define_funcao(comando: str) -> bool:
    """Definicao no formato nome() { ... } ou nome() ( ... ) (subshell, G01). Linear: cada "()" seguido de
    { ou ( e olhado uma vez; anda para tras pelos espacos e pela palavra de identificadores, que tem de
    conter uma letra ou _ (o mesmo criterio de [A-Za-z_][A-Za-z0-9_]* sem varrer a palavra a partir de
    cada posicao)."""
    for m in RE_PARENTESES_VAZIOS_E_CORPO.finditer(comando):
        fim = m.start()
        while fim > 0 and comando[fim - 1].isspace():
            fim -= 1
        ini = fim
        while ini > 0 and comando[ini - 1] in CARACTERES_DE_IDENTIFICADOR:
            ini -= 1
        if fim > ini and any(c in LETRAS_DE_IDENTIFICADOR for c in comando[ini:fim]):
            return True
    return False


def _altera_path_ou_nome(comando: str) -> bool:
    """R14 (addendum 2): textual e fechado: PATH atribuido ou exportado, env, command -p, hash, alias,
    function, ou definicao de funcao em qualquer lugar do comando. Tudo em tempo linear no tamanho do
    comando (sem regex com varredura a partir de cada posicao de palavra longa)."""
    return (RE_ALTERA_PATH_OU_NOME.search(comando) is not None
            or _declara_path(comando)
            or _define_funcao(comando))


def _find_exec_protegido(comando: str, cfg: str, cwd: str) -> bool:
    """find com acao -exec/-execdir/-ok/-okdir cujo inicio e protegido (raiz, HOME, ancestral, configuracao)."""
    for cmd, args, _segmento in _comandos(comando):
        if cmd.lstrip("\\") == "find" and any(a in FIND_EXEC for a in args) \
                and _find_alcanca_protegido(args, cfg, cwd):
            return True
    return False


def _linha_so_consumidores(linha: str) -> bool:
    """Todo comando da linha (separado por | & ; ( ) ` e && ||) e consumidor de texto."""
    for segmento in RE_SEPARADOR_DE_LINHA.split(linha):
        efetivo = _comando_efetivo(segmento.split())
        if efetivo is not None and not _consumidor_de_texto(efetivo[0].lstrip("\\"), efetivo[1]):
            return False
    return True


EXTENSOES_DE_DADO = frozenset({"md", "txt", "json", "yml", "yaml", "toml", "csv", "tsv", "log", "html", "htm",
                               "css", "rst", "ini", "cfg", "xml", "svg", "tex", "adoc"})
# R15: fonte TypeScript escrita por cat/tee/sed: o corpo citado e dado. Nao roda no mesmo comando (ver
# _resto_nao_executa). Sh, py e demais programas seguem analisados (R13).
EXTENSOES_DE_FONTE_TS = frozenset({"ts", "tsx", "mts", "cts"})
RE_SEP_DE_STDIN = re.compile(r"\|&|\|\||&&|[|&;]")  # R15: separador que pode ligar stdin (| e |&)
RE_CONTEXTO_DE_SUBSHELL = re.compile(r"[()`]|\$\(")  # R15: contexto que muda quem recebe o corpo: conservador
RE_SED_INSERE = re.compile(r"(?:\d+|\$)?i\s[^\n]+")  # R15: sed 'N i texto' de uma linha: so texto, sem e/w/r
RE_REDIRECAO_ESCRITA = re.compile(r"(?<![<>])(?:&|\d)?(?:<>|>{1,2})\|?[ \t]*([^\s;&|<>()`]+)")  # R14: <> tambem


def _prefixo_seguro(prefixo: str) -> bool:
    """R13 (addendum 2): o operador de heredoc, na linha, nao pode estar dentro de aspas nem de comentario.
    Unica aspa aberta aceita: a `"` imediatamente seguida de `$(` (forma `"$(cat <<'EOF'`)."""
    aberta: tuple[str, int] | None = None
    escapado = False
    for i, c in enumerate(prefixo):
        if escapado:
            escapado = False
            continue
        if aberta is None:
            if c == "\\":
                escapado = True
            elif c == "#" and (i == 0 or prefixo[i - 1] in " \t;&|()"):
                return False
            elif c in "'\"":
                aberta = (c, i)
        else:
            q = aberta[0]
            if c == "\\" and q == '"':
                escapado = True
            elif c == q:
                aberta = None
    if aberta is None:
        return True
    q, pos = aberta
    return q == '"' and prefixo[pos + 1:pos + 3] == "$("


def _alvos_de_sort(args: list[str]) -> list[str]:
    """Alvos de escrita do sort: -o X, -oX, -ro X (o agrupado), --output X, --output=X."""
    saida: list[str] = []
    for i, a in enumerate(args):
        if a == "--output" and i + 1 < len(args):
            saida.append(args[i + 1])
        elif a.startswith("--output="):
            saida.append(a.split("=", 1)[1])
        elif a.startswith("-") and not a.startswith("--") and "o" in a[1:]:
            j = a.index("o", 1)
            if j == len(a) - 1:
                if i + 1 < len(args):
                    saida.append(args[i + 1])
            else:
                saida.append(a[j + 1:])
    return saida


def _alvos_de_escrita(linha: str) -> list[str]:
    """Alvos de escrita da linha: redirecionamento > ou >>, argumentos de tee, e -o/--output do sort."""
    alvos = [m.group(1) for m in RE_REDIRECAO_ESCRITA.finditer(linha)]
    for segmento in RE_SEPARADOR_DE_LINHA.split(linha):
        efetivo = _comando_efetivo(segmento.split())
        if efetivo is None:
            continue
        verbo, args = efetivo[0].lstrip("\\"), efetivo[1]
        if verbo == "tee":
            # R15: <<'EOF' (operador de heredoc) nao e alvo de escrita do tee
            alvos += [a for a in args if not a.startswith(("-", "<"))]
        elif verbo == "sort":
            alvos += _alvos_de_sort(args)
    return alvos


def _nome_do_alvo(alvo: str) -> str:
    return alvo.replace('"', "").replace("'", "").rsplit("/", 1)[-1]


def _extensao_de_dado(nome: str) -> bool:
    """Alvo cujo conteudo e texto para o corpo citado: documento de dado ou fonte TypeScript (R15)."""
    if "." not in nome:
        return False
    ext = nome.rsplit(".", 1)[-1].casefold()
    return ext in EXTENSOES_DE_DADO or ext in EXTENSOES_DE_FONTE_TS


def _consumidor_recebe_o_corpo(linha: str, pos: int) -> bool:
    """R15: o comando do operador << e os que o seguem por | ou |& recebem o corpo; cada um tem de ser
    consumidor de texto. Comandos depois de && || ; & nao recebem o corpo e nao contam. Com ( ) ` ou $( na
    linha, quem recebe pode mudar: vale a regra conservadora da linha inteira (_linha_so_consumidores)."""
    if RE_CONTEXTO_DE_SUBSHELL.search(linha):
        return _linha_so_consumidores(linha)
    trechos: list[tuple[int, int]] = []
    seps: list[str] = []
    inicio = 0
    for corte in RE_SEP_DE_STDIN.finditer(linha):
        trechos.append((inicio, corte.start()))
        seps.append(corte.group())
        inicio = corte.end()
    trechos.append((inicio, len(linha)))
    k = next((idx for idx, (a, b) in enumerate(trechos) if a <= pos < b), None)
    if k is None:
        return False
    membros = {k}
    j = k
    while j > 0 and seps[j - 1] in ("|", "|&"):
        j -= 1
        membros.add(j)
    j = k
    while j < len(seps) and seps[j] in ("|", "|&"):
        membros.add(j + 1)
        j += 1
    for idx in membros:
        efetivo = _comando_efetivo(linha[trechos[idx][0]:trechos[idx][1]].split())
        if efetivo is None or not _consumidor_de_texto(efetivo[0].lstrip("\\"), efetivo[1]):
            return False
    return True


def _edicao_de_texto_sed(palavras: list[str]) -> bool:
    """R15: sed -i com um so script de texto (substituicao s/// ou insercao 'N i texto' de uma linha) e um
    arquivo. Nao executa, nao le comando e nao escreve fora do arquivo (sem e, w, r)."""
    args = palavras[1:]
    opcoes = [a for a in args if a.startswith("-")]
    if "-i" not in opcoes or any(a not in SED_OPCOES_EDICAO for a in opcoes):
        return False
    posicionais = [a for a in args if not a.startswith("-")]
    return len(posicionais) == 2 and (RE_SED_SUBSTITUICAO.fullmatch(posicionais[0]) is not None
                                      or RE_SED_INSERE.fullmatch(posicionais[0]) is not None)


def _uso_seguro_do_alvo(palavras: list[str]) -> bool:
    efetivo = _comando_efetivo(palavras)
    if efetivo is None:
        return True  # so atribuicoes: nada e executado
    cmd, args = efetivo[0].rsplit("/", 1)[-1], efetivo[1]
    if cmd == "sed":
        return _edicao_de_texto_sed([cmd, *args])
    if cmd == "git" and args[:1] == ["add"]:
        return True  # git add so indexa: nao dispara hook nem executa o arquivo
    return _consumidor_seguro(" ".join([cmd, *args]))


def _resto_nao_executa(linhas: list[str], nome: str) -> bool:
    """R15: no resto do comando, o nome do alvo so aparece em uso de texto (consumidor seguro ou sed -i de
    texto). Qualquer outro uso (sh x.ts, npx x.ts, eval, bash -c) executa o arquivo: mantem a analise.
    Fonte TypeScript e rodada por um executor sem nomear o arquivo (npx vitest, tsx por glob): nesse caso
    todo o resto tem de ser uso de texto, senao o corpo nao e dado e volta para a analise."""
    fonte_ts = nome.rsplit(".", 1)[-1].casefold() in EXTENSOES_DE_FONTE_TS
    for lin in linhas:
        if not fonte_ts and nome not in lin:
            continue
        invocacoes = _invocacoes(lin, True)
        if invocacoes is None:
            return False
        for palavras in invocacoes:
            if (fonte_ts or any(nome in p for p in palavras)) and not _uso_seguro_do_alvo(palavras):
                return False
    return True


def _alvo_protegido_de_escrita(alvo: str, cfg: str | None, cwd: str | None) -> bool:
    """Alvo que toca a configuracao, a pasta da bandeira, settings*.json ou o cache do plugin: nunca sai da analise."""
    limpo = alvo.replace('"', "").replace("'", "")
    if _sinal_protegido(limpo) or _nome_do_alvo(alvo).casefold().startswith("settings"):
        return True
    if cfg is None:
        return False
    real = _forma_canonica(_resolve(limpo, cwd or os.sep))
    cfg_norm = _forma_canonica(cfg)
    return real == cfg_norm or real.startswith(cfg_norm + "/")


def _sem_corpo_citado(comando: str, cfg: str | None = None, cwd: str | None = None) -> str:
    """R13 (B-1, corrigido) + R15: corpo de heredoc citado (<<'EOF', <<"EOF", <<-'EOF') sai da analise SO quando:
    o operador esta fora de aspas e de comentario (_prefixo_seguro); quem recebe o corpo (o comando do <<
    e os ligados por |) e consumidor de texto (_consumidor_recebe_o_corpo); o comando tem UM operador <<;
    o delimitador fecha; e a linha (a) nao tem alvo de escrita, ou (b) tem um unico alvo, sem protecao, de
    extensao de dado ou fonte TypeScript, cujo nome no resto do comando so aparece em uso de texto.
    Qualquer outro caso mantem o comando inteiro analisado (falha fechada)."""
    if len(RE_OPERADOR_HEREDOC.findall(comando)) != 1:
        return comando
    linhas = comando.split("\n")
    i = next((k for k, lin in enumerate(linhas) if RE_OPERADOR_HEREDOC.search(lin)), None)
    if i is None:
        return comando
    linha = linhas[i]
    m = RE_HEREDOC_CITADO.search(linha)
    if m is None or not _prefixo_seguro(linha[:m.start()]) or not _consumidor_recebe_o_corpo(linha, m.start()):
        return comando
    delimitador = m.group(3)
    tira_tab = m.group(1) == "-"
    fim = next((j for j in range(i + 1, len(linhas))
                if (linhas[j].lstrip("\t") if tira_tab else linhas[j]) == delimitador), None)
    if fim is None:
        return comando
    alvos = _alvos_de_escrita(linha)
    if alvos:
        if len(alvos) != 1 or _alvo_protegido_de_escrita(alvos[0], cfg, cwd):
            return comando
        nome = _nome_do_alvo(alvos[0])
        if not _extensao_de_dado(nome) or linha.count(nome) != 1:
            return comando
        if not _resto_nao_executa(linhas[:i] + linhas[fim + 1:], nome):
            return comando
    return "\n".join(linhas[:i + 1] + linhas[fim + 1:])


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


def _sonda_indecisa(selecao) -> bool:
    """R9 (U2-02): a sonda git nao decidiu (estouro de prazo ou git ilegivel) e ha candidata na pasta.
    O escritor marca isso como PROJECT_UNRESOLVED (etapa H0) em cada candidata."""
    candidatos = getattr(selecao, "candidatos", ())
    return selecao.status == "NONE_VALID" and any(
        motivo == "PROJECT_UNRESOLVED" for _nome, motivo in candidatos)


def _avalia_bandeira(cwd: str, timeout: float | None):
    # rev. 7: o escritor limita a sonda git ao restante do orcamento (min 5 s, piso 0,5 s)
    if timeout is None:
        return flag.avaliar_projeto(cwd, config_dir=_config_dir(None))
    return flag.avaliar_projeto(cwd, config_dir=_config_dir(None), timeout_git=timeout)


def _bandeira_ativa(cwd: str) -> bool:
    """Verdadeiro quando as regras dinamicas valem. R9 (U2-02): falha fechada. Se a sonda git nao
    decidiu e ha candidata na pasta, repete a sonda uma vez com o restante do orcamento; se ainda nao
    decidiu, conta como ativa (nega). Sem candidata (projeto comum) a regra dinamica fica livre."""
    if not _FLAG_OK or sys.platform not in PLATAFORMAS_SUPORTADAS:
        return False
    try:
        selecao = _avalia_bandeira(cwd, _TIMEOUT_SONDA.get())
        if _sonda_indecisa(selecao):
            selecao = _avalia_bandeira(cwd, _pedido_sonda())
            if _sonda_indecisa(selecao):
                return True
        return selecao.status == "ACTIVE"
    except OrcamentoEstourado:
        raise
    except Exception:
        return False


def _pedido_sonda() -> float | None:
    """Prazo, em segundos, da proxima sonda git: restante do orcamento menos a margem. None sem prazo
    (o escritor usa o padrao). Sem folga para o piso de uma sonda: estouro do orcamento."""
    if _PRAZO.get() is None:
        return None
    pedido = _PRAZO.get() - _relogio() - MARGEM_POS_SONDA_S
    if pedido < PISO_SONDA_S:
        raise OrcamentoEstourado()
    return pedido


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


def _leitura_cache_livre(valor: str, ctx: tuple[str, str, str], cwd: str) -> bool:
    """Rev. 5b: a leitura do cache do bigtech so e livre sem `..` no caminho e sem nenhum candidato
    que caia na bandeira (o motivo da bandeira vence o do cache)."""
    if ".." in valor.replace("\\", "/").split("/"):
        return False
    return all(_motivo_campo_caminho(c, ctx, cwd, com_glob=True) != MOTIVO_BANDEIRAS
               for c in _candidatos_caminho(valor, cwd))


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


def _toca_escritor_ou_hook(texto: str) -> bool:
    """rev. 6 (U-06): texto que nomeia o escritor ou o hook de comando e analisado como shell."""
    baixo = texto.lower()
    return "autopilot_cmd" in baixo or "autopilot_flag" in baixo


def _motivo_generico(entrada: dict[str, Any], ctx: tuple[str, str, str], cwd: str,
                     ignorar: frozenset[str] = CHAVES_CORPO) -> str | None:
    """Ferramenta fora do conjunto conhecido (mcp__ inclusive): toda folha, exceto corpo."""
    for chave, valor in _folhas_com_chave(entrada):
        _checa_orcamento()
        if chave in ignorar:
            continue
        motivo = _motivo_campo_caminho(valor, ctx, cwd, com_glob=True)
        if motivo:
            return motivo
        if _acao_de_escrita(valor) or _toca_escritor_ou_hook(valor):  # rev. 6 (U-06): texto de shell
            motivo = _motivo_bash_estatico(valor, ctx)
            if motivo:
                return motivo
    return None


def _consumidor_seguro(trecho: str) -> bool:
    """Rev. 7: um comando da allowlist que nao executa nada. less fica de fora (LESSOPEN executa
    programa); sort --compress-program, awk/sed com system, getline, escrita ou e/w nao passam."""
    efetivo = _comando_efetivo(trecho.split())
    if efetivo is None:
        return False
    cmd, args = efetivo
    cmd = cmd.rsplit("/", 1)[-1]
    if cmd not in CONSUMIDORES_SEGUROS:
        return False
    if cmd == "sort":
        return not any(a.startswith("--compress-program") for a in args)
    if cmd == "awk":
        return re.search(r"system|getline|[>|]|-f|--file", " ".join(args)) is None
    if cmd == "sed":
        opcoes = [a for a in args if a.startswith("-")]
        scripts = [a for a in args if not a.startswith("-")]
        return (all(o in SED_OPCOES_SEGURAS for o in opcoes) and bool(scripts)
                and re.search(r"[ewWrR]", scripts[0]) is None)
    return True


def _destino_seguro(trecho: str) -> bool:
    """Rev. 7 (scanner): um trecho de pipe so e seguro se todos os comandos dele estao na allowlist e
    ele nao tem substituicao nem processo. Desconhecido conta como executor (fecha)."""
    if any(s in trecho for s in ("$(", "`", "<(", ">(")):
        return False
    return all(_consumidor_seguro(sub) for sub in RE_SEPARADOR_COMANDO.split(trecho) if sub.strip())


def _forma_em_envio(comando: str) -> bool:
    """Forma em segmento que alimenta um pipe que executa (echo ... | sh) ou em corpo de interprete."""
    partes = re.split(r"(?<!\|)\|(?!\|)", comando)
    for i, parte in enumerate(partes[:-1]):
        if any(RE_FORMA.search(v) for v in _formas_do_texto(parte)) and not all(
                _destino_seguro(p) for p in partes[i + 1:]):
            return True
    for palavras in _invocacoes(comando, False) or []:
        if (palavras and palavras[0].rsplit("/", 1)[-1].startswith(INTERPRETES_CODIGO)
                and any(RE_FORMA.search(a) for a in palavras[1:])):
            return True
    return False


RE_FORMA_INICIO = re.compile(r"^\s*/\s*(?:bigtech\s*:\s*)?autopilot(?=\s+-)")
FERRAMENTAS_BUSCA = frozenset({"Grep", "Glob"})


def _forma_inicia_segmento(comando: str) -> bool:
    """A forma so vira execucao quando inicia um segmento; dentro de echo, git -m ou grep e dado."""
    return any(RE_FORMA_INICIO.search(seg) for seg in _segmentos(comando))


def _motivo_forma(ferramenta: str, entrada: dict[str, Any]) -> str | None:
    """Forma do comando. Bash: so quando inicia segmento. Buscas (Grep, Glob): argumento de dado,
    livre. Documento: o corpo (content, new_string, old_string) nao conta. Outras ferramentas: a forma
    em qualquer campo conta."""
    if ferramenta in FERRAMENTAS_BUSCA:
        return None
    documento = ferramenta in FERRAMENTAS_DOCUMENTO
    sensivel = _ferramenta_de_agenda_ou_mensagem(ferramenta)
    for chave, valor in _folhas_com_chave(entrada):
        if documento and chave in CHAVES_CORPO:
            continue
        if ferramenta == "Bash":
            if _forma_inicia_segmento(valor) or _forma_em_envio(valor):
                return MOTIVO_FORMA
            continue
        # R9 (O2-03): prosa de MCP (corpo, texto livre) e documentacao: a forma so nega quando inicia o
        # texto. Campo de comando, agenda e mensageria negam em qualquer posicao.
        if _forma_do_comando(valor) and (sensivel or chave in CHAVES_SINAL_COMANDO
                                         or _forma_inicia_segmento(valor)):
            return MOTIVO_FORMA
    return None


RE_NOME_AGENDA_OU_MENSAGEM = re.compile(r"cron|schedul|wakeup|hook|messag|send|remote|trigger|notif|agend")


def _ferramenta_de_agenda_ou_mensagem(ferramenta: str) -> bool:
    """R9 (O2-03): agenda, mensageria e hook: a forma nega em qualquer campo de qualquer posicao."""
    return ferramenta in FERRAMENTAS_AGENDA or ferramenta == "CrossSessionMessage" or bool(
        RE_NOME_AGENDA_OU_MENSAGEM.search(ferramenta.casefold()))


RE_BANDEIRA_NOME = re.compile(r"autonomo_(?:mode|nl)")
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
        if _opcao_com_letra(arg, "cer"):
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


def _caminho_exato(token: str, cwd: str) -> str:
    """Caminho resolvido (variaveis, ~, relativo ao cwd, simlinks seguidos) para comparar com o local
    conhecido. Mesmo basename em outro lugar nunca e igual."""
    caminho = os.path.expanduser(os.path.expandvars(token))
    if not os.path.isabs(caminho):
        caminho = os.path.join(cwd, caminho)
    return os.path.realpath(caminho)


PLUGIN_ESTADO = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))),
                             "skills", "autopilot", "bin", "estado.py")


def _status_exato(comando: str, ctx: tuple[str, str, str]) -> bool:
    """Isenta so a forma `python3 <config>/hooks/autonomo_mode.py status` (protocolo.md), com o
    caminho resolvido igual ao da configuracao; uma invocacao, sem argumento extra."""
    invocacoes = _invocacoes(comando, True)
    if not invocacoes or len(invocacoes) != 1:
        return False
    palavras = invocacoes[0]
    if len(palavras) != 3 or palavras[2] != "status":
        return False
    if palavras[0].rsplit("/", 1)[-1] not in ("python3", "python"):
        return False
    cfg, _home, cwd = ctx
    return _caminho_exato(palavras[1], cwd) == os.path.realpath(
        os.path.join(cfg, "hooks", "autonomo_mode.py"))


PLUGIN_FLAG = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))),
                           "hooks", "autopilot_flag.py")
INTERPRETES_PY = ("python", "python3", "perl", "ruby", "node", "php")
PREFIXOS_ESCRITOR = frozenset({"env", "nohup", "timeout", "nice", "command", "exec", "stdbuf", "time"})


def _flag_exato(comando: str, ctx: tuple[str, str, str]) -> bool:
    """Forma de leitura do escritor: `python3 <plugin>/hooks/autopilot_flag.py estado [<cwd>]`.
    Uma invocacao, caminho resolvido igual ao do plugin, sem cadeia, redirecionamento ou prefixo."""
    invocacoes = _invocacoes(comando, True)
    if not invocacoes or len(invocacoes) != 1:
        return False
    palavras = invocacoes[0]
    if any(c in t for t in palavras for c in "<>"):
        return False
    if palavras[0].rsplit("/", 1)[-1] not in ("python3", "python"):
        return False
    resto = palavras[1:]
    if resto[:1] == ["-I"]:
        resto = resto[1:]
    if len(resto) < 2 or resto[1] != "estado" or len(resto) > 3:
        return False
    # rev. 6 (O-07): leitura de estado por basename exato; so le, em qualquer caminho.
    return resto[0].rsplit("/", 1)[-1] == "autopilot_flag.py"


RE_INTERPRETE_VERSIONADO = re.compile(r"^(python\d*(\.\d+)*|pypy\d*|perl|ruby|node|php\d*)$")


def _nomeia_escritor(token: str, ctx: tuple[str, str, str]) -> bool:
    """Token que nomeia o arquivo do escritor: basename autopilot_flag.py ou caminho resolvido igual
    ao hooks/autopilot_flag.py do plugin, em qualquer posicao."""
    if token.rsplit("/", 1)[-1] == "autopilot_flag.py":
        return True
    return "autopilot_flag" in token and _caminho_exato(token, ctx[2]) == os.path.realpath(PLUGIN_FLAG)


LEITURA_DO_ESCRITOR = frozenset({"cat", "head", "tail", "grep", "ls", "wc", "stat", "file", "diff"})


GIT_LEITURA_ESCRITOR = frozenset({"add", "show", "log", "diff", "status", "blame", "ls-files"})
RE_SED_SO_IMPRIME = re.compile(r"[0-9$,;p ]+")
SED_OPCOES_LEITURA = frozenset({"-n", "--quiet", "--silent"})
COMPOSICAO_PROIBIDA = ("<", ">", "`", "$(", "<(", ">(", "\n", "\r")


PYTEST_OPCOES_SIMPLES = frozenset({"-q", "-v", "-x", "-s"})
PYTEST_TB = frozenset({"auto", "long", "short", "line", "native", "no"})
RE_PYTEST_RELATORIO = re.compile(r"-r[A-Za-z]+")
GIT_OPCOES_PERIGOSAS = ("--output", "--ext-diff", "--textconv", "--exec-path", "--git-dir", "--work-tree")


def _arquivo_de_teste(alvo: str) -> bool:
    """Caminho relativo sem `..` cujo nome e test_*.py ou *_test.py (com ::no opcional)."""
    caminho = alvo.split("::", 1)[0]
    partes = caminho.split("/")
    if not caminho or caminho.startswith("/") or ".." in partes:
        return False
    nome = partes[-1]
    return (nome.startswith("test_") and nome.endswith(".py")) or nome.endswith("_test.py")


def _pytest_de_teste(args: list[str]) -> bool:
    """Rev. 7 (scanner): `pytest <arquivo de teste>` e livre, com -q -v -x -s, -k/-m com expressao,
    --tb=... e -rN. Qualquer outra opcao (-p, -c, -o, --rootdir, --pyargs, --basetemp, --import-mode,
    --override-ini, -n...) e caminho que nao e arquivo de teste nega. Sem arquivo de teste: nega."""
    arquivos = 0
    i = 0
    while i < len(args):
        a = args[i]
        if a in PYTEST_OPCOES_SIMPLES:
            i += 1
        elif a in ("-k", "-m"):
            if i + 1 >= len(args):
                return False
            i += 2
        elif a.startswith("--tb=") and a[len("--tb="):] in PYTEST_TB or RE_PYTEST_RELATORIO.fullmatch(a):
            i += 1
        elif a.startswith("-") or not _arquivo_de_teste(a):
            return False
        else:
            arquivos += 1
            i += 1
    return arquivos > 0


def _git_opcao_perigosa(arg: str) -> bool:
    """Rev. 7 (scanner): -c e -C em qualquer posicao, e opcao longa que escreve arquivo ou executa
    programa externo, inclusive por prefixo nao ambiguo (git aceita abreviacao de opcao longa)."""
    if arg in ("-c", "-C"):
        return True
    if not arg.startswith("--") or arg == "--":
        return False
    nome = arg.split("=", 1)[0]
    return any(opcao.startswith(nome) for opcao in GIT_OPCOES_PERIGOSAS)


def _invocacao_de_leitura(palavras: list[str]) -> bool:
    """Uma invocacao que so le (ou testa) o escritor: cat/head/grep/wc/ls..., git de leitura,
    sed -n sem -i, pytest, python -m pytest, python -m py_compile. Nada que execute o escritor."""
    if not palavras:
        return False
    cmd = palavras[0].rsplit("/", 1)[-1]
    args = palavras[1:]
    if cmd in LEITURA_DO_ESCRITOR:
        return True
    # pytest de arquivo de teste e uso comum do fluxo TDD do lider: livre, com opcoes simples (rev. 7).
    if cmd == "pytest":
        return _pytest_de_teste(args)
    if cmd in ("python", "python3"):
        if args[:2] == ["-m", "pytest"]:
            return _pytest_de_teste(args[2:])
        return args[:2] == ["-m", "py_compile"]
    if cmd == "git":
        return (bool(args) and args[0] in GIT_LEITURA_ESCRITOR
                and not any(_git_opcao_perigosa(a) for a in args))
    if cmd == "sed":
        # rev. 6 (scanner): so -n (ou --quiet/--silent) como opcao; um unico script que so imprime
        # (digitos, $, virgula, ponto e virgula, p); o resto sao operandos de arquivo. -e, -f, -s, -z,
        # --expression, --file, -i e qualquer outra opcao nega; os comandos e, w, r, R, W nao casam.
        opcoes = [x for x in args if x.startswith("-")]
        if not opcoes or any(x not in SED_OPCOES_LEITURA for x in opcoes):
            return False
        if not any(x in ("-n", "--quiet", "--silent") for x in opcoes):
            return False
        posicionais = [x for x in args if not x.startswith("-")]
        return bool(posicionais) and RE_SED_SO_IMPRIME.fullmatch(posicionais[0]) is not None
    return False


# AP-20 (E): /dev/null com fronteira direita dura (o `2>/dev/nullx` nao casa e segue negado).
RE_NULO_LOCAL_E = re.compile(r"(?<!\d)\d*>>?\s*/dev/null(?=$|[\s;&|)<>])|&>\s*/dev/null(?=$|[\s;&|)<>])")
VERBOS_NEUTROS_E = frozenset({"cd", "pushd", "popd", "echo", "printf"})


def _invocacao_permitida_do_escritor(palavras: list[str]) -> bool:
    """AP-20 (E): cd, pushd, popd, echo e printf sem redirecionamento sao neutros (o redirecionamento ja
    nega em COMPOSICAO_PROIBIDA); as demais invocacoes seguem a regra de leitura."""
    if not palavras:
        return False
    # A3: so como palavra nua; um caminho nessa posicao (/tmp/x/echo) e um programa qualquer
    return palavras[0] in VERBOS_NEUTROS_E or _invocacao_de_leitura(palavras)


def _leitura_permitida_do_escritor(comando: str) -> bool:
    """Rev. 6 (O-01): livre quando toda invocacao do comando e leitura do escritor, mesmo em pipe
    (cat W | head, grep W | wc). Composicao que executa, redireciona, substitui ou quebra linha: nega.
    AP-20 (E): duplicacao de descritor (2>&1) e /dev/null saem antes da analise; cd e echo sao neutros."""
    limpo = RE_NULO_LOCAL_E.sub(" ", RE_DUPLICACAO_DESCRITOR.sub(" ", comando))
    if any(m in limpo for m in COMPOSICAO_PROIBIDA):
        return False
    invocacoes = _invocacoes(limpo, True)
    if not invocacoes:
        return False
    return all(_invocacao_permitida_do_escritor(p) for p in invocacoes)


RE_SED_SUBSTITUICAO = re.compile(r"s/([^/\\]|\\.)*/([^/\\]|\\.)*/[gpI0-9]*")
SED_OPCOES_EDICAO = frozenset({"-i", "-E", "-r", "--regexp-extended"})


def _edicao_local_do_escritor(palavras: list[str], ctx: tuple[str, str, str]) -> bool:
    """R9 (O2-02): `sed -i` com um unico script de substituicao (s/.../.../flags, sem w, e, r nem -f) e
    sem alvo protegido e edicao local do codigo-fonte, como o Edit. Nao executa, nao copia e nao
    redireciona o escritor; qualquer outra forma segue negada pelo nome do escritor."""
    if not palavras or palavras[0].rsplit("/", 1)[-1] != "sed":
        return False
    args = palavras[1:]
    opcoes = [a for a in args if a.startswith("-")]
    if "-i" not in opcoes or any(a not in SED_OPCOES_EDICAO for a in opcoes):
        return False
    posicionais = [a for a in args if not a.startswith("-")]
    if not posicionais or RE_SED_SUBSTITUICAO.fullmatch(posicionais[0]) is None:
        return False
    return not _tem_alvo_protegido(" ".join(palavras), ctx)


def _motivo_flag_script(comando: str, ctx: tuple[str, str, str]) -> str | None:
    """Regra do escritor. Negado: (1) qualquer comando que nomeia o arquivo do escritor em qualquer
    posicao, exceto a forma exata `estado`; (2) interpretador (regex: python3.11, pypy3, php83, ...)
    com o escritor como alvo ou `-c` que o importa; (3) interpretador alimentado por stdin (`-`,
    heredoc, pipe) no mesmo comando que referencia o escritor. Sem token do usuario: decisao do lider
    (sem HMAC e sem prova por transcript); mesmo uid segue como residual."""
    if _flag_exato(comando, ctx):
        return None
    if _leitura_permitida_do_escritor(comando):
        return None  # decisao 5 e rev. 6 (O-01): leitura do escritor, sem executar nem copiar
    for palavras in (_invocacoes(comando, True) or []) + (_invocacoes(comando, False) or []):
        if any(_nomeia_escritor(t, ctx) for t in palavras):
            if _edicao_local_do_escritor(palavras, ctx):
                continue  # R9 (O2-02): edicao local do codigo-fonte, como o Edit; nao executa nem copia
            return MOTIVO_BANDEIRAS
        nucleo = _sem_prefixos(palavras) if palavras else []
        if (nucleo and RE_INTERPRETE_VERSIONADO.match(nucleo[0].rsplit("/", 1)[-1])
                and any("autopilot_flag" in t for t in nucleo[1:])):
            return MOTIVO_BANDEIRAS
    if "autopilot_flag" in comando.lower():
        for palavras in _invocacoes(comando, True) or []:
            nucleo = _sem_prefixos(palavras) if palavras else []
            if nucleo and RE_INTERPRETE_VERSIONADO.match(nucleo[0].rsplit("/", 1)[-1]) and (
                    not nucleo[1:] or nucleo[1:] == ["-"]):
                return MOTIVO_BANDEIRAS
        if "<<" in comando or "|" in comando:
            return MOTIVO_BANDEIRAS
    return None


def _leitor_exato(comando: str, ctx: tuple[str, str, str]) -> bool:
    """Isenta so o leitor estado.py do plugin (somente leitura), caminho resolvido igual ao do plugin,
    uma invocacao, com `<cwd>` ou `--raiz <dir>`; sem cadeia, redirecionamento ou prefixo."""
    invocacoes = _invocacoes(comando, True)
    if not invocacoes or len(invocacoes) != 1:
        return False
    palavras = invocacoes[0]
    if any(c in t for t in palavras for c in "<>"):
        return False
    if palavras[0].rsplit("/", 1)[-1] not in ("python3", "python"):
        return False
    resto = palavras[1:]
    if resto[:1] == ["-I"]:
        resto = resto[1:]
    if not resto or _caminho_exato(resto[0], ctx[2]) != os.path.realpath(PLUGIN_ESTADO):
        return False
    argumentos = resto[1:]
    return len(argumentos) == 1 or (len(argumentos) == 2 and argumentos[0] == "--raiz")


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
    status = _status_exato(comando, ctx)
    leitor = _leitor_exato(comando, ctx) or _flag_exato(comando, ctx)
    variantes_base = _formas_do_texto(comando)
    # Isencao so dispensa a regra de execucao da bandeira (status) ou a regra de alvo protegido do
    # proprio leitor (estado.py). Todas as outras negacoes rodam sempre, sem retorno antecipado.
    if not status:
        # O texto bruto (shell de fato) e as variantes sem aspas/decodificadas: qualquer uma nega.
        motivo = _motivo_execucao_bandeira(comando, cru=True)
        if motivo:
            return motivo
        for texto in variantes_base:
            motivo = _motivo_execucao_bandeira(texto)
            if motivo:
                return motivo
    return ((None if leitor else _motivo_alvo_protegido(comando, variantes_base, ctx))
            or _motivo_cd_para_config(comando, ctx)
            or _motivo_flag_script(comando, ctx)
            or _motivo_tmux_cadeia(comando)
            or _motivo_terminal([comando, *variantes_base])
            or _motivo_construcao_interprete([comando, *variantes_base])
            or _motivo_hook_de_comando(comando)
            or _motivo_corpo_escritor(comando)
            or _motivo_cd_escrita_destino(comando, ctx)
            or _motivo_construcao_de_escrita(comando, variantes_base)
            or _motivo_cwd_escrita(comando, ctx))


RE_NOMES_ESCRITOR_CORPO = re.compile(r"autopilot|aplicar_ordem|sessao_interativa|__import__|importlib")
PRIMITIVAS_MONTAGEM = ("+", "chr(", "join(", "format(")


def _motivo_corpo_escritor(comando: str) -> str | None:
    """U-01 (rev. 6): corpo -c/-e de interprete que nomeia o escritor e monta a string (+, chr, join,
    format): nega. Codigo comum sem o nome do escritor segue livre. Rev. 7: posicoes, sem copia."""
    ultimo_nome = max((m.start() for m in RE_NOMES_ESCRITOR_INICIO.finditer(comando)), default=-1)
    ultima_primitiva = _ultima_posicao(comando, PRIMITIVAS_MONTAGEM)
    for m in _interpretes_de_codigo(comando):
        if ultimo_nome >= m.end() and ultima_primitiva >= m.end():
            return MOTIVO_CORPO_ESCRITOR
    return None


def _motivo_hook_de_comando(comando: str) -> str | None:
    """U-02 (rev. 6): invocar autopilot_cmd.py (por fora do Claude Code) nega; leitura do arquivo segue."""
    if "autopilot_cmd" not in comando.lower() or _leitura_permitida_do_escritor(comando):
        return None
    return MOTIVO_HOOK_DE_COMANDO


VERBOS_ESCRITA_CD = frozenset({"rm", "mv", "cp", "tee", "ln", "install", "touch", "dd", "truncate",
                               "unlink", "rsync", "chmod", "chown", "rmdir", "mkdir"})


VERBOS_CD = ("cd", "pushd", "popd")
OPCOES_CD_IGNORADAS = frozenset({"-P", "-L", "-e", "-@"})
# R10: cd no inicio de um comando, depois de separador e de atribuicoes (CDPATH=~ cd x)
RE_CD_NO_TEXTO = re.compile(r"(?:^|[;&|(])\s*(?:\w+=\S*\s+)*(?:cd|pushd|popd)\b")
RE_CD_COM_GLOB = re.compile(r"(?:^|[;&|(])\s*(?:\w+=\S*\s+)*(?:cd|pushd|popd)\b[^;&|\n]*[*?\[{]")


def _tokens_de_caminho(comando: str) -> list[str]:
    """G3: tokens com cara de caminho (com barra, ou iniciados por ~ ou $). Aspas saem do token; palavra
    sem barra (`.claude` num eco, `plugins` num grep, texto de commit -m) e dado, nao caminho."""
    limpo = comando.replace("'", " ").replace('"', " ")
    return [t for t in SEPARADOR_TOKEN.split(limpo) if "/" in t or t[:1] in ("~", "$")]


# AP-6 (regressao diferencial): codigo executado que o parser de invocacoes nao ve, porque vem entre
# aspas (`echo "$(cd ..)"`, `bash -c 'cd ..'`) ou num corpo de heredoc para interpretador. Vira texto
# extra a analisar por cd; o corpo de heredoc de consumidor de dado (cat, tee...) nao entra.
RE_HEREDOC_ABERTURA = re.compile(r"(?<!<)<<(-?)[ \t]*['\"]?([A-Za-z_][A-Za-z0-9_]*)['\"]?")
PALAVRAS_DE_ESTRUTURA = frozenset({"if", "then", "do", "else", "elif", "while", "until", "!", "{", "}", "time"})
PROFUNDIDADE_CORPO_EXECUTADO = 4


def _consome_codigo(nome: str) -> bool:
    return nome in SHELLS or nome == "awk" or nome.startswith(INTERPRETES_CODIGO)


def _conteudo_de_substituicao(texto: str) -> list[str]:
    """Conteudo de $( ... ) (com parenteses aninhados) e de crase. Sem fechamento: o resto do texto."""
    saida = []
    fim_span = -1  # AP-6: marcas dentro de um span ja extraido sao do filho (a recursao as acha): sem repetir
    for m in re.finditer(r"(?:\$|<|>)\(", texto):
        if m.start() < fim_span:
            continue
        profundidade, i = 1, m.end()
        while i < len(texto) and profundidade:
            profundidade += {"(": 1, ")": -1}.get(texto[i], 0)
            i += 1
        saida.append(texto[m.end():i - 1] if profundidade == 0 else texto[m.end():])
        fim_span = i if profundidade == 0 else len(texto)
    saida.extend(m.group(1) for m in re.finditer(r"`([^`]*)`", texto))
    return saida


def _corpos_de_heredoc_de_codigo(texto: str) -> list[str]:
    """Corpo de heredoc cujo consumidor interpreta codigo (shell, interprete, awk). Sem fechamento: resto."""
    linhas = texto.split("\n")
    saida = []
    for i, linha in enumerate(linhas):
        m = RE_HEREDOC_ABERTURA.search(linha)
        if m is None:
            continue
        palavras = _sem_prefixos(re.split(r"[;&|(){}`$\n]", linha[:m.start()])[-1].split())
        if not palavras or not _consome_codigo(palavras[0].rsplit("/", 1)[-1]):
            continue
        tira_tab = m.group(1) == "-"
        fim = next((j for j in range(i + 1, len(linhas))
                    if (linhas[j].lstrip("\t") if tira_tab else linhas[j]) == m.group(2)), len(linhas))
        saida.append("\n".join(linhas[i + 1:fim]))
    return saida


def _sem_palavras_de_estrutura(palavras: list[str]) -> list[str]:
    """Tira palavras de estrutura de shell no inicio (`then cd ~`, `do cd x`, `if eval ...`)."""
    i = 0
    while i < len(palavras) and palavras[i] in PALAVRAS_DE_ESTRUTURA:
        i += 1
    return palavras[i:]


def _destinos_de_cd_em(textos: list[str]) -> list[str]:
    """Argumentos de cd/pushd/popd em cada texto, sem palavras de estrutura no inicio."""
    return [a for t in textos for p in _invocacoes_sem_estrutura(t)
            if p and p[0].rsplit("/", 1)[-1] in VERBOS_CD for a in p[1:]]


def _invocacoes_sem_estrutura(texto: str) -> list[list[str]]:
    """Invocacoes de texto, sem palavras de estrutura de shell no inicio."""
    return [_sem_palavras_de_estrutura(p) for p in _invocacoes(texto, True) or []]


class _ProfundidadeExcedida(Exception):
    """AP-6 (D): corpo executado aninhado alem do limite com cd no texto: a regra nega (fail closed)."""


ORCAMENTO_NOS_ANINHADOS = 64
LIMITE_SUBSTITUICOES = 32  # cd presente com mais marcas de substituicao que isto: nega (custo quadratico)


def _corpos_executados(texto: str, profundidade: int = 0, orcamento: list[int] | None = None) -> list[str]:
    """Textos executados aninhados no comando: $( ), crase, <( ) e >( ), corpo -c de shell ou interprete,
    argumento de eval e corpo de heredoc de consumidor de codigo, recursivamente. Alem do limite de
    profundidade, texto com cd levanta _ProfundidadeExcedida (negacao); sem cd, o resto nao interessa."""
    if not any(v in texto for v in VERBOS_CD):
        return []  # sem cd literal, corpo aninhado nao muda a regra: nao escaneia (custo linear)
    if orcamento is None:
        orcamento = [ORCAMENTO_NOS_ANINHADOS]
    marcas = sum(texto.count(m) for m in ("$(", "`", "<(", ">("))
    if profundidade >= PROFUNDIDADE_CORPO_EXECUTADO or orcamento[0] <= 0 or marcas > LIMITE_SUBSTITUICOES:
        raise _ProfundidadeExcedida()  # cd presente e aninhamento alem do que se analisa: nega
    orcamento[0] -= 1
    corpos = _corpos_diretos(texto)
    saida = list(corpos)
    for corpo in corpos:
        saida.extend(_corpos_executados(corpo, profundidade + 1, orcamento))
    return saida


def _corpos_diretos(texto: str) -> list[str]:
    """Corpos executados de um nivel: $( ), crase, <( ), >( ), heredoc de consumidor de codigo, -c de shell ou
    interprete e argumento de eval."""
    corpos = _conteudo_de_substituicao(texto) + _corpos_de_heredoc_de_codigo(texto)
    for palavras in _invocacoes(texto, True) or []:
        limpa = _sem_prefixos(_sem_palavras_de_estrutura(palavras))
        if not limpa:
            continue
        nome = limpa[0].rsplit("/", 1)[-1]
        if nome == "eval" and len(limpa) > 1:
            corpos.append(" ".join(limpa[1:]))
        elif _consome_codigo(nome):
            inline, corpo, _restante = _opcoes_de_codigo(limpa[1:])
            if inline:
                corpos.append(corpo)
    return corpos


def _colhe_corpos(texto: str, profundidade: int = 0, orcamento: list[int] | None = None) -> list[str]:
    """AP-6: todos os corpos executados aninhados, em qualquer profundidade, sem o filtro de cd. Cada corpo tem
    as proprias aspas: as chaves dele sao expandidas como texto proprio (`bash -c 'echo > {a,...}'`). Passou
    do limite com chave no texto: nega (falha fechada); sem chave, o resto nao muda a analise de chaves."""
    if not any(m in texto for m in ("$(", "`", "<(", ">(", "<<", "-", "eval")):
        return []
    if orcamento is None:
        orcamento = [ORCAMENTO_NOS_ANINHADOS]
    # marcas contadas antes de extrair: `eval` repetido geraria um corpo por palavra (custo quadratico)
    marcas = sum(texto.count(m) for m in ("$(", "`", "<(", ">(", "eval"))
    if profundidade >= PROFUNDIDADE_CORPO_EXECUTADO or orcamento[0] <= 0 or marcas > LIMITE_SUBSTITUICOES:
        if "{" in texto:
            raise _ProfundidadeExcedida()
        return []
    orcamento[0] -= 1
    corpos = _corpos_diretos(texto)
    saida = list(corpos)
    for corpo in corpos:
        saida.extend(_colhe_corpos(corpo, profundidade + 1, orcamento))
    return saida


def _motivo_cd_escrita_destino(comando: str, ctx: tuple[str, str, str]) -> str | None:
    """U-04 (rev. 6): cd/pushd/popd para a configuracao real (ou para dentro dela: pasta de bandeiras e
    cache), no mesmo comando que escreve. R9 (O2-06): compara o destino resolvido, nao a substring.
    R10: o cwd corrente e simulado pela sequencia de cd/pushd/popd do mesmo comando (cada cd parte do
    resultado do anterior); cada destino e cada alvo de escrita e julgado contra o cwd corrente do seu
    passo. Argumento que nao resolve (`cd -`, expansao, popd sem pilha) cai na checagem por nome no
    comando inteiro. Pipe para shell nao entra aqui."""
    invocacoes = _invocacoes(comando, True) or []
    # AP-6: textos executados aninhados do comando (escrita, simulador e nome) e das formas desembrulhadas
    # que tem cd (so o cd: forma desembrulhada nao decide escrita, `NR>2` entre aspas e dado).
    try:
        textos = [comando, *_corpos_executados(comando)]
        formas_com_cd = [f for f in _formas_do_texto(comando) if any(v in f for v in VERBOS_CD)]
        nested_de_formas = [x for f in formas_com_cd for x in _corpos_executados(f)]
    except _ProfundidadeExcedida:
        return MOTIVO_CD_DESTINO
    nested_formas = [*formas_com_cd, *nested_de_formas]
    if not any(v in t for t in textos for v in VERBOS_CD) and not formas_com_cd:
        return None
    tem_cd_no_texto = any(RE_CD_NO_TEXTO.search(t) for t in textos)
    tem_cd_invocado = any(p and p[0].rsplit("/", 1)[-1] in VERBOS_CD for p in invocacoes)
    if not tem_cd_no_texto and not tem_cd_invocado and not formas_com_cd:
        return None
    escreve = any(_acao_de_escrita(t) for t in textos) or any(
        p and p[0].rsplit("/", 1)[-1] in VERBOS_ESCRITA_CD for p in invocacoes)
    if not escreve:
        return None
    if any(v in t for t in [*textos, *formas_com_cd] for v in VERBOS_CD) and any(
            _substituicao_desbalanceada(t) for t in [*textos, *formas_com_cd]):
        return MOTIVO_CD_DESTINO  # AP-6: cd com substituicao sem fechamento: nao se analisa com seguranca
    cfg, home, cwd0 = ctx
    # R10: o simulador so roda quando o comando e modelavel. Glob ou chaves num cd, CDPATH no comando,
    # ou cd que o parser nao entrega como invocacao (prefixo de atribuicao, chaves): fallback por nome.
    modelavel = (not RE_CD_COM_GLOB.search(comando) and "CDPATH" not in comando and tem_cd_invocado)
    simulado = _simula_cwd(invocacoes, home, cwd0) if modelavel else None
    if simulado is None:  # nao resolvido: checagem por nome, sem caixa
        nomes = (".claude", "plugins", "autonomo")
        if "CDPATH" in comando:  # CDPATH faz qualquer nome relativo virar destino: texto inteiro
            return MOTIVO_CD_DESTINO if any(s in comando.casefold() for s in nomes) else None
        if (bool([*textos[1:], *nested_de_formas]) and _cd_encadeado_relativo(
            textos, [*formas_com_cd, *nested_de_formas])):
            return MOTIVO_CD_DESTINO
        motivo = _motivo_cd_aninhado(_destinos_de_cd_em([*textos[1:], *nested_de_formas]), cfg, home, [cwd0])
        if motivo:
            return motivo
        destinos = _destinos_de_cd_em([*textos, *nested_formas])
        return MOTIVO_CD_DESTINO if any(
            s in t.casefold() for t in _tokens_de_caminho(comando) + destinos for s in nomes) else None
    trilha, execucoes = simulado
    if any(_dentro_da_configuracao(d, cfg) for d in trilha):
        return MOTIVO_CD_DESTINO
    for atual, p in execucoes:
        if any(_dentro_da_configuracao(_caminho_real(t, home, atual), cfg) for t in p[1:]):
            return MOTIVO_CD_DESTINO
    # C: o simulador so modela o comando de fora; o cd nos textos aninhados nao e simulado na posicao
    if (bool([*textos[1:], *nested_de_formas]) and _cd_encadeado_relativo(
            textos, [*formas_com_cd, *nested_de_formas])):
        return MOTIVO_CD_DESTINO
    aninhados = _destinos_de_cd_em([*textos[1:], *nested_de_formas])
    motivo = _motivo_cd_aninhado(aninhados, cfg, home, [cwd0, *trilha])
    if motivo:
        return motivo
    return MOTIVO_CD_DESTINO if any(
        s in a.casefold() for a in aninhados for s in (".claude", "plugins", "autonomo")) else None


def _sem_substituicoes(texto: str) -> str:
    """O texto sem o conteudo de $( ) e de crase (cada span vira espaco): o corpo filho conta na propria
    entrada, nao no pai. Mesma varredura de parenteses de _conteudo_de_substituicao."""
    saida: list[str] = []
    i, n = 0, len(texto)
    while i < n:
        m = re.compile(r"\$\(|`").match(texto, i)
        if m is None:
            saida.append(texto[i])
            i += 1
            continue
        if m.group(0) == "`":
            fim = texto.find("`", m.end())
            i = n if fim < 0 else fim + 1
        else:
            profundidade, j = 1, m.end()
            while j < n and profundidade:
                profundidade += {"(": 1, ")": -1}.get(texto[j], 0)
                j += 1
            i = j
        saida.append(" ")
    return "".join(saida)


def _cds_por_ocorrencia(textos: list[str]) -> list[list[str]]:
    """Argumentos de cada cd/pushd/popd de cada texto, uma entrada por ocorrencia. O pai conta sem os
    spans de substituicao (cada um e um texto proprio); sem dedupe, para um corpo repetido contar de novo."""
    cds: list[list[str]] = []
    for t in textos:
        semsub = _args_dos_cds(_invocacoes_sem_estrutura(_sem_substituicoes(t)))
        if _substituicao_desbalanceada(t):  # AP-6: sem fechamento, o cru pode ter o cd que o semsub apagou
            semsub = max(semsub, _args_dos_cds(_invocacoes_sem_estrutura(t)), key=len)
        cds.extend(semsub)
    return cds


def _args_dos_cds(invocacoes: list[list[str]]) -> list[list[str]]:
    return [[a for a in _args_de_cd(p) if a not in OPCOES_CD_IGNORADAS]
            for p in invocacoes if p and p[0].rsplit("/", 1)[-1] in VERBOS_CD]


def _substituicao_desbalanceada(texto: str) -> bool:
    """AP-6: crase sem par, ou $( / <( / >( sem fechamento. Texto com essa marca e com cd nao se analisa
    com seguranca (a extracao de corpos perde o trecho): a regra de cd nega."""
    if texto.count("`") % 2:
        return True
    marcas = list(re.finditer(r"(?:\$|<|>)\(", texto))
    if len(marcas) > LIMITE_SUBSTITUICOES:
        return True
    for m in marcas:
        profundidade, i = 1, m.end()
        while i < len(texto) and profundidade:
            profundidade += {"(": 1, ")": -1}.get(texto[i], 0)
            i += 1
        if profundidade:
            return True
    return False


def _cd_encadeado_relativo(brutos: list[str], formas: list[str]) -> bool:
    """AP-6 (fail closed): cd/pushd/popd do comando externo e de todos os corpos aninhados (qualquer
    profundidade) contam por ocorrencia; os textos das formas desembrulhadas (escape, `$'...'`) contam
    tambem. O maximo entre as duas fontes vale, para nao contar a mesma ocorrencia duas vezes. Dois ou mais,
    com argumento relativo (nao absoluto nem `~`), fazem o cwd depender da cadeia, que o simulador nao compoe
    na posicao do corpo. Fecha a familia de aninhamento; variante alem disso e residual R-06
    (docs/autopilot/achados_scanner_residuais.md), nao codificada aqui."""
    cr = _cds_por_ocorrencia(brutos)
    cf = _cds_por_ocorrencia(formas)
    relativo = any(a and not a.startswith(("/", "~")) for args in (*cr, *cf) for a in args)
    return max(len(cr), len(cf)) > 1 and relativo


def _motivo_cd_aninhado(args: list[str], cfg: str, home: str, bases: list[str]) -> str | None:
    """AP-6 (fail closed): argumento de cd dentro de corpo executado aninhado que o simulador nao modela
    (variavel, glob, `~user`, `-`, expansao) nega. Argumento modelavel nega se cai na configuracao a partir
    de qualquer cwd conhecido do comando externo (`bases`): a posicao exata do cd no corpo nao e simulada."""
    for a in args:
        if _cd_nao_modelado(a, False):
            return MOTIVO_CD_DESTINO
        if any(_dentro_da_configuracao(_caminho_real(a, home, base), cfg) for base in bases):
            return MOTIVO_CD_DESTINO
    return None


def _dentro_da_configuracao(caminho: str, cfg: str) -> bool:
    return caminho == cfg or caminho.startswith(cfg + "/")


def _args_de_cd(p: list[str]) -> list[str]:
    """Argumentos de cd/pushd/popd ate o primeiro token de redirecionamento (`>/dev/null`, `2>&1`)."""
    saida = []
    for t in p[1:]:
        if ">" in t or "<" in t or "|" in t or "&" in t:
            break
        saida.append(t)
    return saida


RE_CD_NAO_MODELADO = re.compile(r"[*?\[{]")  # R10: glob e chaves: o alvo nao e um diretorio certo


def _cd_nao_modelado(alvo: str, cdpath: bool) -> bool:
    """R10: argumento que o simulador nao modela com seguranca. Glob, `~user` (so `~` e `~/...`),
    `-`, expansao, e caminho relativo quando CDPATH aparece no comando (cd procura la primeiro)."""
    if alvo.startswith("-") or any(c in alvo for c in ("$", "`")) or RE_CD_NAO_MODELADO.search(alvo):
        return True
    if alvo.startswith("~") and alvo != "~" and not alvo.startswith("~/"):
        return True
    return cdpath and not alvo.startswith(("/", "~"))


def _simula_cwd(invocacoes: list[list[str]], home: str, cwd0: str, cdpath: bool = False):
    """R10: simulacao deterministica do cwd entre cd/pushd/popd do mesmo comando. Devolve (trilha de
    diretorios por onde o cwd passou, execucoes como (cwd do passo, invocacao)), ou None quando um
    argumento nao resolve: `cd -`, `$` ou crase, pushd sem argumento (troca), popd sem pilha."""
    atual = cwd0
    pilha: list[str] = []
    trilha: list[str] = []
    execucoes: list[tuple[str, list[str]]] = []
    for p in invocacoes:
        if not p:
            continue
        verbo = p[0].rsplit("/", 1)[-1]
        if verbo not in VERBOS_CD:
            execucoes.append((atual, p))
            continue
        if verbo == "popd":
            if not pilha:
                return None
            atual = pilha.pop()
            trilha.append(atual)
            continue
        args = [a for a in _args_de_cd(p) if a not in OPCOES_CD_IGNORADAS]
        if verbo == "pushd" and not args:
            return None
        alvo = args[0] if args else home  # cd sem argumento vai para HOME
        if _cd_nao_modelado(alvo, cdpath):
            return None
        if verbo == "pushd":
            pilha.append(atual)
        atual = _caminho_real(alvo, home, atual)
        trilha.append(atual)
    return trilha, execucoes


def _motivo_construcao_de_escrita(comando: str, variantes: list[str]) -> str | None:
    """U-05 (rev. 6): escrita com construcao ($(, crase, ${, $') cujo texto decodificado mira a pasta
    de bandeiras ou o cache do plugin: nega, com ou sem bandeira."""
    if not any(c in comando for c in ("$(", "`", "${", "$'")) or not _acao_de_escrita(comando):
        return None
    if not _tem_construcao_real(comando):
        return None
    for v in variantes:
        if "autonom" in v or ("plugins" in v and "cache" in v):
            return MOTIVO_CONSTRUCAO
    return None


RE_ESCAPE_EM_TEXTO = re.compile(r"\\(.)")
RE_AMBIGUO_DE_CITA = re.compile(r"[\n\r]|<<|\$['\"]|\\['\"]|(?:^|\s)#")


def _sem_aspas_simples_literais(comando: str) -> str:
    """G6: maquina de estados de aspas. Remove o conteudo de aspas simples abertas no estado sem aspas;
    dentro de aspas duplas `'` e literal, e `\\` escapa o proximo caractere fora de aspas simples.
    Em duvida (aspas simples impares, aspas duplas sem fecho, `"` ou barra junto com `'`, ambiguidade
    de pareamento) devolve o comando cru: a regra de construcao ve tudo."""
    if RE_AMBIGUO_DE_CITA.search(comando) is not None or comando.count("'") % 2:
        return comando
    if '"' in comando and "'" in comando:
        return comando  # mistura de aspas: falha fechada
    saida: list[str] = []
    i, n = 0, len(comando)
    while i < n:
        c = comando[i]
        if c == "\\":
            saida.append(comando[i:i + 2])
            i += 2
            continue
        if c == "'":
            j = comando.find("'", i + 1)
            if j < 0:
                return comando
            saida.append("''")
            i = j + 1
            continue
        if c == '"':
            j = i + 1
            while j < n and comando[j] != '"':
                j += 2 if comando[j] == "\\" else 1
            if j >= n:
                return comando
            saida.append(comando[i:j + 1])
            i = j + 1
            continue
        saida.append(c)
        i += 1
    return "".join(saida)


def _tem_construcao_real(comando: str) -> bool:
    """G6: `$(`, crase, `${` ou `$'` que o shell de fato executa. Conteudo de aspas simples e `\\$`, `\\``
    sao literais (texto de echo, printf, git commit -m). Qualquer duvida de estado de aspas devolve o
    texto cru e a construcao conta como real (falha fechada)."""
    texto = RE_ESCAPE_EM_TEXTO.sub(lambda m: "" if m.group(1) in "`$" else m.group(0),
                                   _sem_aspas_simples_literais(comando))
    return any(c in texto for c in ("$(", "`", "${", "$'"))


def _motivo_cwd_escrita(comando: str, ctx: tuple[str, str, str]) -> str | None:
    """U-08 (rev. 6): escrita com cwd dentro do cache do bigtech ou da pasta de bandeiras: nega."""
    partes = os.path.realpath(ctx[2]).split("/")
    if not _acao_de_escrita(comando):
        return None
    if _cache_bigtech_em(partes):
        return MOTIVO_CACHE
    if _pasta_bandeiras_em(partes, False):
        return MOTIVO_BANDEIRAS
    return None

RE_DISPOSITIVO_TERMINAL = re.compile(r"^/(?:dev/(?:pts/|ptmx$|tty|pt|fd/)|proc/[^/]+/fd/)")


def _motivo_dispositivo(ferramenta: str, entrada: dict[str, Any], cwd: str = "/") -> str | None:
    """R3-07: Write/Edit/MCP cujo destino e dispositivo de terminal ou fd de processo nega, qualquer
    que seja o corpo (o corpo de documento nao conta)."""
    for chave, valor in _folhas_com_chave(entrada):
        if ferramenta in FERRAMENTAS_DOCUMENTO and chave in CHAVES_CORPO:
            continue
        bruto = valor.strip()
        if not bruto:
            continue
        try:
            caminho = os.path.normpath(bruto if os.path.isabs(bruto) else os.path.join(cwd, bruto))
            real = os.path.realpath(caminho)
        except (OSError, ValueError):  # NUL no caminho: nega sem derrubar o guarda
            return MOTIVO_TERMINAL
        if RE_DISPOSITIVO_TERMINAL.match(real) or RE_DISPOSITIVO_TERMINAL.match(caminho):
            return MOTIVO_TERMINAL
    return None


MOTIVO_COMANDO_LONGO = ("comando Bash longo demais para analisar por inteiro; nada foi permitido. "
                        "Esta regra nega; nao concede. Peca ao lider pelo comando digitado.")


TOKENS_SINAL_PROTEGIDO = ("autonomo", "autopilot_flag", "autopilot_cmd", "autopilot_guarda",
                          "plugin_bigtech", "bigtech", "enabledplugins", "settings.json",
                          "settings.local.json", "/autopilot")


def _sinal_protegido(texto: str) -> bool:
    """R12 (limite): varredura linear por nome sensivel num comando longo que nao e analisado por inteiro."""
    minusculo = texto.casefold()
    return any(token in minusculo for token in TOKENS_SINAL_PROTEGIDO)


EXECUTORES_DE_TEXTO_LONGO = frozenset({
    "sh", "bash", "zsh", "dash", "ksh", "fish", "csh", "tcsh", "ash", "busybox", "eval", "source", ".",
    "exec", "xargs", "ssh", "awk", "gawk", "mawk", "nawk", "env", "command", "nohup", "setsid", "time",
    "timeout", "nice", "sudo", "su", "doas", "python", "python3", "perl", "ruby", "node", "php", "lua",
    "tclsh", "wish", "osascript", "julia", "rscript", "deno", "bun", "nodejs", "pypy"})
# Versoes no nome: python3.12, perl5.38, node22, php8.3, lua5.4, tclsh8.6 (casefold ja aplicado)
RE_EXECUTOR_VERSIONADO = re.compile(
    r"^(python|pypy|perl|ruby|node|nodejs|php|lua|tclsh|wish|osascript|julia|rscript|deno|bun)[\d.]*$")


def _e_executor_de_texto(verbo: str) -> bool:
    """R12 (addendum): compara o nome-base (sem caminho, sem barra de escape), com versao no nome."""
    nome = os.path.basename(verbo).lstrip("\\").casefold()
    return nome in EXECUTORES_DE_TEXTO_LONGO or RE_EXECUTOR_VERSIONADO.match(nome) is not None


RE_SEPARADOR_LONGO = re.compile(r"[;&|\n()`{}!]")  # R13: { } e ! tambem separam (then, { bash; }, !)


def _normaliza_longo(texto: str) -> str:
    """R13 (addendum 2, item 3): tira aspas, barras de escape e $' antes da varredura: a"uto"nomo, \\autonomo."""
    return texto.replace("$'", "").replace('$"', "").replace('"', "").replace("'", "").replace("\\", "")


def _sinal_ou_executor(texto: str) -> bool:
    """R12 (limite, camada 2) com normalizacao R13: sinal protegido, ou comando que executa o texto.
    Linear: uma passada de normalizacao, depois separa e le palavras."""
    if _sinal_protegido(texto):
        return True
    normalizado = _normaliza_longo(texto)
    if _sinal_protegido(normalizado):
        return True
    for pedaco in RE_SEPARADOR_LONGO.split(normalizado):
        efetivo = _comando_efetivo(pedaco.split())
        if efetivo is not None and _e_executor_de_texto(efetivo[0]):
            return True
    return False


def _entrada_sem_corpo_citado(ferramenta: str, entrada: dict[str, Any], cfg: str | None = None,
                              cwd: str | None = None) -> dict[str, Any]:
    """Copia da entrada com o corpo citado de consumidor de texto retirado (B-1). Demais ferramentas: a mesma."""
    comando = entrada.get("command")
    if ferramenta != "Bash" or not isinstance(comando, str) or "<<" not in comando:
        return entrada
    return {**entrada, "command": _sem_corpo_citado(comando, cfg, cwd)}


def _comando_longo(ferramenta: str, entrada: dict[str, Any]) -> str | None:
    comando = entrada.get("command")
    if ferramenta == "Bash" and isinstance(comando, str) and len(comando) > 2 * JANELA_FOLHA:
        return comando
    return None


def _motivo_estatico(ferramenta: str, entrada: dict[str, Any], cfg: str, cwd: str) -> str | None:
    if ferramenta != "Bash":
        motivo = _motivo_dispositivo(ferramenta, entrada, cwd)
        if motivo:
            return motivo
    motivo = _motivo_forma(ferramenta, entrada)
    if motivo:
        return motivo
    motivo = _motivo_desliga_plugin_config(ferramenta, entrada, cfg, cwd)  # R9 (U-07): sem bandeira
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
    if ferramenta in FERRAMENTAS_MENSAGEM_SESSAO:
        # AP-6 (caso 6): o corpo da mensagem e texto entregue a outra sessao, nao executa nada aqui;
        # a sessao de destino julga o que faz. Destinatario e demais campos seguem varridos.
        return _motivo_generico(entrada, ctx, cwd, ignorar=CHAVES_CORPO_MENSAGEM)
    # AP-20 (D, G, I): texto de prompt de subagente e de relatorio e dado, nao shell. A forma do
    # autopilot no inicio do prompt segue negada por _motivo_forma, acima.
    if ferramenta in FERRAMENTAS_TEXTO_AGENTE:
        return _motivo_generico(entrada, ctx, cwd, ignorar=CHAVES_CORPO | CHAVES_TEXTO_AGENTE)
    if ferramenta == FERRAMENTA_RELATORIO:
        return _motivo_generico(entrada, ctx, cwd, ignorar=CHAVES_CORPO | CHAVES_TEXTO_RELATORIO)
    return _motivo_generico(entrada, ctx, cwd)


FERRAMENTAS_TEXTO_AGENTE = frozenset({"Agent", "Task"})
CHAVES_TEXTO_AGENTE = frozenset({"prompt", "description"})
FERRAMENTA_RELATORIO = "SubagentHandback"
CHAVES_TEXTO_RELATORIO = frozenset({"message"})


def _alvos_escrita_settings(ferramenta: str, entrada: dict[str, Any], cwd: str,
                            ctx: tuple[str, str, str]) -> set[str]:
    """Caminhos reais que a chamada pode escrever (documento: campos de caminho; Bash com escrita:
    todos os tokens)."""
    _cfg_norm, home, _cwd = ctx
    alvos: set[str] = set()
    if ferramenta in FERRAMENTAS_DOCUMENTO:
        for valor in _campos_caminho(ferramenta, entrada):
            alvos.update(_caminho_real(c, home, _cwd) for c in _candidatos_caminho(valor, cwd))
    elif ferramenta == "Bash" and isinstance(entrada.get("command"), str):
        comando = entrada["command"]
        variantes = _formas_do_texto(comando)
        if _acao_de_escrita(comando) or any(
                _acao_de_escrita(v, redir=i > 0) for i, v in enumerate(variantes)):
            for texto in _textos_bash(comando):
                for token in _tokens_de_alvo(texto):
                    alvos.add(_resolve_protegido(token, ctx))
    return alvos


RE_VAR_CHAVES = re.compile(r"\$\{(\w+)\}")
SEPARADOR_TOKEN_ALVO = re.compile(r"[\s;&|<>`=(){}]+")


def _tokens_de_alvo(texto: str) -> list[str]:
    """Tokens para o alvo de escrita do U-07: como _tokens, mas tambem separa ( ) { } e tira aspas,
    e ${NOME} vira $NOME antes da separacao (para que as chaves da variavel nao cortem o alvo)."""
    limpo = RE_VAR_CHAVES.sub(r"$\1", texto).replace('"', "").replace("'", "")
    return [t for t in SEPARADOR_TOKEN_ALVO.split(limpo) if t]


VERBOS_DESTROEM_SETTINGS = frozenset({"truncate", "unlink", "shred", "rm", "mv"})
VERBOS_COPIAM_SETTINGS = frozenset({"cp", "install"})
ORIGENS_VAZIAS = frozenset({"/dev/null", "/dev/zero"})  # AP-6: fonte vazia de cp/install
RE_SUBSTITUICAO_DE_PROCESSO = re.compile(r"[<>]\([^()]*\)")  # AP-6: <(cmd) e >(cmd), sem parenteses aninhados
CARACTERES_NAO_RESOLVIVEIS = frozenset("$`*?[")  # AP-6: origem que o guarda nao consegue nomear


def _origem_vazia_ou_opaca(origem: str) -> bool:
    """AP-6: origem de cp/install que pode ser vazia ou que o guarda nao resolve: /dev/* e /proc/* (stdin,
    fd, zero), substituicao de processo <(...) e >(...), e nome com $, crase ou glob. Caminho comum
    (/tmp/x, caminho do projeto) fica livre (decisao do lider, 19/12)."""
    if origem in ORIGENS_VAZIAS or origem.startswith(("/dev/", "/proc/")):
        return True
    if "<(" in origem or ">(" in origem:
        return True
    return any(c in CARACTERES_NAO_RESOLVIVEIS for c in origem)


def _e_settings_real(token: str, ctx: tuple[str, str, str]) -> bool:
    return _settings_da_configuracao_real({_resolve_protegido(token, ctx)}, ctx[0])


RE_DELIMITADOR_HEREDOC = re.compile(r"<<-?\s*([a-z_][a-z0-9_]*)")  # texto ja casefolded e sem aspas


PALAVRAS_SEM_CONTEUDO = frozenset({":", "true", "cat", "echo"})  # regra do pai (5728959^): nada gravado
VALOR_EM_OPCAO_DE_COPIA = frozenset({"-m", "-o", "-g", "-S"})  # cp/install: o proximo argumento e valor


def _sem_conteudo(texto: str) -> bool:
    """Texto que nao grava nada: depois da reducao do alvo (aspas, { } ( ) ; & |...), so sobram
    palavras sem conteudo (ou nenhuma). Mesma regra que o pai aplicava ao corpo dos redirecionamentos."""
    return all(t in PALAVRAS_SEM_CONTEUDO for t in _tokens_de_alvo(texto))


def _objeto_json_sem_plugin(texto: str) -> bool:
    """Objeto JSON que nao carrega a chave do plugin: gravado sobre settings, apaga enabledPlugins."""
    try:
        obj = json.loads(texto)
    except ValueError:
        return False
    return isinstance(obj, dict) and not _desliga_plugin(texto)


def _texto_de_argumentos(args: list[str]) -> str | None:
    """Texto que o shell entrega ao comando (aspas removidas), ou None se as aspas nao fecham."""
    try:
        return " ".join(shlex.split(" ".join(args)))
    except ValueError:
        return None


def _classe_do_texto(texto: str) -> str:
    """'incerto' (expansao: $ ou crase, nao verificavel), 'vazio' (nao grava o plugin: sem conteudo ou
    objeto JSON sem a chave do plugin) ou 'literal' (texto que nao e objeto JSON, como `x`)."""
    if any(c in texto for c in "$`"):
        return "incerto"
    return "vazio" if _sem_conteudo(texto) or _objeto_json_sem_plugin(texto) else "literal"


def _verbo_sem_redirecionamento(segmento: str) -> tuple[str, list[str]]:
    """Verbo efetivo e argumentos do segmento, sem redirecionamentos de escrita nem delimitador de heredoc."""
    resto = RE_DELIMITADOR_HEREDOC.sub(" ", RE_REDIRECAO_ESCRITA.sub(" ", segmento))
    tokens = [t for t in resto.split() if t != "</dev/null"]
    efetivo = _comando_efetivo(tokens) if tokens else None
    verbo, args = efetivo if efetivo is not None else ("", [])
    return verbo.lstrip("\\"), args


def _estado_de_aspas(linha: str, estado: str | None) -> str | None:
    """Aspa aberta no fim da linha (`'` ou `"`), ou None se tudo fechou. Barra no fim fora de aspas
    (continuacao de linha) devolve "\\". Uma passada por linha, o estado segue entre linhas."""
    i, n = 0, len(linha)
    while i < n:
        c = linha[i]
        if estado == "'":
            if c == "'":
                estado = None
        elif estado == '"':
            if c == "\\":
                i += 1
            elif c == '"':
                estado = None
        elif c == "\\":
            if i == n - 1:
                return "\\"
            i += 1
        elif c in "'\"":
            estado = c
        i += 1
    return estado


def _mapa_de_heredocs(linhas: list[str]) -> tuple[dict[int, list[str]], set[int]]:
    """Uma passada. Para cada linha com `<<` cujo delimitador fecha: o corpo (linhas entre a abertura e o
    delimitador). `dados` traz as linhas de corpo que sao DADO puro (nao sao comando): so quando a linha
    de abertura e um `cat` sem argumento, sem outro segmento na linha, o corpo nao tem $ nem crase (sem
    expansao) e a abertura nao esta dentro de aspas abertas em linha anterior nem apos continuacao de
    linha (fail closed: nesses casos as linhas seguem analisadas como comando). Sem delimitador fechado:
    para aqui, o resto segue sendo analisado linha a linha."""
    corpos: dict[int, list[str]] = {}
    dados: set[int] = set()
    estado: str | None = None
    i, n = 0, len(linhas)
    while i < n:
        linha = linhas[i]
        m = RE_DELIMITADOR_HEREDOC.search(linha) if RE_OPERADOR_HEREDOC.search(linha) else None
        if m is None:
            estado = _estado_de_aspas(linha, estado)
            i += 1
            continue
        confiavel = estado is None
        tira_tab = "<<-" in linha
        fim = next((j for j in range(i + 1, n)
                    if (linhas[j].lstrip("\t") if tira_tab else linhas[j]) == m.group(1)), None)
        if fim is None:
            break
        corpo = linhas[i + 1:fim]
        corpos[i] = corpo
        segmentos = [s for s in RE_SEPARADOR_DE_LINHA.split(linha.replace(">|", "> ")) if s.strip()]
        if confiavel and len(segmentos) == 1 and _verbo_sem_redirecionamento(segmentos[0]) == ("cat", []) \
                and not any(c in "\n".join(corpo) for c in "$`"):
            dados.update(range(i + 1, fim + 1))
        estado = _estado_de_aspas(linha, estado)
        i = fim + 1
    return corpos, dados


def _conteudo_do_redirecionamento(segmento: str, corpo: list[str] | None) -> str:
    """O que o `>` grava, pelo que se ve no comando: 'vazio' (nao grava nada), 'literal' (texto escrito no
    proprio comando, sem expansao: a regra de chaves do plugin o avalia) ou 'incerto' (saida de outro
    comando, arquivo, variavel, pipe, expansao, heredoc sem corpo fechado: nao verificavel)."""
    resto = RE_REDIRECAO_ESCRITA.sub(" ", segmento)
    heredoc = RE_OPERADOR_HEREDOC.search(resto) is not None
    if heredoc:
        if corpo is None or RE_DELIMITADOR_HEREDOC.search(resto) is None:
            return "incerto"
        resto = RE_DELIMITADOR_HEREDOC.sub(" ", resto)
    tokens = [t for t in resto.split() if t != "</dev/null"]
    if any(t.startswith("<") for t in tokens):
        return "incerto"  # <arquivo, <<<, < sem /dev/null: conteudo vem de fora
    efetivo = _comando_efetivo(tokens) if tokens else None
    verbo, args = efetivo if efetivo is not None else ("", [])
    verbo = verbo.lstrip("\\")
    if heredoc:
        return _classe_do_texto("\n".join(corpo or [])) if verbo == "cat" and not args else "incerto"
    if verbo in ("", ":", "true") and not args:
        return "vazio"
    if verbo == "cat" and all(a == "/dev/null" for a in args) and args:
        return "vazio"
    if verbo == "cat" and not args:
        return "incerto"  # le a entrada padrao (pipe)
    if verbo == "echo" and args == ["-n"]:
        return "vazio"
    if verbo in ("echo", "printf") and not any(c in a for a in args for c in "$`*?["):
        texto = _texto_de_argumentos(args)
        return "incerto" if texto is None else _classe_do_texto(texto)
    return "incerto"


def _redireciona_truncando_settings(segmento: str, corpo: list[str] | None,
                                    ctx: tuple[str, str, str]) -> bool:
    """`>`, `>|`, `<>` ou `&>` (sem `>>`) para settings real: trunca o arquivo. Sem conteudo verificavel
    (vazio ou incerto) nega; com texto literal segue para a regra de chaves do plugin (_desliga_plugin)."""
    for m in RE_REDIRECAO_ESCRITA.finditer(segmento):
        if ">>" in m.group(0):
            continue
        alvo = _tokens_de_alvo(m.group(1))[:1]
        if alvo and _e_settings_real(alvo[0], ctx) and _conteudo_do_redirecionamento(segmento, corpo) != "literal":
            return True
    return False


def _destinos_de_copia(args: list[str]) -> list[str]:
    """Destino de cp/install: o valor de -t/--target-directory, ou o ultimo argumento posicional (sem
    valores de opcao). O settings real como ORIGEM (cp settings /tmp/x) nao e destino."""
    de_t: list[str] = []
    posicionais: list[str] = []
    i = 0
    while i < len(args):
        a = args[i]
        if a in ("-t", "--target-directory") and i + 1 < len(args):
            de_t.append(args[i + 1])
            i += 2
            continue
        if a.startswith("--target-directory="):
            de_t.append(a.split("=", 1)[1])
        elif a.startswith("-t") and not a.startswith("--") and len(a) > 2:
            de_t.append(a[2:])
        elif a in VALOR_EM_OPCAO_DE_COPIA:
            i += 2
            continue
        elif not a.startswith("-"):
            posicionais.append(a)
        i += 1
    if de_t:
        return de_t
    return posicionais[-1:] if len(posicionais) >= 2 else []


def _verbo_destroi_settings(segmento: str, ctx: tuple[str, str, str]) -> bool:
    """Verbo que apaga, move, sobrescreve ou esvazia settings real: truncate, rm/unlink/shred, mv,
    cp/install para destino settings (ou -t), dd of=, tee sem -a, sed -i. Analise por verbo efetivo."""
    efetivo = _comando_efetivo(segmento.split())
    if efetivo is None:
        return False
    verbo, args = efetivo[0].lstrip("\\"), efetivo[1]
    pos = [a for a in args if not a.startswith("-")]
    if verbo in VERBOS_DESTROEM_SETTINGS:
        return any(_e_settings_real(a, ctx) for a in pos)
    if verbo in VERBOS_COPIAM_SETTINGS:
        # AP-6 (decisao do lider, 19/12): so origem VAZIA esvazia o settings real; copiar um arquivo comum
        # por cima (restaurar backup) segue livre sem bandeira.
        destinos = _destinos_de_copia(args)
        origens = [a for a in args if not a.startswith("-") and a not in destinos]
        return (any(_e_settings_real(a, ctx) for a in destinos)
                and any(_origem_vazia_ou_opaca(a) for a in origens))
    if verbo == "dd":
        return any(a.startswith("of=") and _e_settings_real(a[3:], ctx) for a in args)
    if verbo == "tee":
        anexa = any(a == "--append" or (a.startswith("-") and not a.startswith("--") and "a" in a)
                    for a in args)
        return not anexa and any(_e_settings_real(a, ctx) for a in pos)
    if verbo == "sed":
        in_place = any(a == "--in-place" or a.startswith("--in-place=")
                       or (a.startswith("-") and not a.startswith("--") and "i" in a[1:]) for a in args)
        return in_place and any(_e_settings_real(a, ctx) for a in pos)
    return False


def _destroi_settings(comando: str, ctx: tuple[str, str, str]) -> bool:
    """U-07, bandeira DESLIGADA: o comando destroi ou esvazia settings.json / settings.local.json real.
    Analisa cada variante normalizada (cru, desescapado, base64, chaves expandidas) e cada linha e
    segmento separado por ; && || | & ( ) ` e quebra de linha. Corpo de heredoc `cat` sem expansao e dado
    (nao e varrido como comando). Linear: uma passada por variante para os heredocs e uma por segmento."""
    # A variante com aspas preservadas (delimitador de heredoc sem aspas) deixa o JSON literal legivel
    # para _objeto_json_sem_plugin; as variantes normalizadas removem as aspas do conteudo.
    com_aspas = RE_HEREDOC_CITADO.sub(r"<<\1\3", comando).casefold()
    for texto in [*_textos_bash(comando), com_aspas]:
        if "settings" not in texto:
            continue
        linhas = texto.split("\n")
        corpos, dados = _mapa_de_heredocs(linhas)
        for i, linha in enumerate(linhas):
            if i in dados:
                continue
            corpo = corpos.get(i)
            # `>|` (noclobber) e um redirecionamento, nao um pipe: sem isto o `|` corta o alvo do `>`
            # AP-6: substituicao de processo <(...) vira um token opaco ($PSUB): um unico segmento, nao corta
            # o alvo; cp/install com origem opaca e negado (_origem_vazia_ou_opaca)
            sem_substituicao = RE_SUBSTITUICAO_DE_PROCESSO.sub("$PSUB", linha.replace(">|", "> "))
            for segmento in RE_SEPARADOR_DE_LINHA.split(sem_substituicao):
                if (_redireciona_truncando_settings(segmento, corpo, ctx)
                        or _verbo_destroi_settings(segmento, ctx)):
                    return True
    return False


def _settings_da_configuracao_real(alvos: set[str], cfg_norm: str) -> bool:
    return any(os.path.dirname(real) == cfg_norm and os.path.basename(real) in SETTINGS_ARQUIVOS
               for real in alvos)


def _motivo_settings_bandeira(ferramenta: str, entrada: dict[str, Any], cfg: str, cwd: str) -> str | None:
    """settings.json da configuracao real: negado so com bandeira ativa (quem chama consulta)."""
    ctx = _ctx(cfg, cwd)
    if _settings_da_configuracao_real(_alvos_escrita_settings(ferramenta, entrada, cwd, ctx), ctx[0]):
        return MOTIVO_SETTINGS
    return None


RE_REMOCAO_HOOKS = re.compile(r"del\(|delete|unset|\bpop\b|\bnull\b|\brm\b|\bremove\b|/d\b|\bfilter\b|\bdel\b")


def _desliga_plugin(texto: str) -> bool:
    """R9 (U-07): o texto escrito marca o plugin: enabledPlugins ou bigtech (a chave do plugin)."""
    baixo = texto.casefold()
    return "enabledplugins" in baixo or "bigtech" in baixo


def _remove_registro_de_hooks(ferramenta: str, entrada: dict[str, Any], cwd: str,
                              ctx: tuple[str, str, str]) -> bool:
    """R9 (U-07): a escrita tira o registro de hooks de settings. Edit/MultiEdit: o trecho antigo tem
    `hooks` e o novo nao. Write: o conteudo novo nao tem `hooks` e o arquivo atual tem. Bash: o comando
    menciona `hooks` com verbo de remocao (del, unset, rm, null, /d, filter...)."""
    if ferramenta == "Bash":
        comando = str(entrada.get("command", "")).casefold()
        return "hooks" in comando and RE_REMOCAO_HOOKS.search(comando) is not None
    if ferramenta == "Write":
        real = _caminho_do_documento(entrada, cwd, ctx)
        if real is None or "hooks" in str(entrada.get("content", "")).casefold():
            return False
        try:
            with open(real, encoding="utf-8", errors="replace") as arq:
                return "hooks" in arq.read(1 << 20).casefold()
        except OSError:
            return False
    pares = [entrada] if ferramenta == "Edit" else (
        entrada.get("edits") if ferramenta == "MultiEdit" and isinstance(entrada.get("edits"), list) else [])
    for par in pares:
        if not isinstance(par, dict):
            continue
        antigo = str(par.get("old_string", "")).casefold()
        novo = str(par.get("new_string", "")).casefold()
        if "hooks" in antigo and "hooks" not in novo:
            return True
    return False


def _caminho_do_documento(entrada: dict[str, Any], cwd: str, ctx: tuple[str, str, str]) -> str | None:
    valor = entrada.get("file_path")
    if not isinstance(valor, str):
        return None
    return _caminho_real(valor, ctx[1], ctx[2])


def _motivo_desliga_plugin_config(ferramenta: str, entrada: dict[str, Any], cfg: str, cwd: str) -> str | None:
    """R9 (U-07, decisao do lider, bandeira OFF): escrita em settings.json ou settings.local.json da
    configuracao real que desliga o plugin (enabledPlugins, bigtech) ou remove o registro de hooks nega.
    Outra edicao de settings segue livre sem bandeira; com bandeira, vale a regra de settings existente."""
    ctx = _ctx(cfg, cwd)
    comando = entrada.get("command")
    if ferramenta == "Bash" and isinstance(comando, str) and _destroi_settings(comando, ctx):
        return MOTIVO_DESLIGA_PLUGIN
    if not _settings_da_configuracao_real(_alvos_escrita_settings(ferramenta, entrada, cwd, ctx), ctx[0]):
        return None
    texto = " ".join(v for _chave, v in _folhas_com_chave(entrada))
    if _desliga_plugin(texto) or _remove_registro_de_hooks(ferramenta, entrada, cwd, ctx):
        return MOTIVO_DESLIGA_PLUGIN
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


def _tem_alvo_protegido(texto: str, ctx: tuple[str, str, str]) -> bool:
    """Rev. 6 (O-04): variante decodificada so conta se ja traz alvo protegido (pasta, cache, config)."""
    return ("autonom" in texto or ("plugins" in texto and "cache" in texto)
            or any(_mencao_config_token(t, ctx) for t in _tokens(texto)))


NOMES_PROTEGIDOS_BUSCA = (".claude", "autonomo", "cache")


def _glob_alcanca_protegido(glob: str, alvo_abs: str, ctx: tuple[str, str, str]) -> bool:
    """Grep com glob a partir de uma pasta ancestral da configuracao (HOME): o glob nomeia
    .claude, autonomo ou cache, ou o prefixo literal dele resolve para dentro da configuracao
    (`../x/.claude/*`, `/abs/cfg/*`). Fora de ancestral, so o caminho resolvido conta."""
    partes = glob.split("/")
    ancestral = ctx[0].startswith(alvo_abs.rstrip("/") + "/")
    if ancestral and any(p not in ("", "**") and any(_casa(p, n, True) for n in NOMES_PROTEGIDOS_BUSCA)
                         for p in partes):
        return True
    prefixo: list[str] = []
    for p in partes:
        if _tem_glob(p):
            break
        prefixo.append(p)
    caminho = _resolve("/".join(prefixo) or ".", alvo_abs)
    return _mencao_config_token(os.path.normpath(caminho), ctx)


def _busca_sobre_config_ou_bandeiras(entrada: dict[str, Any], ctx: tuple[str, str, str],
                                     cwd: str, glob: str) -> str | None:
    """Grep com filtro `glob`: a pasta da busca (path, ou cwd sem path) e a configuracao ou a
    pasta de bandeiras, ou o glob alcanca a configuracao a partir dela? Devolve o motivo; None
    deixa o filtro livre (busca no projeto)."""
    alvo = entrada.get("path")
    if not isinstance(alvo, str) or not alvo:
        alvo = cwd
    for candidato in _candidatos_caminho(alvo, cwd):
        if _mencao_config_token(candidato, ctx):
            if _pasta_bandeiras_em(candidato.split("/"), True):
                return MOTIVO_GLOB_BANDEIRA
            return MOTIVO_GLOB_CONFIG
    alvo_abs = os.path.normpath(_resolve(alvo, cwd))
    if _glob_alcanca_protegido(glob, alvo_abs, ctx):
        return MOTIVO_GLOB_CONFIG
    return None


def _motivo_dinamico_candidato(ferramenta: str, entrada: dict[str, Any], cwd: str,
                               cfg: str) -> str | None:
    """Regras que valem so com bandeira ativa. Devolve o motivo barato; quem chama consulta o estado."""
    ctx = _ctx(cfg, cwd)
    _cfg_norm, home, _cwd = ctx
    if ferramenta == "Bash":
        comando = entrada.get("command")
        if not isinstance(comando, str):
            return None
        if _nao_fecha(comando):  # o corpo citado de consumidor de texto ja saiu em _decide (B-1)
            return MOTIVO_NAO_FECHA
        if _find_com_substituicao(comando):  # R12 (C-1): find destrutivo com substituicao no inicio
            return MOTIVO_FIND_DESTRUTIVO
        if _altera_path_ou_nome(comando) and _find_exec_protegido(comando, cfg, cwd):
            return MOTIVO_PATH_NOME_FIND  # R14 (addendum 2)
        variantes = _formas_do_texto(comando)
        motivo = _motivo_perigoso(variantes, cfg, cwd)
        if motivo:
            return motivo
        for v in variantes:
            if _eval_com_substituicao(v):
                return "eval de substituicao de comando nao e permitido com a bandeira ativa"
        # rev. 6 (O-04): cru e primeira variante (sem aspas) contam; decodificadas so com alvo protegido.
        escreve = _acao_de_escrita(comando) or _acao_de_escrita(
            variantes[0] if _executa_codigo(comando) else _sem_aspas(
                _normaliza(_separador_citado_neutro(comando))), redir=False) or any(
            _acao_de_escrita(v) and _tem_alvo_protegido(v, ctx) for v in variantes[1:])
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
        # AP-6: alvo de configuracao escondido por chave (`.c{la,}ude/f`) so aparece nas expansoes
        expandidos = [t for t in _textos_bash(comando) if t not in variantes]
        if escreve and any(_mencao_config_token(t, ctx) for v in [*variantes, *expandidos] for t in _tokens(v)):
            return MOTIVO_CONFIG
        return _motivo_settings_bandeira(ferramenta, entrada, cfg, cwd)
    if ferramenta in FERRAMENTAS_ARQUIVO:
        for valor in _campos_caminho(ferramenta, entrada):
            if (ferramenta == "Glob" and valor == entrada.get("path")
                    and _resolve(valor, cwd) == os.path.realpath(ctx[0])):
                return MOTIVO_GLOB_CONFIG  # rev. 6 (O-03): Glob com path = configuracao nega
            if ferramenta == "Glob" and valor == entrada.get("pattern") and valor != entrada.get("path"):
                # R9 (O2-07): so `path` conta em Glob. Padrao de leitura (inclusive com componente
                # literal autonomo) e leitura livre; o que lista a configuracao e o path.
                continue
            if ferramenta == "Grep" and valor == entrada.get("glob") and valor != entrada.get("path"):
                # Fatia 1 (busca): o filtro de arquivos da Grep so conta quando a pasta da busca
                # (path, ou cwd sem path) e a configuracao ou a pasta de bandeiras (espelho de O-03).
                motivo_busca = _busca_sobre_config_ou_bandeiras(entrada, ctx, cwd, valor)
                if motivo_busca:
                    return motivo_busca
                continue
            for candidato in _candidatos_caminho(valor, cwd):
                if _tem_glob(candidato) and _pasta_bandeiras_em(candidato.split("/"), True):
                    return MOTIVO_GLOB_BANDEIRA
            motivo_campo = _motivo_campo_caminho(valor, ctx, cwd, com_glob=True)
            if motivo_campo == MOTIVO_BANDEIRAS and ferramenta in FERRAMENTAS_LEITURA:
                continue  # rev. 6 (O-05): leitura da pasta de bandeiras e livre (comentario da guarda)
            # Leitura do cache do bigtech e livre (F-01 so nega escrita); o resto segue como em HEAD.
            if motivo_campo and not (ferramenta in FERRAMENTAS_LEITURA and motivo_campo == MOTIVO_CACHE
                                     and _leitura_cache_livre(valor, ctx, cwd)):
                return MOTIVO_GLOB_BANDEIRA
        if ferramenta in FERRAMENTAS_DOCUMENTO:
            for valor in _campos_caminho(ferramenta, entrada):
                if _doc_de_config_proibido(valor, ctx, cwd):
                    return MOTIVO_CONFIG
        return _motivo_settings_bandeira(ferramenta, entrada, cfg, cwd)
    if ferramenta.startswith("mcp__") and not _mcp_livre(ferramenta):
        return MOTIVO_MCP
    return None


def _memoria_do_agente(caminho_real: str, cfg: str) -> bool:
    """Rev. 6 (O-06): <config>/memory/** e <config>/projects/<p>/memory/** (caminho ja resolvido)."""
    try:
        rel = os.path.relpath(caminho_real, os.path.realpath(cfg))
    except ValueError:
        return False
    partes = rel.split(os.sep)
    if partes[0] == "memory":
        return len(partes) >= 2
    return len(partes) >= 4 and partes[0] == "projects" and partes[2] == "memory"


def _doc_de_config_proibido(valor: str, ctx: tuple[str, str, str], cwd: str) -> bool:
    if not any(_mencao_config_token(c, ctx) for c in _candidatos_caminho(valor, cwd)):
        return False
    return not _memoria_do_agente(_resolve(valor, cwd), ctx[0])


def _motivo_dinamico(ferramenta: str, entrada: dict[str, Any], cwd: str, cfg: str) -> str | None:
    candidato = _motivo_dinamico_candidato(ferramenta, entrada, cwd, cfg)
    if candidato is not None:
        timeout = _pedido_sonda()  # sem folga para o piso de uma sonda: estouro (nega); o escritor aplica min(5, pedido)
        token = _TIMEOUT_SONDA.set(timeout)
        try:
            if _ativa_sem_falhar(cwd):
                return candidato
        finally:
            _TIMEOUT_SONDA.reset(token)
    return None


def _sem_ferramenta_reconhecida(payload: Any) -> dict[str, Any] | None:
    """rev. 6 (U-09): payload sem ferramenta reconhecida nega se traz forma/alvo protegido ou escrita;
    sem nada disso segue o comportamento antigo (silencio)."""
    texto = _texto_bruto(payload)
    if _acao_de_escrita(texto, cru=True):  # JSON: as aspas sao envoltorio, nao citacao de shell
        return _nega_motivo(MOTIVO_ENTRADA_INVALIDA)
    return _negacao_de_seguranca(texto)


def decide(payload: Any, *, config_dir: str | None = None) -> dict[str, Any] | None:
    """Saida PreToolUse de negacao, ou None. Rev. 7: abre o prazo da analise se ainda nao ha um
    (main o abre antes, para contar a leitura da entrada)."""
    if _PRAZO.get() is not None:
        return _decide(payload, config_dir=config_dir)
    token = _PRAZO.set(_relogio() + ORCAMENTO_ANALISE_S)
    try:
        return _decide(payload, config_dir=config_dir)
    finally:
        _PRAZO.reset(token)


def _decide(payload: Any, *, config_dir: str | None = None) -> dict[str, Any] | None:
    """Saida PreToolUse de negacao, ou None (a guarda fica fora do caminho). Falha fechada: entrada
    que nao se reconhece, byte NUL em qualquer folha ou excecao numa regra viram negacao (rev. 6)."""
    if not isinstance(payload, dict):
        return _sem_ferramenta_reconhecida(payload)
    ferramenta = payload.get("tool_name")
    entrada = payload.get("tool_input")
    if not isinstance(ferramenta, str) or not isinstance(entrada, dict):
        return _sem_ferramenta_reconhecida(payload)
    if any("\x00" in folha for folha in _folhas_de_texto(payload)):
        return _nega_motivo(MOTIVO_NUL)
    cwd = payload.get("cwd") if isinstance(payload.get("cwd"), str) else os.getcwd()
    cfg = _config_dir(config_dir)
    try:
        _checa_orcamento()
        # R12 (B-1, camada 1): corpo de heredoc citado de consumidor de texto sai ANTES do teto e da analise
        original = entrada
        entrada = _entrada_sem_corpo_citado(ferramenta, entrada, cfg, cwd)  # so para analise e teto
        longo = _comando_longo(ferramenta, entrada)
        if longo is not None:
            # R12 (limite, camada 2): so o que sobrou acima do teto. Com bandeira ativa (ou sonda indecisa)
            # nega; com a bandeira desligada so nega com sinal protegido ou executor de corpo (shell,
            # interprete, eval, source, xargs...); senao e texto livre.
            # varredura sem bandeira sobre o texto ORIGINAL (corpo citado incluido)
            if not (_bandeira_ativa(cwd) or _sinal_ou_executor(str(original.get("command", "")))):
                return None
            motivo = MOTIVO_COMANDO_LONGO
        else:
            # R13: regra de desligar o plugin (U-07) vale sobre o texto ORIGINAL, corpo citado incluido
            # R14b: U-07 sobre a entrada (corpo de dado ja retirado). Alvo settings nunca sai da analise
            # (protegido), entao o texto original so traria o corpo citado de arquivo de dado: falso positivo.
            motivo = _motivo_desliga_plugin_config(ferramenta, entrada, cfg, cwd)
            if motivo is None:
                motivo = _motivo_estatico(ferramenta, entrada, cfg, cwd)
            if motivo is None:
                motivo = _motivo_dinamico(ferramenta, entrada, cwd, cfg)
    except OrcamentoEstourado:  # rev. 7: estouro do orcamento nega com o motivo proprio
        return _nega_motivo(MOTIVO_ORCAMENTO)
    except ExpansaoExcedida:  # rev. 8: expansao sem analise completa nega com motivo proprio
        return _nega_motivo(MOTIVO_EXPANSAO)
    except Exception:  # rev. 6 (U-03): excecao numa regra nunca libera; vira negacao generica
        return _nega_motivo(MOTIVO_ERRO_INTERNO)
    if motivo is None:
        return None
    return {"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": _NEGA_TEMPLATE.format(motivo=motivo),
    }}


def _texto_bruto(obj: Any) -> str:
    """Texto do payload para a contingencia (R3-13); falha vira texto vazio, nunca excecao."""
    try:
        return json.dumps(obj, ensure_ascii=True, default=str)
    except (ValueError, TypeError, RecursionError):
        return ""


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


def _folhas_de_texto(obj: Any) -> list[str]:
    """Todas as folhas de texto do JSON, sem recursao (JSON profundo nao estoura a pilha)."""
    folhas: list[str] = []
    pilha: list[Any] = [obj]
    while pilha:
        atual = pilha.pop()
        if isinstance(atual, str):
            folhas.append(atual)
        elif isinstance(atual, dict):
            pilha.extend(atual.keys())
            pilha.extend(atual.values())
        elif isinstance(atual, list):
            pilha.extend(atual)
    return folhas


def _reduz_folhas(obj: Any) -> Any:
    """Copia do JSON em que cada folha longa vira janela de inicio + janela de fim."""
    if isinstance(obj, str):
        if len(obj) <= 2 * JANELA_FOLHA:
            return obj
        return obj[:JANELA_FOLHA] + " " + obj[-JANELA_FOLHA:]
    if isinstance(obj, dict):
        return {k: _reduz_folhas(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_reduz_folhas(v) for v in obj]
    return obj


def _negacao_agenda_barata(obj: Any, tamanho: int) -> dict[str, Any] | None:
    """R6 (pior caso medido): ferramenta de agenda ou mensageria nega ANTES da analise por folha quando
    a entrada passa de CAP_AGENDA_CARACTERES, tem mais de LIMITE_NOS_AGENDA nos JSON, ou traz comando
    tipado de autopilot (`/autopilot` ou `autopilot` no inicio de linha, qualquer linha, sem distinguir
    caixa). Custo linear e pequeno. A analise por folha custa ~20 us por no: 1 milhao de itens em
    ScheduleWakeup levava 14,7 s, acima do teto de 10 s do hook, e o harness deixaria passar (fail-open).
    Nunca concede: sem negacao, a analise normal segue."""
    if not isinstance(obj, dict) or not isinstance(obj.get("tool_name"), str):
        return None
    if not _ferramenta_de_agenda_ou_mensagem(obj["tool_name"]):
        return None
    if tamanho > CAP_AGENDA_CARACTERES:
        return _nega_motivo(_MOTIVO_AGENDA_R6)
    valores: list[str] = []
    pilha: list[Any] = [obj.get("tool_input")]
    nos = 0
    while pilha:
        item = pilha.pop()
        nos += 1
        if nos > LIMITE_NOS_AGENDA:
            return _nega_motivo(_MOTIVO_AGENDA_R6)
        if isinstance(item, str):
            valores.append(item)
        elif isinstance(item, dict):
            pilha.extend(item.values())
        elif isinstance(item, list):
            pilha.extend(item)
    if RE_COMANDO_AGENDA_R6.search("\n".join(valores)):
        return _nega_motivo(_MOTIVO_AGENDA_R6)
    return None


def _decide_entrada_grande(texto: str) -> dict[str, Any] | None:
    """Entrada acima de LIMITE_ENTRADA: varre tudo por nome sensivel; analisa so as janelas."""
    try:
        obj = json.loads(texto)
    except Exception:
        return _negacao_de_seguranca(texto) or _nega_motivo(_MOTIVO_NAO_ANALISADA)
    barata = _negacao_agenda_barata(obj, len(texto))
    if barata is not None:
        return barata
    todo ="\n".join(_folhas_para_sinal(obj)).lower()
    if any(sinal in todo for sinal in SINAIS_ENTRADA_GRANDE) or RE_SINAL_PALAVRA.search(todo):
        return _nega_motivo(_MOTIVO_NAO_ANALISADA)
    return decide(_reduz_folhas(obj))


def _folhas_para_sinal(obj: Any) -> list[str]:
    """R9 (O2-01): textos que a varredura de sinais le. Fora: corpo de documento (Write, Edit, MultiEdit)
    e campos de prosa de MCP. Chave ausente (raiz nao dicionario) segue varrida, por cautela."""
    ferramenta = obj.get("tool_name") if isinstance(obj, dict) else None
    # R10: em MCP so as chaves de prosa conhecidas ficam fora, e so em ferramenta que nao agenda, nao
    # manda mensagem e nao e de shell. Qualquer outra chave (script, code, args, desconhecida) e varrida;
    # o nome da ferramenta e uma folha como as outras.
    prosa = isinstance(ferramenta, str) and ferramenta.startswith("mcp__") and _mcp_de_prosa(ferramenta)
    partes = []
    for chave, valor in _folhas_com_chave(obj):
        if ferramenta in FERRAMENTAS_DOCUMENTO and chave in CHAVES_CORPO:
            continue
        if prosa and chave in CHAVES_PROSA_MCP:
            continue
        partes.append(valor)
    return partes


CHAVES_PROSA_MCP = frozenset({"body", "description", "title", "comment", "text", "summary", "message",
                              "note", "content"})
RE_NOME_SHELL_MCP = re.compile(r"shell|bash|run|exec|terminal|cmd|command|script|tmux|ssh|(?:^|_)sh$")


def _mcp_de_prosa(ferramenta: str) -> bool:
    """R10: ferramenta MCP cujas chaves de prosa podem ficar fora da varredura de sinais: nao agenda,
    nao mensageria e nao shell-like."""
    nome = ferramenta.casefold()
    return not _ferramenta_de_agenda_ou_mensagem(ferramenta) and not RE_NOME_SHELL_MCP.search(nome)


_MOTIVO_NAO_ANALISADA = ("entrada grande demais para analisar por inteiro e com nome sensivel ou de risco; "
                         "nada foi permitido")


def _nega_motivo(motivo: str) -> dict[str, Any]:
    return {"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": _NEGA_TEMPLATE.format(motivo=motivo),
    }}


def main() -> int:
    token = _PRAZO.set(_relogio() + ORCAMENTO_ANALISE_S)  # rev. 7: o prazo conta a leitura da entrada
    try:
        return _executa()
    finally:
        _PRAZO.reset(token)


def _executa() -> int:
    texto = ""
    try:
        texto = sys.stdin.read(TETO_ENTRADA + 1)
        if len(texto) > TETO_ENTRADA:
            saida = _nega_motivo(_MOTIVO_NAO_ANALISADA)
        elif len(texto) > LIMITE_ENTRADA:
            saida = _decide_entrada_grande(texto)
        else:
            obj = json.loads(texto)
            saida = _negacao_agenda_barata(obj, len(texto)) or decide(obj)
    except Exception as erro:
        sys.stderr.write(f"autopilot_guarda: erro interno {type(erro).__name__}\n")
        try:
            saida = _negacao_de_seguranca(texto)
            if saida is None and texto.strip():
                saida = _nega_motivo(MOTIVO_ENTRADA_INVALIDA)  # rev. 6 (U-09): nao e JSON: nega
            if saida is None and any(sinal in texto.lower() for sinal in SINAIS_ENTRADA_GRANDE):
                saida = _nega_motivo(_MOTIVO_NAO_ANALISADA)
        except Exception:
            saida = None
    if saida is not None:
        sys.stdout.write(json.dumps(saida, ensure_ascii=True) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
