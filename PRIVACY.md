# Privacy Policy

**[English](#english)** (below) · **[Português](#português)** (abaixo)

---

## English

**Effective date:** 2026-12-29

This Privacy Policy describes how the **bigtech** plugin for Claude Code handles
data. The summary in one sentence: **the plugin does not collect personal data,
does not store it on any server, and does not send it to its author; its hooks
run locally and open no network connection themselves.**

### What the plugin is

`bigtech` is a local plugin for Claude Code, made up of Markdown files (agents,
skills, and documentation), fifteen hook scripts (eleven in Python and four in
bash, three from the `eficacia` skill and one from the `watchcode` skill,
registered eighteen times in `hooks/hooks.json`), and the scripts of a few
skills. Skill scripts run when you invoke the skill, with
one exception: once you install it, the timer of the `eficacia` skill runs its
watcher on its own every few minutes. It has no server and no backend operated
by the author. It does not create an account and does not require a login.

### No data collection by the author

The plugin does not send data to its author. It runs no telemetry, no
analytics, and no usage tracking. Nothing you do in a session is reported to
the maintainer.

### What the hooks do

The hooks run locally on your machine, under your own user account, in response
to Claude Code session events (SessionStart, UserPromptSubmit, PreToolUse,
PermissionRequest, Stop, PostToolUse, and SessionEnd). They read the local session context:
the files of the project you have open, the `.bigtech-porte` marker that
records the project size, the Claude Code settings files of your machine, and,
for the backlog-table reminders, the `git` history of the project, read-only.
**None of the hooks opens a network connection itself.**

For the sleep, the three hooks of the `eficacia` skill act only while the session's git
repository sleeps under the autopilot, a state you turn on by typing
`/autopilot --sleep`. To find out, they ask the plugin's read-only flag reader,
which reads that repository's autopilot flag, a file in a private folder of
your user, and asks `git` for the repository root. When the repository does
not sleep, or the reader fails, they exit without writing anything. While it
sleeps, the question hook and the permission hook look up the session name in
the Claude Code session files (`$HOME/.claude/sessions/*.json`) and add to a
local queue the project root and either the text of the blocked question with
its options, or the tool and a short summary of the blocked permission
request: for a command, the names of the program, the subcommand and a wrapper
such as `sudo`, and how many arguments follow, without their text; for a file
tool, the path, up to 200 characters; for any other tool, only the names of
the input fields. A question or a path can hold anything that was in the
session, so treat the queue as private. The sleep covers one repository, its
linked worktrees included, and no other session; the queue, though, is one
file for the whole machine.

The Stop hook of the `eficacia` skill also applies a minimum of agents, but
only in a session where you typed `/bigtech:eficacia --agents N`. At the end of
each turn of that session, it counts the agents in flight in the list of
background tasks that Claude Code gives the hook and, below the minimum, sends
the turn back once. At the next end of turn, it appends one line to a local
log: the time, the session id, the working folder, the minimum, the count, the
outcome, and a text, which is the reason the session gave, up to 500
characters, or, with no reason, the first 300 characters of the session's last
reply. That reply can hold anything that was in the session, so treat the log
as private. In a session without the order, nothing is written.

The `watchcode` skill has two hooks, which act only on Linux. While the watch is
on in a session, the delivery hook reads the crashes that the daemon found and
hands them to the session, at a prompt event or at the end of the turn. That
text becomes part of the conversation, like anything else in it. It carries only
the kind, class, color, count, signal or code, and time of each crash, and the
path of the file with the detail; the names of programs and of other projects
stay in that file, which the session may open. In a session without the watch,
this hook writes only a small mark with the process number of Claude Code. The
session-end hook deletes that mark and the watch files of the session that ends.

The hooks are fail-safe: an internal error is caught and the session continues
normally. Four features change the flow on purpose. The first is the TDD guard,
an opt-in test guard-rail that may decline a code edit when the test cycle
requires it. The TDD feature acts only in projects that include a
`.claude/tdd-guard.json` file; with that file present, the test runner executes
the test command declared by that project. That command can do anything the
project's test suite does when you run it by hand, network access included.
This is the same kind of trust as running `make test` or `npm test` in a
repository. The second is the sleep of the autopilot, described above: while a
repository sleeps, the questions and permission requests of its sessions are
denied instead of waiting for you, and the first attempt to end a turn is
blocked. The third is the minimum of agents, also described above: below it,
the end of a turn is blocked once per prompt you type, and again each time the
count reaches the minimum and drops. The fourth is the delivery of `watchcode`:
in a session where the watch is on, a crash not delivered yet, or the notice
that the watch stopped, blocks the end of the turn so that the session sees it.
For the full trust model and how to disable all four, see
[SECURITY.md](./SECURITY.md).

### What the `eficacia` watcher reads

The watcher of the `eficacia` skill (`vigia.sh`) runs without an AI model and
offline. It reads only data of your own user:

- the Claude Code session files, the `.json` files in `$HOME/.claude/sessions/`:
  process number, session name, status, time of the last status change, and
  working folder;
- the transcripts of each session's project, in `$HOME/.claude/projects/`:
  `vigia.sh check` reads only the time each file last changed; `vigia.sh status`
  reads the transcripts changed in the last 24 hours, but keeps only the token
  counts (input, output, and cache);
- for `vigia.sh status`, the `git` history of each session's working folder,
  read-only, to count the commits of the last 24 hours, and only when the
  `.git` folder belongs to your user;
- through the same read-only flag reader as the hooks, the autopilot flag of
  each live session's working folder, and the `git` root of that folder, to
  decide whether a new deviation goes to the queue instead of your phone;
- its own settings file, if you created one.

What the watcher reads and writes stays on your machine. The only thing that
leaves it is the notice to your phone, described in the next section.

### What can leave your machine

The code of the hooks sends nothing off your machine; the project's test
command, which the TDD hook runs, is covered above. Outside the hooks, these
are the only paths, and each one depends on a feature you turn on or a command
you run:

- **`manter_ligado` skill.** At 20% and at 5% battery, it sends a short battery
  notice to a phone already paired with your computer through KDE Connect, if
  there is one. Without a paired phone, it shows a desktop notification.
- **`manter_ligado` with `MEMO_HEADLESS=1`.** At 5% battery, it also starts a
  headless Claude Code session (`claude -p`) for each registered session, to
  save its memories. That session talks to Anthropic like any other Claude Code
  session. It asks for the `/memo_persistente` skill, which does not ship with
  the plugin and only works if it exists in your configuration; the output and
  errors of that call are discarded.
- **`eficacia` skill, the timer's watcher.** Each new deviation (a session
  waiting for an answer, stuck, or expected and not running) becomes a short
  notice to a phone already paired with your computer through KDE Connect, if
  there is one; without a paired phone, it shows a desktop notification. The
  notice carries the session name and, when it applies, the process number and
  how many minutes the session has waited or been stuck. While the project of
  at least one live session sleeps under the autopilot, the watcher sends
  nothing and adds the new deviations, of any session, to the local queue
  instead, with no project root. A failure to read the flag counts as awake,
  and a write the queue refuses also sends the notice to your phone. With
  `"vigia_so_log": true` in `eficacia.json`, no notice is sent: they all go only
  to `avisos.log`, in the skill's state folder.
