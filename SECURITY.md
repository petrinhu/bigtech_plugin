# Segurança

Política de segurança e modelo de confiança do plugin **bigtech** (versão 2.11.0).

Este documento existe para que você decida, com informação completa, se quer
instalar e operar o plugin. O resumo em uma frase: **os hooks deste plugin
executam código na sua máquina, um deles pode rodar o comando de teste
definido pelo projeto que você abrir, três deles negam perguntas e pedidos de
permissão enquanto o projeto da sessão dorme pelo autopilot
(`/autopilot --sleep`), o fim de turno também cobra um mínimo de agentes, mas
só numa sessão em que você digitou `/bigtech:eficacia --agents N`, e entrega
os crashes achados pelo `watchcode`, só numa sessão em que ele está ligado, e
alguns skills são opt-in e sobem processos ou serviços locais.** Abaixo, o
detalhe de cada ponto.

## Modelo de confiança em uma frase

Instalar o `bigtech` equivale, em nível de confiança, a rodar `make test` ou
`npm test` num repositório: você está concedendo a um arquivo versionado o
direito de executar um comando na sua máquina. A diferença é que aqui isso
acontece de forma automática durante a sessão, e não quando você digita o
comando. Trate repositórios de terceiros com o mesmo cuidado que já teria
antes de rodar a suíte de testes deles.

## Superfície do plugin

O arquivo `hooks/hooks.json` registra **18 entradas** de hook, que usam **15
scripts** distintos: 11 em Python e 4 em bash, três da skill `eficacia` e um da
`watchcode`. Os hooks são executados localmente, com o seu usuário.

| Script | Evento | O que faz |
|---|---|---|
| `hooks/bigtech_session_init.py` | SessionStart | Injeta o caminho dos manuais no contexto; avisa sobre conflito e sobre dependências recomendadas ausentes, lendo as configurações do Claude Code (`CLAUDE_CONFIG_DIR` ou `$HOME/.claude`). |
| `hooks/bigtech_porte_reminder.py` | SessionStart | Com o marcador `.bigtech-porte` na raiz do projeto, ancora o modo de operação e cita o porte registrado; sem o marcador, em projeto de código, lembra de classificar o porte. Só lê o marcador e confere se há arquivo de build ou manifesto na raiz. |
| `hooks/tab_pendencias_reminder.py` | SessionStart, UserPromptSubmit | Carimba o início da sessão e lembra de revisar o `TODO.md` quando a sessão passa do tempo configurado. Ver "Estado gravado pelos hooks". |
| `skills/tab_pendencias/tools/hooks/tab_pendencias_reminder.py` | SessionStart, UserPromptSubmit | Adaptador do motor de sinais de frescor da tabela de pendências: avisa quando o `TODO.md` falta ou está defasado. Lê o histórico do `git` em modo somente-leitura. |
| `hooks/bigtech_reinforce.py` | UserPromptSubmit | Reforça o modo de operação e roteia pedidos em linguagem natural. |
| `hooks/autopilot_cmd.py` | UserPromptSubmit | Lê o comando `/autopilot` digitado pelo líder, confere a prova de origem e grava a bandeira do autopilot só pelo escritor único (`hooks/autopilot_flag.py`). |
| `hooks/tdd_guard.py` | PreToolUse (`Write\|Edit`) | Gate opt-in de TDD; pode bloquear a escrita de código de produção. |
| `hooks/autopilot_guarda.py` | PreToolUse (todas as ferramentas) | Só nega, nunca concede, com ou sem bandeira: escrita na pasta de bandeiras; ordem `/autopilot` levada a agenda, mensagem, terminal ou outro `claude` (ver "Ordem levada adiante: o que é negado e o que passa", abaixo); e o escritor da bandeira rodado por Bash. Entrada que não analisa passa, salvo a contingência (pasta junto de escrita, ou ordem junto de agenda). Riscos aceitos pelo líder (26/12): a autoproteção do plugin e das settings não é bloqueada, e variáveis, globs e caminhos montados em vários comandos não são rastreados (R-06). Resíduo aceito (26/12): embrulhos com opção de valor, destino efetivo de `cp`, `$()` e crase aninhados, `cd -P`, `--` e `pushd`, contexto na recursão de shell, e `find`, `rsync` e `tar`, não são analisados. Resíduo aceito (27/12): o que a fila `pesado` roda e um script passado por pipe a um interpretador não são examinados. |
| `hooks/tdd_runner.py` | PostToolUse (`Write\|Edit`) | Roda a suíte de testes do projeto após a edição e grava o resultado. |
| `skills/eficacia/bin/hook_lider_dormindo.sh` | PreToolUse (`AskUserQuestion`) | Enquanto o projeto da sessão dorme pelo autopilot (`/autopilot --sleep`), nega a pergunta, grava o texto dela, as opções e a raiz do projeto na fila local e manda o agente seguir sem você. Fora disso, ou se a leitura da bandeira do autopilot falhar, sai em silêncio. |
| `skills/eficacia/bin/hook_permissao.sh` | PermissionRequest | Enquanto o projeto da sessão dorme, nega o pedido de permissão e grava na fila a ferramenta, a raiz do projeto e um resumo: num comando, os nomes do programa, do subcomando e de um wrapper como `sudo`, e quantos argumentos seguem, sem o texto deles; numa ferramenta de arquivo, o caminho, até 200 caracteres; nas demais, só os nomes dos campos da entrada. Fora disso, ou se a leitura da bandeira falhar, sai em silêncio e o pedido chega a você como sempre. |
| `skills/eficacia/bin/hook_fim_turno.sh` | Stop | Enquanto o projeto da sessão dorme, bloqueia uma vez o fim do turno e manda pegar um item do `TODO.md` que não dependa da resposta pendente ou, se a escolha for reversível, seguir a opção recomendada num ramo próprio, sem merge; se nada sobrar, a sessão pode parar. Na tentativa seguinte (`stop_hook_active` verdadeiro), libera, sem laço. Junto disso, chama o `hooks/agentes_minimo.py`: numa sessão com mínimo de agentes, abaixo dele bloqueia uma vez por prompt do líder, e de novo a cada vez que a contagem chega ao mínimo e cai; no Stop seguinte, registra o desfecho. Por último, com o `watchcode` ligado na sessão, chama o `hooks/watchcode_entrega.py`: um achado ainda não entregue, ou o aviso de vigia parada, também bloqueia o fim do turno, para a sessão o ver. A saída é sempre uma decisão só: com o líder dormindo, os textos se somam; se o mínimo bloquear, a regra `fim_de_turno` não roda. Sem o sono, sem mínimo e sem achado, sai em silêncio; uma falha na leitura da bandeira conta como acordado. A segunda regra dele, `fim_de_turno`, vem desligada e não tem efeito nesta versão: o prazo, fixo no código, venceu em 25/12/2026. |
| `hooks/agentes_minimo.py` | UserPromptSubmit, PreToolUse (todas as ferramentas); no Stop, chamado pelo `hook_fim_turno.sh`, sem entrada própria | Mínimo de agentes da `eficacia`, por sessão e desligado por padrão. No prompt, grava `/bigtech:eficacia --agents N` (N de 0 a 10, como o prompt inteiro) depois da mesma prova de origem do autopilot, e rearma a cobrança a cada prompt digitado pelo líder. No Stop, conta os agentes em voo e, abaixo do mínimo, bloqueia uma vez por prompt do líder, e de novo a cada vez que a contagem chega ao mínimo e cai; no Stop seguinte, registra o desfecho. Antes de cada ferramenta, só nega, nunca concede: escrita na pasta de estado, o próprio script rodado por Bash e a ordem levada a agenda, mensagem, terminal ou outro `claude`. Limites em "Guarda do mínimo de agentes e o que ela não cobre", abaixo. |
| `hooks/watchcode_entrega.py` | UserPromptSubmit; no Stop, chamado pelo `hook_fim_turno.sh`, sem entrada própria | Só no Linux. Entrega à sessão que ligou o `watchcode` os crashes achados pelo daemon, os vermelhos primeiro, e avisa quando o daemon está parado. Só lê e grava arquivos locais. O texto entregue leva só valores de lista fechada, números, horas e o caminho do arquivo de detalhe; os nomes de programa e de projeto, que um processo local pode escolher, ficam nesse arquivo, marcado como dado não confiável. O achado conta como entregue no fim do turno; se o turno for interrompido, ele se repete, até 3 vezes. Sem vigia na sessão, só grava a marca descrita em "Estado gravado pelos hooks" e sai em silêncio. |
| `skills/watchcode/bin/hook_fim_sessao.sh` | SessionEnd | Só no Linux. Quando uma sessão termina, apaga a marca e o recibo do hook de entrega e o que a vigia dela deixou (o registro, os achados e a posição da entrega), também depois de um `--off`. Se a vigia estava ligada, nenhuma outra sessão usa o daemon e ele não está fixado com `pin`, manda o `systemctl --user` pará-lo; no `/clear` e na troca de sessão pelo `/resume`, avisa você de que a vigia acabou, e o modelo não vê esse aviso. Com a vigia desligada, trabalha em silêncio. |

