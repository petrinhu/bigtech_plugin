#!/usr/bin/env python3
# tools/session_signals.py -- motor de sinais de frescor (Fase 6 / TAB-HOOK-*)
# SPDX-License-Identifier: Apache-2.0
# Licença: Apache-2.0 (ver NOTICE na raiz do plugin).
# Derivado do projeto standalone tab_pendencias, do mesmo autor, relicenciado sob Apache-2.0.
"""
tools/session_signals.py

Motor de sinais de frescor da TODO.md (Fase 6). Read-only, offline, sem LLM,
sem rede, sem escrever no TODO. Predicados deterministicos com relogio
injetavel (`now=datetime.date`).

Consumidores: `todo_health.py` (CLI humano) e o adapter de hook
`tools/hooks/tab_pendencias_reminder.py` (SessionStart + UserPromptSubmit).
A regra de negocio mora aqui -- o adapter so formata e emite. Qual sinal
pertence a qual evento tambem e regra deste modulo (`SIGNALS_BY_EVENT` /
`signals_for_event`, TAB-HOOK-005).
"""
from __future__ import annotations

import datetime
import os
import sys
import time
from dataclasses import dataclass, field

import es_confinada as es
import git_cru
import todo_lib as L

try:
    import concurrent_inbox as CI
except ImportError:  # pragma: no cover
    CI = None

try:
    import intake_journal as J
except ImportError:  # pragma: no cover
    J = None


SIGNAL_IDS = (
    "TAB_TODO_CREATE_REQUIRED",
    "TAB_STATUS_SYNC_RECOMMENDED",
    "TAB_TRIAGE_REQUIRED",
    "TAB_CONCURRENT_INBOX_PRESENT",
    "TAB_LEADER_DECISION_AGED",
    "TAB_VERIFICATION_AGING",
    "TAB_INTAKE_RECOVERY_REQUIRED",
)

# Textos ao MODELO (additionalContext do hook), em ingles (I18N-O6). Nenhum
# leitor de tela: format_human so alimenta o hook. Tokens que outro codigo le
# (TAB_*, nomes de comando, status "🔍 Pendente verificação", INBOX, --drain,
# state != DONE) ficam literais. Sem reordenar por relogio (TAB-HOOK-003).
_HUMAN = {
    "TAB_TODO_CREATE_REQUIRED": (
        "Git repository has no TODO.md at the root. Run "
        "/bigtech:tab_pendencias --create."
    ),
    "TAB_STATUS_SYNC_RECOMMENDED": (
        "There are ⏳/🔄 items and the table has not been touched for several "
        f"commits/days. Run {L.comando_tool('todo_sync.py')} (cheap; never reorders)."
    ),
    "TAB_TRIAGE_REQUIRED": (
        "INBOX needs triage: classifiable, aged residual and/or concurrent "
        "inbox/. Run --drain at the next safe point (not a full reorder by clock)."
    ),
    "TAB_CONCURRENT_INBOX_PRESENT": (
        "There are findings in inbox/ (fallback between sessions). "
        "Drain them in the main session."
    ),
    "TAB_LEADER_DECISION_AGED": (
        "A leader decision in the residual INBOX has aged (cycles or age). "
        "Present 2-3 options with trade-offs (AskUserQuestion), then run the "
        "intake again after the decision."
    ),
    "TAB_VERIFICATION_AGING": (
        "Items in 🔍 Pendente verificação accumulate without the table being "
        "touched. Check the branch CI and close with ✅ those that turned green."
    ),
    "TAB_INTAKE_RECOVERY_REQUIRED": (
        "The intake journal has orphans (state != DONE). Run idempotent "
        "recovery before a new intake."
    ),
}


@dataclass
class Signal:
    id: str
    active: bool
    reasons: list = field(default_factory=list)

    def to_dict(self):
        return {"id": self.id, "active": self.active, "reasons": list(self.reasons)}