- **`tab_pendencias` skill, `--audit` command.** Up to version 2.3.13, it
  queried the git remote of your project with `git ls-remote` to check claims
  in the table such as "not pushed yet" or "on branch X". Since 2.3.14 it no
  longer does: the address of the remote lives in the repository's settings,
  which the plugin does not read, and those claims come out as "not
  verifiable".
- **Dependencies of the `bigtech-completo` bundle.** They are third-party
  plugins with their own behavior. For example, `playwright` downloads the
  `@playwright/mcp` package from the internet every time its server starts.

Agents and skills can also ask Claude Code to use its own tools during a
session, such as web search. Those tools are part of Claude Code and follow
Anthropic's policies.

### Local state written by the plugin

The plugin writes local state only on your own machine, under your home
directory, the runtime directory of your user, or the project you open. No path
is hard-coded; each is resolved at run time from your environment:

- TDD cycle results: `$HOME/.claude/state/tdd-guard/`, one folder per project.
- Backlog-table hooks: the hook in `hooks/` keeps the session start time in
  `bigtech_tab_sessao`, and the hook of the `tab_pendencias` skill keeps, per
  session, the notices it has already shown in `tab_pendencias_hook_state`.
  Both folders live in `$XDG_RUNTIME_DIR`, or in `$HOME/.cache` when that
  variable is not set, are created with mode `0700`, and are pruned by age.
  The hook in `hooks/` never writes to the shared temporary directory (`/tmp`).
  Since 2.3.14, the hook of the `tab_pendencias` skill creates in the system
  temporary directory, for each `git` query, a private folder (`es_sombra_*`,
  mode `0700`) and deletes it when the query ends; on Windows, only inside your user profile. See
  [SECURITY.md](./SECURITY.md).