Os 18 registros se distribuem assim: quatro em SessionStart, seis em
UserPromptSubmit, quatro em PreToolUse, um em PermissionRequest, um em Stop, um
em PostToolUse e um em SessionEnd. O `hooks/agentes_minimo.py` tem dois deles,
em UserPromptSubmit e em PreToolUse, e o `hooks/watchcode_entrega.py` tem um, em
UserPromptSubmit; no Stop, os dois rodam dentro do registro do
`hook_fim_turno.sh`.

### Fail-open do guarda do autopilot

O `hooks/autopilot_guarda.py` fica aberto (fail-open) quando estoura o tempo
limite ou não consegue iniciar, como os hooks `PreToolUse` do Claude Code fazem
por padrão. O plugin não declara `onFailure: block`, a menos que a medição do
pior caso de tempo estoure o timeout. Segundo o contrato da bandeira (revisão 8,
seção 1), essa medição ainda está pendente.

### Ordem levada adiante: o que é negado e o que passa

As guardas do autopilot e do mínimo de agentes negam que um agente leve a ordem
de cada uma (`/autopilot` e `/eficacia --agents`) a outra rodada por:

- ferramenta de agenda ou de mensagem do Claude Code;
- `claude` com a ordem, com `-p`, com `--output-format` ou sem opção nenhuma;
- `at`, `batch`, `crontab` e `systemd-run`;
- `tmux`, `screen`, `xdotool`, `ydotool` e `wtype`;
- escrita direta num terminal (`/dev/pts/N` ou `/dev/tty*`), só por comando do
  Bash.

No Bash, isso vale para a ordem escrita no próprio comando, recebida por pipe,
heredoc ou here-string, ou lida de um arquivo gravado na mesma chamada, também
dentro de `bash -c`. Consultar a agenda (`crontab -l`, `at -l`) é livre.