@dataclass
class SignalReport:
    """Resultado de collect_signals. `signals` na ordem de SIGNAL_IDS."""
    signals: list = field(default_factory=list)
    metrics: dict = field(default_factory=dict)
    root: str = ""
    now: object = None

    def active(self):
        return [s for s in self.signals if s.active]

    def by_id(self, signal_id):
        for s in self.signals:
            if s.id == signal_id:
                return s
        return None

    def is_active(self, signal_id):
        s = self.by_id(signal_id)
        return bool(s and s.active)

    def to_flags(self):
        """Flags aditivas para o dict de retorno do todo_health."""
        out = {}
        for s in self.signals:
            key = s.id.lower()
            out[key] = s.active
        return out


# --- Roteamento por evento de hook (TAB-HOOK-005) ---------------------------
#
# O MESMO adapter e ligado a dois eventos do harness (SessionStart e
# UserPromptSubmit). Sem roteamento, cada sinal ativo era emitido nos DOIS
# eventos e a mesma mensagem de defasagem se repetia a cada turno.
#
# Criterio da particao:
#   - SessionStart      -> sinais de ESTADO DO REPOSITORIO, que nao mudam a
#                          cada prompt (granularidade de commit/dia/ciclo de
#                          drain). Reavaliar por turno so gera ruido.
#   - UserPromptSubmit  -> sinais REATIVOS AO TURNO, que outra sessao/agent
#                          pode produzir enquanto esta sessao roda, e cuja
#                          acao esperada acontece dentro do turno.
#
# Onde o criterio nao decide sozinho, decide o lider. `TAB_INTAKE_RECOVERY_
# REQUIRED` cabe nas duas leituras (o orfao pode nascer no meio da sessao,
# mas tambem e estado durado do repositorio) e a escolha foi feita em 19/08/2026
# pelo SessionStart, alinhando com a letra do plano de campanha. O criterio
# de desempate foi ZERO repeticao ao usuario -- o custo aceito esta anotado
# na propria entrada da tupla.
#
# A particao e EXAUSTIVA e DISJUNTA sobre SIGNAL_IDS: todo sinal pertence a
# exatamente um evento (garantido por teste). Um sinal em dois eventos
# reintroduziria a duplicacao.
EVENT_SESSION_START = "SessionStart"
EVENT_USER_PROMPT_SUBMIT = "UserPromptSubmit"

_SESSION_START_SIGNALS = (
    # repo git sem TODO.md: so muda quando alguem cria o arquivo.
    "TAB_TODO_CREATE_REQUIRED",
    # defasagem por commits/dias: granularidade de commit, nao de prompt.
    "TAB_STATUS_SYNC_RECOMMENDED",
    # "planejar um --drain": decisao tomada uma vez por sessao. A parcela
    # rapida (inbox/ concorrente) tem sinal proprio por turno.
    "TAB_TRIAGE_REQUIRED",
    # envelhecimento em dias/ciclos de drain.
    "TAB_LEADER_DECISION_AGED",
    # contagem de 🔍 + dias sem tocar a tabela: planejamento de onda.
    "TAB_VERIFICATION_AGING",
    # orfao de journal de intake. Decisao de produto em 19/08/2026: alinhar com
    # a letra do plano de campanha (docs/campanha/PLANO-MELHORIA-BIGTECH-CLAUDE-CODE-2026-08-16.md)
    # e o journal write-ahead de tools/intake_journal.py. A escolha foi ZERO
    # repeticao; trade-off aceito e explicito: orfao que NASCE no meio da
    # sessao so aparece na sessao seguinte.
    "TAB_INTAKE_RECOVERY_REQUIRED",
)

_USER_PROMPT_SIGNALS = (
    # inbox/*.md e escrito por OUTRA sessao enquanto esta roda.
    "TAB_CONCURRENT_INBOX_PRESENT",
)

SIGNALS_BY_EVENT = {
    EVENT_SESSION_START: _SESSION_START_SIGNALS,
    EVENT_USER_PROMPT_SUBMIT: _USER_PROMPT_SIGNALS,
}

# `hook_event_name` ausente/vazio (invocacao manual, harness de terceiro,
# payload truncado): assume SessionStart. Nao e arbitrario --
#  (a) e o lado que NAO repete: SessionStart dispara poucas vezes por sessao,
#      enquanto assumir UserPromptSubmit emitiria a cada turno, exatamente o
#      defeito que este roteamento conserta;
#  (b) e o conjunto informativo (estado do repositorio), que e o que um
#      consumidor manual quer ver;
#  (c) emitir NADA deixaria o hook indistinguivel de "nenhum sinal ativo"
#      para todo harness que nao mande o campo -- falha silenciosa.
DEFAULT_EVENT = EVENT_SESSION_START


