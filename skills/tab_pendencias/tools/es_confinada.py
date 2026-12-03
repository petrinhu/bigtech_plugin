"""E/S de arquivo confinada a raizes-capacidade (SEC-ES1, fatia F1).

Unica porta de arquivo da tab_pendencias e dos hooks dela. Nenhuma operacao
recebe caminho absoluto: toda operacao recebe (Raiz, rel). Recusa herda de
BaseException, de proposito, para nenhum `except Exception` antigo transformar
uma recusa em "vazio" (fail-open).

Decisao de desenho: docs/house e /var/tmp/verif_cons/decisao_ciso_es_confinada.md
(secoes 3.1 a 3.6). API congelada: nao mudar assinatura sem voltar ao CISO.
"""
from __future__ import annotations

from dataclasses import dataclass

# --- tetos (secao 3.4) -------------------------------------------------------

TETOS = {"todo": 8 << 20, "config": 64 << 10, "ref": 1 << 10, "journal": 1 << 20,
         "inbox": 1 << 20, "estado": 64 << 10, "licenca": 4 << 10, "log": 1 << 20}


# --- recusa (principio 6: herda de BaseException) ------------------------------

class Recusa(BaseException):
    """Recusa de confinamento. motivo: link | nao_regular | nao_pasta | hard_link |
    grande | dono | modo | nome | muitos | fora_da_raiz | plataforma | erro_es |
    nao_utf8."""

    def __init__(self, motivo: str, raiz: str, rel: str) -> None:
        super().__init__(motivo, raiz, rel)
        self.motivo = motivo
        self.raiz = raiz
        self.rel = rel

    def mensagem(self) -> str:
        raise NotImplementedError("SEC-ES1 F1: Recusa.mensagem")


# --- raiz (capacidade) --------------------------------------------------------

class Raiz:
    """Raiz opaca. Use como context manager; __exit__ fecha fds e handles."""

    tipo: str

    def __enter__(self) -> Raiz:
        raise NotImplementedError("SEC-ES1 F1: Raiz.__enter__")

    def __exit__(self, *exc) -> bool:
        raise NotImplementedError("SEC-ES1 F1: Raiz.__exit__")


@dataclass(frozen=True)
class Info:
    tamanho: int
    mtime: float
    nlink: int
    dono: int | None
    modo: int


@dataclass(frozen=True)
class Entrada:
    nome: str
    tipo: str  # "arquivo" | "pasta" | "link" | "especial"


@dataclass(frozen=True)
class Varredura:
    arquivos: tuple[str, ...]
    recusados: tuple[tuple[str, str], ...]  # (rel, motivo)


# --- fabricas (callsite restrito pela guarda, secao 4.2) -----------------------

def raiz_de_repo(caminho_canonico: str, tipo: str) -> Raiz:
    raise NotImplementedError("SEC-ES1 F1: raiz_de_repo")


def raiz_sem_repo(pasta: str) -> Raiz:
    raise NotImplementedError("SEC-ES1 F1: raiz_sem_repo")


def raiz_estado(nome: str, *, criar: bool) -> Raiz | None:
    raise NotImplementedError("SEC-ES1 F1: raiz_estado")


def raiz_licenca_no_mdash() -> Raiz | None:
    raise NotImplementedError("SEC-ES1 F1: raiz_licenca_no_mdash")


def raiz_operador(caminho_arquivo: str) -> tuple[Raiz, str]:
    raise NotImplementedError("SEC-ES1 F1: raiz_operador")


def raiz_sombra() -> Raiz:
    raise NotImplementedError("SEC-ES1 F1: raiz_sombra")


def procurar_acima(inicio: str, nome: str) -> str | None:
    raise NotImplementedError("SEC-ES1 F1: procurar_acima")


def caminho_canonico(caminho: str) -> str:
    raise NotImplementedError("SEC-ES1 F1: caminho_canonico")


def _nome_reservado_windows(nome: str) -> bool:
    """Regra de nomes da 3.3 (so Windows na producao; funcao pura, testavel em qualquer SO)."""
    raise NotImplementedError("SEC-ES1 F1: _nome_reservado_windows")


# --- operacoes ----------------------------------------------------------------

def tipo(raiz: Raiz, rel: str) -> str:
    raise NotImplementedError("SEC-ES1 F1: tipo")


def info(raiz: Raiz, rel: str) -> Info | None:
    raise NotImplementedError("SEC-ES1 F1: info")


def ler_bytes(raiz: Raiz, rel: str, *, teto: int) -> bytes | None:
    raise NotImplementedError("SEC-ES1 F1: ler_bytes")


def ler_texto(raiz: Raiz, rel: str, *, teto: int) -> str | None:
    raise NotImplementedError("SEC-ES1 F1: ler_texto")