Um comando com mais de 65.536 caracteres não é analisado, para a guarda não
estourar o prazo e deixar passar. Ele é negado se o texto trouxer a ordem e, em
qualquer ponto, `claude`, um agendador ou um terminal da lista, ou se trouxer o
caminho da pasta protegida e um sinal de escrita, mesmo que só os cite.

Continua passando:

- arquivo de cron ou timer do systemd gravado direto na pasta dele;
- arquivo com a ordem preparado numa chamada e entregue em outra;
- script com a ordem gravado e rodado, mesmo na mesma chamada (`bash t.sh`);
- ordem montada com variáveis ou de outro jeito que a esconda no texto;
- `claude` chamado por dentro de outro programa ou de um texto entre aspas:
  `taskset ... claude`, `script -c`, `xargs -I {} claude {}`, `"$(claude ...)"`;
- conteúdo de arquivo posto no argumento: `claude "$(cat arquivo)"`;
- terminal aberto antes com `exec 3>/dev/pts/N`, ou dado como arquivo à
  ferramenta de escrita do Claude Code;
- na guarda do autopilot, também a saída de um laço ou de um `if` levada por
  pipe à agenda, o arquivo copiado para uma pasta e agendado de lá, e o arquivo
  gravado por código de outra linguagem, como `python3 -c`;
- os demais limites da análise do Bash, na linha do `hooks/autopilot_guarda.py`
  da tabela acima.

Falsos positivos conhecidos, em texto que só cita a ordem:

- o texto que segue por um desses caminhos, como o `crontab -` que recebe por
  pipe a saída de um `grep` pela ordem;
- a citação em qualquer ponto da chamada, quando ela também roda `claude -p` ou
  uma das ferramentas de terminal da lista, como o `tmux`; na guarda do mínimo,
  também quando roda `at`, `batch`, `crontab` ou `systemd-run`;
- a citação numa chamada com aspas que a guarda não consegue fechar, como o
  apóstrofo num heredoc, quando o texto também traz o nome de uma dessas
  ferramentas de terminal, ou `claude` seguido de `-p` ou `--print`.

### Guarda do mínimo de agentes e o que ela não cobre

Antes de cada chamada de ferramenta, com ou sem a ordem na sessão, o
`hooks/agentes_minimo.py` nega três coisas: escrever na pasta de estado
(`${CLAUDE_CONFIG_DIR:-$HOME/.claude}/bigtech-minimo-agentes/`) por ferramenta
de arquivo ou por comando do Bash, inclusive apagar ou mover uma pasta que a
contenha; rodar o próprio script pelo Bash, pelo caminho, por `-m` ou por
`import`; e levar a ordem `/eficacia --agents` a outra rodada, pelos caminhos
da seção "Ordem levada adiante: o que é negado e o que passa", acima.
Ele só nega, nunca concede. A análise do Bash é a mesma da guarda do autopilot,
com os mesmos limites declarados na tabela acima, e, como ela, fica aberta
(fail-open) quando estoura os 10 segundos do limite ou não consegue iniciar. A
cobrança também falha aberta: sem a lista de tarefas no Stop, com o estado
ilegível ou com a pasta de estado fora do modo `0700`, nada é cobrado.
Falsos positivos conhecidos: ela também nega uma mensagem, um texto de
`claude -p` ou um comando de agenda ou de terminal que só cita
`/eficacia --agents`, e um comando que roda um interpretador com o nome da
pasta de estado e uma palavra como `mkdir` ou `copy`.

Continua contornável:

- Bash ofuscado, ou um script escrito em outro lugar e rodado depois, que
  grave na pasta de estado.
- Desligar os hooks ou o plugin, ou editar os arquivos do plugin: esta guarda
  não protege o plugin, assim como a do autopilot desde 26/12/2026.
- A detecção do `claude -p` e a prova de origem são esforço de defesa, não
  prova: um `claude` interativo, com terminal, aberto por um agente pode passar
  por humano.
- O modelo pode lançar agentes de enchimento ou escrever um motivo fraco: o
  hook conta agentes e aceita qualquer texto na linha `MOTIVO-MINIMO:`, sem
  julgar o trabalho nem o motivo.
- Esc ou erro de API não produzem Stop: o turno acaba sem cobrança e sem
  registro.
- Outro hook de Stop, de outro plugin ou das suas configurações, pode bloquear
  antes e deixar `stop_hook_active` verdadeiro, e a cobrança daquele turno é
  pulada.
- Prompts do cron, do wakeup ou do `/loop` que chegam sem envelope rearmam a
  cobrança como se viessem do líder; só a passada `--sessao --tick` é
  reconhecida e não rearma.

### Os hooks não usam a rede

Nenhum dos 15 scripts abre conexão de rede, faz telemetria ou envia dados para
fora da máquina. A única exceção é o próprio comando de teste do projeto,
executado pelo `tdd_runner`, que pode fazer o que o projeto já faz quando você
roda a suíte à mão. Os caminhos de rede das skills estão em "Rede fora dos
hooks", mais abaixo.

### Estado gravado pelos hooks

- **TDD:** `$HOME/.claude/state/tdd-guard/<hash>/last-run.json`, resolvido em
  tempo de execução. Nenhum caminho é fixado no código.