def normalize_event(event):
    """Normaliza `hook_event_name`.

    Ausente/vazio -> DEFAULT_EVENT. Conhecido (case-insensitive) -> forma
    canonica. DESCONHECIDO -> devolvido como veio, e nao casa nenhuma chave
    de SIGNALS_BY_EVENT: um evento para o qual ninguem projetou o conteudo
    emite silencio, nao ruido.
    """
    if event is None:
        return DEFAULT_EVENT
    name = str(event).strip()
    if not name:
        return DEFAULT_EVENT
    for known in SIGNALS_BY_EVENT:
        if name.lower() == known.lower():
            return known
    return name


def signals_for_event(report, event=None):
    """Novo SignalReport contendo so os sinais que pertencem a `event`.

    Nao muta o relatorio de origem; `metrics` e copiado por valor.
    """
    allowed = SIGNALS_BY_EVENT.get(normalize_event(event), ())
    kept = [s for s in report.signals if s.id in allowed]
    return SignalReport(
        signals=kept,
        metrics=dict(report.metrics),
        root=report.root,
        now=report.now,
    )


def _is_todo_work_pending(status):
    """⏳ ou 🔄 apenas (TAB_STATUS_SYNC_RECOMMENDED; 🎨 nao conta)."""
    s = (status or "").strip()
    return s.startswith(("⏳", "🔄"))


def _mtime_todo(todo):
    """mtime do TODO.md pela porta (es.info, seguindo nada), nas duas raizes
    (worktree e sem_repo tem `info` no REGISTRO). None se ausente ou nao medivel.
    Recusa (link, FIFO) atravessa como es.Recusa, como nas demais leituras."""
    raiz, rel = L.raiz_do_todo(todo)
    try:
        inf = es.info(raiz, rel)
        return inf.mtime if inf is not None else None
    finally:
        raiz.fechar()


def todo_touch_stats(root, now_ts=None):
    """(commits_since_touch, days_since_touch) do ultimo commit em TODO.md.

    TODO.md untracked ou sem baseline: commits=None; dias via mtime se
    o arquivo existir. Fora de repo git: (None, None) se sem arquivo.
    """
    if now_ts is None:
        now_ts = time.time()
    todo = L.find_todo(root)
    if not todo:
        return None, None

    if L.repo_root(root) is None:
        m = _mtime_todo(todo)
        if m is None:
            return None, None
        return None, max(0.0, (now_ts - m) / 86400.0)

    try:
        h = (git_cru.git_cru_texto(["rev-list", "-1", "HEAD", "--", "TODO.md"],
                                   cwd=root).strip())
    except git_cru.GitCruErro:
        h = ""
    if not h:
        m = _mtime_todo(todo)
        if m is None:
            return None, None
        return None, max(0.0, (now_ts - m) / 86400.0)

    commits = None
    try:
        c = git_cru.git_cru_texto(["rev-list", "--count", f"{h}..HEAD"], cwd=root).strip()
    except git_cru.GitCruErro:
        c = ""  # desconhecido (None): nao e zero, e nao vira "" silencioso no caminho do repo
    if c.isdigit():
        commits = int(c)

    days = None
    try:
        ct = git_cru.timestamp_commit(root, h)
    except git_cru.GitCruErro:
        ct = None
    if ct is not None:
        days = max(0.0, (now_ts - ct) / 86400.0)
    else:
        m = _mtime_todo(todo)
        days = max(0.0, (now_ts - m) / 86400.0) if m is not None else None
    return commits, days


