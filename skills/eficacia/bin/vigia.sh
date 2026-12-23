#!/usr/bin/env bash
# vigia.sh - vigia de sessoes do Claude Code, SEM modelo de IA (skill /bigtech:eficacia).
# Mecanico e offline: le $HOME/.claude/sessions e os transcripts, aplica os
# detectores e avisa so o desvio NOVO. Um python3 por passada, sem fork por item.
#
# Subcomandos:
#   check [--dry-run]          uma passada; --dry-run imprime e nao grava nem avisa
#   status                     disponibilidade e tempo em "esperando" (log das ultimas 24 h)
#   instalar [--intervalo MIN] timer systemd --user bigtech-eficacia.timer (padrao 5 min)
#   remover                    apaga o timer e o service
#   entregar [--projeto <raiz> | --sem-projeto] entrega e arquiva a fila; com --projeto, so os itens
#                              daquela raiz; com --sem-projeto, so os itens sem raiz (desvios da noite)
# dormir e acordar foram removidos (AP-4): a ausencia do lider vem do autopilot (skills/autopilot).
set -euo pipefail

# Pasta de configuracao do Claude: a mesma regra do leitor (CLAUDE_CONFIG_DIR, senao a pasta padrao do Claude Code).
CFG_DIR="${CLAUDE_CONFIG_DIR:-$HOME/.claude}"
SESS_DIR="$CFG_DIR/sessions"
PROJ_DIR="$HOME/.claude/projects"
# XDG_STATE_HOME: so caminho absoluto; um relativo cai no padrao com aviso (AP4B-09).
XSH="${XDG_STATE_HOME:-}"
case "$XSH" in
  /*) ;;
  "") XSH="$HOME/.local/state" ;;
  *) printf 'vigia: XDG_STATE_HOME nao e absoluto; uso %s/.local/state\n' "$HOME" >&2; XSH="$HOME/.local/state" ;;
esac
STATE_DIR="$XSH/bigtech-eficacia"
SO_LOG=0   # vigia_so_log (eficacia.json): 1 grava avisos so no log; a linha C do python o define
CONF_FILE="${XDG_CONFIG_HOME:-$HOME/.config}/bigtech/eficacia.json"
UNIT_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
UNIT="bigtech-eficacia"
SELF="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/$(basename "${BASH_SOURCE[0]}")"
LIMPA="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/limpa_texto.py"
# Gate and queue helpers. Beside this file in the timer copy (instalar copies them), else in the repo layout.
HERE_VIGIA="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ESTADO_PY="$HERE_VIGIA/estado.py"
[ -f "$ESTADO_PY" ] || ESTADO_PY="$HERE_VIGIA/../../autopilot/bin/estado.py"
ESCREVE_PY="$HERE_VIGIA/escreve_fila.py"
# Pasta fixa do timer: a copia do vigia que o systemd roda. Nao depende da versao do plugin.
DATA_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/bigtech-eficacia"
# Copias que instalar grava na pasta fixa (e VERSAO); remover apaga exatamente estas (AP4C, simetria).
COPIAS_TIMER=(vigia.sh limpa_texto.py escreve_fila.py estado.py autopilot_flag.py)

die() { printf 'vigia: %s\n' "$1" >&2; exit "${2:-1}"; }

# fixnum <var>: so digitos passam para a aritmetica; qualquer outra coisa vira 0.
# Aritmetica do bash avalia subscrito (a[$(cmd)]), por isso valida ANTES de cada $(( )).
fixnum() { case "${!1:-}" in ''|*[!0-9]*) printf -v "$1" '%s' 0 ;; esac; }

# Aviso ao celular: copia minima do lib.sh do manter_ligado (sem source entre skills).
# EFICACIA_NOTIFY_CMD existe so para teste (stub). Falha de aviso nunca derruba a passada.
vigia_notify() {
  local msg="$1" dev=""
  # Chave "vigia_so_log": true em eficacia.json (padrao: desligada). Grava so no log; sem celular, sem notify-send.
  if [ "${SO_LOG:-0}" = 1 ]; then
    mkdir -p "$STATE_DIR" && printf '%s\t%s\n' "$(date +%s)" "$msg" >> "$STATE_DIR/avisos.log" 2>/dev/null || true
    return 0
  fi
  if [ -n "${EFICACIA_NOTIFY_CMD:-}" ]; then $EFICACIA_NOTIFY_CMD "$msg" 2>/dev/null || true; return 0; fi
  dev="$(kdeconnect-cli -a --id-only 2>/dev/null | head -n1 || true)"
  if [ -n "$dev" ]; then
    kdeconnect-cli --ping-msg "$msg" -d "$dev" >/dev/null 2>&1 && return 0
  fi
  notify-send "bigtech-eficacia" "$msg" >/dev/null 2>&1 || true
  return 0
}

# Leitura unica: python3 -I le config e sessoes e devolve TSV. Nunca abre os .key.
# Linhas: C<esp><trav><ociosa><shell> | E<nome> (esperada) | S<pid><nome><status><statusUpdatedAt_s><mtime_transcript_s><vivo><mtime_sessao_s>
# statusUpdatedAt ausente ou zero: a idade de waiting/idle vem do mtime do arquivo de sessao (EFI-2).
# updatedAt NAO e usado como batimento (nao confiavel).
PY_READ='
import glob, json, os, re, sys
cfg_path, sess_dir, proj_dir = sys.argv[1], sys.argv[2], sys.argv[3]

def clean(v):
    return re.sub(r"[^A-Za-z0-9_.-]", "_", str(v))

try:
    cfg = {}
    if os.path.isfile(cfg_path):
        with open(cfg_path, encoding="utf-8") as f:
            cfg = json.load(f)
    if not isinstance(cfg, dict):
        raise ValueError("raiz deve ser objeto")
    esp = int(cfg.get("limiar_espera_min", 10))
    trav = int(cfg.get("limiar_travada_min", 15))
    ocio = int(cfg.get("limiar_ociosa_min", 10))
    shel = int(cfg.get("limiar_shell_min", 60))
    nomes = cfg.get("esperadas", [])
    if not isinstance(nomes, list):
        raise ValueError("esperadas deve ser lista")
except (OSError, ValueError, TypeError) as e:
    sys.stderr.write("vigia: config invalida em %s (%s)\n" % (cfg_path, e))
    sys.exit(2)

so_log = 1 if cfg.get("vigia_so_log") is True else 0
print("C\t%d\t%d\t%d\t%d\t%d" % (esp, trav, ocio, shel, so_log))
for n in nomes:
    print("E\t%s" % clean(n))

for p in sorted(glob.glob(os.path.join(sess_dir, "*.json"))):
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        pid = int(d["pid"])
    except (OSError, ValueError, KeyError, TypeError):
        continue
    name = clean(d.get("name") or "pid-%d" % pid)
    status = clean(d.get("status") or "")
    try:
        sua = int(float(d.get("statusUpdatedAt") or 0)) // 1000
    except (ValueError, TypeError):
        sua = 0
    try:
        smt = int(os.path.getmtime(p))
    except OSError:
        smt = 0
    cwd = str(d.get("cwd") or "")
    tm = 0
    if cwd:
        slug = re.sub(r"[^A-Za-z0-9]", "-", cwd)
        try:
            cands = glob.glob(os.path.join(proj_dir, slug, "*.jsonl"))
            if cands:
                tm = int(max(os.path.getmtime(c) for c in cands))
        except OSError:
            tm = 0
    vivo = 1 if os.path.exists("/proc/%d" % pid) else 0
    cwd_linha = cwd.replace("\t", " ").replace("\n", " ").replace("\r", " ")
    print("S\t%d\t%s\t%s\t%d\t%d\t%d\t%d\t%s" % (pid, name, status, sua, tm, vivo, smt, cwd_linha))
'

vigia_read() {
  PYOUT="$(python3 -I -c "$PY_READ" "$CONF_FILE" "$SESS_DIR" "$PROJ_DIR")" \
    || die "falha ao ler config ou sessoes" 2
}

# desde_visto <nome> <token> <dry>: primeira vez que o vigia viu este token (status e statusUpdatedAt
# brutos) da sessao. Gravado em $STATE_DIR/vistos; token diferente reinicia a contagem. Define VISTO_DESDE
# (epoca do primeiro registro, vazio sem registro) e VISTO_FALHA=1 quando o estado nao pode ser usado
# com seguranca: link simbolico, ou gravacao falhou. Quem chama alarma ESTADO nesse caso; nunca silencia.
desde_visto() {
  local f="$STATE_DIR/vistos/s_$1" tok="$2" dry="$3" cur="" v=""
  VISTO_DESDE=""; VISTO_FALHA=0
  if [ -L "$f" ]; then VISTO_FALHA=1; return 0; fi
  cur="$(cat "$f" 2>/dev/null || true)"
  if [ -n "$cur" ] && [ "${cur%%$'\t'*}" = "$tok" ]; then
    v="${cur#*$'\t'}"
    # So digitos, > 0 e nao no futuro passam para a aritmetica. Qualquer outra coisa = nao visto.
    case "$v" in ''|*[!0-9]*) v="" ;; esac
    if [ -n "$v" ] && [ "$v" -gt 0 ] && [ "$v" -le "$EPOCHSECONDS" ]; then VISTO_DESDE="$v"; return 0; fi
  fi
  [ "$dry" = 1 ] && return 0
  if [ -L "$f.tmp" ]; then VISTO_FALHA=1; return 0; fi
  if ( umask 077; mkdir -p "$STATE_DIR/vistos" ) 2>/dev/null \
     && printf '%s\t%s\n' "$tok" "$EPOCHSECONDS" > "$f.tmp" 2>/dev/null \
     && mv -f "$f.tmp" "$f" 2>/dev/null; then
    VISTO_DESDE="$EPOCHSECONDS"
  else
    VISTO_FALHA=1
  fi
}

# vigia_sono_de <cwd>...: one line per cwd, in order: S when the reader says DORMINDO for that cwd's
# project, A otherwise (awake, reader error or no reader: the caller alerts the phone). One estado.py
# call for all cwds; its timeout grows with the number of cwds (AP4B-13).
vigia_sono_de() {
  local n=$# lista="" out="" c k
  local -a linhas=()
  [ "$n" -gt 0 ] || return 0
  for c in "$@"; do lista+="$c"$'\n'; done
  if [ -f "$ESTADO_PY" ]; then
    out="$(printf '%s' "$lista" | timeout $(( 10 + 7 * n )) python3 -I "$ESTADO_PY" --varios 2>/dev/null || true)"
  fi
  while IFS= read -r c; do linhas+=("$c"); done <<< "$out"
  for ((k = 0; k < n; k++)); do
    case "${linhas[k]:-}" in
      DORMINDO$'\t'*) printf 'S\n' ;;
      *) printf 'A\n' ;;
    esac
  done
}

# vigia_enfileira_desvios <indices de D_MSG>: appends the given deviations to the machine queue as
# items with NO "- PROJETO:" line, so only entregar --sem-projeto or the plain entregar delivers them.
# Called only for deviations whose own session's project sleeps (AP4B-08).
# Status 1 when the write is refused; the caller then alerts the phone.
vigia_enfileira_desvios() {
  local j quando
  quando="$(date '+%Y-%m-%d %H:%M')"
  ( umask 077; mkdir -p "$STATE_DIR" ) || return 1
  {
    for j in "$@"; do
      printf '## %s - sessao: vigia\n- DESVIO: %s\n\n' "$quando" "${D_MSG[j]}"
    done
  } | python3 -I "$ESCREVE_PY" "$STATE_DIR/fila.md"
}

cmd_check() {
  local dry=0
  while [ $# -gt 0 ]; do
    case "$1" in
      --dry-run) dry=1 ;;
      *) die "argumento desconhecido: $1" 2 ;;
    esac
    shift
  done

  vigia_read
  local now=$EPOCHSECONDS esp=10 trav=15 ocio=10 shel=60 kind a b c d e f g
  local -a E_NAMES=() S_PID=() S_NAME=() S_STATUS=() S_SUA=() S_TM=() S_VIVO=() S_SMT=() S_CWD=()
  local -a R_NAME=() R_STATE=() R_DET=() D_KEY=() D_MSG=() D_CWD=()
  local cur_cwd=""
  declare -A alive=()

  while IFS=$'\t' read -r kind a b c d e f g h; do
    case "$kind" in
      C) esp="$a"; trav="$b"; ocio="$c"; shel="$d"; SO_LOG="$e"; fixnum esp; fixnum trav; fixnum ocio; fixnum shel; fixnum SO_LOG ;;
      E) E_NAMES+=("$a") ;;
      S)
        fixnum a; fixnum d; fixnum e; fixnum f; fixnum g
        S_PID+=("$a"); S_NAME+=("$b"); S_STATUS+=("$c")
        S_SUA+=("$d"); S_TM+=("$e"); S_VIVO+=("$f"); S_SMT+=("$g"); S_CWD+=("$h")
        ;;
    esac
  done <<< "$PYOUT"

  add_row() { R_NAME+=("$1"); R_STATE+=("$2"); R_DET+=("$3"); }
  add_des() { D_KEY+=("$1"); D_MSG+=("$2"); D_CWD+=("$cur_cwd"); }

  local i n p st sua tm smt key age base lim skew ref desde
  for ((i = 0; i < ${#S_NAME[@]}; i++)); do
    [ "${S_VIVO[i]}" = 1 ] || continue
    n="${S_NAME[i]}"; p="${S_PID[i]}"; st="${S_STATUS[i]}"; cur_cwd="${S_CWD[i]}"
    sua="${S_SUA[i]}"; tm="${S_TM[i]}"; smt="${S_SMT[i]}"; key="$n@$p"
    # Relogio: data mais de 60 s no futuro e descartada (vira "desconhecida") e sinalizada como RELOGIO.
    lim=$(( now + 60 )); skew=0
    if [ "$sua" -gt "$lim" ] || [ "$smt" -gt "$lim" ] || [ "$tm" -gt "$lim" ]; then skew=1; fi
    [ "$sua" -le "$lim" ] || sua=0
    [ "$smt" -le "$lim" ] || smt=0
    [ "$tm" -le "$lim" ] || tm=0
    # Base da idade de waiting/idle: statusUpdatedAt; sem ele (ausente, zero ou futuro), o mtime da sessao.
    base=$(( sua > 0 ? sua : smt ))
    alive["$n"]=1
    if [ -e "$STATE_DIR/parada/$n" ]; then
      add_row "$n" parada "pid $p, parada ordenada"; continue
    fi
    if [ "$skew" = 1 ]; then
      add_des "RELOGIO $key" "RELOGIO: $n (pid $p) tem data no futuro (relogio desajustado); usada a outra fonte, se houver"
    fi
    # Sem data confiavel (base 0: ambas no futuro ou zeradas), a idade conta da primeira vez vista
    # com este status e statusUpdatedAt bruto (desde_visto). Futuro nunca vira idade zero.
    if [ "$st" = waiting ] || [ "$st" = idle ]; then
      if [ "$base" -gt 0 ]; then desde=$base
      else
        desde_visto "$n" "$st:${S_SUA[i]}" "$dry"; desde=$VISTO_DESDE
        if [ "$VISTO_FALHA" = 1 ]; then
          add_des "ESTADO $key" "ESTADO: vigia sem estado utilizavel para $n (pid $p); idade indisponivel, revisar $STATE_DIR/vistos"
          if [ "$st" = waiting ]; then add_row "$n" esperando "pid $p, estado do vigia indisponivel"
          else add_row "$n" ociosa "pid $p, estado do vigia indisponivel"; fi
          continue
        fi
      fi
      if [ -z "$desde" ]; then
        if [ "$st" = waiting ]; then add_row "$n" esperando "pid $p, sem data confiavel"
        else add_row "$n" ociosa "pid $p, sem data confiavel"; fi
        continue
      fi
      age=$(( now - desde )); [ "$age" -lt 0 ] && age=0
    fi
    if [ "$st" = waiting ]; then
      if [ "$age" -gt $(( esp * 60 )) ]; then
        add_row "$n" esperando "pid $p, aguarda ha $(( age / 60 )) min"
        add_des "ESPERANDO $key" "ESPERANDO: $n (pid $p) aguarda resposta ha $(( age / 60 )) min"
      else
        add_row "$n" esperando "pid $p, aguardando recente"
      fi
      continue
    fi
    if [ "$st" = idle ]; then
      if [ "$age" -gt $(( ocio * 60 )) ]; then
        add_row "$n" ociosa_longa "pid $p, ociosa ha $(( age / 60 )) min"
        add_des "OCIOSA $key" "OCIOSA: $n (pid $p) ociosa ha $(( age / 60 )) min"
      else
        add_row "$n" ociosa "pid $p, ociosa recente"
      fi
      continue
    fi
    # shell = comando (Bash em foreground ou modo "!") em execucao: estado proprio, nao e ocupada.
    # Transcript parado e normal enquanto o comando roda; so alarma acima do limiar proprio (limiar_shell_min).
    # Sem transcript, a idade vem do statusUpdatedAt (ou do mtime da sessao): sem nenhuma data, fica executando.
    # O limiar e finito: um estado mal lido custa um alarme tardio, nunca silencio.
    if [ "$st" = shell ]; then
      if [ "$tm" -gt 0 ]; then ref=$tm; else ref=$base; fi
      # Sem transcript e sem data confiavel (base 0): conta da primeira vez vista, como waiting e idle.
      if [ "$tm" -eq 0 ] && [ "$base" -eq 0 ]; then
        desde_visto "$n" "shell:${S_SUA[i]}" "$dry"; ref=${VISTO_DESDE:-0}
        if [ "$VISTO_FALHA" = 1 ]; then
          add_des "ESTADO $key" "ESTADO: vigia sem estado utilizavel para $n (pid $p); idade indisponivel, revisar $STATE_DIR/vistos"
          add_row "$n" desconhecida "pid $p, estado do vigia indisponivel"
          continue
        fi
      fi
      if [ "$ref" -gt 0 ] && [ $(( now - ref )) -gt $(( shel * 60 )) ]; then
        if [ "$tm" -gt 0 ]; then
          add_row "$n" travada "pid $p, comando parado ha $(( (now - ref) / 60 )) min"
          add_des "TRAVADA $key" "TRAVADA: $n (pid $p) comando parado ha $(( (now - ref) / 60 )) min, transcript sem gravar"
        else
          add_row "$n" travada "pid $p, comando parado ha $(( (now - ref) / 60 )) min, sem transcript"
          add_des "TRAVADA $key" "TRAVADA: $n (pid $p) comando parado ha $(( (now - ref) / 60 )) min, sem transcript nem gravacao de status"
        fi
      else
        add_row "$n" executando "pid $p, comando em execucao"
      fi
      continue
    fi
    # A VERIFICAR (fora desta fatia): falta de delta de CPU da arvore do pid; por ora so o transcript.
    if [ "$tm" -gt 0 ]; then
      if [ $(( now - tm )) -gt $(( trav * 60 )) ]; then
        add_row "$n" travada "pid $p, transcript parado ha $(( (now - tm) / 60 )) min"
        add_des "TRAVADA $key" "TRAVADA: $n (pid $p) transcript parado ha $(( (now - tm) / 60 )) min"
      else
        add_row "$n" ocupada "pid $p"
      fi
      continue
    fi
    # Busy sem transcript: statusUpdatedAt nao anda durante o turno. Recente = evidencia de ocupada.
    # Antigo = desconhecida, sem alarme: um turno longo sem transcript e indistinguivel de um travamento.
    if [ "$base" -gt 0 ] && [ $(( now - base )) -le $(( trav * 60 )) ]; then
      add_row "$n" ocupada "pid $p, sem transcript (status recente)"
    else
      add_row "$n" desconhecida "pid $p, sem transcript (estado desconhecido)"
    fi
  done

  # Morta: esperada sem nenhum processo vivo (precedencia: parada > morta). Sem sessao, sem cwd.
  cur_cwd=""
  local m
  for m in "${E_NAMES[@]}"; do
    [ -n "${alive[$m]:-}" ] && continue
    if [ -e "$STATE_DIR/parada/$m" ]; then
      add_row "$m" parada "parada ordenada"
    else
      add_row "$m" morta "esperada, sem processo vivo"
      add_des "MORTA morta:$m" "MORTA: $m esperada e sem processo vivo"
    fi
  done

  # Desvio novo = chave que nao estava na passada anterior.
  declare -A prev=()
  local k
  if [ -f "$STATE_DIR/desvios.txt" ]; then
    while IFS= read -r k; do prev["$k"]=1; done < "$STATE_DIR/desvios.txt"
  fi

  local j marca
  local -a NOVOS=()
  for ((j = 0; j < ${#D_KEY[@]}; j++)); do
    if [ -n "${prev[${D_KEY[j]}]:-}" ]; then marca="ja avisado"; else marca="NOVO"; NOVOS+=("$j"); fi
    if [ "$dry" = 1 ]; then printf 'desvio\t%s\t%s\n' "$marca" "${D_MSG[j]}"; fi
  done

  for ((i = 0; i < ${#R_NAME[@]}; i++)); do
    [ "$dry" = 1 ] && printf '%s\t%s\t%s\n' "${R_STATE[i]}" "${R_NAME[i]}" "${R_DET[i]}"
  done

  if [ "$dry" = 1 ]; then
    printf '(dry-run: nada gravado, nada avisado)\n'
    return 0
  fi

  ( umask 077; mkdir -p "$STATE_DIR" )
  : > "$STATE_DIR/desvios.txt.tmp"
  for ((j = 0; j < ${#D_KEY[@]}; j++)); do printf '%s\n' "${D_KEY[j]}" >> "$STATE_DIR/desvios.txt.tmp"; done
  mv -f "$STATE_DIR/desvios.txt.tmp" "$STATE_DIR/desvios.txt"

  for ((i = 0; i < ${#R_NAME[@]}; i++)); do
    printf '%s\t%s\t%s\n' "$now" "${R_NAME[i]}" "${R_STATE[i]}" >> "$STATE_DIR/log.tsv"
  done

  # AP4B-08: a new deviation goes to the queue (no root) only when its own session's project sleeps.
  # Any other deviation (awake project, no session, reader error) alerts the phone, as before.
  if [ "${#NOVOS[@]}" -gt 0 ]; then
    local -a CWD_NOVOS=() SONO=() FILA_J=() AVISA_J=()
    local idx_c=0
    for j in "${NOVOS[@]}"; do
      if [ -n "${D_CWD[j]}" ]; then CWD_NOVOS+=("${D_CWD[j]}"); fi
    done
    if [ "${#CWD_NOVOS[@]}" -gt 0 ]; then
      mapfile -t SONO < <(vigia_sono_de "${CWD_NOVOS[@]}")
    fi
    for j in "${NOVOS[@]}"; do
      if [ -z "${D_CWD[j]}" ]; then AVISA_J+=("$j"); continue; fi
      if [ "${SONO[idx_c]:-A}" = S ]; then FILA_J+=("$j"); else AVISA_J+=("$j"); fi
      idx_c=$(( idx_c + 1 ))
    done
    if [ "${#FILA_J[@]}" -gt 0 ] && ! vigia_enfileira_desvios "${FILA_J[@]}"; then
      AVISA_J+=("${FILA_J[@]}")
    fi
    for j in "${AVISA_J[@]}"; do
      vigia_notify "${D_MSG[j]}"
    done
  fi
  return 0
}

cmd_status() {
  local log="$STATE_DIR/log.tsv"
  if [ ! -f "$log" ]; then printf 'sem dados: nenhum log em %s\n' "$STATE_DIR"; return 0; fi
  printf '%-24s %14s %14s\n' "sessao" "disponibilidade" "esperando_min"
  awk -F'\t' -v lim=$(( EPOCHSECONDS - 86400 )) '
    $1 < lim { next }
    {
      s = $2; e = $3
      # Disponivel = ocupada, executando ou ociosa recente. OCIOSA (ociosa_longa, acima do limiar) sai da conta.
      # desconhecida (sem transcript, sem prova de travamento) nao entra na conta: nao e nem disponivel nem parada.
      if (e != "parada" && e != "desconhecida") { tot[s]++; if (e == "ocupada" || e == "executando" || e == "ociosa") oc[s]++ }
      # Tempo em esperando = soma dos intervalos entre passadas consecutivas da mesma sessao
      # cuja passada anterior estava em "esperando" (o log nao guarda o intervalo).
      if ((s in pe) && pe[s] == "esperando") esp[s] += $1 - pt[s]
      pe[s] = e; pt[s] = $1
    }
    END {
      T_tot = 0; T_oc = 0; T_esp = 0
      for (s in pe) {
        t = (s in tot) ? tot[s] : 0; o = (s in oc) ? oc[s] : 0; w = (s in esp) ? esp[s] : 0
        pct = t > 0 ? sprintf("%.1f%%", o * 100 / t) : "-"
        printf "D\t%s\t%s\t%.1f\n", s, pct, w / 60
        T_tot += t; T_oc += o; T_esp += w
      }
      printf "T\tTOTAL\t%s\t%.1f\n", (T_tot > 0 ? sprintf("%.1f%%", T_oc * 100 / T_tot) : "-"), T_esp / 60
    }' "$log" | sort | while IFS=$'\t' read -r kind s pct w; do
      if [ "$kind" = "T" ]; then printf '%-24s %14s %14s\n' "TOTAL" "$pct" "$w"
      else printf '%-24s %14s %14s\n' "$s" "$pct" "$w"; fi
    done
}

# Tokens (input, output, cache) dos transcritos das ultimas 24 h, uma passada de python3;
# entregas = commits nas ultimas 24 h no repo do cwd da sessao (um git por sessao).
PY_TOKENS='
import glob, json, os, re, sys, time, unicodedata
sess_dir, proj_dir = sys.argv[1], sys.argv[2]
corte = time.time() - 86400
for p in sorted(glob.glob(os.path.join(sess_dir, "*.json"))):
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        continue
    cwd = str(d.get("cwd") or "")
    nome = " ".join(str(d.get("name") or "desconhecida").split())
    tin = tout = tcache = 0
    if cwd:
        slug = re.sub(r"[^A-Za-z0-9]", "-", cwd)
        for t in glob.glob(os.path.join(proj_dir, slug, "*.jsonl")):
            try:
                if os.path.getmtime(t) < corte:
                    continue
                with open(t, encoding="utf-8", errors="replace") as f:
                    for linha in f:
                        try:
                            o = json.loads(linha)
                        except ValueError:
                            continue
                        msg = o.get("message") if isinstance(o, dict) else None
                        u = msg.get("usage") if isinstance(msg, dict) else None
                        if not isinstance(u, dict):
                            u = o.get("usage") if isinstance(o, dict) else None
                        if not isinstance(u, dict):
                            continue
                        tin += int(u.get("input_tokens") or 0)
                        tout += int(u.get("output_tokens") or 0)
                        tcache += int(u.get("cache_creation_input_tokens") or 0) + int(u.get("cache_read_input_tokens") or 0)
            except (OSError, ValueError, TypeError):
                continue
    cwd_limpo = " ".join(cwd.split())
    print("T\t%s\t%s\t%d\t%d\t%d" % (nome, cwd_limpo, tin, tout, tcache))
'

cmd_tokens() {
  local out
  out="$(python3 -I -c "$PY_TOKENS" "$SESS_DIR" "$PROJ_DIR" 2>/dev/null | python3 -I "$LIMPA" || true)"
  [ -n "$out" ] || return 0
  printf '\n%-24s %12s %12s %12s %12s %10s %18s\n' sessao tokens input output cache entregas tokens_por_entrega
  local k nome cwd tin tout tcache entregas total per
  while IFS=$'\t' read -r k nome cwd tin tout tcache; do
    [ "$k" = T ] || continue
    fixnum tin; fixnum tout; fixnum tcache
    entregas=0
    # Repo de terceiro: so conta se o .git for do usuario atual, e com git endurecido
    # (sem fsmonitor, hooks, gpg nem verificacao de assinatura).
    if [ -n "$cwd" ] && [ -d "$cwd" ] && [ "$(stat -c %u "$cwd/.git" 2>/dev/null || echo x)" = "$(id -u)" ]; then
      entregas="$(git_limpo -c core.fsmonitor= -c core.hooksPath=/dev/null -c gpg.program=true -c log.showSignature=false --no-pager -C "$cwd" log --no-show-signature --since="24 hours ago" --oneline 2>/dev/null | wc -l | tr -d ' ')" || entregas=0
    fi
    fixnum entregas
    total=$(( tin + tout + tcache ))
    per="-"
    [ "$entregas" -gt 0 ] && per=$(( total / entregas ))
    printf '%-24s %12s %12s %12s %12s %10s %18s\n' "$nome" "$total" "$tin" "$tout" "$tcache" "$entregas" "$per"
  done <<< "$out"
}

# Versao do plugin (plugin.json), so quando rodado de dentro da pasta do plugin.
vigia_versao_plugin() {
  case "$(dirname "$SELF")" in */skills/eficacia/bin) ;; *) return 0 ;; esac
  local pj; pj="$(dirname "$SELF")/../../../.claude-plugin/plugin.json"
  [ -f "$pj" ] || return 0
  python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1],encoding="utf-8")).get("version",""))' "$pj" 2>/dev/null || true
}