- **`tab_pendencias` (cópia da skill):** diretório `$XDG_RUNTIME_DIR/tab_pendencias_hook_state`
  ou, na falta dele, `$HOME/.cache/tab_pendencias_hook_state`, criado com
  permissão `0700`. Guarda um arquivo por sessão e é podado por idade. Desde a
  versão 2.3.14, cada consulta ao `git` cria também uma pasta-sombra privada
  (`es_sombra_*`) no diretório temporário do sistema, apagada no fim da
  consulta. No Windows, as pastas de estado e a temporária só são usadas dentro
  do perfil do usuário; fora dele, são recusadas com o motivo `modo`.
- **Carimbo de sessão do hook da raiz (`hooks/tab_pendencias_reminder.py`):**
  diretório `$XDG_RUNTIME_DIR/bigtech_tab_sessao` ou, na falta dele,
  `$HOME/.cache/bigtech_tab_sessao`, criado com permissão `0700`. Nunca grava
  no diretório temporário compartilhado (`/tmp`). Recusa symlink no diretório
  e diretório de outro dono: nesse caso nada é gravado e a sessão segue
  (fail-open). Os arquivos são podados por idade.
- **Hooks da `eficacia`:** só enquanto o projeto da sessão dorme pelo
  autopilot, os hooks de pergunta e de permissão acrescentam o que barraram a
  `${XDG_STATE_HOME:-$HOME/.local/state}/bigtech-eficacia/fila.md`, com `flock`
  na trava `.fila.lock`, dentro de uma pasta criada com permissão `0700`. A
  fila é uma só para a máquina inteira e guarda, em cada item, a raiz do
  projeto e o texto da pergunta e das opções ou o resumo do pedido de
  permissão barrado: trate-a como privada. Um item só sai dali quando o
  `vigia.sh entregar` o move para `arquivo/<data-hora>/`, que não é podado: o
  `/autopilot --wake` roda o `entregar --projeto <raiz>`, que move só os itens
  daquele projeto, e o `vigia.sh entregar` sem `--projeto` move tudo o
  que restar.
- **Mínimo de agentes da `eficacia`:** só numa sessão em que o líder digitou
  `/bigtech:eficacia --agents N`, em
  `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/bigtech-minimo-agentes/`, pasta criada
  com permissão `0700` e conferida a cada uso (dono e modo; fora disso, nada é
  lido nem gravado). Guarda um `<id da sessão>.json` por sessão (`0600`), com o
  mínimo, o estado da cobrança e, de até 30 pedidos agendados da sessão, um
  resumo SHA-256 encurtado do texto (nunca o texto; acima de 1.000 caracteres,
  só do começo), os tamanhos, a agenda e a hora em que foi visto ou atendido. É
  por eles que um pedido de timer deixa de contar como digitado. Limites: um
  pedido digitado igual a um agendado vencido conta como o agendado; e podem
  contar como digitados o agendado com agenda fora do formato, o segundo de dois
  agendados idênticos e o disparo que vence até 90 segundos depois de outro
  igual ter sido atendido. O arquivo é gravado por arquivo temporário e troca
  atômica, sem seguir symlink. Guarda também o `motivos.log` (`0600`), um só para a
  máquina, com uma linha JSON por desfecho, anexada pelo mesmo ajudante da
  fila (`escreve_fila.py`, com `flock` na trava `.fila.lock`). A linha leva a
  hora, o id da sessão, a pasta de trabalho, o mínimo, a contagem, o desfecho
  e o motivo dado (até 500 caracteres) ou, sem motivo, os primeiros 300
  caracteres da última resposta, já sem caracteres de controle
  (`limpa_texto.py`): trate-o como privado. Nada disso é podado.
- **Entrega do `watchcode`:** só no Linux, em
  `${XDG_RUNTIME_DIR:-$HOME/.cache}/watchcode`, pasta criada com permissão
  `0700` e conferida a cada uso (dono e modo; fora disso, nada é gravado). Em
  toda sessão, mesmo sem vigia, `gancho/<id da sessão>` guarda o número do
  processo do Claude Code: é por ele que o `--on` sabe que a sessão carregou o
  hook. Com a vigia ligada, `entrega/<id da sessão>.entregue` guarda até onde os
  achados já foram entregues, e `gancho/<id da sessão>.emitido`, vazio, prova
  que o texto do fim de turno saiu. O fim da sessão apaga os três. O que o daemon
  grava, e o que acontece quando a sessão cai, está em "Skills com processos ou
  serviços locais".

## O `git` dentro do hook de pendências

Para medir a defasagem da tabela de pendências, o hook da skill executa o `git`
no projeto que você abriu **em modo somente-leitura**: só os comandos de
consulta que o gate da skill aceita (`rev-list`, `rev-parse`, `ls-files`,
`ls-tree` e `cat-file`), com argumentos fixos, sem interpolar entrada do
projeto e **sem passar por um shell** (a chamada usa lista de argumentos, com
tempo limite de 15 segundos). Ele só conta quantos commits e quantos dias se
passaram desde o último toque no `TODO.md`; não escreve no repositório, não
acessa a rede e não altera nenhum arquivo.

Desde a versão 2.3.14, cada chamada roda numa pasta-sombra: um `GIT_DIR`
temporário, criado pelo plugin com uma configuração mínima e apagado no fim.
O `git` não lê a configuração nem os hooks do repositório, nem a sua
configuração global ou a do sistema, e as variáveis `GIT_*` herdadas são
descartadas. O executável do `git` é procurado só nas entradas absolutas do
`PATH`; a pasta atual e a do repositório nunca contam. Os arquivos do projeto
passam por um único módulo de leitura e gravação, que nunca segue link
simbólico. Um repositório que o plugin não lê com segurança (refs em reftable,
objetos fora do repositório, `.git` que é link, repositório de outro usuário)
é tratado como não verificável: as ferramentas param e dizem o motivo.