- `bigtech` skill: once the project size is classified, the `.bigtech-porte`
  marker at the root of the project.
- `tab_pendencias` skill: when you run it, it writes `TODO.md` in your project,
  the project's `TESTES.md` and `AUDITORIAS.md` only with `--add_tests_audit`
  and when they are missing, and, when it needs them, an `inbox/` folder next
  to `TODO.md` and, inside the
  `.git` folder of the repository, an intake journal and a write lock (outside
  a git repository, the lock sits next to `TODO.md`).
- `watchcode` skill: state in `${XDG_RUNTIME_DIR:-$HOME/.cache}/watchcode`, a
  folder with mode `0700`, and an optional baseline that you create in
  `$HOME/.config/bigtech/watchcode_baseline.txt`. For each session with the watch
  on, `sessions/<session id>` keeps the project folder, the folder above it, the
  time the watch started and the Claude Code process;
  `entrega/<session id>.achados` keeps the findings (kind, time, class, color,
  signal or code and, depending on the kind, the path or name of the program);
  and `entrega/<session id>.entregue` keeps how far they were delivered. One
  file for the whole machine, `findings.jsonl`, keeps the findings of all
  sessions, with the paths of the programs, and kernel lines about the GPU and
  the disk, up to 300 characters each. In every session on Linux, even without
  the watch, `gancho/<session id>` keeps the process number of Claude Code, and
  an empty receipt, `gancho/<session id>.emitido`, may sit next to it.
  `--off` deletes only the `sessions/` file. The end of the session, `/clear` and
  switching with `/resume` delete all the files of that session, also after an
  `--off`. If a session dies without that event, its files in `gancho/` go at the
  next `--on` of any session; the files of a watch still on go at the next
  `--on`, `--off`, `--status` or `unpin`, or when another session with the watch
  on ends; and the findings of a watch already turned off with `--off` go only if
  that same session comes back and ends, or runs `--on` again. With `pin`, the
  file `pinned` keeps the project folder you pinned from, the folder above it and
  the time, and `unpin` deletes it; what the daemon finds with no session to
  receive it goes to `entrega/pin.lacuna`, with the paths or names of the
  programs, and enters the first session that runs `--on`, in any project. That
  file is then renamed to `pin.lacuna.lida` and stays until the next one replaces
  it. The plugin never prunes `findings.jsonl`, `pin.lacuna.lida` or the control
  files of the daemon: they stay until the
  folder is cleaned, which in `$XDG_RUNTIME_DIR` usually happens when you log out
  or restart, and in `$HOME/.cache` has no time limit. With the watch off, you
  can delete the folder by hand.
- `manter_ligado` skill: state in `${XDG_RUNTIME_DIR:-$HOME/.cache}/manter_ligado`.
  At 5% battery, it copies the transcripts of the registered sessions to
  `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/manter_ligado_snapshots` and keeps only
  the latest copy. Its `--limpar` command deletes these copies.
- `eficacia` skill, `--sessao` mode: the monitor deadline, the stop order you gave (if any),
  and the last work it announced as done, in
  `$HOME/.config/olhe_agentes/<project folder>/`.
- `eficacia` skill: its state lives in
  `${XDG_STATE_HOME:-$HOME/.local/state}/bigtech-eficacia/`, a folder created
  with mode `0700`. It holds the log of the passes, `log.tsv` (time, session
  name, and state); the current deviations, `desvios.txt`; the orderly stops,
  `parada/<name>`; the queue, `fila.md`, with the blocked questions and
  permission requests, each with its project root, and the deviations noted
  while a project slept; the notices, `avisos.log` (time and text), only with
  `vigia_so_log`; the decisions recorded with
  `vigia.sh registrar` go to the project's own decision log, not to this folder
  (`decisoes_clevel.md` is a legacy file, delivered only if it exists); and `arquivo/<date-time>/`,
  where each `vigia.sh entregar` moves what it delivers. `/autopilot --wake`
  runs `vigia.sh entregar --projeto <root>`, which delivers only that
  repository's items; the deviations and the decisions wait for the plain
  `vigia.sh entregar`. The skill never prunes `log.tsv`, `avisos.log` or
  `arquivo/`; remove them by hand when you no longer want them. The timer's
  pass does not print the queue, the decisions, or the deviations: the watcher
  leaves only short error messages in your user journal
  (`journalctl --user -u bigtech-eficacia.service`). `vigia.sh instalar`
  writes the units `bigtech-eficacia.service` and `bigtech-eficacia.timer` in
  `${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/`, and `vigia.sh remover`
  deletes them. The optional settings file
  `${XDG_CONFIG_HOME:-$HOME/.config}/bigtech/eficacia.json` is one you create.
  The sleep state is not kept in the skill's folder: it is the autopilot flag,
  a file in a private folder of your user,
  `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/autonomo/` (folder mode `0700`, file
  mode `0600`), which the plugin's prompt hook writes only on an `/autopilot`
  order you type, and which stays on your machine. The log of the decisions
  taken while the autopilot is on lives in the project instead
  (`docs/decisoes_autopilot.md` when the project has no decision log of its
  own), so it goes wherever the project goes, a push included.