# Aviso (so no plugin): a copia do timer e mais velha que o plugin. A copia no timer nao avisa.
vigia_avisa_copia() {
  local ver_plugin ver_copia
  ver_plugin="$(vigia_versao_plugin)"
  [ -n "$ver_plugin" ] || return 0
  [ -f "$DATA_DIR/VERSAO" ] || return 0
  ver_copia="$(head -n1 "$DATA_DIR/VERSAO")"
  [ "$ver_copia" = "$ver_plugin" ] && return 0
  if python3 -I -c 'import sys
def v(s):
    try:
        return tuple(int(x) for x in s.split(".")[:3])
    except ValueError:
        return None
a, b = v(sys.argv[1]), v(sys.argv[2])
sys.exit(0 if a is not None and b is not None and a < b else 1)' "$ver_copia" "$ver_plugin"; then
    printf 'timer com copia da versao %s; rode vigia.sh instalar para atualizar\n' "$ver_copia"
  fi
}

cmd_instalar() {
  local min=5
  while [ $# -gt 0 ]; do
    case "$1" in
      --intervalo)
        [ $# -ge 2 ] || die "--intervalo exige MIN" 2
        min="$2"; shift ;;
      *) die "argumento desconhecido: $1" 2 ;;
    esac
    shift
  done
  case "$min" in ''|*[!0-9]*) die "intervalo deve ser inteiro em minutos" 2 ;; esac
  [ "$min" -ge 1 ] || die "intervalo minimo e 1 minuto" 2
  command -v systemctl >/dev/null 2>&1 || die "systemctl ausente (exige systemd --user)" 3

  local src ver
  src="$(dirname "$SELF")"
  ( umask 077; mkdir -p "$DATA_DIR" )
  chmod 700 "$DATA_DIR"
  if [ "$src" != "$DATA_DIR" ]; then
    cp -f "$src/vigia.sh" "$src/limpa_texto.py" "$src/escreve_fila.py" "$DATA_DIR/"
    # AP-4b: the timer copy checks the leader's sleep through the gate, so it carries the wrapper and
    # the reader flat, side by side (estado.py looks for autopilot_flag.py beside itself first).
    if [ -f "$src/../../autopilot/bin/estado.py" ]; then cp -f "$src/../../autopilot/bin/estado.py" "$DATA_DIR/"; fi
    if [ -f "$src/../../../hooks/autopilot_flag.py" ]; then cp -f "$src/../../../hooks/autopilot_flag.py" "$DATA_DIR/"; fi
  fi
  for f in "${COPIAS_TIMER[@]}"; do
    [ -f "$DATA_DIR/$f" ] && chmod 700 "$DATA_DIR/$f"
  done
  ver="$(vigia_versao_plugin)"
  if [ -n "$ver" ]; then
    printf '%s\n' "$ver" > "$DATA_DIR/VERSAO"
  elif [ ! -f "$DATA_DIR/VERSAO" ]; then
    printf '%s\n' desconhecida > "$DATA_DIR/VERSAO"
  fi
  mkdir -p "$UNIT_DIR"
  cat > "$UNIT_DIR/$UNIT.service" <<EOF