É benigno e **fail-open**: fora de um repositório ou com saída inesperada, o
hook simplesmente não avisa; sem o `git`, ele ainda reconhece o repositório
pela pasta `.git` e mede a defasagem só pela data do `TODO.md`; diante de um
arquivo recusado, deixa uma nota curta para o assistente. Num repositório não
verificável, ele fica em silêncio, e quem deixa a nota é o hook da raiz
(`hooks/tab_pendencias_reminder.py`). Nunca interrompe o turno.

O comando `--audit` da skill, que só roda quando é chamado, também não usa a
rede desde a versão 2.3.14: ele não consulta mais o remoto do projeto (ver
"Rede fora dos hooks").

## Paridade de confiança do `tdd_runner`

Este é o ponto que exige atenção explícita.

O hook `tdd_runner.py` executa **como comando de shell** o que estiver
definido em `fast_command` ou `test_command` dentro do arquivo
`.claude/tdd-guard.json` do **projeto que você abriu**. Por isso, trate esse
arquivo como código confiável e não ative o modo TDD em repositório de
terceiro não-confiável sem antes inspecionar esse comando. Em termos
práticos:

- Se você abre um repositório de terceiros que já traz um
  `.claude/tdd-guard.json` e, durante a sessão, edita um arquivo de produção
  ou de teste, o plugin roda **aquele** comando de teste, como o autor do
  repositório o escreveu.
- Isso tem a **mesma natureza de confiança** de rodar `make test`,
  `npm test`, `pytest` ou qualquer alvo de build que o repositório traz: o
  comando é controlado pelo arquivo versionado, não por você no momento da
  execução.

Por isso, abrir repositório de terceiros tem a mesma diligência que você já
deveria aplicar antes de executar a suíte de testes deles: dê uma olhada no
`test_command`/`fast_command` declarado em `.claude/tdd-guard.json` antes de
editar arquivos numa sessão sobre código que você não auditou.

### O recurso é opt-in

O TDD (guard e runner) **só atua em projetos que contêm
`.claude/tdd-guard.json`**. Sem esse arquivo, os dois hooks de TDD ficam
completamente inertes: nada é executado, nada é gravado, nada é bloqueado.
Um repositório que não traz esse arquivo não dispara o `tdd_runner`.

### Ancorado no diretório da sessão

O `tdd_runner` só roda a suíte se o arquivo editado estiver **dentro do
diretório de trabalho da sessão** (o `cwd` enviado no payload do hook).
Editar um arquivo de um projeto vizinho (um diretório irmão que também traga
o seu próprio `.claude/tdd-guard.json`) não dispara o comando de teste da
sua sessão atual. O `tdd_guard` aplica a mesma guarda de contenção: arquivo
fora da raiz do projeto não é avaliado.

## Comportamento dos hooks: silent-fail

Os hooks são **silent-fail**: qualquer erro interno é capturado e o turno
segue normalmente. Eles nunca interrompem o seu trabalho por falha própria. Há
quatro exceções intencionais. A primeira é o `tdd_guard`, que é o **gate de TDD**
e pode recusar a escrita de código de produção quando não há um teste vermelho
registrado. Esse gate também é opt-in (só atua com `.claude/tdd-guard.json`) e
tem válvulas de escape descritas abaixo. A segunda são os três hooks da
`eficacia`: enquanto um projeto dorme pelo autopilot
(`/autopilot --sleep`), eles negam a pergunta e o pedido de permissão e
bloqueiam uma vez o fim do turno, nas sessões que trabalham nesse
projeto. Fora disso, ou se a leitura da bandeira falhar, saem em
silêncio. A terceira é o mínimo de agentes da `eficacia`: numa sessão em que
o líder digitou `/bigtech:eficacia --agents N`, o fim do turno abaixo do
mínimo é bloqueado uma vez por prompt do líder, e de novo a cada vez que a
contagem chega ao mínimo e cai. A quarta é a entrega do `watchcode`: numa sessão
em que ele está ligado, um achado ainda não entregue, ou o aviso de vigia
parada, bloqueia o fim do turno para a sessão o ver; a tentativa seguinte de
parar passa.

Em particular:

- `tdd_runner.py` retorna sempre código 0; mesmo que a suíte falhe, demore
  ou o comando não exista, o fluxo do Claude Code não é interrompido.
- Se o runner não conseguir executar (comando ausente, timeout, binário não
  executável), o guard faz **fail-open**: avisa, mas permite a edição.

## Rede fora dos hooks

Fora dos hooks, estes são os únicos caminhos de rede do plugin, e cada um
depende de um recurso que você liga ou de um comando que você roda:

- **`manter_ligado`:** com 20% e com 5% de bateria, envia um aviso curto de
  bateria a um celular já pareado com o computador pelo KDE Connect, se houver
  um. Sem celular pareado, mostra uma notificação local (`notify-send`).
- **`manter_ligado` com `MEMO_HEADLESS=1`:** com 5% de bateria, abre também
  uma sessão do Claude Code sem interface (`claude -p`) para cada sessão
  registrada. Essa sessão fala com a Anthropic como qualquer outra sessão do
  Claude Code. Ela pede a skill `/memo_persistente`, que não vem no plugin e
  só funciona se existir na sua configuração; a saída e o erro dessa chamada
  são descartados.