- `eficacia` skill, minimum of agents: only in a session where you typed
  `/bigtech:eficacia --agents N`, in
  `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/bigtech-minimo-agentes/` (folder mode
  `0700`, file mode `0600`). The hooks keep `<session id>.json`, with the
  minimum, the state of the charge and, for up to 30 prompts scheduled in the
  session, a shortened SHA-256 digest of the text (never the text itself), its
  length, the schedule and the time it was seen, to tell a timer from what you
  type. It is written through a temporary file in the same folder. They also append the line described above to `motivos.log`, one
  file for the whole machine, under the lock file `.fila.lock`; a charge cut
  short by a new prompt of yours is also recorded, as `sem motivo`. The plugin never prunes these files; delete them by hand
  when you no longer want them.

### Scope and responsibility

This policy covers the **bigtech plugin only.** The plugin operates inside Claude
Code, which is a product of Anthropic. Your use of Claude Code itself, and of any
artificial-intelligence model it relies on, is governed by Anthropic's own
policies, not by this policy. The optional plugins listed as dependencies of the
`bigtech-completo` bundle, and tools such as KDE Connect, have their own
policies. This document does not control, and cannot speak for, how Anthropic,
GitHub (where the repository and its issues live), or any third party handles
your data.

### Changes to this policy

Any change to this Privacy Policy is published in the project repository. The
effective date above is updated when the policy changes.

### Contact

Questions about this policy can be raised through the public repository issues:

- GitHub: https://github.com/petrinhu/bigtech_plugin

Maintainer handle: `petrinhu`.

---

## Português

**Data de vigência:** 2026-12-29

Esta Política de Privacidade descreve como o plugin **bigtech** para o Claude
Code lida com dados. O resumo em uma frase: **o plugin não coleta dados
pessoais, não os guarda em servidor nenhum e não os envia ao seu autor; os
hooks rodam localmente e não abrem conexão de rede por conta própria.**

### O que é o plugin

O `bigtech` é um plugin local do Claude Code, composto por arquivos Markdown
(agents, skills e documentação), quinze scripts de hook (onze em Python e quatro
em bash, três da skill `eficacia` e um da skill `watchcode`, registrados dezoito
vezes em `hooks/hooks.json`) e os scripts de algumas skills. Os scripts de skill rodam quando você invoca a
skill, com uma exceção: depois que você o instala, o timer da skill `eficacia`
roda o vigia dela sozinho, a cada poucos minutos. Ele não tem servidor nem
backend operado pelo autor. Ele não cria conta e não exige login.

### Nenhuma coleta de dados pelo autor

O plugin não envia dados ao seu autor. Ele não roda telemetria, não roda
analytics e não faz rastreamento de uso. Nada do que você faz numa sessão é
reportado ao mantenedor.

### O que os hooks fazem

Os hooks são executados localmente na sua máquina, sob o seu próprio usuário,
em resposta a eventos de sessão do Claude Code (SessionStart,
UserPromptSubmit, PreToolUse, PermissionRequest, Stop, PostToolUse e SessionEnd). Eles leem
o contexto local da sessão: os arquivos do projeto que você abriu, o marcador
`.bigtech-porte`, que registra o porte do projeto, os arquivos de configuração
do Claude Code da sua máquina e, nos lembretes da tabela de pendências, o
histórico `git` do projeto, só para leitura. **Nenhum dos hooks abre conexão de
rede por conta própria.**

