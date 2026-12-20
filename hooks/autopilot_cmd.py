#!/usr/bin/env python3
"""Hook UserPromptSubmit do autopilot (flag-v2 11.1 e 11.2).

Faz duas coisas a cada prompt:
1. Se o prompt bruto e um comando /autopilot valido (autopilot_origem), chama o
   unico escritor (autopilot_flag.aplicar_ordem) com o registro de origem do
   contrato e nota o desfecho: aplicada, sem mudanca, recusada ou falhou.
2. Com uma bandeira valida ativa, mostra o banner em TODO prompt.

Sem bandeira, plugin desabilitado, configuracao ilegivel ou plataforma sem
suporte: silencio e saida 0. Nunca bloqueia um prompt comum e nunca imprime
traceback no contexto. Saida: JSON com hookSpecificOutput.additionalContext.

Executado com `python3 -I`: o -I tira o diretorio do script do sys.path, entao
o hook o insere explicitamente, e nunca importa modulo do cwd.
"""
from __future__ import annotations

import datetime
import json
import os
import re
import subprocess
import sys
from typing import Any

HOOKS_DIR = os.path.dirname(os.path.abspath(__file__))
if HOOKS_DIR not in sys.path:
    sys.path.insert(0, HOOKS_DIR)

import autopilot_origem as origem

try:
    import autopilot_flag as flag
    _FLAG_OK = True
except Exception:  # modulo ausente ou quebrado: o hook fica silencioso
    flag = None  # type: ignore[assignment]
    _FLAG_OK = False

PLUGIN_ID = "bigtech@petrinhu"
PLATAFORMAS_SUPORTADAS = ("linux", "darwin")
LIMITE_ENTRADA = 1 << 20
PROTOCOLO_REL = os.path.join("skills", "autopilot", "references", "protocolo.md")
ECO_MAXIMO = 80  # B: a ordem ecoada numa linha, no maximo 80 caracteres
EPOCA_MAXIMA = 253402300799  # D: 9999-12-31T23:59:59 UTC, limite do calendario de datetime
BANNER_INDISPONIVEL = "Autopilot ligado. Banner indisponível."


def plataforma_suportada(plataforma: str | None = None) -> bool:
    return (plataforma or sys.platform) in PLATAFORMAS_SUPORTADAS


def _settings_ilegivel(config_dir: str) -> bool:
    """settings.json existe mas nao le como JSON de objeto (ausente conta como legivel: sem plugin)."""
    caminho = os.path.join(config_dir, "settings.json")
    if not os.path.exists(caminho):
        return False
    try:
        with open(caminho, encoding="utf-8") as fh:
            return not isinstance(json.load(fh, object_pairs_hook=_sem_repeticao), dict)
    except (OSError, ValueError):
        return True


def _sem_repeticao(pares: list[tuple[str, Any]]) -> dict[str, Any]:
    """R3-11: chave repetida em settings e ilegivel (JSON ambiguo nao decide nada)."""
    vistos: dict[str, Any] = {}
    for chave, valor in pares:
        if chave in vistos:
            raise ValueError(f"chave repetida em settings: {chave}")
        vistos[chave] = valor
    return vistos


def plugin_ligado(config_dir: str) -> bool:
    """Settings do usuario com o plugin habilitado? Ausente ou ilegivel: nao."""
    try:
        with open(os.path.join(config_dir, "settings.json"), encoding="utf-8") as fh:
            dados: Any = json.load(fh, object_pairs_hook=_sem_repeticao)
        habilitados = dados.get("enabledPlugins") if isinstance(dados, dict) else None
        return isinstance(habilitados, dict) and habilitados.get(PLUGIN_ID) is True
    except (OSError, ValueError):
        return False


CLAUDE_NOMES = ("claude", "claude-code")
FLAGS_NAO_INTERATIVO = ("-p", "--print")
RE_VERSAO = re.compile(r"^\d+(\.\d+)*$")