- **`eficacia`:** o vigia do timer manda cada desvio novo como aviso curto a
  um celular já pareado pelo KDE Connect, se houver um, ou como notificação
  local (`notify-send`). O aviso leva o nome da sessão e, quando cabe, o número
  do processo e os minutos de espera. Enquanto o projeto de pelo menos uma
  sessão viva dorme pelo autopilot, ele não manda nada e grava os desvios
  novos, de qualquer sessão, na fila local, sem raiz de projeto. Uma falha na
  leitura da bandeira conta como acordado, e uma gravação recusada pela fila
  também manda o aviso ao celular. Com `"vigia_so_log": true` no
  `eficacia.json`, nenhum aviso sai: todos vão só para o `avisos.log`, na pasta
  de estado da skill.
- **`tab_pendencias`, comando `--audit`:** até a versão 2.3.13, consultava o
  remoto git do projeto com `git ls-remote` para conferir afirmações como "não
  pushado" ou "na branch X". Desde a 2.3.14, não consulta mais: o endereço do
  remoto fica na configuração do repositório, que o plugin não lê, e essas
  afirmações saem como "não verificável".
- **Dependências do `bigtech-completo`:** são plugins de terceiros, com
  comportamento próprio. Por exemplo, o `playwright` baixa o pacote
  `@playwright/mcp` da internet toda vez que o servidor dele inicia.

Agents e skills também podem pedir ao Claude Code que use as ferramentas dele
durante a sessão, como a busca na web. Essas ferramentas fazem parte do Claude
Code e seguem as políticas da Anthropic.

## Estado gravado pelas skills

As skills não são hooks: gravam só quando rodam. O que os hooks da `eficacia` e
do `watchcode` gravam está em "Estado gravado pelos hooks", acima.

- **`bigtech`:** depois que o porte é classificado, o marcador
  `.bigtech-porte` na raiz do projeto.
- **`tab_pendencias`:** o `TODO.md` do projeto; o `TESTES.md` e o
  `AUDITORIAS.md` do projeto, só com o `--add_tests_audit` e quando faltam; e,
  quando precisa, uma pasta `inbox/` ao lado do `TODO.md` e, dentro da pasta
  `.git` do repositório, um
  journal de intake e uma trava de escrita (fora de repositório git, a trava
  fica ao lado do `TODO.md`).
- **`eficacia`, modo `--sessao`:** o prazo do monitor, a parada que você ordenou (se
  houver) e o último trabalho anunciado como concluído, em
  `$HOME/.config/olhe_agentes/<pasta do projeto>/`.
- **`watchcode`, `manter_ligado` e `eficacia`:** na seção seguinte.

## Skills com processos ou serviços locais

Estes skills dependem do systemd; os hooks do `watchcode` e da `eficacia` estão
descritos acima. O `watchcode` e o
`manter_ligado` só rodam no Linux com systemd, quando você os invoca, e sobem
apenas unidades transitórias. A `eficacia` precisa do systemd só para o
timer, e é a exceção: o `vigia.sh instalar`, que a skill só roda com o seu
sim, instala um timer permanente do `systemd --user`.

### `watchcode`

- Vigia o diário do sistema (`journalctl -f -o json`) e os coredumps, em busca
  de falhas de GPU, falta de espaço, processos mortos pelo kernel e
  `systemd-oomd`.
- O daemon sobe como **unidade transitória** do `systemd --user`
  (`systemd-run --user --collect`). Não há arquivo de unidade instalado nem
  `enable`.
- O daemon classifica e colore cada achado, sem modelo, e o hook de entrega o
  leva à sessão no próximo evento de pedido ou no fim do turno. Nenhum timer
  acorda o modelo.
- Quando o sistema mata um processo por falta de memória, ou um erro de GPU traz
  o nome do programa, o daemon procura um arquivo com esse nome na pasta do
  projeto, por até 3 segundos, para saber se o processo é dele. Ele só compara
  nomes de arquivo, sem ler o conteúdo.
- Estado em `${XDG_RUNTIME_DIR:-$HOME/.cache}/watchcode`, pasta com permissão
  `0700`; baseline local em `$HOME/.config/bigtech/watchcode_baseline.txt`.
  Por sessão com a vigia ligada, `sessions/<id da sessão>` guarda a pasta do
  projeto, a pasta acima dela, a hora em que a vigia começou e o processo do
  Claude Code, e `entrega/<id da sessão>.achados` guarda os achados: tipo, hora,
  classe, cor, sinal ou código e, conforme o tipo, o caminho ou o nome do
  programa. O `findings.jsonl`, um só para a máquina, guarda os achados de todas
  as sessões, com o caminho dos programas, e linhas do kernel sobre GPU e disco,
  até 300 caracteres cada. Trate a pasta como privada.
- **Quando sai.** O `--off` apaga só o registro. O fim da sessão, o `/clear` e a
  troca pelo `/resume` apagam o registro, os achados, inclusive os não
  entregues, a marca e o recibo daquela sessão, também depois de um `--off`.
- **Se a sessão cai sem esse evento.** A marca e o recibo saem no próximo `--on`
  de qualquer sessão. O registro e os achados de uma vigia ainda ligada saem no
  próximo `--on`, `--off`, `--status` ou `unpin`, ou no fim de outra sessão com
  vigia. Os achados de uma vigia já desligada com `--off` só saem se a mesma
  sessão voltar e terminar, ou rodar o `--on` de novo.