No sono, os três hooks da skill `eficacia` só agem enquanto o repositório git da sessão
dorme pelo autopilot, estado que você liga digitando `/autopilot --sleep`. Para saber,
eles consultam o leitor da bandeira do plugin, que só lê: ele lê a bandeira do
autopilot daquele repositório, um arquivo numa pasta privada do seu usuário, e
pergunta ao `git` a raiz do repositório. Quando o repositório não dorme, ou o
leitor falha, eles saem sem gravar nada. Enquanto ele dorme, o hook de
pergunta e o de permissão procuram o nome da sessão nos arquivos de sessão do
Claude Code (`$HOME/.claude/sessions/*.json`) e acrescentam a uma fila local a
raiz do projeto e o texto da pergunta barrada, com as opções, ou a ferramenta
e um resumo curto do pedido de permissão barrado: num comando, os nomes do
programa, do subcomando e de um wrapper como `sudo`, e quantos argumentos
seguem, sem o texto deles; numa ferramenta de arquivo, o caminho, até 200
caracteres; nas demais ferramentas, só os nomes dos campos da entrada. Uma
pergunta ou um caminho pode conter qualquer coisa que estava na sessão; por
isso, trate a fila como privada. O sono vale para um repositório, com os
worktrees ligados a ele, e para nenhuma outra sessão; a fila, porém, é um
arquivo só para a máquina inteira.

O hook de Stop da skill `eficacia` também aplica um mínimo de agentes, mas só
numa sessão em que você digitou `/bigtech:eficacia --agents N`. No fim de cada
turno dessa sessão, ele conta os agentes em voo na lista de tarefas em segundo
plano que o Claude Code passa ao hook e, abaixo do mínimo, manda o turno de
volta uma vez. No fim de turno seguinte, ele acrescenta uma linha a um registro
local: a hora, o id da sessão, a pasta de trabalho, o mínimo, a contagem, o
desfecho e um texto, que é o motivo que a sessão deu, até 500 caracteres, ou,
sem motivo, os primeiros 300 caracteres da última resposta da sessão. Essa
resposta pode conter qualquer coisa que estava na sessão; por isso, trate o
registro como privado. Numa sessão sem a ordem, nada é gravado.

A skill `watchcode` tem dois hooks, que só agem no Linux. Com a vigia ligada numa
sessão, o hook de entrega lê os crashes que o daemon achou e os leva à sessão, num
evento de pedido ou no fim do turno. Esse texto passa a fazer parte da conversa,
como tudo o que está nela. Ele leva só o tipo, a classe, a cor, a contagem, o
sinal ou código e a hora de cada crash, e o caminho do arquivo com o detalhe; os
nomes de programas e de outros projetos ficam nesse arquivo, que a sessão pode
abrir. Numa sessão sem a vigia, esse hook grava só uma pequena marca com o número
do processo do Claude Code. O hook de fim de sessão apaga essa marca e os arquivos
da vigia da sessão que termina.

Os hooks são fail-safe: um erro interno é capturado e a sessão segue
normalmente. Quatro recursos mudam o fluxo de propósito. O primeiro é o guard de
TDD, um guard-rail de testes opt-in que pode recusar uma edição de código
quando o ciclo de testes exige. O recurso de TDD só atua em projetos que contêm
um arquivo `.claude/tdd-guard.json`; com esse arquivo presente, o executor de
testes roda o comando de teste declarado por aquele projeto. Esse comando pode
fazer tudo o que a suíte de testes do projeto faz quando você a roda à mão,
inclusive acessar a rede. Isso tem a mesma natureza de confiança de rodar
`make test` ou `npm test` em um repositório. O segundo é o sono do autopilot,
descrito acima: enquanto um repositório dorme, as perguntas e os pedidos de
permissão das sessões dele são negados em vez de esperar por você, e a
primeira tentativa de encerrar um turno é bloqueada. O terceiro é o mínimo de
agentes, também descrito acima: abaixo dele, o fim do turno é bloqueado uma vez
por prompt que você digita, e de novo a cada vez que a contagem chega ao mínimo
e cai. O quarto é a entrega do `watchcode`: numa sessão com a vigia ligada, um
crash ainda não entregue, ou o aviso de que a vigia parou, bloqueia o fim do turno
para a sessão o ver. Para o modelo de confiança completo e como desativar os
quatro, consulte o [SECURITY.md](./SECURITY.md).

### O que o vigia da `eficacia` lê

O vigia da skill `eficacia` (`vigia.sh`) roda sem modelo de IA e offline. Ele
lê só dados do seu próprio usuário:

- os arquivos de sessão do Claude Code, os `.json` de `$HOME/.claude/sessions/`:
  número do processo, nome da sessão, estado, hora da última mudança de estado
  e pasta de trabalho;