def _info_processo(pid: int, proc_root: str) -> tuple[int, str, list[str]] | None:
    """(pai, executavel, argv). Linux: /proc/<pid>/exe e cmdline. Sem /proc (darwin): ps comm=.

    No darwin o argv e so [comm]: a identidade vem do executavel, nunca dos argumentos.
    """
    if os.path.isdir(proc_root):
        try:
            with open(os.path.join(proc_root, str(pid), "status"), encoding="utf-8") as fh:
                ppid = next(int(linha.split()[1]) for linha in fh if linha.startswith("PPid:"))
            with open(os.path.join(proc_root, str(pid), "cmdline"), "rb") as fh:
                argv = [a.decode("utf-8", "replace") for a in fh.read(65536).split(b"\0") if a]
        except (OSError, StopIteration, ValueError, IndexError):
            return None
        try:
            exe = os.readlink(os.path.join(proc_root, str(pid), "exe"))
        except OSError:
            exe = ""
        return ppid, exe, argv
    saida = _ps(["ppid=,comm=", pid])
    if saida is None:
        return None
    partes = saida.split(None, 1)
    try:
        ppid = int(partes[0])
    except (IndexError, ValueError):
        return None
    comm = partes[1].strip() if len(partes) > 1 else ""
    return ppid, comm, []