def ler_rastreado(raiz: Raiz, rel: str, *, teto: int) -> bytes | None:
    raise NotImplementedError("SEC-ES1 F1: ler_rastreado")


def listar(raiz: Raiz, rel_pasta: str, *, teto_entradas: int = 10_000) -> list[Entrada] | None:
    raise NotImplementedError("SEC-ES1 F1: listar")


def varrer(raiz: Raiz, rel_pasta: str, *, sufixos: tuple[str, ...], pular: frozenset[str],
           teto_arquivos: int = 50_000, profundidade: int = 32) -> Varredura:
    raise NotImplementedError("SEC-ES1 F1: varrer")


def substituir(raiz: Raiz, rel: str, dados: bytes, *, conferir: bool = True) -> None:
    raise NotImplementedError("SEC-ES1 F1: substituir")


def criar_exclusivo(raiz: Raiz, rel: str, dados: bytes, *, modo: int = 0o600) -> bool:
    raise NotImplementedError("SEC-ES1 F1: criar_exclusivo")


def anexar(raiz: Raiz, rel: str, dados: bytes, *, teto_arquivo: int) -> None:
    raise NotImplementedError("SEC-ES1 F1: anexar")


def remover(raiz: Raiz, rel: str) -> bool:
    raise NotImplementedError("SEC-ES1 F1: remover")


def garantir_pasta(raiz: Raiz, rel: str, *, modo: int = 0o700) -> None:
    raise NotImplementedError("SEC-ES1 F1: garantir_pasta")


def copiar_para(origem: Raiz, rel: str, destino: Raiz, rel_destino: str, *, teto: int,
                exigir_dono: bool = True) -> None:
    raise NotImplementedError("SEC-ES1 F1: copiar_para")


def remover_arvore(raiz: Raiz) -> None:
    raise NotImplementedError("SEC-ES1 F1: remover_arvore")


class Trava:
    def __init__(self, raiz: Raiz, rel: str, *, timeout: float, intervalo: float = 0.05):
        raise NotImplementedError("SEC-ES1 F1: Trava.__init__")

    def __enter__(self) -> Trava:
        raise NotImplementedError("SEC-ES1 F1: Trava.__enter__")

    def __exit__(self, *exc) -> bool:
        raise NotImplementedError("SEC-ES1 F1: Trava.__exit__")


# --- registro (secao 3.4 e 3.6; fonte unica dos caminhos tocados) --------------

@dataclass(frozen=True)
class Caminho:
    raiz: str
    padrao: str
    ops: frozenset
    teto: int
    consumidores: tuple

    def __post_init__(self) -> None:
        return None


# Tetos git_cru espelhados como literais (git_cru segue dono dos valores reais;
# a F2 trava a igualdade). Ver _LIMITE_* em git_cru.py.
_L_INDICE = 64 * 1024 * 1024
_L_CONFIG = 1024 * 1024
_L_PACKED = 4 * 1024 * 1024
_L_REF = 4096
_L_GITFILE = 4096
_L_ARQUIVO = 16 * 1024 * 1024
_MAX_BYTES_CHK = 1_000_000