- os transcritos do projeto de cada sessão, em `$HOME/.claude/projects/`: o
  `vigia.sh check` lê só a hora da última mudança de cada arquivo; o
  `vigia.sh status` lê os transcritos que mudaram nas últimas 24 horas, mas
  guarda só a contagem de tokens (entrada, saída e cache);
- no `vigia.sh status`, o histórico `git` da pasta de trabalho de cada
  sessão, só para leitura, para contar os commits das últimas 24 horas, e só
  quando a pasta `.git` é do seu usuário;
- pelo mesmo leitor da bandeira que os hooks usam, que só lê, a bandeira do
  autopilot da pasta de trabalho de cada sessão viva e a raiz `git` dessa
  pasta, para decidir se um desvio novo vai para a fila em vez do celular;
- o próprio arquivo de configuração, se você criou um.

O que o vigia lê e grava fica na sua máquina. A única coisa que sai dela é o
aviso ao seu celular, descrito na seção seguinte.

### O que pode sair da sua máquina

O código dos hooks não envia nada para fora da sua máquina; o comando de teste
do projeto, que o hook de TDD roda, está descrito acima. Fora dos hooks, estes
são os únicos caminhos, e cada um depende de um recurso que você liga ou de um
comando que você roda:

- **Skill `manter_ligado`.** Com 20% e com 5% de bateria, ela envia um aviso
  curto de bateria a um celular já pareado com o computador pelo KDE Connect,
  se houver um. Sem celular pareado, ela mostra uma notificação na área de
  trabalho.
- **`manter_ligado` com `MEMO_HEADLESS=1`.** Com 5% de bateria, ela também abre
  uma sessão do Claude Code sem interface (`claude -p`) para cada sessão
  registrada, para salvar as memórias dela. Essa sessão fala com a Anthropic
  como qualquer outra sessão do Claude Code. Ela pede a skill
  `/memo_persistente`, que não vem no plugin e só funciona se existir na sua
  configuração; a saída e o erro dessa chamada são descartados.
- **Skill `eficacia`, o vigia do timer.** Cada desvio novo (sessão esperando
  resposta, travada, ou esperada e fora do ar) vira um aviso curto a um celular
  já pareado com o computador pelo KDE Connect, se houver um; sem celular
  pareado, vira uma notificação na área de trabalho. O aviso leva o nome da
  sessão e, quando cabe, o número do processo e há quantos minutos a sessão
  espera ou está travada. Enquanto o projeto de pelo menos uma sessão viva
  dorme pelo autopilot, o vigia não manda nada e acrescenta os desvios novos,
  de qualquer sessão, à fila local, sem raiz de projeto. Uma falha na leitura
  da bandeira conta como acordado, e uma gravação recusada pela fila também
  manda o aviso ao celular. Com `"vigia_so_log": true` no `eficacia.json`,
  nenhum aviso sai: todos vão só para o `avisos.log`, na pasta de estado da
  skill.
- **Skill `tab_pendencias`, comando `--audit`.** Até a versão 2.3.13, ela
  consultava o remoto git do seu projeto com `git ls-remote` para conferir
  afirmações da tabela como "não pushado" ou "na branch X". Desde a 2.3.14,
  não consulta mais: o endereço do remoto fica na configuração do repositório,
  que o plugin não lê, e essas afirmações saem como "não verificável".
- **Dependências do pacote `bigtech-completo`.** São plugins de terceiros, com
  comportamento próprio. Por exemplo, o `playwright` baixa o pacote
  `@playwright/mcp` da internet toda vez que o servidor dele inicia.

Agents e skills também podem pedir ao Claude Code que use as ferramentas dele
durante a sessão, como a busca na web. Essas ferramentas fazem parte do Claude
Code e seguem as políticas da Anthropic.

### Estado local gravado pelo plugin

O plugin grava estado local apenas na sua máquina, sob o seu diretório pessoal,
o diretório de execução do seu usuário ou o projeto que você abriu. Nenhum
caminho é fixado no código; cada um é resolvido em tempo de execução a partir
do seu ambiente:

- Resultados do ciclo de TDD: `$HOME/.claude/state/tdd-guard/`, uma pasta por
  projeto.