[Unit]
Description=bigtech eficacia: vigia de sessoes (sem modelo)

[Service]
Type=oneshot
Nice=19
ExecStart=/bin/bash "$DATA_DIR/vigia.sh" check
EOF
  cat > "$UNIT_DIR/$UNIT.timer" <<EOF
[Unit]
Description=bigtech eficacia: timer do vigia

[Timer]
OnBootSec=2min
OnUnitActiveSec=${min}min

[Install]
WantedBy=timers.target
EOF
  systemctl --user daemon-reload
  systemctl --user enable --now "$UNIT.timer"
  printf 'instalado: %s.timer a cada %s min; copia em %s (versao %s)\n' "$UNIT" "$min" "$DATA_DIR" "$(head -n1 "$DATA_DIR/VERSAO")"
}

cmd_remover() {
  # Apaga exatamente as copias que instalar grava (COPIAS_TIMER e VERSAO), uma a uma, nunca por glob.
  local a
  local -a apagar=("${COPIAS_TIMER[@]}" VERSAO)
  for a in "$UNIT_DIR/$UNIT.timer" "$UNIT_DIR/$UNIT.service"; do
    [ -e "$a" ] && printf 'apagando: %s\n' "$a"
  done
  for a in "${apagar[@]}"; do
    [ -e "$DATA_DIR/$a" ] && printf 'apagando: %s\n' "$DATA_DIR/$a"
  done
  if command -v systemctl >/dev/null 2>&1; then
    systemctl --user disable --now "$UNIT.timer" >/dev/null 2>&1 || true
  fi
  rm -f "$UNIT_DIR/$UNIT.timer" "$UNIT_DIR/$UNIT.service"
  for a in "${apagar[@]}"; do
    rm -f "$DATA_DIR/$a"
  done
  rmdir "$DATA_DIR" 2>/dev/null || true
  if command -v systemctl >/dev/null 2>&1; then
    systemctl --user daemon-reload >/dev/null 2>&1 || true
  fi
  printf 'removido: %s\n' "$UNIT"
}