REGISTRO: tuple[Caminho, ...] = (
    Caminho("worktree", "TODO.md", frozenset({"tipo", "info", "ler", "substituir"}),
            TETOS["todo"], ("todo_sync", "todo_intake", "todo_fix", "todo_audit",
                            "todo_health", "todo_freshness", "session_signals")),
    Caminho("worktree", ".tab_pendencias.ini", frozenset({"tipo", "ler"}), TETOS["config"],
            ("todo_lib", "todo_intake", "todo_audit", "wsjf")),
    Caminho("worktree", ".tab-staleness.json", frozenset({"ler"}), TETOS["config"],
            ("reminder_topo",)),
    Caminho("worktree", ".no_mdash.json", frozenset({"tipo", "ler"}), TETOS["config"],
            ("no_mdash_staged", "no_mdash")),
    Caminho("worktree", ".bigtech-porte", frozenset({"tipo"}), 0, ("reminder_topo",)),
    Caminho("worktree", "inbox", frozenset({"listar", "pasta"}), 0,
            ("concurrent_inbox", "todo_migrate_inbox")),
    Caminho("worktree", "inbox/*.md", frozenset({"ler", "criar", "remover"}), TETOS["inbox"],
            ("concurrent_inbox",)),
    Caminho("worktree", "**/*.md", frozenset({"varrer", "ler"}), _MAX_BYTES_CHK,
            ("chk21",)),
    Caminho("worktree", "**", frozenset({"ler_rastreado"}), _L_ARQUIVO,
            ("git_cru_entradas",)),
    Caminho("sem_repo", "TODO.md", frozenset({"ler", "substituir", "travar"}), TETOS["todo"],
            ("todo_lib",)),
    Caminho("sem_repo", ".TODO.md.lock", frozenset({"travar"}), 0, ("lock",)),
    Caminho("gitdir", "todo-sync-ref", frozenset({"tipo", "ler", "substituir"}), TETOS["ref"],
            ("todo_sync",)),
    Caminho("gitdir", "todo-freshness.log", frozenset({"ler", "anexar"}), TETOS["log"],
            ("todo_freshness", "todo_health")),
    Caminho("gitdir", "index", frozenset({"info", "listar", "copiar"}), _L_INDICE,
            ("git_cru_sombra",)),
    Caminho("gitdir", "sharedindex.*", frozenset({"info", "listar", "copiar"}), _L_INDICE,
            ("git_cru_sombra",)),
    Caminho("gitdir", "HEAD", frozenset({"ler"}), _L_GITFILE, ("git_cru_entradas",)),
    Caminho("gitdir", "commondir", frozenset({"ler"}), _L_GITFILE, ("git_cru_entradas",)),
    Caminho("gitdir", "gitdir", frozenset({"ler"}), _L_GITFILE, ("git_cru_entradas",)),
    Caminho("commondir", "config", frozenset({"tipo", "ler", "copiar"}), _L_CONFIG,
            ("git_cru_sombra",)),
    Caminho("commondir", "packed-refs", frozenset({"tipo", "ler", "copiar"}), _L_PACKED,
            ("git_cru_sombra",)),
    Caminho("commondir", "refs/**", frozenset({"tipo", "ler", "copiar"}), _L_REF,
            ("git_cru_sombra",)),
    Caminho("commondir", "shallow", frozenset({"tipo", "ler", "copiar"}), _L_REF,
            ("git_cru_sombra",)),
    Caminho("commondir", "objects/**", frozenset({"varrer"}), 0, ("git_cru_entradas",)),
    Caminho("commondir", "objects/info/alternates", frozenset({"tipo"}), 0,
            ("git_cru_entradas",)),
    Caminho("commondir", "objects/info/http-alternates", frozenset({"tipo"}), 0,
            ("git_cru_entradas",)),
    Caminho("commondir", "worktrees/*/gitdir", frozenset({"ler"}), _L_GITFILE,
            ("git_cru_entradas",)),
    Caminho("commondir", "tab-pendencias", frozenset({"pasta", "listar"}), 0, ("journal_escrever",)),
    Caminho("commondir", "tab-pendencias/intake-journal", frozenset({"pasta", "listar"}), 0,
            ("journal_escrever", "journal_listar")),
    Caminho("commondir", "tab-pendencias/todo.write.lock", frozenset({"travar"}), 0, ("lock",)),
    Caminho("commondir", "tab-pendencias/intake-journal/*.json",
            frozenset({"ler", "substituir", "remover"}), TETOS["journal"],
            ("journal_escrever", "journal_listar")),
    Caminho("estado", "*.json",
            frozenset({"listar", "info", "ler", "criar", "substituir", "remover"}),
            TETOS["estado"], ("reminder_sessionstart", "reminder_userprompt")),
    Caminho("estado", "claude-tab-sess-*.json",
            frozenset({"listar", "info", "ler", "criar", "substituir", "remover"}),
            TETOS["estado"], ("reminder_sessionstart",)),
    Caminho("licenca", "licenca_*.json", frozenset({"ler"}), TETOS["licenca"],
            ("no_mdash",)),
    # Folha dada pelo operador. Desvio registrado no relatorio da F1: "tipo" entra
    # porque o irmao do no_mdash (excecao_de_origem) precisa de tipo antes de ler.
    Caminho("operador", "*", frozenset({"tipo", "ler", "substituir"}), TETOS["todo"],
            ("todo_audit", "todo_intake", "todo_migrate_inbox", "no_mdash")),
    Caminho("sombra", "config", frozenset({"criar", "pasta", "copiar"}), 0, ("git_cru_sombra",)),
    Caminho("sombra", "objects", frozenset({"pasta"}), 0, ("git_cru_sombra",)),
    Caminho("sombra", "index", frozenset({"copiar"}), _L_INDICE, ("git_cru_sombra",)),
    Caminho("sombra", "shallow", frozenset({"copiar"}), _L_REF, ("git_cru_sombra",)),
    Caminho("sombra", "sharedindex.*", frozenset({"copiar"}), _L_INDICE, ("git_cru_sombra",)),
    Caminho("sombra", "", frozenset({"remover_arvore"}), 0, ("git_cru_sombra",)),
)

# Traco de operacoes (raiz.tipo, rel, op). None em producao; o teste liga para provar
# completude (C2 da secao 7.2).
TRILHA: list | None = None