- Hooks da tabela de pendências: o hook em `hooks/` guarda a hora de início da
  sessão em `bigtech_tab_sessao`, e o hook da skill `tab_pendencias` guarda, por
  sessão, os avisos que já mostrou em `tab_pendencias_hook_state`. As duas
  pastas ficam em `$XDG_RUNTIME_DIR` ou, quando essa variável não existe, em
  `$HOME/.cache`, são criadas com permissão `0700` e são podadas por idade.
  O hook em `hooks/` nunca grava no diretório temporário compartilhado
  (`/tmp`). Desde a 2.3.14, o hook da skill `tab_pendencias` cria no diretório
  temporário do sistema, a cada consulta ao `git`, uma pasta privada (`es_sombra_*`, permissão `0700`) e a
  apaga quando a consulta termina; no Windows, só dentro do seu perfil de
  usuário. Veja o [SECURITY.md](./SECURITY.md).
- Skill `bigtech`: depois que o porte do projeto é classificado, o marcador
  `.bigtech-porte` na raiz do projeto.
- Skill `tab_pendencias`: quando você a roda, ela grava o `TODO.md` no seu
  projeto, o `TESTES.md` e o `AUDITORIAS.md` do projeto só com o
  `--add_tests_audit` e quando faltam e, quando precisa, uma pasta `inbox/`
  ao lado do `TODO.md` e, dentro da pasta
  `.git` do repositório, um journal de intake e uma trava de escrita (fora de
  repositório git, a trava fica ao lado do `TODO.md`).
- Skill `watchcode`: estado em `${XDG_RUNTIME_DIR:-$HOME/.cache}/watchcode`,
  pasta com permissão `0700`, e uma baseline opcional, criada por você, em
  `$HOME/.config/bigtech/watchcode_baseline.txt`. Para cada sessão com a vigia
  ligada, `sessions/<id da sessão>` guarda a pasta do projeto, a pasta acima
  dela, a hora em que a vigia começou e o processo do Claude Code;
  `entrega/<id da sessão>.achados` guarda os achados (tipo, hora, classe, cor,
  sinal ou código e, conforme o tipo, o caminho ou o nome do programa); e
  `entrega/<id da sessão>.entregue` guarda até onde eles foram entregues. Um
  arquivo só para a máquina inteira, o `findings.jsonl`, guarda os achados de
  todas as sessões, com o caminho dos programas, e linhas do kernel sobre a GPU e
  o disco, até 300 caracteres cada. Em toda sessão no Linux, mesmo sem a vigia,
  `gancho/<id da sessão>` guarda o número do processo do Claude Code, e um recibo
  vazio, `gancho/<id da sessão>.emitido`, pode ficar ao lado dele.
  O `--off` apaga só o arquivo de `sessions/`. O fim da sessão, o `/clear` e a
  troca pelo `/resume` apagam todos os arquivos daquela sessão, também depois de
  um `--off`. Se uma sessão cai sem esse evento, os arquivos dela em `gancho/`
  saem no próximo `--on` de qualquer sessão; os de uma vigia ainda ligada saem no
  próximo `--on`, `--off`, `--status` ou `unpin`, ou quando termina outra sessão
  com a vigia ligada; e os achados de uma vigia já desligada com `--off` só saem
  se a mesma sessão voltar e terminar, ou rodar o `--on` de novo. Com o `pin`, o
  arquivo `pinned` guarda a pasta do projeto de onde você fixou o daemon, a pasta
  acima dela e a hora, e o `unpin` o apaga; o que o daemon acha sem nenhuma
  sessão para receber vai para `entrega/pin.lacuna`, com o caminho ou o nome dos
  programas, e entra na primeira sessão que rodar o `--on`, seja de que projeto
  for. Depois esse arquivo passa a se chamar `pin.lacuna.lida` e fica até o
  próximo o substituir. O plugin nunca poda o `findings.jsonl`, o
  `pin.lacuna.lida` nem os arquivos de controle do daemon: eles ficam até a
  pasta ser limpa, o que em `$XDG_RUNTIME_DIR` em geral acontece quando você sai
  da conta ou reinicia a máquina e em `$HOME/.cache` não tem prazo. Com a vigia
  desligada, você pode apagar a pasta à mão.
- Skill `manter_ligado`: estado em `${XDG_RUNTIME_DIR:-$HOME/.cache}/manter_ligado`.
  Com 5% de bateria, ela copia os transcripts das sessões registradas para
  `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/manter_ligado_snapshots` e guarda só a
  cópia mais recente. O comando `--limpar` apaga essas cópias.
- Skill `eficacia`, modo `--sessao`: o prazo do monitor, a parada que você ordenou (se
  houver) e o último trabalho que ele anunciou como concluído, em
  `$HOME/.config/olhe_agentes/<pasta do projeto>/`.