def _ps(campos: list[object]) -> str | None:
    """Saida de `ps -o <campos> -p <pid>`; None se falhar. Sem shell e sem partir a linha."""
    formato, pid = str(campos[0]), str(campos[1])
    try:
        saida = subprocess.run(["ps", "-o", formato, "-p", pid], capture_output=True,
                               text=True, timeout=2, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    linha = saida.stdout.strip()
    if saida.returncode != 0 or not linha:
        return None
    return linha


def _executavel_claude(exe: str, argv: list[str]) -> bool:
    """Identidade do claude pelo executavel REAL (realpath). argv[0] nunca conta: `exec -a` o forja.

    - basename do executavel em CLAUDE_NOMES; ou
    - binario versionado: basename numerico e um diretorio `claude` no caminho do executavel; ou
    - node: argv[1] realpath com basename cli.js dentro de um diretorio claude/claude-code.
    """
    if not exe:
        return False
    real = os.path.realpath(exe)
    partes = real.split("/")
    base = partes[-1]
    if base in CLAUDE_NOMES:
        return True
    if RE_VERSAO.match(base) and "claude" in partes[:-1]:
        return True
    if base == "node" and len(argv) > 1:
        script = os.path.realpath(argv[1])
        partes_script = script.split("/")
        if partes_script[-1] == "cli.js" and any(
                c in CLAUDE_NOMES or c == "claude" for c in partes_script[:-1]):
            return True
    return False


def _ancestral_claude(pid: int, proc_root: str, limite: int) -> tuple[int, list[str]] | None:
    """(pid, argv) do primeiro ancestral claude provado pelo executavel, ou None.

    O argv devolvido e o da linha de comando (Linux) ou o do `ps args=` (darwin, so depois de provado).
    """
    atual = pid
    visitados: set[int] = set()
    for _ in range(limite):
        if atual <= 1 or atual in visitados:
            return None
        visitados.add(atual)
        info = _info_processo(atual, proc_root)
        if info is None:
            return None
        ppid, exe, argv = info
        if _executavel_claude(exe, argv):
            if not os.path.isdir(proc_root):
                linha = _ps(["args=", atual])
                if linha is None:
                    return None
                argv = linha.split()
            return atual, argv
        atual = ppid
    return None


def _claude_interativo(pid: int, proc_root: str, limite: int) -> bool:
    """True so se o primeiro claude provado pelo executavel existe e nao roda com -p/--print."""
    achado = _ancestral_claude(pid, proc_root, limite)
    if achado is None:
        return False
    return not any(a in FLAGS_NAO_INTERATIVO or a.startswith("--output-format") for a in achado[1])


def _terminal_do_claude(pid: int, proc_root: str) -> bool:
    """R11: o processo claude ancestral tem terminal de controle? A prova e do claude, nao do hook (que
    roda em sessao nova e nunca tem /dev/tty). Linux: fd 0, 1 ou 2 em /dev/pts ou /dev/tty, ou tty_nr
    diferente de zero em /proc/<pid>/stat. Darwin: `ps -o tty=` nao vazio e diferente de `??`.
    Sem evidencia legivel: nao ha terminal (fail-closed)."""
    if not os.path.isdir(proc_root):
        saida = _ps(["tty=", pid])
        return saida is not None and saida.strip() not in ("", "??")
    base = os.path.join(proc_root, str(pid))
    for descritor in ("0", "1", "2"):
        try:
            destino = os.readlink(os.path.join(base, "fd", descritor))
        except OSError:
            continue
        if destino.startswith(("/dev/pts/", "/dev/tty")):
            return True
    try:
        with open(os.path.join(base, "stat"), encoding="utf-8") as fh:
            campos = fh.read().rsplit(")", 1)[1].split()
        return int(campos[4]) != 0  # tty_nr: campo 7 do stat (indice 4 depois do nome entre parenteses)
    except (OSError, IndexError, ValueError):
        return False


def humano_pelo_ancestral(pid: int, proc_root: str = "/proc", limite: int = 32) -> bool:
    """R11 (contrato 11.2 passo 4): humano so se o claude ancestral e interativo (sem -p/--print/
    --output-format) E tem terminal de controle. O terminal do proprio hook nao entra na decisao."""
    achado = _ancestral_claude(pid, proc_root, limite)
    if achado is None:
        return False
    claude_pid, argv = achado
    if any(a in FLAGS_NAO_INTERATIVO or a.startswith("--output-format") for a in argv):
        return False
    return _terminal_do_claude(claude_pid, proc_root)


def claude_nao_interativo(pid: int, proc_root: str = "/proc", limite: int = 32) -> bool:
    """Fail-closed (contrato 11.2 passo 4): sem ancestral claude interativo provado, nao e humano.

    Ancestral claude com -p/--print/--output-format, ausencia dele, /proc ilegivel e ps
    indisponivel contam como nao humano. So um claude interativo sem -p conta como humano.
    """
    return not _claude_interativo(pid, proc_root, limite)


def sessao_nao_humana(pid: int | None = None, proc_root: str = "/proc") -> bool:
    """DEFESA EM PROFUNDIDADE, NAO PROVA. Nao humano = sem claude interativo com terminal provado no
    ancestral. `pid` e o ponto de partida da busca (padrao: o pai do hook)."""
    return not humano_pelo_ancestral(os.getppid() if pid is None else pid, proc_root)


def _config_dir(config_dir: str | None) -> str:
    return config_dir or os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(
        os.path.expanduser("~"), ".claude")


def _plugin_root(plugin_root: str | None) -> str:
    return plugin_root or os.environ.get("CLAUDE_PLUGIN_ROOT") or os.path.dirname(HOOKS_DIR)


def _epoca(valor: object) -> int | None:
    """D: epoca usavel no banner; bool, texto, nao positivo e fora do calendario viram None."""
    if isinstance(valor, bool) or not isinstance(valor, int):
        return None
    return valor if 0 < valor <= EPOCA_MAXIMA else None


def _hora(epoch: int) -> str:
    try:
        return datetime.datetime.fromtimestamp(epoch).strftime("%H:%M")
    except (OverflowError, OSError, ValueError):  # fuso no limite do calendario: horario desconhecido
        return "--:--"


def _eco(texto: str) -> str:
    """B: a ordem como uma linha so, com os caracteres de controle escapados por ascii() e no maximo 80."""
    escapado = ascii(texto)[1:-1]  # ascii() poe aspas em volta; a nota as dispensa
    if len(escapado) > ECO_MAXIMO:
        escapado = escapado[:ECO_MAXIMO - 3] + "..."
    return escapado


def _le_registro_ativo(config_dir: str, nome: str) -> dict[str, Any] | None:
    """Le a bandeira que o leitor ja validou. So para mostrar tempos no banner."""
    caminho = os.path.join(flag.diretorio_bandeiras(config_dir), nome)
    try:
        fd = os.open(caminho, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        with os.fdopen(fd, "rb") as fh:
            dados = json.loads(fh.read(flag.LIMITE_BYTES + 1).decode("utf-8"))
    except (OSError, ValueError):
        return None
    return dados if isinstance(dados, dict) else None


def _banner(selecao, config_dir: str, agora: int) -> str:
    registro = _le_registro_ativo(config_dir, selecao.nome_ativo or "") or {}
    ligado = _epoca(registro.get("ligado_em_epoch"))
    if ligado is not None:
        horas = max(0, agora - ligado) // 3600
        idade = f"há {horas}h" if horas >= 1 else "há menos de 1h"
    else:
        idade = "há tempo desconhecido"
    partes = [f"Autopilot ligado {idade}", f"nível {selecao.efetivo.nivel}"]
    if selecao.efetivo.dormindo:
        fim = _epoca(registro.get("sleep_expira_epoch"))
        partes.append("dormindo" + (f" até {_hora(fim)}" if fim is not None else ""))
    if selecao.efetivo.nivel == "yolo":
        fim = _epoca(registro.get("yolo_expira_epoch"))
        partes[1] += f" até {_hora(fim)}" if fim is not None else ""
    caminho = os.path.join(os.path.dirname(HOOKS_DIR), PROTOCOLO_REL)
    return ". ".join(partes) + f". Regras: {caminho}"


def _estado(cwd: str, config_dir: str, agora: int) -> tuple[str | None, bool]:
    """(banner ou None, ativa?). Nunca levanta excecao para o chamador."""
    selecao = flag.avaliar_projeto(cwd, config_dir=config_dir, agora=agora)
    if selecao.status != "ACTIVE" or selecao.efetivo is None:
        return None, False
    try:
        return _banner(selecao, config_dir, agora), True
    except Exception:  # D: um banner ruim nao apaga a nota; o resultado da escrita segue
        return BANNER_INDISPONIVEL, True


def _aviso_yolo(fim: int) -> list[str]:
    """Texto fixo da SKILL (autopilot, secao 4, --yolo): aviso, o que protege, o risco aberto."""
    return [
        (f"ATENÇÃO: --yolo ligado até {_hora(fim)} (8 h). Libera as 6 classes irreversíveis; legal e secret-key continuam com o líder. "
         "Nunca: gasto e comandos perigosos. Modo altamente NÃO recomendado: "
         "você o usa sob sua conta e risco."),
        ("Com gates que leiam a flag, as ações das 6 classes passam sem pedido de permissão; "
         "sem eles, a flag não concede nada na camada de permissão e valem as suas regras de permissão."),
        ("Até o plugin provar que distingue a ordem digitada da enviada por `claude -p`, um agente que "
         "abra uma sessão `claude -p` neste repositório pode obter o yolo."),
    ]


def _aviso_fila_devida() -> str:
    return "Fila devida: a sessão acordou; entregue a fila do eficacia antes de seguir (seção 2)."


def _junta(linhas: list[str], banner: str | None) -> str:
    texto = "\n".join(linha for linha in linhas if linha)
    return f"{texto}\n{banner}" if banner else texto


def _rotulo_status(banner: str | None) -> str:
    return banner if banner else "Autopilot desligado neste repositório."


RE_SLUG_NOTA = re.compile(r"[A-Za-z0-9._-]{1,64}")


def _nota_desfecho(acao: str, motivo: str, arquivo: str = "") -> str:
    if acao == "GRAVADO":
        return "Resultado: aplicada."
    if acao == "SEM_ESCRITA":
        # AP-20 (F): a nota nomeia o projeto pelo slug do arquivo da bandeira (sem .json); sem slug valido, curta
        slug = os.path.basename(arquivo)[:-len(".json")] if arquivo.endswith(".json") else ""
        if RE_SLUG_NOTA.fullmatch(slug):
            return f"Resultado: sem mudança ({slug})."
        return "Resultado: sem mudança."
    if acao == "RECUSADO":
        return f"Resultado: recusada ({motivo}). Nada foi gravado."
    return f"Resultado: falhou ({motivo}). Nada foi confirmado no disco."


def processa(payload: dict[str, Any], *, escritor=None, agora: int | None = None,
             plugin_root: str | None = None, plataforma: str | None = None,
             config_dir: str | None = None, state_home: str | None = None) -> str | None:
    """Texto do contexto para este prompt, ou None (silencio)."""
    prompt = payload.get("prompt")
    if not isinstance(prompt, str):
        return None
    cwd = payload.get("cwd")
    if not isinstance(cwd, str) or not cwd:
        cwd = os.getcwd()
    cfg = _config_dir(config_dir)
    if not _FLAG_OK:
        return None
    if not plugin_ligado(cfg):
        # R3-12: settings ilegivel com ordem de comando tem recusa visivel; plugin desligado, silencio.
        if _settings_ilegivel(cfg) and origem.interpreta(prompt) is not None:
            linha = (f"Ordem: {_eco(origem.sem_envelope(prompt))}. Recusada (CONFIG_ILEGIVEL): "
                     "settings.json ilegível; nada foi gravado.")
            return _junta([linha], None)
        return None
    relogio = int(datetime.datetime.now().timestamp()) if agora is None else agora
    res = origem.interpreta(prompt)
    if res is None:
        if not plataforma_suportada(plataforma):
            return None
        banner, _ativa = _estado(cwd, cfg, relogio)
        return banner
    ordem_texto = _eco(origem.sem_envelope(prompt))
    if not plataforma_suportada(plataforma):
        aviso = f"Ordem: {ordem_texto}. Autopilot não suportado nesta plataforma; nada foi gravado."
        return _junta([aviso], None)
    if isinstance(res, origem.Recusa):
        banner, _ativa = _estado(cwd, cfg, relogio)
        linha = (f"Ordem: {ordem_texto}. Recusada ({res.codigo}): {res.motivo}. "
                 "Nada foi gravado.")
        return _junta([linha], banner)
    if res.sem_argumento or res.acoes == frozenset({"status"}):
        banner, _ativa = _estado(cwd, cfg, relogio)
        return _junta([f"Ordem: {_eco(res.ordem_verbatim)}. Somente leitura."], _rotulo_status(banner))
    escrever = escritor if escritor is not None else flag.aplicar_ordem
    registro: dict[str, Any] = {}
    fila_devida = False
    arquivo = ""
    try:
        resultado = escrever(cwd, prompt, prompt_id=str(payload.get("prompt_id") or ""),
                             session_id=str(payload.get("session_id") or ""),
                             plugin_root=_plugin_root(plugin_root),
                             sessao_interativa=not sessao_nao_humana(), config_dir=cfg,
                             state_home=state_home, agora=relogio)
        acao = str(resultado.acao)
        motivo = str(resultado.motivo or "")
        registro = dict(getattr(resultado, "registro", None) or {})
        fila_devida = getattr(resultado, "fila_devida", False) is True
        arquivo = str(getattr(resultado, "arquivo", "") or "")
    except Exception as erro:  # o hook nunca quebra; o tipo do erro basta para o diagnostico
        acao, motivo = "FALHOU", f"erro interno {type(erro).__name__}"
    banner, _ativa = _estado(cwd, cfg, relogio)
    linhas = [f"Ordem: {_eco(res.ordem_verbatim)}. {_nota_desfecho(acao, motivo, arquivo)}"]
    fim = registro.get("yolo_expira_epoch")
    if acao == "GRAVADO" and "yolo" in res.acoes and isinstance(fim, int):
        # F-02 (AP-8): as tres frases da SKILL, secao 4, bullet --yolo (teste le o SKILL.md). So o horario
        # de expiracao e variavel; o resto e texto fixo, sem conteudo inventado.
        linhas.extend(_aviso_yolo(fim))
    if acao == "GRAVADO" and fila_devida:
        # flag-v2 2.4 e 8: --wake, e --on a partir de SLEEP, reportam a fila devida sem consumi-la.
        # A SKILL (secao 2) manda entregar a fila quando a nota a marca como devida.
        linhas.append(_aviso_fila_devida())
    return _junta(linhas, banner)


def _le_entrada() -> str:
    return sys.stdin.read(LIMITE_ENTRADA + 1)


def main() -> int:
    try:
        bruto = _le_entrada()
        if len(bruto) > LIMITE_ENTRADA:
            return 0
        payload = json.loads(bruto)
        if not isinstance(payload, dict):
            return 0
        nota = processa(payload)
    except Exception as erro:  # saida 0 sempre; nada de traceback no contexto
        sys.stderr.write(f"autopilot_cmd: erro interno {type(erro).__name__}\n")
        return 0
    if nota:
        # additionalContext: o modelo recebe a nota. systemMessage: a nota tambem aparece na tela
        # do lider. Que a tela a mostre de fato e medido na prova viva (P1), nao garantido aqui.
        saida = {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit",
                                        "additionalContext": nota},
                 "systemMessage": nota}
        sys.stdout.write(json.dumps(saida, ensure_ascii=True) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