- **Com o `pin`.** O arquivo `pinned` guarda a pasta do projeto de onde você
  fixou o daemon, a pasta acima dela e a hora; o `unpin` o apaga. O que o daemon
  acha sem nenhuma sessão para receber vai para `entrega/pin.lacuna`, com o
  caminho ou o nome dos programas, e entra na primeira sessão que rodar o
  `--on`, seja de que projeto for. Depois disso o arquivo passa a se chamar
  `pin.lacuna.lida` e fica até o próximo o substituir.
- **O que fica.** O plugin não poda o `findings.jsonl`, o `pin.lacuna.lida` nem
  os arquivos de controle do daemon. Eles ficam até a pasta ser limpa: em `XDG_RUNTIME_DIR`, em
  geral quando você sai da conta ou reinicia a máquina; em `~/.cache`, sem
  prazo. Com a vigia desligada, você pode apagar a pasta à mão.
- Para parar: o `--off` tira a sessão da vigia e encerra a unidade se nenhuma
  outra sessão a usa e ela não está fixada com `pin`. O fim da sessão faz o
  mesmo.
- **Limites conhecidos**, em que uma sessão fica sem vigia e sem aviso:
  - Versões misturadas: um comando do `watchcode` da 2.8.1, rodado em outra
    sessão, ainda pode tirar da vigia uma sessão parada da 2.9.0. Depois de
    atualizar, rode `/reload-plugins` em toda sessão aberta, ou reinicie-a.
  - A mesma sessão aberta em dois processos do Claude Code: quando termina o
    processo que rodou o `--on`, a vigia acaba também para o outro. Rode o
    `--on` de novo no que ficou.

### `manter_ligado`

- Mantém a máquina acordada com a tampa fechada, por meio de
  `systemd-inhibit` na unidade transitória, e salva o estado das sessões
  quando a bateria chega a 5%.
- Enquanto está ativo, a suspensão automática fica bloqueada. Use `--off` para
  devolver o comportamento normal de energia.
- Estado em `${XDG_RUNTIME_DIR:-$HOME/.cache}/manter_ligado`.
- Com 5% de bateria, copia os transcripts das sessões registradas, isto é, as
  conversas inteiras, para
  `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/manter_ligado_snapshots` e guarda só a
  cópia mais recente. O comando `--limpar` apaga essas cópias.
- Os avisos de bateria pelo KDE Connect e o `claude -p` opcional estão em
  "Rede fora dos hooks".

### `eficacia`

- **Timer permanente.** O `vigia.sh instalar` grava `bigtech-eficacia.service`
  e `bigtech-eficacia.timer` em `${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/`
  e os liga com `enable --now`. O timer sobrevive a reinício e roda o
  `vigia.sh check` a cada 5 minutos (ajustável com `--intervalo`), com
  `Nice=19`. O `vigia.sh remover` desliga e apaga as duas unidades.
- **O timer chama o script pelo caminho absoluto** dentro da pasta do plugin.
  Antes de desinstalar o plugin, rode `vigia.sh remover`; depois de atualizar o
  plugin, rode `vigia.sh instalar` de novo, para o timer apontar para a cópia
  nova.
- **Sem modelo e sem rede.** O vigia não usa modelo de IA, não abre conexão de
  rede (fora o aviso ao celular, em "Rede fora dos hooks") e não lê o diário
  do sistema nem coredumps. Ele lê os `.json` de `$HOME/.claude/sessions/`, a
  hora da última mudança dos transcritos, a bandeira do autopilot da pasta de
  cada sessão viva, pelo mesmo leitor dos hooks, e, no `vigia.sh status`, a
  contagem de tokens dos transcritos das últimas 24 horas.
- **Estado** em `${XDG_STATE_HOME:-$HOME/.local/state}/bigtech-eficacia/`,
  pasta criada com permissão `0700`: `log.tsv`, `desvios.txt`,
  `parada/<nome>`, `fila.md`, `avisos.log` (só com `vigia_so_log`) e `arquivo/<data-hora>/`. As decisões de `vigia.sh registrar` não ficam aqui: vão para o log de decisões do próprio projeto (o arquivo de decisões que já existir em `docs/` ou na raiz; sem ele, `docs/decisoes_autopilot.md`; dois candidatos são recusados). O `decisoes_clevel.md` antigo não é mais gravado por nenhum código do plugin; o `vigia.sh` só o lê se ele existir.
  A skill nunca poda o `log.tsv`, o `avisos.log` nem o `arquivo/`: apague-os à
  mão quando não os quiser mais.
- **Journal.** A passada do timer não imprime a fila, as decisões nem os
  desvios. No journal do seu usuário
  (`journalctl --user -u bigtech-eficacia.service`), o vigia só deixa
  mensagens curtas de erro, como a de falha na leitura da bandeira, com a
  retenção que a configuração do journal do sistema definir.
- **O sono é do projeto; a fila é da máquina.** O sono vem da bandeira do
  autopilot do projeto, um arquivo numa pasta privada do seu usuário
  (`${CLAUDE_CONFIG_DIR:-$HOME/.claude}/autonomo/`, pasta `0700`, arquivo
  `0600`) que, no plugin, só o hook de prompt grava, quando você digita uma
  ordem `/autopilot`. O arquivo fica na sua máquina, e o plugin não o envia a
  lugar nenhum. Os três hooks só o leem, pelo `skills/autopilot/bin/estado.py`,
  e agem só nas sessões que trabalham naquele projeto: num repositório git e
  nos worktrees ligados a ele ou, fora do git, na pasta onde você digitou a
  ordem e nas subpastas dela fora de qualquer repositório. A janela de sono
  dura 10 horas; depois, a bandeira vale como nível on, os hooks voltam ao
  silêncio e a fila espera o `/autopilot --wake`.