- Skill `eficacia`: o estado fica em
  `${XDG_STATE_HOME:-$HOME/.local/state}/bigtech-eficacia/`, pasta criada com
  permissão `0700`. Ali ficam o registro das passadas, `log.tsv` (hora, nome da
  sessão e estado); os desvios atuais, `desvios.txt`; as paradas ordenadas,
  `parada/<nome>`; a fila, `fila.md`, com as perguntas e os pedidos de
  permissão barrados, cada um com a raiz do projeto, e os desvios anotados
  enquanto um projeto dormia; os avisos, `avisos.log` (hora e texto), só com o
  `vigia_so_log`; as decisões anotadas com
  `vigia.sh registrar` vão para o log de decisões do próprio projeto, não para
  esta pasta (`decisoes_clevel.md` é um arquivo legado, entregue só se existir); e `arquivo/<data-hora>/`, para
  onde cada `vigia.sh entregar` move o que entrega. O `/autopilot --wake` roda
  o `vigia.sh entregar --projeto <raiz>`, que entrega só os itens daquele
  repositório; os desvios e as decisões esperam o `vigia.sh entregar` sem
  `--projeto`. A skill nunca poda o `log.tsv`, o `avisos.log` nem o `arquivo/`;
  apague-os à mão quando não os quiser mais. A passada do timer não imprime a
  fila, as decisões nem os desvios: o vigia só deixa mensagens curtas de erro no
  journal do seu usuário (`journalctl --user -u bigtech-eficacia.service`). O
  `vigia.sh instalar` grava as unidades `bigtech-eficacia.service` e
  `bigtech-eficacia.timer` em `${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/`,
  e o `vigia.sh remover` as apaga. O arquivo opcional de configuração,
  `${XDG_CONFIG_HOME:-$HOME/.config}/bigtech/eficacia.json`, é criado por você.
  O estado do sono não fica na pasta da skill: ele é a bandeira do autopilot,
  um arquivo numa pasta privada do seu usuário,
  `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/autonomo/` (pasta com permissão `0700`,
  arquivo com `0600`), que o hook de prompt do plugin só grava com uma ordem
  `/autopilot` digitada por você, e que fica na sua máquina. Já o registro das
  decisões tomadas com o autopilot ligado fica no projeto
  (`docs/decisoes_autopilot.md`, quando o projeto não tem registro de
  decisões próprio) e, por isso, vai para onde o projeto for, num push
  inclusive.
- Skill `eficacia`, mínimo de agentes: só numa sessão em que você digitou
  `/bigtech:eficacia --agents N`, em
  `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/bigtech-minimo-agentes/` (pasta com
  permissão `0700`, arquivos com `0600`). Os hooks mantêm o
  `<id da sessão>.json`, com o mínimo, o estado da cobrança e, de até 30 pedidos
  agendados na sessão, um resumo SHA-256 encurtado do texto (nunca o texto), o
  tamanho, a agenda e a hora em que foi visto, para separar o timer do que você
  digita. Ele é gravado por um arquivo temporário na mesma pasta. Também acrescentam a linha descrita acima ao
  `motivos.log`, um arquivo só para a máquina inteira, sob a trava
  `.fila.lock`; uma cobrança interrompida por um prompt novo seu também é
  registrada, como `sem motivo`. O plugin nunca poda esses arquivos; apague-os
  à mão quando não os quiser mais.

### Escopo e responsabilidade

Esta política cobre **apenas o plugin bigtech.** O plugin opera dentro do Claude
Code, que é um produto da Anthropic. O uso do próprio Claude Code, e de qualquer
modelo de inteligência artificial do qual ele dependa, é regido pelas políticas
da própria Anthropic, e não por esta política. Os plugins opcionais listados
como dependências do pacote `bigtech-completo`, e ferramentas como o KDE
Connect, têm políticas próprias. Este documento não controla, e não pode
responder por, como a Anthropic, o GitHub (onde ficam o repositório e as
issues) ou qualquer terceiro lida com os seus dados.

### Mudanças nesta política

Qualquer mudança nesta Política de Privacidade é publicada no repositório do
projeto. A data de vigência acima é atualizada quando a política muda.

### Contato

Dúvidas sobre esta política podem ser registradas pelas issues do repositório
público:

- GitHub: https://github.com/petrinhu/bigtech_plugin

Handle do mantenedor: `petrinhu`.