def collect_signals(root, now=None, cfg=None, now_ts=None):
    """Avalia todos os SIGNAL_IDS no repositorio `root`.

    `now`: datetime.date injetavel (aging). `now_ts`: epoch float para
    commits/dias desde toque no TODO.md. `cfg`: dict de limiares (defaults
    via load_signals_config). Nunca levanta para o hook (falhas parciais
    degradam o sinal afetado).
    """
    if now is None:
        now = datetime.date.today()
    if now_ts is None:
        now_ts = time.time()
    root = os.path.abspath(root) if root else ""
    try:
        todo = L.find_todo(root) if root else None
    except (git_cru.GitCruErro, es.Recusa):
        # Repo nao verificavel ou caminho recusado: o contrato e nunca levantar
        # para o hook. Sem TODO confiavel nao ha sinal de tabela a emitir.
        todo = None
    if cfg is None:
        cfg = L.load_signals_config(todo)

    max_cycles = int(cfg.get("triage_max_cycles", 2))
    max_age_days = int(cfg.get("triage_max_age_days", 1))
    verif_min_count = int(cfg.get("verification_aging_min_count", 5))
    verif_min_days = int(cfg.get("verification_aging_min_days", 7))
    sync_min_commits = int(cfg.get("status_sync_min_commits", 5))
    sync_min_days = int(cfg.get("status_sync_min_days", 3))

    metrics = {
        "has_todo": bool(todo),
        "is_git": bool(root and L.repo_root(root)),
        "n_items": 0,
        "n_pending_work": 0,  # ⏳/🔄
        "n_verif": 0,
        "inbox_count": 0,
        "classifiable_count": 0,
        "residual_count": 0,
        "aged_residual_count": 0,
        "needs_leader_count": 0,
        "needs_leader_aged_count": 0,
        "concurrent_inbox_count": 0,
        "journal_orphan_count": 0,
        "commits_since_todo_touch": None,
        "days_since_todo_touch": None,
    }

    signals_map = {sid: Signal(id=sid, active=False, reasons=[])
                   for sid in SIGNAL_IDS}

    # --- CREATE: git sem TODO.md ---
    if metrics["is_git"] and not todo:
        signals_map["TAB_TODO_CREATE_REQUIRED"].active = True
        signals_map["TAB_TODO_CREATE_REQUIRED"].reasons.append("git_sem_todo")

    commits, days = (None, None)
    if todo:
        commits, days = todo_touch_stats(root, now_ts=now_ts)
    metrics["commits_since_todo_touch"] = commits
    metrics["days_since_todo_touch"] = days

    text = ""
    items = []
    if todo:
        text = L.ler_todo_texto(root) or ""  # Recusa atravessa: nada de "" silencioso
        tbl = L.parse_table(text) if text else None
        if tbl:
            items = tbl["items"]
            metrics["n_items"] = len(items)

    n_pending_work = sum(1 for it in items if _is_todo_work_pending(it["status"]))
    n_verif = sum(1 for it in items if L.is_awaiting_verification(it["status"]))
    metrics["n_pending_work"] = n_pending_work
    metrics["n_verif"] = n_verif

    entries = L.inbox_entries(text) if text else []
    classifiable = [e for e in entries if e["classifiable"]]
    residual = [e for e in entries if not e["classifiable"]]
    metrics["inbox_count"] = len(entries)
    metrics["classifiable_count"] = len(classifiable)
    metrics["residual_count"] = len(residual)

    aged_residual = []
    leader_aged = []
    needs_leader = []
    for e in residual:
        reason = (e.get("triage") or {}).get("fields", {}).get("reason")
        if reason == "needs-leader-decision":
            needs_leader.append(e)
        if L.residual_is_aged(
            e, now=now, max_cycles=max_cycles, max_age_days=max_age_days
        ):
            aged_residual.append(e)
            if reason == "needs-leader-decision":
                leader_aged.append(e)
    metrics["aged_residual_count"] = len(aged_residual)
    metrics["needs_leader_count"] = len(needs_leader)
    metrics["needs_leader_aged_count"] = len(leader_aged)

    concurrent_count = 0
    if CI is not None and root:
        try:
            concurrent_count = CI.count_pending(root)
        except (es.Recusa, CI.ConcurrentInboxError) as exc:
            # SEC-ES1 (item 11): recusa da inbox nao vira zero em silencio.
            # A contagem fica 0 no contrato, mas a nota diz que NAO foi feita.
            # so o motivo curto: o texto da excecao pode trazer caminho de fora (O2)
            motivo = exc.motivo if isinstance(exc, es.Recusa) else type(exc).__name__
            sys.stderr.write(f"tab_pendencias: inbox/ recusada ({motivo}), "
                             "contagem nao feita\n")
        except Exception:
            concurrent_count = 0
    metrics["concurrent_inbox_count"] = concurrent_count

    orphan_count = 0
    if J is not None and root:
        try:
            jd = J.journal_dir_for(cwd=root)
            if jd:
                orphan_count = len(J.list_orphans(jd))
        except Exception:
            orphan_count = 0
    metrics["journal_orphan_count"] = orphan_count

    # --- STATUS_SYNC: ⏳/🔄 E (commits>=N OU days>=D) ---
    if n_pending_work > 0 and todo:
        bate_c = commits is not None and commits >= sync_min_commits
        bate_d = days is not None and days >= sync_min_days
        if bate_c or bate_d:
            sig = signals_map["TAB_STATUS_SYNC_RECOMMENDED"]
            sig.active = True
            if bate_c:
                sig.reasons.append(f"commits_since_todo_touch={commits}")
            if bate_d:
                sig.reasons.append(
                    f"days_since_todo_touch={int(days) if days is not None else days}"
                )
            sig.reasons.append(f"pending_work={n_pending_work}")

    # --- CONCURRENT ---
    if concurrent_count > 0:
        signals_map["TAB_CONCURRENT_INBOX_PRESENT"].active = True
        signals_map["TAB_CONCURRENT_INBOX_PRESENT"].reasons.append(
            f"inbox_files={concurrent_count}"
        )

    # --- TRIAGE: classifiable OU residual aged OU concurrent
    # (NAO inbox_count>=3 so de leader novos -- ADR-0002 F9 refinado, ver
    # skills/tab_pendencias/references/sinais-de-frescor.md, secao "What does
    # not trigger TAB_TRIAGE_REQUIRED"; o ADR-0002 e do produto standalone) ---
    triage_reasons = []
    if classifiable:
        triage_reasons.append(f"classifiable={len(classifiable)}")
    if aged_residual:
        triage_reasons.append(f"aged_residual={len(aged_residual)}")
    if concurrent_count > 0:
        triage_reasons.append(f"concurrent_inbox={concurrent_count}")
    if triage_reasons:
        signals_map["TAB_TRIAGE_REQUIRED"].active = True
        signals_map["TAB_TRIAGE_REQUIRED"].reasons.extend(triage_reasons)

    # --- LEADER_AGED ---
    if leader_aged:
        signals_map["TAB_LEADER_DECISION_AGED"].active = True
        signals_map["TAB_LEADER_DECISION_AGED"].reasons.append(
            f"aged_leader={len(leader_aged)}"
        )

    # --- VERIFICATION_AGING: n_verif>=5 OU (n_verif>=1 e days>=7) ---
    if n_verif >= verif_min_count or (
        n_verif >= 1 and days is not None and days >= verif_min_days
    ):
        sig = signals_map["TAB_VERIFICATION_AGING"]
        sig.active = True
        sig.reasons.append(f"n_verif={n_verif}")
        if days is not None and days >= verif_min_days:
            sig.reasons.append(f"days_since_todo_touch={int(days)}")

    # --- RECOVERY: journal orphans ---
    if orphan_count > 0:
        signals_map["TAB_INTAKE_RECOVERY_REQUIRED"].active = True
        signals_map["TAB_INTAKE_RECOVERY_REQUIRED"].reasons.append(
            f"orphans={orphan_count}"
        )

    ordered = [signals_map[sid] for sid in SIGNAL_IDS]
    return SignalReport(
        signals=ordered, metrics=metrics, root=root, now=now
    )


def format_machine(report):
    """Uma linha por sinal ativo: `TAB_ID reason1,reason2`."""
    lines = []
    for s in report.signals:
        if not s.active:
            continue
        if s.reasons:
            lines.append(f"{s.id} {','.join(s.reasons)}")
        else:
            lines.append(s.id)
    return "\n".join(lines)


def format_human(report):
    """Prosa curta para additionalContext do hook / stdout do health."""
    parts = []
    for s in report.signals:
        if not s.active:
            continue
        body = _HUMAN.get(s.id, s.id)
        if s.reasons:
            parts.append(f"{s.id}: {body} ({', '.join(s.reasons)})")
        else:
            parts.append(f"{s.id}: {body}")
    return "\n".join(parts)