- **Sanitizador único.** Todo texto que vem de fora (a pergunta, as opções, o
  comando, o nome da sessão, o texto do `vigia.sh registrar`) passa pelo
  `bin/limpa_texto.py` antes de ser gravado ou mostrado. Ele descarta todo
  caractere Unicode de categoria de controle ou de formato (Cc, Cf, Co e Cn),
  menos a tabulação e a quebra de linha. Assim, escape de terminal (ESC, BEL e
  o CSI de 8 bits U+009B) e override bidi (U+202E) não chegam à fila, às
  decisões, aos desvios nem à saída do `vigia.sh entregar`. O nome e a pasta da
  sessão têm os espaços normalizados, para tabulação e quebra de linha não
  deslocarem colunas nem injetarem linha, e todo campo numérico é validado
  antes da aritmética do bash.
- **`git` endurecido.** Para contar as entregas, o `vigia.sh status` roda
  `git log` só para leitura, sem fsmonitor, hooks, programa de assinatura nem
  verificação de assinatura (`core.fsmonitor=`, `core.hooksPath=/dev/null`,
  `gpg.program=true`, `--no-show-signature`), e só em `.git` do seu próprio
  usuário, para que um repositório de terceiro não execute código pelo `git`.

## `github-gossips`: saiu do plugin

O `github-gossips` saiu do plugin na versão 2.0.0 e continua disponível fora dele. Nenhum servidor, hook ou túnel dele vem com o plugin, então esta versão não tem essa superfície.

## Dependências do bundle

O bundle `bigtech-completo` declara como dependências:

- `bigtech` (este plugin);
- `playwright@claude-plugins-official`;
- `superpowers@claude-plugins-official`;
- `frontend-design@claude-plugins-official`.

Esses são plugins de terceiros, com hooks, permissões e políticas próprios.
Este plugin não os controla nem audita. O `bigtech_session_init.py` apenas
avisa, no início da sessão, quais dependências recomendadas não estão
habilitadas. O plugin também chama ferramentas do sistema: `python3` (hooks),
`git` (pendências, `vigia.sh status` e o leitor da bandeira do autopilot, que
os hooks e o vigia da `eficacia` consultam e que roda `git rev-parse` na pasta
da sessão), `systemd` e `journalctl` (`watchcode` e `manter_ligado`), `bash` (hooks da `eficacia` e do `watchcode`), `systemctl` (timer da `eficacia`),
`kdeconnect-cli` e `notify-send` (avisos do `manter_ligado` e da `eficacia`) e
`claude` (`manter_ligado` com `MEMO_HEADLESS=1`).

## Como desativar

Você tem três níveis de controle para o TDD, do mais amplo ao mais específico:

1. **Desligar o TDD no projeto inteiro.** Remova ou renomeie o arquivo
   `.claude/tdd-guard.json`. Sem ele, os hooks de TDD ficam inertes. Como
   alternativa sem apagar o arquivo, defina `"enabled": false` dentro dele.

2. **Desligar o TDD na sessão atual.** Exporte a variável de ambiente:

   ```bash
   export TDD_GUARD=off
   ```

   Guard e runner ficam inertes até o fim da sessão do terminal.

3. **Permitir refatoração com a suíte verde.** Exporte:

   ```bash
   export TDD_PHASE=refactor
   ```

   O guard passa a permitir a edição de produção mesmo quando todos os testes
   estão verdes (`has_red=false`), útil para reorganizar código sem adicionar
   funcionalidade nova.

Para os skills de processo local, use o comando `--off` de cada um. 

Para a `eficacia`: o `/autopilot --wake` ou o `/autopilot --off`, digitados
por você, tiram o projeto do sono, e os três hooks deixam de agir pelo sono;
sem nenhum dos dois, o sono acaba sozinho depois de 10 horas; o
`/bigtech:eficacia --agents 0`, digitado por você, desliga o mínimo de agentes
da sessão, e uma sessão nova começa sem mínimo; e o `vigia.sh remover` desliga
e apaga o timer.

Para desinstalar o plugin por completo, rode antes o `vigia.sh remover`, se
instalou o timer da `eficacia`, porque a desinstalação não o desliga. Depois,
use o gerenciador de plugins do Claude Code (`/plugin`), o que remove o
registro de todos os hooks. A desinstalação não apaga o estado local listado
acima; remova esses diretórios à mão se quiser um estado limpo.

## Boas práticas ao abrir código de terceiros

- Antes de editar arquivos numa sessão sobre um repositório que você não
  auditou, inspecione `.claude/tdd-guard.json` (se existir) e confira o
  `test_command`/`fast_command`.
- Se não quiser que qualquer comando de teste rode automaticamente, exporte
  `TDD_GUARD=off` antes de começar a sessão.
- Mantenha o hábito que você já tem com `make test`/`npm test`: rodar a suíte
  de um projeto é executar código que veio com ele.

## Reportar uma vulnerabilidade

Encontrou um problema de segurança no plugin? Abra uma issue no repositório
público (`petrinhu/bigtech_plugin` no GitHub). Para falhas sensíveis,
descreva o impacto e o passo a passo de reprodução sem expor dados de
terceiros. Correções de segurança são tratadas com prioridade.