# Nome da sessao pelo cwd (PWD): casa com $HOME/.claude/sessions/*.json. Uma chamada de python3.
PY_NOME='
import glob, json, os, sys
cwd, sess = sys.argv[1], sys.argv[2]
for p in sorted(glob.glob(os.path.join(sess, "*.json"))):
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        continue
    if str(d.get("cwd") or "") == cwd:
        print(" ".join(str(d.get("name") or "desconhecida").split()))
        break
else:
    print("desconhecida")
'

# Log de decisoes do projeto (protocolo.md, secao 6): o mesmo lookup do leitor (autopilot_flag.py,
# decisoes_do_projeto), sem criar nada. Usa a copia fixa do timer quando existe; senao o leitor do plugin.
PY_DECISOES='import sys; sys.path.insert(0, sys.argv[1]); import autopilot_flag; print(autopilot_flag.decisoes_do_projeto(sys.argv[2]))'

# Anexo do log de decisoes (AP-4f): python3 -I, argv = raiz e log, a linha pela entrada padrao (sem limite
# de tamanho de argumento). Anda a partir de um fd da raiz,
# um componente por vez, com O_NOFOLLOW: nenhum link entre a raiz e o log e seguido, e a pasta criada e
# so a que falta (0755). Recusa (saida 1, mensagem em stderr) link em qualquer componente, pasta fora da
# raiz, pasta ou log de outro dono e arquivo que nao e regular (FIFO nao trava: O_NONBLOCK).
PY_ANEXA='
import errno, os, stat, sys

def recusa(msg):
    sys.stderr.write("vigia: registrar: %s\n" % msg)
    sys.exit(1)

def pasta_segura(pai, nome):
    try:
        os.mkdir(nome, 0o755, dir_fd=pai)
    except FileExistsError:
        pass
    try:
        st = os.stat(nome, dir_fd=pai, follow_symlinks=False)
    except OSError as e:
        recusa("pasta do log de decisoes nao verificada (%s)" % e.strerror)
    if stat.S_ISLNK(st.st_mode):
        recusa("a pasta do log de decisoes e um symlink, recusada")
    if not stat.S_ISDIR(st.st_mode):
        recusa("a pasta do log de decisoes nao e pasta, recusada")
    try:
        fd = os.open(nome, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=pai)
    except OSError as e:
        recusa("a pasta do log de decisoes mudou durante a gravacao (%s), recusada" % e.strerror)
    if os.fstat(fd).st_uid != os.geteuid():
        os.close(fd)
        recusa("a pasta do log de decisoes e de outro dono, recusada")
    return fd

def main():
    raiz, alvo = sys.argv[1], sys.argv[2]
    dados = sys.stdin.buffer.read()
    real = os.path.realpath(raiz)
    rel = os.path.relpath(alvo, real)
    partes = rel.split(os.sep)
    if os.path.isabs(rel) or any(p in ("", ".", "..") for p in partes):
        recusa("log de decisoes fora da raiz do projeto, recusado")
    *pastas, nome = partes
    dfd = os.open(real, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    fa = None
    try:
        for p in pastas:
            prox = pasta_segura(dfd, p)
            os.close(dfd)
            dfd = prox
        if os.fstat(dfd).st_uid != os.geteuid():
            recusa("a pasta do log de decisoes e de outro dono, recusada")
        # Sem /proc (macOS, contrato 16): o caminho literal, ja sem link em nenhum componente, e o que vale.
        pasta_real = os.path.realpath(os.path.join(real, *pastas))
        if os.path.commonpath([real, pasta_real]) != real:
            recusa("a pasta do log de decisoes sai da raiz do projeto, recusada")
        try:
            fa = os.open(nome, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK,
                         0o600, dir_fd=dfd)
        except OSError as e:
            if e.errno == errno.ELOOP:
                recusa("o log de decisoes e um symlink, recusado")
            if e.errno in (errno.ENXIO, errno.EISDIR):
                recusa("o log de decisoes nao e um arquivo regular, recusado")
            recusa("log de decisoes nao aberto (%s)" % e.strerror)
        st = os.fstat(fa)
        if not stat.S_ISREG(st.st_mode):
            recusa("o log de decisoes nao e um arquivo regular, recusado")
        if st.st_uid != os.geteuid():
            recusa("o log de decisoes e de outro dono, recusado")
        feito = 0
        while feito < len(dados):
            feito += os.write(fa, dados[feito:])
    except OSError as e:
        recusa("decisao nao gravada (%s)" % e.strerror)
    finally:
        if fa is not None:
            os.close(fa)
        os.close(dfd)

main()
'

cmd_registrar() {
  [ $# -ge 1 ] && [ -n "$1" ] || die "uso: vigia.sh registrar \"<texto da decisao>\"" 2
  local texto="$1" nome hora raiz decisoes leitor_dir
  nome="$(python3 -I -c "$PY_NOME" "$PWD" "$SESS_DIR" 2>/dev/null | python3 -I "$LIMPA" || echo desconhecida)"
  texto="$(printf '%s' "$texto" | python3 -I "$LIMPA" | tr '\n' ' ')"
  hora="$(date +%Y-%m-%d\ %H:%M)"
  raiz="$(resolve_raiz "$PWD")" || die "registrar: raiz do projeto nao resolvida" 2
  leitor_dir="$(dirname "$SELF")/../../../hooks"
  [ -f "$DATA_DIR/autopilot_flag.py" ] && leitor_dir="$DATA_DIR"
  decisoes="$(python3 -I -c "$PY_DECISOES" "$leitor_dir" "$raiz")" || die "registrar: log de decisoes nao resolvido" 1
  # Anexo pelo python (protocolo.md, secao 6; AP-4f): sem seguir link em nenhum componente entre a raiz e o log.
  # A recusa sai com mensagem em stderr do proprio python; o formato da linha segue o de sempre.
  printf -- '- %s [%s] %s\n' "$hora" "$nome" "$texto" | python3 -I -c "$PY_ANEXA" "$raiz" "$decisoes" || exit 1
  printf 'decisao registrada (%s) em %s\n' "$nome" "$decisoes"
}

# Agrupa fila, decisoes e desvios por sessao (uma chamada de python3, sem fork por item).
PY_AGRUPA='
import re, sys, os
st = sys.argv[1]
grupos, ordem = {}, []
VIGIA = "vigia (desvios da noite)"
def add(nome, linha):
    if nome not in grupos:
        grupos[nome] = []
        ordem.append(nome)
    grupos[nome].append(linha)
fila = os.path.join(st, "fila.md")
if os.path.isfile(fila):
    sess = "desconhecida"
    for linha in open(fila, encoding="utf-8", errors="replace"):
        linha = linha.rstrip("\n")
        m = re.match(r"^## .* - sessao: (.*)$", linha)
        if m:
            sess = m.group(1).strip()
        if linha.strip():
            add(sess, linha)
dec = os.path.join(st, "decisoes_clevel.md")
if os.path.isfile(dec):
    for linha in open(dec, encoding="utf-8", errors="replace"):
        linha = linha.rstrip("\n")
        m = re.search(r"\[(.*?)\] (.*)$", linha)
        if m:
            add(m.group(1), "[decisao] " + m.group(2))
vig = os.path.join(st, "desvios_noite.md")
if os.path.isfile(vig):
    for linha in open(vig, encoding="utf-8", errors="replace"):
        if linha.strip():
            add(VIGIA, linha.rstrip("\n"))
for nome in ordem:
    cab = "== vigia (desvios da noite) ==" if nome == VIGIA else "== sessao: %s ==" % nome
    print(cab)
    for linha in grupos[nome]:
        print(linha)
    print()
'

# Splits fila.md in two by the "- PROJETO:" line of each "## " block (AP-4b). argv: fila, raiz,
# arquivo de saida (itens da raiz), arquivo de saida (o resto). Blocks with no project line stay.
# Opens with O_NOFOLLOW and O_EXCL; never writes the real fila.md (the caller swaps it in).
PY_SEPARA='
import os, sys
fila, raiz, sel, rest, modo = sys.argv[1:6]
alvo = os.path.normpath(os.path.abspath(raiz))
def le(caminho):
    fd = os.open(caminho, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, encoding="utf-8", errors="surrogateescape", newline="") as f:
        return f.read()
def escreve(caminho, texto):
    fd = os.open(caminho, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8", errors="surrogateescape", newline="") as f:
        f.write(texto)
def divide(texto):
    linhas = texto.split("\n")
    blocos, atual = [], []
    for i, linha in enumerate(linhas):
        if linha.startswith("## ") and atual:
            blocos.append("".join(atual))
            atual = []
        atual.append(linha + ("\n" if i < len(linhas) - 1 else ""))
    if atual:
        blocos.append("".join(atual))
    return blocos
def projeto(bloco):
    for linha in bloco.split("\n"):
        if linha.startswith("- PROJETO: "):
            return os.path.normpath(os.path.abspath(linha[len("- PROJETO: "):]))
    return None
blocos = divide(le(fila))
def selecionado(bloco):
    if modo == "sem":
        return projeto(bloco) is None
    return projeto(bloco) == alvo
da_raiz = [b for b in blocos if selecionado(b)]
resto = [b for b in blocos if not selecionado(b)]
escreve(sel, "".join(da_raiz))
escreve(rest, "".join(resto))
sys.stdout.write("itens do projeto: %d; mantidos na fila: %d\n" % (len(da_raiz), len(resto)))
'

# resolve_raiz <caminho>: the project root the path names (AP4B-06, AP-4d). realpath first. Inside git, the
# parent of the common dir when it ends in .git, so a linked worktree, a symlink or a subdirectory all name
# the main root that the queue stores. Outside git (AP-4d), the root is the one the reader reports for the
# folder (estado.py --raiz, contract flag-v2 2.2 and 6.4): never guessed here. A reader failure refuses
# (status 1, nothing moved). A valid "no flag" answer falls back to the realpath, which matches only items
# stored with that exact folder. GIT_* variables are removed before git runs.
# git_limpo <args do git>: git sem as variaveis GIT_* herdadas do ambiente (V63). Um GIT_DIR exportado
# (por exemplo por um git hook) trocaria o repo consultado: vale a pasta dos argumentos, nao a do ambiente.
git_limpo() {
  local v
  while IFS= read -r v; do unset "$v"; done < <(env | sed -n 's/^\(GIT_[^=]*\)=.*/\1/p')
  git "$@"
}

resolve_raiz() {
  local r c out
  r="$(python3 -I -c 'import os, sys; print(os.path.realpath(sys.argv[1]))' "$1")" || return 1
  c="$(git_limpo -C "$r" rev-parse --path-format=absolute --git-common-dir 2>/dev/null </dev/null)" || c=""
  c="${c%%$'\n'*}"
  case "$c" in /*) ;; *) c="" ;; esac
  if [ -n "$c" ]; then
    if [ "$(basename "$c")" = ".git" ]; then r="$(dirname "$c")"; fi
    printf '%s' "$r"
    return 0
  fi
  out="$(python3 -I "$ESTADO_PY" --raiz "$r" 2>/dev/null)" || out=""
  case "$out" in
    RAIZ$'\t'*) printf '%s' "${out#RAIZ$'\t'}" ;;
    SEM_RAIZ$'\t'*) printf '%s' "$r" ;;
    *) printf 'vigia: leitor de autopilot nao respondeu para %s (%s)\n' "$r" "${out#ERRO$'\t'}" >&2; return 1 ;;
  esac
}

# entregar [--projeto <raiz> | --sem-projeto]: delivers and archives the queue (AP-4b, AP-4c).
#   --projeto <raiz>  only the items whose "- PROJETO:" line is that project's main root (the argument
#                     is resolved by resolve_raiz first). The rest of the queue stays in place.
#   --sem-projeto     only the items with no "- PROJETO:" line (night deviations, legacy questions), plus
#                     decisoes_clevel.md and desvios_noite.md, which carry no project root. Items of any
#                     project stay in fila.md. Refused together with --projeto.
#   no option         delivers everything: fila.md, decisoes_clevel.md and desvios_noite.md.
# Reads and moves the queue only. Never creates or removes the autopilot flag.
cmd_entregar() {
  local raiz="" sem=0
  while [ $# -gt 0 ]; do
    case "$1" in
      --projeto)
        [ $# -ge 2 ] || die "--projeto exige a raiz do projeto" 2
        raiz="$2"; shift ;;
      --sem-projeto) sem=1 ;;
      *) die "argumento desconhecido: $1" 2 ;;
    esac
    shift
  done
  if [ -n "$raiz" ] && [ "$sem" = 1 ]; then
    die "--projeto e --sem-projeto sao excludentes" 2
  fi
  local modo=tudo
  if [ -n "$raiz" ]; then
    [ -d "$raiz" ] || die "raiz do projeto nao e uma pasta: $raiz" 2
    raiz="$(resolve_raiz "$raiz")" || die "raiz do projeto nao resolvida" 2
    modo=projeto
  elif [ "$sem" = 1 ]; then
    modo=sem
  fi
  [ -d "$STATE_DIR" ] || { printf 'fila vazia\n'; return 0; }
  # Secao critica (leitura e troca da fila) roda como filho do escreve_fila --com-lock: o lock e
  # tomado pelo helper (sem 9> no shell, que seguia symlink e truncava o alvo).
  python3 -I "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/escreve_fila.py" --com-lock "$STATE_DIR/.fila.lock" -- \
    bash -c '
      umask 077
      STATE_DIR="$1"; LIMPA="$2"; PY_AGRUPA="$3"; PY_SEPARA="$4"; RAIZ="$5"; MODO="$6"
      f=""; dest=""; tem=0; extras=""
      if [ "$MODO" = projeto ] || [ "$MODO" = sem ]; then
        if [ "$MODO" = projeto ] && [ ! -e "$STATE_DIR/fila.md" ]; then printf "fila vazia\n"; exit 0; fi
        sel="$STATE_DIR/fila.sel.tmp"; rest="$STATE_DIR/fila.md.tmp"
        rm -f "$sel" "$rest" || exit 1
        if [ -e "$STATE_DIR/fila.md" ]; then
          python3 -I -c "$PY_SEPARA" "$STATE_DIR/fila.md" "$RAIZ" "$sel" "$rest" "$MODO" || { rm -f "$sel" "$rest"; exit 1; }
        else
          : > "$sel"; : > "$rest"
        fi
        if [ "$MODO" = sem ]; then extras="decisoes_clevel.md desvios_noite.md"; fi
        [ -s "$sel" ] && tem=1
        for f in $extras; do [ -s "$STATE_DIR/$f" ] && tem=1; done
        if [ "$tem" = 0 ]; then
          rm -f "$sel" "$rest" || exit 1
          if [ "$MODO" = projeto ]; then printf "nenhum item deste projeto\n"; else printf "nenhum item sem projeto\n"; fi
          exit 0
        fi
        # So aqui a pasta arquivo/ nasce: sem item, nada e criado (AP4B-07, mutante 7).
        mkdir -p "$STATE_DIR/arquivo" || exit 1
        dest="$(mktemp -d "$STATE_DIR/arquivo/$(date +%Y%m%d-%H%M%S)-XXXXXX")" || exit 1
        if [ -s "$sel" ]; then mv -f "$sel" "$dest/fila.md" || exit 1; else rm -f "$sel"; fi
        for f in $extras; do
          if [ -e "$STATE_DIR/$f" ]; then mv -f "$STATE_DIR/$f" "$dest/$f" || exit 1; fi
        done
        # Saida filtrada: sem caracteres de controle (escape de terminal), so \t e \n.
        python3 -I -c "$PY_AGRUPA" "$dest" | python3 -I "$LIMPA" || true
        # Troca da fila: se falhar, a fila nunca foi trocada, entao volta-se o arquivado e nada se repete.
        if [ -s "$rest" ]; then
          if ! mv -f "$rest" "$STATE_DIR/fila.md" 2>/dev/null; then
            rm -f "$rest" "$dest/fila.md"
            for f in $extras; do
              if [ -e "$dest/$f" ]; then mv -f "$dest/$f" "$STATE_DIR/$f" 2>/dev/null || true; fi
            done
            rmdir "$dest" 2>/dev/null || true
            printf "eficacia: entrega recusada, fila.md nao trocada; os itens continuam na fila\n" >&2
            exit 1
          fi
        else
          rm -f "$rest" "$STATE_DIR/fila.md" || exit 1
        fi
        printf "\nmovido para %s\n" "$dest"
        exit 0
      fi
      # Sem opcao: entrega tudo, como antes.
      for f in fila.md decisoes_clevel.md desvios_noite.md; do
        [ -s "$STATE_DIR/$f" ] && tem=1
      done
      if [ "$tem" = 0 ]; then
        printf "fila vazia\n"
      else
        mkdir -p "$STATE_DIR/arquivo" || exit 1
        # Saida filtrada: sem caracteres de controle (escape de terminal), so \t e \n.
        python3 -I -c "$PY_AGRUPA" "$STATE_DIR" | python3 -I "$LIMPA" || true
        dest="$(mktemp -d "$STATE_DIR/arquivo/$(date +%Y%m%d-%H%M%S)-XXXXXX")" || exit 1
        for f in fila.md decisoes_clevel.md desvios_noite.md; do
          if [ -e "$STATE_DIR/$f" ]; then mv -f "$STATE_DIR/$f" "$dest/$f" || exit 1; fi
        done
        printf "\nmovido para %s\n" "$dest"
      fi
    ' _ "$STATE_DIR" "$LIMPA" "$PY_AGRUPA" "$PY_SEPARA" "$raiz" "$modo"
}

usage() {
  cat <<'EOF'
uso: vigia.sh {check [--dry-run] | status | instalar [--intervalo MIN] | remover | entregar [--projeto <raiz> | --sem-projeto] | registrar "<texto>"}
EOF
}

case "${1:-help}" in
  check) shift; vigia_avisa_copia; cmd_check "$@" ;;
  status) cmd_status; cmd_tokens; vigia_avisa_copia ;;
  instalar) shift; cmd_instalar "$@" ;;
  remover) cmd_remover ;;
  dormir) die "dormir foi removido: a ausencia do lider agora se liga por /autopilot --sleep, no chat" 2 ;;
  acordar) die "acordar foi renomeado para entregar: use vigia.sh entregar --projeto <raiz>" 2 ;;
  registrar) shift; cmd_registrar "$@" ;;
  entregar) shift; cmd_entregar "$@" ;;
  -h|--help|help) usage ;;
  *) usage >&2; die "subcomando desconhecido: $1" 2 ;;
esac
