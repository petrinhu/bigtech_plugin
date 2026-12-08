## [2.3.15] - 2026-12-07

Patch: three fixes to `--drain` in `/bigtech:tab_pendencias`, the option that handles the INBOX section of `TODO.md`, the list of findings that are not in the table yet. A drain whose judgments mixed `integrate` or `split` with `keep` in the same file always failed; now it goes through. The `[triage ...]` block is now also recognized at the start of a line, and a line without an ID that is kept with `keep` no longer loses the text before its first `:`. The drain report gains a `judgment_keys:` line with the full keys in JSON. `todo_audit.py --todo` on a repository that cannot be verified safely now ends with the same short line and exit code 1 as without `--todo`, instead of a Python traceback. Update the plugin. No hook events, slash commands or triggers change.

Patch: três correções no `--drain` do `/bigtech:tab_pendencias`, a opção que trata a seção INBOX do `TODO.md`, a lista de descobertas que ainda não entraram na tabela. Um drain com julgamentos `integrate` ou `split` e `keep` no mesmo arquivo falhava sempre; agora passa. O bloco `[triage ...]` passa a ser reconhecido também no começo da linha, e uma linha sem ID mantida com `keep` não perde mais o texto antes do primeiro `:`. O relatório do drain ganha a linha `judgment_keys:`, com as chaves completas em JSON. O `todo_audit.py --todo` num repositório que não pode ser verificado com segurança agora termina com a mesma linha curta e o mesmo código 1 do caso sem `--todo`, em vez de um traceback do Python. Atualize o plugin. Nenhum evento de hook, comando de barra ou gatilho muda.

### Fixed

- **tab_pendencias: `--drain` com `integrate` e `keep` no mesmo arquivo.** Com `--drain --apply`, você passa num arquivo JSON (`--judgments-json`) uma decisão, chamada julgamento, para cada linha da INBOX que ainda não tem uma: `integrate` ou `split` transformam a linha em uma ou mais tarefas da tabela, e `keep` a deixa na INBOX, marcada com um bloco `[triage ...]`. Quando o mesmo arquivo tinha `integrate` ou `split` e também `keep`, o drain falhava sempre com `classifiable_inbox_present`: ao gravar cada tarefa nova, uma conferência via as linhas `keep` ainda sem decisão gravada e recusava. Agora essa conferência ignora só as linhas que o próprio drain julga na mesma chamada. Se uma gravação falhar no meio, o resultado continua parcial, como antes: o que já foi gravado fica gravado, e as linhas que faltaram continuam na INBOX sem decisão, sem perder nenhuma. Para tentar de novo, corrija o julgamento, faça commit do `TODO.md` e rode outra vez, porque o `--apply` recusa um `TODO.md` com mudança ainda não commitada (TAB-DR1).
- **tab_pendencias: `[triage ...]` no começo da linha e linha sem ID sem perda de texto.** A leitura das linhas da INBOX tomava como ID da linha o trecho antes do primeiro `:`, mesmo quando era texto comum, e só procurava o bloco `[triage ...]` depois desse `:`. Por isso, uma linha que começava pelo bloco e tinha um `:` mais adiante era lida como se não tivesse triagem, e uma linha sem ID com `:` no meio do texto, ao ser mantida com `keep`, perdia o trecho antes do `:`. Agora o bloco vale também no começo da linha, e o trecho antes do primeiro `:` só conta como ID quando é uma palavra sem espaço e sem sinais como crase, colchete ou barra, como `LEG-9` em `LEG-9: texto`. Efeito para quem escreve os julgamentos: numa linha sem ID que tem `:` no texto, a chave do julgamento, que é o nome que aponta a linha no arquivo JSON, passa a ser o texto inteiro da linha, e não mais o trecho antes do `:`. Copie a chave da linha `judgment_keys:` do relatório (próximo item) (TAB-DR2).
- **tab_pendencias: chaves completas em JSON no relatório do `--drain`.** O relatório mostra cada linha sem decisão com a chave dela e a descrição cortada em 60 caracteres. Agora ele traz também a linha `judgment_keys: [...]`, com todas as chaves completas numa lista em JSON, um formato que um script lê direto. A opção `--json` continua com o mesmo sentido: ler os julgamentos da entrada padrão (stdin). Não há opção nova (TAB-DR3).
- **tab_pendencias: `todo_audit.py --todo` num repositório não verificável sai sem traceback.** Num repositório que existe, mas que o plugin não consegue verificar com segurança (veja a 2.3.14), o `todo_audit.py` chamado com `--todo` terminava com um traceback do Python. Agora ele mostra a mesma linha curta do caso sem `--todo`, `Repositorio git nao pode ser verificado com seguranca: <motivo>.`, e sai com o mesmo código 1 (SEC-ES1-RES).

## [2.3.14] - 2026-12-03

Patch: security fix against a hostile repository, that is, a project folder whose `.git` came from someone else, such as a zip, a tar or a copied folder (a plain `git clone` does not bring the inside of `.git`). From 2.0.0 to 2.3.13, links planted in such a `.git` made the `tab_pendencias` tools write outside the repository: the write lock emptied a file chosen by whoever prepared the folder, the intake journal wrote its files into a folder chosen the same way, and the freshness log added a line to a chosen file. The tools, including the reminder that runs at the start of each session, also ran git inside the repository, where the repository's own git config and hooks can make git run a program. Now the `tab_pendencias` tools read and write files only through one module that never follows a link and decides on the file it has already opened, and git runs in a temporary shadow folder made by the plugin, without the repository's config and hooks. A repository the plugin cannot read safely is reported as unverifiable: the tools stop with the reason and change nothing, and the dash check before a commit blocks the commit. The `--audit` check against the remote no longer runs. On Windows, where the module cannot check who owns a folder, the plugin only uses state folders inside the user profile. The TDD guard keeps its own small helper and stays out of this round. Upgrade note: Python 3.11 or later is now required in practice. Update the plugin; if you copied the freshness hook into a project, copy its files again, now five: `todo_freshness.py`, `todo_lib.py`, `git_cru.py`, `es_confinada.py` and `es_confinada_win.py`. No hook events, slash commands or triggers change.

Patch: correção de segurança contra repositório hostil, ou seja, uma pasta de projeto cujo `.git` veio de outra pessoa, como um zip, um tar ou uma pasta copiada (um `git clone` comum não traz o conteúdo de dentro do `.git`). Da 2.0.0 até a 2.3.13, links plantados num `.git` assim faziam as ferramentas do `tab_pendencias` gravar fora do repositório: a trava de escrita esvaziava um arquivo escolhido por quem preparou a pasta, o journal da entrada de tarefas gravava os arquivos dele numa pasta escolhida do mesmo jeito, e o log de frescor acrescentava uma linha a um arquivo escolhido. As ferramentas, inclusive o aviso que roda no começo de cada sessão, também rodavam o git dentro do repositório, onde a config e os hooks do próprio repositório podem fazer o git rodar um programa. Agora as ferramentas do `tab_pendencias` só leem e gravam arquivos por um único módulo, que nunca segue link e decide pelo arquivo já aberto, e o git roda numa pasta-sombra temporária criada pelo plugin, sem a config e os hooks do repositório. Um repositório que o plugin não lê com segurança passa a ser dito não verificável: as ferramentas param com o motivo e não mudam nada, e a checagem do travessão antes do commit barra o commit. A conferência do `--audit` com o remoto deixa de rodar. No Windows, onde o módulo não consegue conferir o dono de uma pasta, o plugin só usa pastas de estado dentro do perfil do usuário. A guarda de TDD fica com um ajudante próprio e fora desta rodada. Nota de atualização: o Python 3.11 ou mais novo passa a ser exigido na prática. Atualize o plugin; se você copiou o hook de frescor para um projeto, copie os arquivos dele de novo, agora cinco: `todo_freshness.py`, `todo_lib.py`, `git_cru.py`, `es_confinada.py` e `es_confinada_win.py`. Nenhum evento de hook, comando de barra ou gatilho muda.

### Changed

- **tab_pendencias: repositório que o plugin não lê com segurança passa a ser não verificável.** Antes de ler qualquer coisa do repositório, o plugin agora confere a pasta `.git` e recusa o que não consegue ler com segurança, em vez de seguir em frente. Viram não verificáveis: referências no formato reftable ou uma extensão do git que o plugin não conhece; objetos guardados fora do repositório (`objects/info/alternates` ou `http-alternates`, de um clone com `--shared` ou `--reference`); dentro de `objects/`, um link, um arquivo especial ou, no Linux e no macOS, um hard link de outro usuário, e no Windows qualquer hard link; um `objects/` que não seja pasta de verdade; um `info/grafts` (história reescrita) ou um arquivo `shallow` malformado; um índice ou `sharedindex` que seja link, FIFO ou hard link, de outro usuário ou grande demais, e um split index com defeito; split index junto com `index.skipHash`; um `GIT_INDEX_FILE` com nome diferente de `index`, `index.lock` ou `next-index-<número>.lock` na raiz do gitdir; um `.git` que seja link ou FIFO, ou um arquivo `.git` inválido; um gitdir fora da pasta do projeto sem o vínculo de volta de um worktree ligado (`git worktree add`) nem o `core.worktree` de um submódulo; e, no Linux e no macOS, um gitdir ou uma pasta comum do git de outro usuário, a mesma regra do `safe.directory` do git. Um submódulo comum e um worktree ligado continuam funcionando. Num repositório assim, o `todo_sync`, o `todo_health`, o `--audit` e o `--fix` param com `Repositorio git nao pode ser verificado com seguranca: <motivo>.`, saem com código 1 e não gravam nada; o `todo_sync` também não avança a ref de sincronização. A frase `Nao e um repositorio git.` fica só para pastas sem `.git`. No `--audit`, um caso que só aparece na hora de rodar o git, como o `info/grafts`, vira um achado `CHK-21 nao verificavel` e o resto da auditoria segue. O aviso de frescor depois do commit e os sinais do aviso de sessão não aparecem nesse repositório. A checagem do travessão antes do commit, quando instalada, barra o commit com `no_mdash_staged: FAILED. repositorio nao verificavel (<motivo>).`, em vez de deixá-lo passar sem conferir. O split index com `index.skipHash` tem mensagem própria, porque nesse caso o próprio git deixa de ler o índice: ``split index com index.skipHash: o git nao le este indice; desligue um dos dois (`git config index.skipHash false` ou `git update-index --no-split-index`) e refaca o indice (`git read-tree HEAD` e `git add`).`` O que fazer: se a pasta veio de outra pessoa, faça um `git clone` novo da fonte original e trabalhe nele. Nos casos comuns: reftable, `git refs migrate --ref-format=files`; alternates, `git repack -a -d` e depois apague `.git/objects/info/alternates` (e `http-alternates`, se existir), ou clone de novo com `--dissociate`; hard link em `objects/`, `git repack -a -d` ou um clone novo com `--no-local`; `info/grafts`, `git replace --convert-graft-file`; `GIT_INDEX_FILE`, desfaça a variável (SEC-CF1, SEC-ES1).
- **Python 3.11 ou mais novo passa a ser exigido na prática.** O piso de Python 3.11 já estava no README das ferramentas do `tab_pendencias`. Agora o módulo único de E/S usa um recurso que só existe a partir do 3.11 (`typing.Self`), e com um Python mais antigo as ferramentas não carregam. Medido com o Python 3.9: a checagem do travessão antes do commit, quando instalada, falha e barra todo commit; o aviso de pendências da skill falha com erro; o hook de frescor mostra um erro depois de cada commit; e o hook de lembrete do plugin fica inativo com o aviso `tab_pendencias: modulo de E/S ausente; hook inativo.`, que fala em módulo ausente quando a causa é a versão do Python. O 3.10 também não tem `typing.Self` e para no mesmo ponto. Confira com `python3 --version`. O `python3` padrão de algumas distribuições ainda é mais antigo, como o do Ubuntu 22.04 (3.10) e o do Debian 11 (3.9): nelas, instale um Python 3.11 ou mais novo e deixe-o no PATH como `python3`. Só para mantenedores: sai o teste que importava as ferramentas no 3.9 e no 3.10, abaixo do piso; a CI segue no 3.11 e no 3.12.
- **Requisito de Python 3.11:** resumo e passo a passo de instalação no [README, seção Python 3.11 ou mais novo](README.md#python-311-ou-mais-novo) (em inglês: [Python 3.11 or newer](README.md#python-311-or-newer)).
- **tab_pendencias: a receita do hook de frescor por projeto copia cinco arquivos.** A receita "Per project" do `skills/tab_pendencias/tools/README.md`, que copia o hook de frescor para a pasta `.githooks/` do projeto, agora copia `todo_freshness.py`, `todo_lib.py`, `git_cru.py`, `es_confinada.py` e `es_confinada_win.py`; na 2.3.13 eram só os dois primeiros. A linha nova é `cp tools/todo_freshness.py tools/todo_lib.py tools/git_cru.py tools/es_confinada.py tools/es_confinada_win.py .githooks/`. Se você usa essa receita, copie os cinco de novo depois de atualizar: uma cópia antiga continua rodando como na 2.3.13, sem as proteções desta versão, e uma cópia nova a que falte um dos cinco mostra um erro depois de cada commit.
- **tab_pendencias: a checagem do travessão barra o commit quando não acha o git.** Sem um git numa entrada absoluta do PATH (veja Security), a checagem antes do commit, quando instalada, barra o commit com `no_mdash_staged: FAILED. git nao encontrado por caminho absoluto no PATH (diretorio atual e repositorio nao contam). Commit bloqueado.`; na 2.3.13, sem git, ela deixava passar. Fora de um repositório git, ela continua deixando passar, com um aviso (SEC-ES1).
- **tab_pendencias: nota repetida num repositório não verificável.** Num repositório assim, o hook de lembrete do plugin (`hooks/tab_pendencias_reminder.py`) passa ao assistente, a cada mensagem da sessão, a nota `tab_pendencias: repositorio nao verificavel (<motivo>); sinais deste repo suspensos nesta sessao.`, em vez de ficar em silêncio; o aviso de pendências da skill não emite sinal ali. `BIGTECH_TAB_REMINDER=off` desliga a nota junto com o resto desse hook (SEC-ES1).
- **tab_pendencias: tetos de pastas e de entradas.** A varredura do módulo único para em 10 mil pastas, 1 milhão de entradas, 50 mil arquivos procurados ou 32 níveis de pasta, e a listagem de uma pasta, como a `inbox/` ou o journal, para em 10 mil entradas; a de `objects/` aceita até 1 milhão de entradas e 3 níveis. Passar de um teto vira a recusa `muitos` (`Pasta com entradas demais para varrer com seguranca.`). No `--audit` de um projeto sem git, isso sai como o achado COSMÉTICO `CHK-21 nao verificavel (muitos)`, e o resto da auditoria segue; em `objects/`, o repositório fica não verificável (`objects/ (muitos)`), e `git repack -a -d` resolve (SEC-ES1).
- **tab_pendencias: o `--audit` não varre mais o disco num repositório não verificável.** Na 2.3.13, quando o git não listava os arquivos, o `CHK-21` caía numa varredura do disco. Agora ele nunca varre o disco de um repositório que existe e não se verifica: ou o `--audit` para antes, com código 1, ou sai o achado COSMÉTICO `CHK-21 nao verificavel: repositorio recusado (<motivo>); a varredura do checklist nao rodou.`, e o resto da auditoria segue. A varredura do disco fica só para pastas sem `.git` (SEC-ES1).

### Fixed

- **tab_pendencias: recusa do git vira aviso e saída diferente de zero.** Quando o repositório existe e não pode ser verificado com segurança, o `todo_sync` para com a mensagem "Repositório git não pode ser verificado com segurança: <motivo>.", sai com código 1 e não grava nada nem avança a ref de sincronização. Antes, a recusa virava lista vazia e o sync avançava "nada" em silêncio. O `todo_health` usa a mesma mensagem; a frase "Não é um repositório git." fica só para pastas sem `.git`.
- **tab_pendencias: últimas corridas de gravação fechadas.** O `todo_sync --apply` lê, calcula e grava sob a trava de escrita do `TODO.md`, e grava por arquivo temporário único, com releitura e troca atômica; recusa um `TODO.md` que seja symlink e só grava a ref de sincronização dentro do próprio repositório. A publicação de registros da caixa de entrada (`concurrent_inbox`) não tem mais a janela entre checar e publicar: dois registros no mesmo segundo ficam os dois, cada um com seu nome. O aviso do lembrete grava o registro de emissão com erro visível no stderr, em vez de engolir o erro. No Windows, as trocas de arquivo do `tab_pendencias` tentam de novo, até 5 vezes, só quando o Windows nega a troca porque o arquivo está aberto ou o acesso foi negado; essa repetição agora fica no módulo único de E/S, e a da guarda de TDD fica num ajudante próprio (veja Security) (RACE-WR1).

### Security

- **tab_pendencias: a trava, o journal e o log de frescor não gravam mais fora do repositório por link.** É o conserto de três falhas graves presentes da 2.0.0 até a 2.3.13, todas com um link simbólico (um arquivo que só aponta para outro) plantado dentro da pasta `.git` de um repositório que você recebe pronto, como um zip, um tar ou uma pasta copiada. Um `git clone` comum não traz o conteúdo de dentro do `.git` e por isso não carrega esses links. (1) **Trava de escrita:** a trava do `TODO.md` (`tab-pendencias/todo.write.lock` na pasta comum do git, ou `.TODO.md.lock` ao lado do `TODO.md` numa pasta sem git) era aberta seguindo link e, no Linux e no macOS, esvaziada depois de travada. Um comando que grava na tabela com a trava, como a entrada de uma tarefa (`--add`) ou a aplicação de uma correção do `--fix`, apagava o conteúdo de um arquivo qualquer que você possa gravar, escolhido por quem preparou a pasta, e deixava nele só o número do processo e a hora. (2) **Journal da entrada de tarefas:** com a pasta `tab-pendencias` trocada por um link, a entrada de uma tarefa criava a pasta `intake-journal` e gravava os arquivos do journal na pasta para onde o link apontava, porque a conferência olhava só o último nome do caminho. (3) **Log de frescor:** a cada commit num repositório com tabela no `TODO.md`, o hook de frescor acrescentava uma linha (data e contagens) ao arquivo para onde apontava um link posto no lugar do `todo-freshness.log`. Quem preparou a pasta escolhia onde o plugin gravava, não o que gravava. Agora as três gravações passam pelo módulo único de E/S (próximo item): a trava não segue link nem é esvaziada, o journal só grava na pasta dele dentro do próprio repositório e o log não segue link. Diante de um link desses, a ferramenta recusa com `tab_pendencias: RECUSADO <raiz>:<caminho> (link). Nada foi lido nem gravado nesse caminho.`, seguida do que fazer, e o arquivo para onde o link aponta fica intacto. O que fazer: apague o link. Se você já abriu com o plugin uma pasta de projeto que veio de outra pessoa, confira se algum destes é link: `.git/tab-pendencias`, `.git/tab-pendencias/todo.write.lock`, `.git/todo-freshness.log` ou `.TODO.md.lock` (SEC-ES1).
- **tab_pendencias: um único módulo de E/S, que não segue link.** As ferramentas do `tab_pendencias` e o hook de lembrete do plugin passam a ler, gravar e listar arquivos só pelo `es_confinada.py`, com o `es_confinada_win.py` no Windows. Cada operação parte de uma pasta-raiz conhecida, como a pasta do projeto, a pasta do git ou uma pasta de estado sua, e de um caminho que precisa estar no registro fixo do módulo; qualquer outro caminho é recusado. No Linux e no macOS, o módulo abre o caminho pasta a pasta, sem seguir link em nenhuma delas, e decide pelo arquivo já aberto, não por uma conferência anterior; assim, trocar um nome por um link entre a conferência e o uso não desvia mais a leitura nem a gravação. Ele recusa link, FIFO (um arquivo especial que fica parado à espera de que outro programa o leia), dispositivo e pasta onde espera arquivo; recusa hard link (o mesmo arquivo com mais de um nome) na leitura e na gravação no lugar, como a trava e o log, enquanto a troca atômica grava um arquivo novo e deixa o outro nome intacto; e recusa arquivo acima de um teto de tamanho. Uma pasta de estado com escrita para o grupo ou para outros usuários é recusada (`chmod 700` resolve). Isso vale para o `TODO.md`, o `.tab_pendencias.ini`, a `inbox/`, o journal, a ref de sincronização do `todo_sync`, o log de frescor, o `.no_mdash.json`, o `.tab-staleness.json` e os `.md` que a auditoria varre. O que você pode notar: um `TODO.md` que seja link, FIFO ou hard link é recusado com `tab_pendencias: RECUSADO ...`, e o aviso de sessão diz `tab_pendencias: TODO.md recusado (link); sinais deste repo suspensos nesta sessao.`; um `.no_mdash.json` que seja link barra o commit; uma ref de sincronização que seja link ou FIFO faz o `todo_sync` sair com código 1, em vez de tratá-la como primeira execução; e o `--journal-dir` do diagnóstico `intake_journal.py` só aceita a pasta do journal do próprio repositório (`tab-pendencias/intake-journal` na pasta comum do git), porque o journal é de cada repositório. A `inbox/` e o `.tab_pendencias.ini` continuam funcionando numa pasta sem git. Limites declarados: os hooks de TDD (veja abaixo), a skill `eficacia` e o `scripts/validate_plugin.py` ficam fora desta rodada; o macOS usa o mesmo caminho do Linux, mas não roda na CI; um ponto de montagem dentro do repositório fica fora do modelo, porque criá-lo exige administrador; e o encadeamento dos hooks de git globais com os hooks do próprio repositório segue a regra do git: num repositório de terceiros, os hooks dele rodam quando você faz commit nele, com ou sem o plugin (SEC-ES1).
- **tab_pendencias: o git não lê mais a config nem os hooks do repositório.** A config e os hooks do git guardados numa pasta `.git` podem mandar o git rodar outros programas, e o manual do git avisa que não é seguro rodar o git dentro de uma pasta `.git` vinda de fonte não confiável. Um `git clone` comum não traz a config nem os hooks, mas um zip ou uma pasta copiada de outra pessoa trazem a pasta `.git` inteira. As ferramentas do `tab_pendencias` rodavam o git dentro do repositório do projeto, inclusive o aviso de pendências, que roda sozinho no começo de cada sessão e a cada mensagem; o `hooks/tdd_init.py` também. Por isso, com o plugin instalado, bastava abrir o Claude Code numa pasta dessas para o git rodar um programa escolhido por quem a preparou. Agora cada consulta ao git acontece numa pasta-sombra: uma pasta temporária que o plugin cria pelo módulo único de E/S só para aquela consulta, com uma config mínima escrita por ele, e apaga logo depois. Dali o git lê só os dados do projeto, como a história e os arquivos registrados, e nunca lê a config nem os hooks do repositório, nem a sua config global do git. O `hooks/tdd_init.py` também não roda mais o git dentro do repositório. O que você vê de diferente: a conferência do `--audit` com o remoto deixa de rodar em qualquer repositório, inclusive nos seus, porque o endereço do remoto fica na config do repositório. As tarefas descritas como "não pushado", "commit local" ou "está na branch X" passam a sair como achado COSMÉTICO "não verificável", mesmo quando a descrição ainda é verdade; só uma tarefa "não pushado" ou "commit local" que cita entre crases um arquivo já idêntico no branch principal local continua saindo como "possivelmente OBSOLETA". Um repositório que o plugin não lê com segurança vira não verificável (veja Changed). Detalhe técnico: cada chamada usa um `GIT_DIR` temporário (modo 700 em POSIX), lê os objetos por `GIT_OBJECT_DIRECTORY` e uma cópia validada do índice por `GIT_INDEX_FILE`, desliga a config global e a de sistema, aceita só `ls-files`, `ls-tree`, `cat-file`, `rev-parse` e `rev-list`, e lê HEAD e refs em Python, sem seguir link. O índice e, num split index, o `sharedindex.<hash>` são lidos pelo módulo único e copiados para a sombra com a estrutura e o hash conferidos, então um split index comum funciona como antes. Motivo na seção SECURITY do git(1), https://git-scm.com/docs/git#_security, e no CVE-2022-24765, em que o git podia rodar comandos definidos na `.git/config` de outro usuário (SEC-CF1).
- **tab_pendencias: o git é procurado só nas entradas absolutas do PATH.** No Windows, o sistema procura um programa na pasta do próprio programa e na pasta atual antes do PATH, então um `git.exe` deixado dentro do projeto rodaria no lugar do git de verdade. Agora, em qualquer sistema, as ferramentas do `tab_pendencias` só usam um git achado numa entrada absoluta do PATH; entradas relativas, a pasta atual e a pasta do repositório, com o que fica dentro delas, não contam. Sem um git assim, a checagem do travessão barra o commit (veja Changed), e as demais ferramentas seguem sem os dados que viriam do git (SEC-ES1).
- **tab_pendencias: objetos do git conferidos sem seguir link.** Um repositório clonado com `--shared` ou `--reference` guarda os objetos em outra pasta, e o plugin não lê objetos de fora do repositório: ele fica não verificável até o conserto (veja Changed). A pasta `objects/` é varrida pelo módulo único, pasta a pasta, a partir da pasta já aberta e sem seguir link; um link ou um arquivo especial ali deixa o repositório não verificável. O motivo dessa varredura são o CVE-2022-39253 (link simbólico em `objects/`) e o CVE-2024-32021, em que uma troca entre a checagem e o uso levava o git a criar, num clone local, hard link para um arquivo qualquer em `objects/`; o plugin não cria links. Risco aceito e declarado: no Linux e no macOS, um objeto com hard link, como os de um clone feito a partir de uma pasta do próprio computador, é aceito quando o arquivo é do seu usuário, porque o git confere o hash de cada objeto que lê; o hard link de outro usuário é recusado. No Windows, onde o dono não é conferido, todo hard link em `objects/` é recusado (veja o próximo item) (SEC-CF1, SEC-ES1).
- **tab_pendencias no Windows: critério compensatório para o dono.** No Windows, o módulo único abre cada pasta do caminho sem seguir ponto de reparse (link simbólico ou junction), exige um arquivo comum de disco e mantém abertas as pastas de cima, sem deixar outro processo apagá-las ou renomeá-las enquanto ele trabalha; nomes reservados do Windows, como `CON` e `NUL`, são recusados. O que o módulo não confere no Windows é o dono e a permissão de uma pasta: isso exigiria chamar a API do Windows por fora da biblioteca padrão do Python (ctypes), opção que ficou de fora. No lugar, vale um critério compensatório. (1) As pastas de estado e de licença e a pasta-sombra do git só são usadas dentro do seu perfil de usuário, comparado pasta a pasta e sem diferença entre maiúsculas e minúsculas; fora dele, por exemplo com `TEMP=C:\Temp`, a ferramenta recusa com uma linha `tab_pendencias: RECUSADO ... (modo)` que diz `Pasta de estado fora do perfil do usuario; no Windows o tab_pendencias so usa pastas dentro do perfil (ACL privada).` (2) As pastas que o módulo cria saem com modo 700, que aplica uma permissão restrita ao seu usuário no Python 3.11.10 ou mais novo da série 3.11, no 3.12.4 ou mais novo da série 3.12 e do 3.13 em diante (a correção do CVE-2024-4030 no Python); nas versões anteriores, a pasta herda a permissão do perfil. (3) O dono do gitdir e da pasta comum do git não é conferido no Windows, e isso fica declarado: o papel dessa conferência, que é não deixar o git rodar a config de outra pessoa, já é coberto pela pasta-sombra, porque o git nunca lê a config do repositório. Riscos que ficam: uma pasta dentro do perfil cuja permissão você ou um administrador alargou; uma variável `USERPROFILE` adulterada, o que já exige controlar o ambiente do processo; e, como todo hard link em `objects/` é recusado no Windows, um clone feito a partir de uma pasta do computador fica não verificável até um `git repack -a -d` ou um clone novo com `--no-local` (SEC-ES1).
- **Guarda de TDD: ajudante próprio e fora desta rodada.** A troca de arquivo com novas tentativas no Windows, que a guarda de TDD usa para gravar o resultado dos testes e as aprovações, fica num arquivo próprio, `hooks/tdd_estado_seguro.py`, ao lado do `hooks/tdd_common.py`, com o mesmo comportamento da 2.3.13: só no Windows, só quando o Windows nega a troca, até 5 tentativas com espera de 10 a 50 ms. O `skills/tab_pendencias/tools/diretorio_seguro.py`, que conferia a pasta da trava e do journal, sai do plugin, porque o módulo único faz esse papel. Os hooks de TDD ficam fora do módulo único nesta versão, porque o estado deles fica na sua pasta `~/.claude/state/tdd-guard/`, fora do repositório, com as defesas da 2.3.13 (pasta 700, arquivos 600, dono conferido e link recusado). A leitura do `.claude/tdd-guard.json` do repositório segue como na 2.3.13 e fica para uma versão futura (SEC-ES1).

### Tests

- **Guarda do módulo único de E/S e ataques por caminho.** Só para mantenedores: uma guarda lê, pela árvore sintática do Python, todo `.py` de `skills/tab_pendencias/tools/` e o `hooks/tab_pendencias_reminder.py`, e reprova, por uma lista do que é permitido, qualquer acesso a arquivo ou pasta que não passe pelo módulo; a execução de processo tem uma guarda própria. A lista de pendências da migração (`_PENDENTE` em `test_guarda_es_confinada.py`) congelou a contagem de cada arquivo e só podia encolher; ela chega vazia nesta versão, e daqui em diante o teste exige que continue vazia. Uma guarda irmã faz o mesmo com os shims de shell dos hooks de git (`test_guarda_shims.py`), e um teste genérico (`test_es_confinada_generico.py`) ataca cada caminho do registro do módulo com link, link numa pasta do meio, FIFO, hard link, arquivo grande demais e outros casos. A matriz da CI deixa de parar no primeiro sistema com falha, para o Windows rodar sempre (SEC-ES1).

## [2.3.13] - 2026-12-03

Patch: the `eficacia` watchman (`vigia.sh`) now records C-level decisions and archives the queue through the same helper as the hooks, so it no longer follows a symlink at the queue lock or at `decisoes_clevel.md`, and it ends with an error, writing or moving nothing, when the helper refuses. The queue writer also refuses a FIFO in place of the lock or the queue file, without hanging the hook, and a state folder that is a symlink, and it refuses with a short warning, instead of an unhandled error, when it cannot read the details of the lock or the queue file. On Windows, the `tab_pendencias` intake journal, the TDD test result and the TDD approvals try again a few times, briefly, when another process has the file open, and two approval changes at the same time no longer undo each other. Two TDD runs at the same time in one project no longer share a temporary file, so the saved result is always whole, and converting an old `TODO.md` no longer loses a task added in the meantime. In the `docs/house` manuals, links to notes that do not exist in the plugin become plain text. No hook events, slash commands or triggers change.

Patch: o vigia do `eficacia` (`vigia.sh`) passa a registrar as decisões dos C-level e a arquivar a fila pelo mesmo ajudante dos hooks, então não segue mais symlink na trava da fila nem em `decisoes_clevel.md`, e sai com erro, sem gravar nem mover nada, quando o ajudante recusa. O ajudante que grava a fila também recusa um FIFO no lugar da trava ou da fila, sem deixar o hook parado, e uma pasta de estado que seja symlink, e, quando não consegue ler as informações da trava ou da fila, recusa com um aviso curto, em vez de um erro sem tratamento. No Windows, o journal do intake do `tab_pendencias`, o resultado dos testes do TDD e as aprovações do TDD tentam de novo algumas vezes, por pouco tempo, quando outro processo está com o arquivo aberto, e duas mudanças de aprovação ao mesmo tempo não se desfazem mais. Duas execuções do TDD ao mesmo tempo no mesmo projeto não dividem mais um arquivo temporário, então o resultado gravado sai sempre inteiro, e a conversão de um `TODO.md` antigo não perde mais uma tarefa acrescentada no meio do caminho. Nos manuais de `docs/house`, os links para notas que não existem no plugin viram texto simples. Nenhum evento de hook, comando de barra ou gatilho muda.

### Fixed

- **tab_pendencias: journal do intake sem falha no Windows quando o arquivo está aberto.** No Windows, quando dois registros do mesmo candidato chegavam ao journal do intake ao mesmo tempo, a gravação de um deles podia falhar com erro, porque o Windows não deixa trocar um arquivo que outro processo mantém aberto. Agora, só no Windows e só quando o Windows nega a troca do arquivo, a gravação faz até 5 tentativas, com uma espera curta (de 10 a 50 ms) entre elas. Se as 5 falham, o erro aparece como antes, o journal anterior fica intacto e não sobra arquivo temporário. Fora do Windows, nada muda.
- **Guarda de TDD: resultado dos testes e aprovações sem gravações que se atropelam.** Duas execuções do `tdd_runner` ao mesmo tempo no mesmo projeto, por exemplo com duas sessões abertas nele, gravavam o resultado dos testes pelo mesmo arquivo temporário e podiam sobrescrever o temporário uma da outra. Agora cada execução usa um temporário próprio, e o resultado gravado é sempre inteiro: o da execução que gravou por último. No Windows, as mudanças nas aprovações do TDD (como aprovar e revogar) não tinham trava, e a última a gravar podia desfazer a outra, inclusive trazer de volta uma aprovação revogada. Agora elas esperam uma pela outra, como já acontecia no Linux e no macOS; se a outra não termina em 10 segundos, a mudança dá erro e não grava nada. Também só no Windows, a gravação do resultado e a das aprovações fazem até 5 tentativas, com uma espera curta (de 10 a 50 ms) entre elas, quando o Windows nega a troca do arquivo, por exemplo porque outro processo está com ele aberto naquele instante; antes, a gravação falhava com erro. Esgotadas as 5, o erro aparece como antes, e não sobra arquivo temporário.
- **tab_pendencias: conversão do `TODO.md` antigo com a trava de escrita.** A conversão de um `TODO.md` no formato antigo (INBOX depois da tabela) para a ordem atual, com `todo_migrate_inbox.py --apply`, lia o arquivo, reordenava e gravava de novo sem a trava de escrita do `TODO.md`: uma tarefa que outra sessão acrescentasse ou corrigisse nesse meio-tempo era sobrescrita e se perdia. Agora o `--apply` segura a trava do começo ao fim, como já fazem a entrada de tarefas e a correção da tabela; se não consegue a trava, sai com erro e uma mensagem, sem mexer no arquivo. O `--check`, que só diagnostica, não muda.

### Security

- **eficacia: o vigia grava e arquiva a fila pelo ajudante comum.** Os comandos `registrar` e `acordar` do vigia (`skills/eficacia/bin/vigia.sh`) ainda abriam a trava da fila (`.fila.lock`) de um jeito que segue symlink e esvazia o arquivo de destino, como os hooks faziam antes da 2.3.12, e o `registrar` anotava a decisão em `decisoes_clevel.md` pelo caminho, também seguindo symlink. Agora os dois passam pelo mesmo ajudante dos hooks, `escreve_fila.py`. O `registrar` anota a decisão em `decisoes_clevel.md` com as mesmas conferências da fila: a pasta de estado é sua e só você pode abri-la (modo 700), a trava e o arquivo são arquivos comuns seus, abertos sem seguir symlink, e o arquivo fica só para o seu usuário (modo 600). Quando o ajudante recusa, o `registrar` sai com erro e não grava. No `acordar`, o ajudante confere a pasta de estado e abre a trava sem seguir symlink, e a fila continua travada durante toda a leitura e o arquivamento, mesmo que o próprio ajudante seja encerrado antes do fim; como antes, dois `acordar` ao mesmo tempo arquivam a fila uma vez só, sem perder linha. Quando o ajudante recusa, nada é movido, o alvo de um symlink fica intacto e o `acordar` sai com erro. Como antes, a bandeira "líder dormindo" é apagada antes de o `acordar` tocar na fila, então ela sai mesmo quando ele falha, e uma falha ao criar a pasta `arquivo/` ou ao mover um arquivo faz o `acordar` sair com erro, sem dizer que moveu a fila. Isso vale também para o arquivamento automático quando a tela é desbloqueada, que usa o mesmo `acordar` (SEC-EF1b).
- **eficacia: FIFO e pasta de estado symlink recusados.** Um FIFO (um arquivo especial em que quem vai gravar fica parado até outro programa abri-lo para leitura) no lugar da `.fila.lock` ou da `fila.md` não deixa mais o hook parado à espera: o ajudante recusa o que não é arquivo comum, nada é gravado e a resposta de negação ao modelo não muda. Uma pasta de estado que seja um symlink também é recusada, e nada é gravado no alvo dele. A pasta é conferida uma vez e usada exatamente como foi conferida, então trocá-la por um symlink entre a conferência e a gravação não desvia mais a gravação (SEC-EF1).
- **eficacia: descritor fechado quando a conferência da pasta ou de um arquivo da fila falha.** Antes, quando a leitura das informações da `.fila.lock` ou da `fila.md` falhava, o descritor do arquivo (a referência ao arquivo aberto) não era fechado e o erro escapava sem tratamento. Agora, nesse caso e no equivalente da pasta de estado, que o ajudante passa a abrir por descritor nesta versão, o descritor é fechado e o ajudante recusa como nos outros casos: nada é gravado nem movido, um aviso curto vai ao stderr e ele sai com erro (SEC-EF1b).

### Docs

- **Manuais: links para fora de `docs/house` viram texto.** Os manuais de `docs/house` vêm do vault do mantenedor e traziam 46 wikilinks (links no formato `[[Nome]]`) para notas que não existem no plugin, como pastas e notas de memória do vault; no plugin, esses links não levavam a lugar nenhum. Agora cada um vira texto simples: o rótulo do link ou só o nome da nota, sem pasta. Os 123 que apontam para um arquivo da própria pasta ficam como estão. Um wikilink dentro de um trecho de código também fica como está, mesmo quando aponta para fora, porque ali ele não é link (como o atributo `[[nodiscard]]` do C++). Só para mantenedores: a troca acontece na geração dos manuais (`scripts/sync_house.py`), antes do mascaramento dos nomes privados, e o README de `docs/house` documenta a regra (CONS-10A).

## [2.3.12] - 2026-12-02

Patch: the `eficacia` hooks open the queue lock and `fila.md` without following a symlink, and write only in a state folder owned by the user in mode 700. `hooks/tdd_init.py` gains the `rust-cargo` and `node-npm` presets, refuses a root with more than one stack so that the skill asks the user, counts `pyproject.toml`, `setup.py` and `requirements*.txt` as a Python test stack only with pytest or Python tests when another stack is present, stops with a message on a CMake project with no tests registered in CTest (`qt_add_test`, `ecm_add_tests` and `doctest_discover_tests` count as registration), and lets a tools-only `pyproject.toml` yield to the real test stack. An orphan `tab_pendencias` test is removed. The pt-br half of the README and `LLM.md`, and `hooks/README-tdd.md`, now match the 2.3.11 notes. Upgrade note: a CMake project with no test registered in CTest is now refused by the guard (exit 3) instead of getting the `cpp-ctest` preset; register the tests and run `tdd_init` again. No hook events, slash commands or triggers change.

Patch: os hooks do `eficacia` abrem o lock da fila e a `fila.md` sem seguir symlink, e só gravam numa pasta de estado do usuário em modo 700. O `hooks/tdd_init.py` ganha os presets `rust-cargo` e `node-npm`, recusa uma raiz com mais de uma stack para que a skill pergunte ao usuário, só conta `pyproject.toml`, `setup.py` e `requirements*.txt` como stack Python de teste com pytest ou testes Python quando há outra stack, para com uma mensagem num projeto CMake sem testes registrados no CTest (`qt_add_test`, `ecm_add_tests` e `doctest_discover_tests` contam como registro), e faz um `pyproject.toml` só de ferramentas ceder à stack de teste real. Um teste órfão do `tab_pendencias` sai da suíte. A metade em pt-br do README e do `LLM.md`, e o `hooks/README-tdd.md`, passam a bater com as notas da 2.3.11. Nota de atualização: um projeto CMake sem teste registrado no CTest agora é recusado pelo guarda (saída 3), em vez de receber o preset `cpp-ctest`; registre os testes e rode o `tdd_init` de novo. Nenhum evento de hook, comando de barra ou gatilho muda.

### Added

- **Presets `rust-cargo` e `node-npm` no guarda de TDD.** O `hooks/tdd_init.py` passa a gerar a config para mais duas stacks. Com `Cargo.toml` na raiz, usa o preset `rust-cargo`, com `cargo test --quiet` pela fila de trabalho pesado (`pesado`), teto de 2 minutos e `timeout_sec` 165, como no C/C++: sem a fila ou com ela ocupada, fica inerte e sai com 126, sem rodar os testes, e também sai com 126 quando passa do teto. Com um `package.json` que declara um `scripts.test` de verdade (não o placeholder do `npm init`) e sem vitest nem jest, usa o preset `node-npm`, com `npm test --silent`; vitest e jest seguem com prioridade. Em Rust, só `tests/**` e `**/*_test.rs` contam como teste: um módulo `#[cfg(test)]` dentro de `src/*.rs` conta como produção, o que pode dar falso vermelho, nunca falso verde. O `hooks/README-tdd.md` passa a listar os 9 presets e as regras de detecção, e `proj_software` e `proj_jogo` citam os presets na linha do guarda de TDD (TDS-5).

### Changed

- **Mais de uma stack na raiz: o `tdd_init` recusa e a skill pergunta.** Antes, com marcadores de mais de uma stack na raiz, o `hooks/tdd_init.py` escolhia a primeira pela ordem de detecção e só anotava as outras. Agora, com mais de uma stack com preset (por exemplo, `Cargo.toml` e um `package.json` com teste de verdade, ou um `pyproject.toml` com pytest e um `go.mod`), sai com 3, nomeia as stacks e não cria a config, porque um runner errado daria verde falso. `proj_software` e `proj_jogo` então perguntam ao usuário qual stack roda os testes, ou se ele escreve o comando de teste à mão (recomendado), ou se o projeto fica sem o guarda. Marcadores sem runner, como o placeholder do `npm init` ou um `composer.json` sem phpunit, não contam: `Cargo.toml` com um `package.json` placeholder fica com `rust-cargo` (TDS-5).
- **Arquivo Python só de ferramentas não é stack de teste.** `pyproject.toml`, `setup.py` e `requirements*.txt` só tornam o projeto uma stack Python de teste quando citam `pytest` ou quando o repositório tem `test_*.py`, `*_test.py` ou arquivos `.py` sob `tests/`; `pytest.ini` segue contando sozinho. Essa regra só desempata quando há outra stack: um arquivo só de ferramentas ou bibliotecas (ruff, maturin, black, requests), num repositório sem testes Python, cede à stack do projeto (CMake, Jest, Go ou Cargo); sozinho, sem outra stack, ele segue dando `python-pytest`, como na 2.3.11, para que um projeto Python novo ligue o guarda antes do primeiro teste. Antes, um `pyproject.toml` desses dava `python-pytest` num projeto Jest ou Cargo (TDS-5).
- **C/C++ sem testes no CTest: o `tdd_init` para com mensagem.** Antes, um projeto CMake recebia o preset `cpp-ctest` mesmo sem nenhum teste registrado no CTest. Agora o `hooks/tdd_init.py` procura o registro nos `CMakeLists.txt` e `*.cmake` do projeto, fora das pastas de build, ocultas e de terceiros, e ignora comentários: `enable_testing()`, `add_test()`, `include(CTest)`, `gtest_discover_tests()`, `catch_discover_tests()`, `qt_add_test()`, `ecm_add_tests()` ou `doctest_discover_tests()`. `qt_add_test` e `ecm_add_tests` contam porque chamam `add_test` por dentro. Sem nenhum desses registros, sai com 3 e uma mensagem que pede para acrescentar `enable_testing()` e `add_test()` (ou um dos `*_discover_tests()` acima) e rodar o `tdd_init` de novo: um `ctest` sem teste dá verde sempre, e o guarda não guardaria nada. A seção "Mudanças desde a 2.3.11" do `hooks/README-tdd.md` documenta esta mudança e a anterior (TDS-5).

### Security

- **eficacia: fila e lock abertos sem seguir symlink.** Com a trava "líder dormindo" ligada, o `hook_permissao.sh` e o `hook_lider_dormindo.sh` gravam na `fila.md` sob o lock `.fila.lock`. O shell abria o lock com um redirecionamento, que segue symlink e esvazia o alvo, e checava se a `fila.md` era symlink antes de abri-la pelo caminho, o que deixava um intervalo para trocar o arquivo por um symlink. Agora o shell não abre nenhum dos dois: um ajudante comum, `skills/eficacia/bin/escreve_fila.py`, confere que a pasta de estado é do usuário e está em modo 700, abre o `.fila.lock` sem seguir symlink (`O_NOFOLLOW`) e sem esvaziá-lo, pega o lock, abre a `fila.md` do mesmo jeito, põe o modo 600 e grava pelo mesmo descritor; o lock e a `fila.md` precisam ser arquivos regulares do usuário. Quando uma dessas condições falha, nada é gravado, o alvo de um symlink fica intacto e um aviso curto vai ao stderr; a resposta de negação ao modelo não muda (SEC-EF1).

### Tests

- **Teste órfão do `tab_pendencias` removido.** O `skills/tab_pendencias/tests/test_recovery_drill.py` testava o script `scripts/recovery_drill.py`, que não veio para o plugin, e os 3 testes dele ficavam como skip. O arquivo sai da suíte, junto com a entrada de skip dele no `conftest.py`. O smoke `test_e2e_recovery_drill_smoke`, que usa o mesmo script, segue como skip, com o motivo visível (TAB-RD1).

### Docs

- **Textos alinhados às notas da 2.3.11.** A 2.3.11 trocou o aviso de dependências só na metade em inglês do README e do `LLM.md`. A metade em pt-br ainda dizia que, sem as dependências recomendadas, o bigtech fica "muito comprometido"; agora diz que elas não são obrigatórias e que o bigtech funciona sem elas, com menos recursos. O `hooks/README-tdd.md` dizia que as skills criam o `.claude/tdd-guard.json` "ao iniciar um projeto de código" e agora diz que o criam quando o projeto já tem código de produto.

## [2.3.11] - 2026-12-02

Patch: the CI privacy job now checks the maintainer's private-terms list, read from the `BIGTECH_TERMOS_PRIVADOS` secret of the `privacidade` environment, which is released only to pushes to `main` and to `v*` tags, and `validate_plugin.py` masks every private term in its whole output. Pull requests, including those from forks, and manual runs skip the list. A note records the five `.gitleaksignore` exceptions that shipped in 2.3.10 without a mention. Also in this release: a milder missing-dependencies warning; "imprudence" in `dr-medico-perito`; a watchcode fix for JSON lines cut in the middle of an escape, with the watchcode shell suite in CI; heavy work through the `pesado` queue, with an honest fallback when the queue is not installed; and the `tab_pendencias` tool tests inside the plugin, run in CI. Also new: `hooks/tdd_init.py`, which `proj_software` and `proj_jogo` run when the project gains product code, writes the TDD guard config, and the C/C++ test command builds only in a private per-user directory. The TDD guard can be armed per project; approval stays with the user (TOFU). No hook events, slash commands or triggers change.

Patch: o job de privacidade da CI passa a checar a lista de termos privados do mantenedor, lida do segredo `BIGTECH_TERMOS_PRIVADOS` do environment `privacidade`, liberado só em push na `main` e em tags `v*`, e o `validate_plugin.py` mascara todo termo privado na saída inteira. Pull requests, inclusive os de fork, e execuções manuais rodam sem a lista. Uma nota registra as cinco exceções do `.gitleaksignore` que entraram na 2.3.10 sem menção. Também nesta release: um aviso de dependências mais brando; "imprudence" no `dr-medico-perito`; a correção do watchcode para a linha de JSON cortada no meio de um escape, com a suíte shell do watchcode na CI; o trabalho pesado pela fila `pesado`, com um fallback honesto quando a fila não está instalada; e os testes das tools do `tab_pendencias` dentro do plugin, rodando na CI. Também novo: o `hooks/tdd_init.py`, que o `proj_software` e o `proj_jogo` rodam quando o projeto ganha código de produto, grava a config do guarda de TDD, e o comando de teste C/C++ só compila numa pasta privada do usuário. O guarda de TDD pode ser armado por projeto; a aprovação fica com o usuário (TOFU). Nenhum evento de hook, slash command ou gatilho muda.

### Added

- **Guarda de TDD armado quando o projeto ganha código de produto.** O guarda de TDD pode ser armado por projeto; a aprovação fica com o usuário (TOFU). O `hooks/tdd_init.py`, que `proj_software` e `proj_jogo` rodam uma vez por projeto, cria o `.claude/tdd-guard.json` com o preset da linguagem detectada, um comando de teste explícito e as exclusões da stack, e nunca sobrescreve um arquivo que já existe; sem preset para a stack, sai com código 3 sem criar nada. Em C/C++, o comando de teste gerado faz o build antes do `ctest` e passa pela fila de trabalho pesado (`pesado`) quando ela existe; sem a fila, com ela ocupada ou quando o build passa do teto de tempo da fila, fica inerte e sai com 126, sem rodar os testes (TDS-1).

### Changed

- **Termos privados checados na CI.** Só para mantenedores: o job `privacidade` da CI passa a rodar o `scripts/validate_plugin.py` com a lista de termos privados do mantenedor, lida do segredo `BIGTECH_TERMOS_PRIVADOS`. O segredo fica no environment `privacidade`, liberado só em push na `main` e em tags `v*`, e entra só no passo que grava a lista num arquivo temporário do runner, em modo 600; um passo final apaga o arquivo mesmo quando o job falha. A saída inteira do validador (stdout e stderr) troca cada termo privado por `<termo #N>`, em todas as dimensões, e a dimensão de termos pessoais mostra só o caminho mascarado, a linha e o número do termo, então o log público da CI não exibe nenhum termo. Pull requests, inclusive os de fork, e execuções manuais rodam sem a lista, com a checagem de termos pessoais em `SKIPPED`: um termo privado vindo de PR só é pego depois do merge, no push na `main`, um limite aceito. Isso atualiza a nota da 2.3.10 que dava a checagem como `SKIPPED` na CI (CONS-10, merge 70112a6).
- **Aviso de dependências mais brando.** O aviso de início de sessão (`hooks/bigtech_session_init.py`) dizia que, sem as dependências recomendadas, o bigtech fica "heavily compromised". Agora diz que elas são recomendadas, não obrigatórias: o bigtech funciona sem elas, com menos recursos, e o bundle `bigtech-completo` traz todas. O README e o `LLM.md` trocam a mesma frase (CONS-12A).
- **Quando o `tdd_init` roda.** O `hooks/tdd_init.py` roda quando o projeto já tem código de produto (por exemplo, no fim do scaffold, depois do primeiro código de produção e do seu teste), nunca numa raiz vazia. A saída 3 numa raiz ainda sem código de produto quer dizer que a stack ainda não foi detectada, e a skill roda de novo mais tarde, sem perguntar. A saída 3 com código de produto quer dizer que a stack não tem preset, e aí a skill pergunta ao usuário se ele escreve o comando de teste à mão (recomendado) ou deixa o projeto sem o guarda (TDS-1).

### Fixed

- **watchcode: linha de JSON inválida no corte do texto livre.** O watchcode limita a 300 caracteres o texto livre do kernel, que já chega com os escapes JSON, e cortava por caractere: um corte no meio de um escape (`\"` partido, `\uXXXX` incompleto, barra dupla partida) gravava em `findings.jsonl` uma linha de JSON inválido. Agora o corte anda por token JSON e descarta inteiro o token que não cabe. Um teste de regressão varre a fronteira dos 300 caracteres, e a suíte `skills/watchcode/tests/test_watchcode.sh`, que só rodava à mão, passa a rodar na CI, só no Linux.
- **"imprudence" no `dr-medico-perito`.** No texto em inglês do agent, "imprudência" saía como "recklessness" e passa a "imprudence", o cognato fiel, nos dois trechos (áreas cobertas e responsabilidade técnica). O texto em pt-br não muda (DA-83).

### Security

- **Pasta de build privada no guarda de TDD em C/C++.** O comando de teste C/C++ que o `hooks/tdd_init.py` gera compila numa pasta por usuário, criada com modo 700. Antes de compilar, o comando confere que a pasta base, a pasta do usuário e a pasta final são pastas reais (não symlink), do próprio usuário e sem permissão de escrita para grupo ou outros; se a checagem falha, o guarda fica inerte e sai com 126, sem compilar. Assim, outro usuário da mesma máquina não consegue preparar a pasta de build com um arquivo de build malicioso para executar código em seu nome (80abefa).

### Tests

- **Testes das tools do `tab_pendencias` no plugin.** A suíte das tools da skill entra em `skills/tab_pendencias/tests`, e a CI a coleta ao lado de `hooks/tests` e `scripts/tests`: no `preci.sh` do job Linux (b116fb8), no job do Windows e, nas tags, nos contêineres Debian, Fedora e Arch. Os testes cuja tool não veio para o plugin ficam como skip, com o motivo visível.

### Docs

- **Correção de registro da 2.3.10.** As notas da 2.3.10 não citaram as cinco exceções novas do `.gitleaksignore`, além das duas de prosa da 2.3.9. São credenciais sintéticas, pares falsos de usuário e senha nos casos de `curl -u` e `--user`, que o teste `skills/eficacia/tests/test_hooks_fila.sh` trazia escritas no código. O commit que as trazia segue no histórico, que o gitleaks varre inteiro; por decisão do CISO, cada exceção é a fingerprint exata do achado (commit, arquivo, regra e linha), sem ignorar uma regra ou um arquivo inteiro. O teste agora monta o par na hora, a partir de partes sintéticas, e segue exigindo que o segredo não chegue à fila (OT-GL).
- **Trabalho pesado pela fila `pesado`.** O trabalho pesado passa a ir pela fila `pesado` (`${CLAUDE_CONFIG_DIR:-$HOME/.claude}/bin/pesado --teto N --`), com um fallback honesto (`timeout` e `nice`, sem exclusão mútua) quando a fila não está instalada. Isso substitui o `flock /var/tmp/pesado.lock` na seção 11 de `docs/principles/hardware-resource-limits.md` e em 16 agents. O `docs/house/TOOLING.md` também passa a usar a fila (e924563), e as skills `bigtech`, `eficacia`, `proj_software` e `proj_jogo` alinham o texto a ela (PES-1).

## [2.3.10] - 2026-12-02

Patch: every skill now says the user's instructions take precedence over the plugin's manuals, agents and reminders. Upgrade note: if you use the TDD guard, the runner now asks once per repository for your approval before it runs the test command, and again after any change to the config. Until the config is approved, the test command does not run, and `tdd_guard` lets every edit through and warns once per session; TDD enforcement resumes only after the one-time approval. To approve, run in an interactive terminal the line the hook warning shows, in the form `python3 <raiz-do-plugin>/hooks/tdd_trust.py approve <raiz-do-projeto>`. The 3-business-day ANPD deadline applies only to incidents that may cause relevant risk or damage to data subjects, which corrects the 2.3.9 notes. Also in: a time cap and a config search that stops at the repository root for the TDD hooks, an eficacia permission queue that keeps only a command summary, watchman and reminder-hook fixes, a list of the files the no_mdash gate skipped, tab_pendencias signals that state the required action, the agent and watchcode instruction prose that was still in pt-br now in English (frontmatter unchanged), private rule numbers removed from skills and the AGILE manual, and private names removed from docs and tests. A note records three rules that lost force in 2.0.0. No hook events, slash commands or triggers change.

Patch: toda skill agora diz que as instruções do usuário prevalecem sobre os manuais, agents e lembretes do plugin. Nota de atualização: quem usa o TDD guard precisa aprovar cada repositório uma vez depois de atualizar, porque o runner agora pede aprovação antes de rodar o comando de teste, e de novo depois de qualquer mudança na config. Até a config ser aprovada, o comando de teste não roda, e o `tdd_guard` deixa passar toda edição e avisa uma vez por sessão; o TDD só volta a ser exigido depois dessa aprovação única. Para aprovar, rode num terminal interativo a linha que o aviso do hook mostra, no formato `python3 <raiz-do-plugin>/hooks/tdd_trust.py approve <raiz-do-projeto>`. O prazo de 3 dias úteis à ANPD vale só para incidente que possa causar risco ou dano relevante aos titulares, o que corrige as notas da 2.3.9. Também entram: um teto de tempo e uma busca da config que para na raiz do repositório nos hooks de TDD, a fila de permissões do eficacia só com o resumo do comando, correções do vigia e dos hooks de lembrete, a lista dos arquivos que o gate no_mdash deixou de fora, sinais do tab_pendencias que dizem a ação obrigatória, a prosa de instrução de agents e do watchcode que ainda estava em pt-br agora em inglês (sem mudar o frontmatter), a saída dos números de regra privados de skills e do manual AGILE e a dos nomes privados de docs e testes. Uma nota registra três regras que perderam força na 2.0.0. Nenhum evento de hook, slash command ou gatilho muda.

### Added

- **no_mdash lista o que ficou fora do gate.** Quando nenhum arquivo em stage foi analisado, o `no_mdash_staged.py` imprime no stdout, depois da linha de contagem, os arquivos que deixou fora do gate e o motivo (até 20 linhas, depois `+N`). Caracteres de controle no caminho saem escapados, e a lista mostra só caminho e motivo, nunca o conteúdo. O código de saída e a linha de contagem não mudam. Teste em `hooks/tests/test_no_mdash_staged_listagem.py` (I18N-227-OPT).
- **Opt-in `.no_mdash.json` documentado.** O opt-in existe desde a 2.3.8; agora o `skills/tab_pendencias/tools/README.md` explica como usá-lo. O arquivo fica na raiz do repositório e tem o formato `{"publico": ["docs/api-conventions.md", "docs/guia/"]}`, com caminhos relativos à raiz. Uma entrada terminada em `/` cobre a pasta inteira; sem a barra, cobre só aquele arquivo. Uma entrada com `..` é recusada: o arquivo inteiro é ignorado e o aviso o nomeia. Só documentos entram pelo opt-in (`.md`, `.txt`, `.html`, `.htm`, `.xhtml`). Sem o arquivo, nada muda (I18N-227-OPT).

### Changed

- **Aprovação única do comando de teste do TDD.** O `tdd_runner` só roda o comando de teste da config `.claude/tdd-guard.json` depois que o usuário aprova essa config para o repositório. A aprovação vale para a config inteira: qualquer mudança nela (comando, `timeout_sec`, glob ou preset) pede aprovação de novo. Até a aprovação, nenhum comando roda, o `tdd_guard` fica inativo (deixa passar toda edição) e o hook mostra na tela, uma vez por sessão, a raiz, o comando que rodaria e a linha exata para aprovar; o modelo recebe só o aviso de que o guard está inativo, sem o comando de aprovação. Para aprovar, rode num terminal interativo a linha que o aviso mostra, no formato `python3 <raiz-do-plugin>/hooks/tdd_trust.py approve <raiz-do-projeto>`; o `approve` mostra a config e só grava depois que você digita a raiz. `revoke` e `list` no mesmo script desfazem e listam as aprovações, que ficam em `$HOME/.claude/state/tdd-guard/trust/trust.json`, fora de qualquer repositório. A aprovação é consentimento, não controle de acesso: impede que um repositório clonado execute algo sozinho, mas não limita o próprio Claude com a ferramenta Bash (isso cabe às permissões do Claude Code) nem cobre os scripts que o comando executa (CONS hooks F3-F6).
- **Teto de tempo e busca da config do TDD.** O `timeout_sec` ganha teto de 170 s: `null` e valores acima disso rodam com 170 s, com um aviso único, e `0` passa a ser config inválida. No estouro do tempo, o runner mata o grupo de processos inteiro (o shell e o que ele abriu). A busca da config sobe do arquivo editado e para na raiz do repositório, o primeiro diretório com `.git` (pasta ou arquivo); uma config acima dela nunca é lida, e o `$HOME` nunca vira raiz de projeto. Um arquivo do projeto cujo nome começa com `..` deixa de ser tratado como fora do projeto (CONS hooks F3-F6).
- **Precedência das instruções do usuário.** `bigtech`, `dr-advogado`, `dr-medico-perito` e `dr-medico-psiquiatra` trocam "prevail over" por "take precedence over", com o mesmo escopo (manuais, agents e lembretes do plugin). `dr-medico-trabalho`, `eficacia` (em `references/sessao.md`), `learning-designer`, `manter_ligado`, `pericia-medica`, `proj_software`, `suporte-linux`, `visual-design-director` e `watchcode` diziam só que as instruções do usuário prevalecem sobre os lembretes da skill; agora dizem que prevalecem sobre os manuais, agents e lembretes do plugin. Assim, as 15 skills trazem o escopo completo. `ml-engineer` e `security-engineer` passam a usar a frase padrão de precedência e seguem citando o CLAUDE.md do projeto (DA-52, CONS-15).
- **Prazo da ANPD só com risco ou dano relevante.** O aviso à ANPD em 3 dias úteis vale só quando o incidente pode causar risco ou dano relevante aos titulares (Res. CD/ANPD 15/2024, arts. 4 a 6), e os titulares são avisados no mesmo prazo (art. 9). Isso corrige a redação das notas da 2.3.9, que davam o prazo sem essa condição. A regra vale no `compliance-legal`, no `claudio-clo`, no `narciso-ciso` e no manual `docs/house/pipeline_release_1.0.md`. No modelo de notificação do `compliance-legal`, a linha de titulares "sem demora indevida se alto risco" passa a indicar que é a regra da UE (GDPR art. 34). O texto dos agents não trata da declaração à ANPD de que os titulares foram avisados, devida em até 3 dias úteis depois do fim do prazo de aviso a eles (art. 9, § 4), nem do prazo em dobro para agente de pequeno porte (art. 6, § 8, e art. 9, § 6); confira esses pontos na resolução (CONS-09V).
- **Avisos do TDD em dois canais.** Os avisos com exit 0 de `tdd_guard` e `tdd_runner` (fail-open, config ignorada, testes que não rodaram, erro interno) mostram o texto em pt-br na tela (`systemMessage`) e mandam ao modelo o mesmo sentido em inglês (`additionalContext`). Detalhes técnicos interpolados (`invalid JSON`, `unknown preset`, campo com tipo errado, `command not executable`) saem em inglês nos dois canais, e o texto de erro do sistema operacional sai sem tradução. Os textos de bloqueio (exit 2) não mudam. As chaves do `last-run.json` não mudam; o texto do campo `reason` passa a inglês (por exemplo, `no test_command`), e quem compara esse texto num script próprio precisa ajustar a comparação. Os testes conferem os dois canais e o texto exato dos bloqueios (DA-88).
- **Fila de permissões do eficacia só com resumo.** Com a trava "líder dormindo" ligada, o pedido de permissão negado vai à `fila.md` só com um resumo do comando: prefixo como `sudo` ou `env`, programa, subcomando só de letras minúsculas e hífens, número de argumentos e a marca `composto` quando o comando encadeia outros (`&&`, `|`, `;` e afins). O texto dos argumentos nunca é gravado. Ferramenta com arquivo grava só o caminho; as demais, só o nome da ferramenta e os nomes dos campos. O comando completo fica no transcript da sessão indicada na entrada. Se a `fila.md` for um symlink ou não puder ficar em modo 600, nada é gravado e um aviso vai ao stderr; o mesmo vale para as perguntas barradas, cujo texto segue gravado como está (OT-B2).
- **Vigia do eficacia: status `shell`, datas pouco confiáveis e relógio.** O status `shell` do Claude Code (comando em execução, com Bash em primeiro plano ou no modo `!`) ganha o estado `executando`, que conta como disponível, e só vira `TRAVADA` depois de `limiar_shell_min` sem progresso (padrão 60 min, configurável). `waiting` e `idle` envelhecem pelo `statusUpdatedAt`; quando ele falta, está zerado ou no futuro, pelo mtime do arquivo de sessão; sem nenhuma data confiável, a partir da primeira passada do vigia que viu aquele status. Uma sessão `busy` sem transcript conta como `ocupada` enquanto a última atualização de status é recente (dentro de `limiar_travada_min`) e depois fica `desconhecida`, sem alarme e fora da conta de disponibilidade: `TRAVADA` passa a exigir um transcript parado ou um comando `shell` parado além do próprio limite. Data mais de 60 s no futuro é descartada, a outra fonte é usada, se houver, e o desvio `RELOGIO` é avisado uma vez. Se o registro de quando cada status foi visto não puder ser gravado ou for um symlink, o vigia avisa o desvio `ESTADO` e mantém a linha visível, sem silenciar a sessão. O rótulo da linha de espera passa a "aguardando recente". Testes em `skills/eficacia/tests/test_vigia.sh` (EFI-1, EFI-2).
- **Hooks de lembrete com entrada malformada.** `bigtech_reinforce.py` e `bigtech_porte_reminder.py` não quebram mais quando `cwd` ou `prompt` chegam com tipo errado ou quando a pasta corrente foi apagada: o campo conta como ausente e, em qualquer erro inesperado, o hook sai com código 0, sem saída e sem bloquear a sessão (OT-A).
- **Sinais de sessão do tab_pendencias em inglês, com a ação obrigatória.** As sete mensagens dos sinais `TAB_*` em `session_signals.py` só chegam ao modelo (`additionalContext` do hook, sem texto na tela). Agora saem em inglês e dizem, no imperativo, a ação que a tabela de `references/sinais-de-frescor.md` espera para cada sinal: sem `TODO.md` na raiz, por exemplo, o modelo lê "Run /bigtech:tab_pendencias --create." no lugar de uma sugestão. Os ids `TAB_*`, os comandos, `inbox/` e o status "Pendente verificação" não mudam (I18N-O6).
- **Texto de agents e do watchcode.** Passam para inglês os termos jurídicos e médicos com equivalente em inglês de `dr-advogado` e `dr-medico-perito`, as regras de comentário de review do `tech-lead` e as chaves do handoff do `narrative-designer`. A prosa de instrução que ainda estava em pt-br vai ao inglês no checklist do `technical-writer`, no checklist de App Store do `compliance-legal`, nos itens 4 a 6 da rubrica do `revisor-textual` e nas glosas do `watchcode`; os rótulos de saída (MÉDIO, AMARELO, VERMELHO) seguem em pt-br. Cinco linhas recuperam o sentido do original: no item de teste da ordem de serviço de `caetano-cto` e `caio-caio`, "such as a check" vira "how to check"; na linha de risco financeiro do `game-producer`, "currency" vira "FX (cambial)"; e no passo de AskUserQuestion sem resposta de `product-manager` e `product-marketing-manager`, "stop the step" vira "stop the part". O frontmatter não muda (I18N-O6).
- **Sem números de regra privada do mantenedor.** Três citações saem de comentários de código: duas em `skills/eficacia/bin/vigia.sh` e uma em `skills/tab_pendencias/tools/hooks/no_mdash.py`. O manual `docs/house/AGILE.md` perde a última citação. Teste novo em `scripts/tests/test_neutralidade_regras_usuario.py`: todo agent e toda skill trazem a frase de precedência; agents, skills, hooks e scripts não citam número de regra privada; e agents, skills, hooks, scripts e `docs/house` não fixam meta numérica de cobertura (CONS-15, DA-87).
- **Nomes privados.** Docs de campanha, uma referência do tab_pendencias (`references/frescor-da-tabela.md`) e alguns testes trocam nomes de projetos privados do mantenedor por nomes genéricos, e os docs de campanha trocam o caminho pessoal do mantenedor por um caminho genérico. Só para mantenedores: o `scripts/validate_plugin.py` não traz mais nenhum termo pessoal no código e lê todos, como o `scripts/sync_house.py`, de uma lista local fora do repo (`~/.config/bigtech/termos_privados.txt`), achando o termo também quando colado por `_`; sem a lista, como na CI, a checagem de termos pessoais aparece como `SKIPPED` (CONS-10, DA-87).

### Docs

- **Correção de registro da 2.0.0.** A triagem das linhas removidas na consolidação dos manuais achou três regras de `docs/house/CONTRACT.md` que perderam força na 2.0.0 sem nota neste CHANGELOG. A 2.3.10 não muda o texto delas. Duas passaram a deixar a decisão às instruções do usuário, e a terceira virou indicação. As instruções do usuário prevalecem sobre o plugin desde a 2.0.0; quem quer a regra antiga, mais rígida, a escreve nas próprias instruções (CONS-R9).
- **Limpeza pós-release.** Os manuais antigos obrigavam o agente a perguntar ao usuário, depois de toda release publicada, se podia apagar as pastas geradas no ciclo de build e teste. O `CONTRACT` agora manda limpar os builds e temporários do próprio trabalho conforme as instruções do usuário e, quando elas não definem a limpeza, perguntar antes (CONS-R9).
- **Limites de função.** Os manuais antigos proibiam (MUST NOT) função com mais de 40 linhas, mais de 4 parâmetros ou mais de 3 níveis de aninhamento. O `CONTRACT` agora trata os três números como indicação (SHOULD): a função que passa deles é revisada, sem divisão automática (CONS-R9).
- **Versão mínima do C++.** Os manuais antigos fixavam C++20 como versão mínima. O `CONTRACT` agora deixa a versão ao projeto ou às instruções do usuário e não fixa mínimo (CONS-R9).

## [2.3.9] - 2026-12-02

Patch: CI is green on every job (ruff, gitleaks, Windows), the local pre-CI gate matches the CI, and several hook, tab_pendencias and agent fixes are in. The ruff gate in preci is required and ruff is pinned; gitleaks is pinned to 8.30.1 with a narrow exception for two prose lines; the no_mdash opt-in test and git detection work on Windows. The drain post-check and the intake keep valid same-id residuals. tdd-guard.json warns on wrongly typed fields and keeps previously valid values accepted. caio-caio and software-architect gain NOT-for boundaries. The ANPD incident deadline is 3 business days (Res. CD/ANPD 15/2024, art. 6). Stale pointers are fixed. No hook events, commands or triggers change.

Patch: a CI fica verde em todos os jobs (ruff, gitleaks, Windows), o gate de pre-CI local bate com a CI, e entram várias correções de hooks, tab_pendencias e agents. O gate ruff do preci passa a ser obrigatório e o ruff é fixado; o gitleaks é fixado em 8.30.1 com uma exceção estreita para duas linhas de prosa; o teste do opt-in no_mdash e a detecção do git funcionam no Windows. O drain pós-checagem e o intake mantêm resíduos válidos de mesmo id. O tdd-guard.json avisa campos com tipo errado e mantém aceitos os valores que já eram válidos. caio-caio e software-architect ganham limites de NÃO-É. O prazo de incidente à ANPD é de 3 dias úteis (Res. CD/ANPD 15/2024, art. 6). Ponteiros desatualizados foram corrigidos. Nenhum evento, comando ou gatilho de hook muda.

### Changed

- **CI verde (ruff, gitleaks, Windows).** `preci.sh` exige o ruff, com versão fixada em `requirements-dev.txt` (0.17.6). O gitleaks fica em 8.30.1 e ignora duas fingerprints de prosa de checklist de senha (`.gitleaksignore`). A detecção do git no `no_mdash_staged.py` usa `shutil.which`, que acha `git.exe` no Windows (I18N-O6).
- **Drain e intake com mesmo id.** A pós-checagem do drain confere o resíduo que acabou de gravar; o intake mantém resíduos válidos de mesmo id e recusa os inválidos (fail-closed) (I18N-O6).
- **tdd-guard.json.** Avisa campos com tipo errado; valores que já eram válidos seguem aceitos (CONS-R10).
- **Limites de NÃO-É.** `caio-caio` e `software-architect` ganham limites de escopo alinhados ao CTO (CONS-08).
- **Prazo ANPD.** Incidente: 3 dias úteis, conforme a Res. CD/ANPD 15/2024, art. 6 (CONS-12B).
- **Ponteiros.** Links quebrados e referências de inventário corrigidos (CONS-R8).

## [2.3.8] - 2026-12-01

Patch: the plugin's no_mdash hook now honors the per-project opt-in (`.no_mdash.json` at the repo root) and ships its own copy of `no_mdash.py`, so the staged-files gate no longer fails closed on a machine without `~/.claude`. The shipped copy has no personal paths or names; its code matches the canon. Hook events, commands and triggers are unchanged.

Patch: o hook no_mdash do plugin passa a respeitar a opção por projeto (`.no_mdash.json` na raiz do repo) e traz a própria cópia de `no_mdash.py`, então o gate de arquivos em stage deixa de falhar fechado numa máquina sem `~/.claude`. A cópia distribuída não tem caminhos nem nomes pessoais; o código é o do canon. Eventos, comandos e gatilhos dos hooks não mudam.

### Changed

- **no_mdash com opt-in por projeto (I18N-227).** `skills/tab_pendencias/tools/hooks/no_mdash_staged.py` lê `.no_mdash.json` e importa o `no_mdash.py` irmão, incluído no plugin. Teste em `hooks/tests/test_no_mdash_staged_optin.py` (10 casos).

## [2.3.7] - 2026-12-01

Patch: review fixes for wave 6. Nine agent body lines are corrected after the meaning review (mandatory-reading titles restored, a pt-br notice and a pt-br label fixed, a Kotlin literal back to pt-br, and three wordings made faithful). The tab_pendencias tools README and the SKILL section names it cites are in English, and the prose of the docs/house README is in English; the table between its sync markers is unchanged. Frontmatter, triggers and hooks are unchanged.

Patch: correções de revisão da onda 6. Nove linhas do corpo dos agents são corrigidas após a revisão de sentido (títulos de leitura obrigatória restaurados, um aviso e um rótulo em pt-br corrigidos, um literal Kotlin de volta ao pt-br e três redações fiéis). O README de tools do tab_pendencias e os nomes de seção do SKILL que ele cita ficam em inglês, e a prosa do README do docs/house fica em inglês; a tabela entre as marcas de sync não muda. Frontmatter, gatilhos e hooks não mudam.

### Changed

- **Nove linhas de corpo de agents corrigidas (I18N-O6).** Títulos "Mandatory reading before deciding" de celso, capitolino e cicero; aviso "não há TODO.md" em visual-design-director; "is minimal beyond the first slide" em ux-ui-designer; "how to check" em camilo-cmo; "CERIMÔNIA" em cosimo-chief-of-staff; glosa pt-br em dr-medico-psiquiatra; literal "Erro" em mobile-engineer.
- **tab_pendencias em inglês (I18N-O6).** `tools/README.md` traduzido e as citações de seção do SKILL ("Agentic flow", "Concurrency") acompanham os títulos atuais.
- **docs/house README em inglês (I18N-O6).** A prosa fora das marcas de sync vai ao inglês; a tabela gerada não muda.

## [2.3.6] - 2026-12-01

Patch: wave 6 is complete. The agents, skills, principles, LLM.md and house manuals have English bodies, and the README's English half is fully English. All agents and skills still report to the leader in pt-br. No change to hooks, commands or triggers.

Patch: a onda 6 está completa. Os agents, skills, princípios, LLM.md e manuais house têm o corpo em inglês, e a metade em inglês do README está totalmente em inglês. Todos os agents e skills seguem reportando ao líder em pt-br. Sem mudança de hooks, comandos ou gatilhos.

### Changed

- **Onda 6 completa (R5, I18N-155 a 157).** O README passa a ter a metade em inglês totalmente em inglês (I18N-155 e 156). Agents, skills, princípios, LLM.md e manuais house têm o corpo em inglês, e os agents e skills seguem reportando ao líder em pt-br (I18N-157).

## [2.3.5] - 2026-12-01

Patch: the bodies of the remaining 37 agents move to English, so all 71 agents now have their bodies in English. Frontmatter, descriptions, tools, triggers and the closing line "Report to main thread in pt-br." are unchanged, so every agent keeps reporting to the leader in pt-br. No change to hooks, commands or triggers.

Patch: o corpo dos 37 agents restantes passa para inglês, então os 71 agents agora têm o corpo em inglês. Frontmatter, descriptions, ferramentas, gatilhos e a linha final "Report to main thread in pt-br." ficam iguais, então todos os agents seguem reportando ao líder em pt-br. Sem mudança de hooks, comandos ou gatilhos.

### Changed

- **Corpo dos 71 agents em inglês.** Os agents de `agents/3d-artist-rigger.md` a `agents/visual-design-director.md` (I18N-111 a 154) têm o corpo em inglês. Cada um termina com "Report to main thread in pt-br." (Q-02 e Q-14).

## [2.3.4] - 2026-12-01

Patch: the bodies of 22 agents (from `3d-artist-rigger` to `engineering-manager`) move to English. Frontmatter, descriptions, tools, triggers and the closing line "Report to main thread in pt-br." are unchanged, so these agents keep reporting to the leader in pt-br. No change to hooks, commands or triggers.

Patch: o corpo de 22 agents (de `3d-artist-rigger` a `engineering-manager`) passa para inglês. Frontmatter, descriptions, ferramentas, gatilhos e a linha final "Report to main thread in pt-br." ficam iguais, então esses agents seguem reportando ao líder em pt-br. Sem mudança de hooks, comandos ou gatilhos.

### Changed

- **Corpo de 22 agents em inglês (R3).** Os agents de `agents/3d-artist-rigger.md` a `agents/engineering-manager.md` (I18N-111 a 132) têm o corpo em inglês. Cada um termina com "Report to main thread in pt-br." (Q-02 e Q-14). Os demais agents ainda não tiveram o corpo traduzido nesta onda.

## [2.3.3] - 2026-12-01

Patch: the bodies of the skills and the principles move to English, and the `eficacia` hook messages go to the model in English. Frontmatter, triggers, the keys of `TODO.md` and the text the leader reads stay in pt-br. No change to agents, hooks behavior, commands or triggers.

Patch: o corpo das skills e os princípios passam para inglês, e as mensagens dos hooks do `eficacia` ao modelo também. Frontmatter, gatilhos, chaves do `TODO.md` e o texto que o líder lê ficam em pt-br. Sem mudança de agents, comportamento dos hooks, comandos ou gatilhos.

### Changed

- **Princípios em inglês.** `agile-methodology`, `arquitetura-principios`, `anti-patterns`, `hardware-resource-limits` e `missing-tool-policy` em `docs/principles/` (I18N-97, I18N-98).
- **`LLM.md` com a seção em inglês.** Só o texto muda; as linhas de versão seguem iguais (I18N-99).
- **Corpo das skills em inglês.** `bigtech`, `dr-advogado`, `dr-medico-perito`, `dr-medico-psiquiatra`, `dr-medico-trabalho`, `learning-designer`, `manter_ligado`, `pericia-medica`, `proj_jogo`, `proj_software`, `suporte-linux`, `tab_pendencias` (com `references` e `templates`), `visual-design-director` e `watchcode` (I18N-100 a 109). Os gatilhos entre aspas continuam em pt-br.
- **Mensagens do `eficacia` ao modelo em inglês.** Os hooks `hook_lider_dormindo`, `hook_fim_turno` e `hook_permissao`, e os testes que leem essas mensagens (I18N-110).

## [2.3.2] - 2026-12-01

Patch: the `docs/house` manuals are now in English, generated from the vault, and the sync and drift parsers accept both languages. Also, the messages of `tab_pendencias` go to the model in English, and `caio-caio` enters the `/bigtech` dispatch table. No change to agents, hooks, commands or triggers.

Patch: os manuais de `docs/house` passam para inglês, gerados do vault, e os parsers do sync e do drift aceitam as duas línguas. As mensagens de `tab_pendencias` ao modelo passam para inglês, e `caio-caio` entra na tabela de despacho do `/bigtech`. Sem mudança de agents, hooks, comandos nem gatilhos.

### Changed

- **`docs/house` em inglês, gerado do vault.** Os 12 manuais e o README são regenerados do vault em inglês (I18N-96). (I18N-96)
- **Parsers do sync e do drift bilingues.** `sync_house` e `check_semantic_drift` casam a fonte em pt-br e em inglês, com testes nas duas línguas. (I18N-87)
- **Mensagens de `tab_pendencias` em inglês.** `todo_lib`, `todo_freshness` e o hook `no_mdash_staged` falam com o modelo em inglês; os cabeçalhos e status da TODO.md não mudam. (I18N-84, I18N-85, I18N-227)
- **`caio-caio` na tabela do `/bigtech`.** A linha de IA como capability entra em `skills/bigtech/SKILL.md`, e a citação do WSJF passa a §17.3 do AGILE. (I18N-228)

## [2.3.1] - 2026-12-01

Patch: the `eficacia` vigia no longer reports an idle session as busy. No change to agents, hooks, skills or commands.

### Fixed

- **Idle sessions get their own state.** A session with status `idle` was reported as `ocupada` unless its transcript had stalled, so two stopped sessions looked busy. Past `limiar_ociosa_min` (default 10 min, configurable) it becomes the deviation `OCIOSA`. A recent idle counts as available in `status`; an `OCIOSA` leaves the availability count.

## [2.3.0] - 2026-11-30

Agents get a turn cap, read-only agents skip the project CLAUDE.md, and five shortcut skills become command-only. Behavior change: an agent that reaches its turn cap returns partial output, and the five shortcut skills no longer appear in the model's skill listing.

### Changed

- **Turn cap on all 71 agents (`maxTurns`).** A runaway loop now stops at a fixed number of turns, with a higher cap for agents that have `Bash`. An agent that hits the cap returns partial output. (I18N-214)
- **Read-only agents skip CLAUDE.md.** `internal-auditor` and `revisor-textual` set `omitClaudeMd`, so they no longer load the project CLAUDE.md. (I18N-214)
- **Five shortcut skills are command-only.** `dr-advogado`, `dr-medico-perito`, `dr-medico-psiquiatra`, `dr-medico-trabalho` and `learning-designer` set `disable-model-invocation`, so they run only when typed as `/name`. (I18N-215)

## [2.2.3] - 2026-11-30

Textos que os hooks mandam ao modelo passam para inglês. Sem mudança de gatilhos, de ferramentas nem de comandos.

### Changed

- **Quatro hooks emitem em inglês o texto que vai ao modelo.** `bigtech_session_init` (docs-bootstrap, precedência das instruções do usuário, compatibilidade com o caveman e aviso de dependências recomendadas), `bigtech_porte_reminder` (modo de operação e lembrete de porte), `bigtech_reinforce` (reforço por turno e roteamento para `/bigtech:bigtech`, com o teto de 240 caracteres e duas linhas mantido) e `tab_pendencias_reminder` (lembrete de higiene da tabela). Os padrões que o usuário digita (regex e listas de frases) seguem em pt-br, e os comandos `/bigtech:*`, o marcador `.bigtech-porte`, a chave `porte=` e o formato da TODO.md não mudam.

## [2.2.2] - 2026-11-30

Gatilhos em pt-br de volta nas descriptions dos agents. Sem mudança de comportamento, de corpo nem de ferramentas dos agents.

### Changed

- **Gatilhos em pt-br de volta nas descriptions dos 71 agents.** As frases que o usuário digita voltam em pt-br, entre aspas simples e iguais às da 2.1.1: as que estavam entre aspas e as da lista "Use proactively when" ou "Use quando". O resto segue em inglês enxuto, com as fronteiras "NOT for … (agent)", os comandos `/bigtech:*` e "Outputs in pt-br." preservados. Os termos técnicos iguais em inglês (API, CI, LGPD, OWASP) ficam sem aspas. A soma das descriptions, pela régua da L-23, vai de 41.323 para 39.383 caracteres (teto de 42.000).

## [2.2.1] - 2026-11-30

Descriptions das skills em inglês, com as saídas em pt-br. Sem mudança de comportamento, de corpo nem de ferramentas das skills.

### Changed

- **Descriptions das 15 skills em inglês.** As 14 que ainda estavam em pt-br foram reescritas em inglês enxuto e terminam em "Outputs in pt-br.": o corpo e as saídas das skills seguem em pt-br. As frases que o usuário digita (os gatilhos) ficam em pt-br, entre aspas, iguais às de antes, e os comandos `/bigtech:*`, os flags, o `name:` e o `argument-hint` não mudam. A linha da description passa de YAML entre aspas duplas com `\"` para YAML entre aspas simples, sem mudar o texto das frases. A soma das 15 descriptions vai de 13.893 para 14.179 caracteres; sem a `eficacia`, que ganhou as frases do item abaixo, de 12.861 para 12.841.
- **Gatilhos em pt-br de volta na `eficacia`.** A tradução da 2.2.0 tinha deixado a description só com os gatilhos em inglês. Voltam, entre aspas e ao lado dos em inglês, as sete frases da `eficacia` da 2.1.2 e três da antiga `olhe_agentes` ("ligue o monitor dos agentes", "olhe os agentes", "vigie se os agentes pararam").

## [2.2.0] - 2026-11-29

Monitor de agentes dentro da `eficacia`, com o texto da skill em inglês. A constelação segue com **71 agents**, e as skills passam a **15**.

### Changed

- **`olhe_agentes` fundida na `eficacia`.** O monitor de agentes dentro da sessão vira o modo `/bigtech:eficacia --sessao` (`--off`, `--status`, `--tick`), com o procedimento em `skills/eficacia/references/sessao.md`. O estado segue em `~/.config/olhe_agentes/<projeto>/`. As skills passam de 16 para 15.

### Removed

- **Skill `olhe_agentes`.** Use `/bigtech:eficacia --sessao`. Sessões com tick antigo armado (`/bigtech:olhe_agentes --tick`) param no próximo tick; ligue de novo pelo comando novo.

## [2.1.2] - 2026-11-29

Descriptions dos agents mais curtas e CI seletivo. Sem mudança de comportamento, de corpo nem de ferramentas dos agents.

### Changed

- **Descriptions dos 71 agents em inglês telegráfico.** O Claude Code avisava que a soma das descriptions passava do teto de 15 mil tokens: eram 57.491 caracteres de texto (cerca de 14,5 mil tokens pela estimativa). Reescritas em inglês, sem artigos e preposições desnecessárias e sem as frases de enchimento, somam 40.258 caracteres (cerca de 10 mil tokens), ou 41.323 contando a chave `description:` e as aspas. O gatilho "Use proactively when" fica em 63 agents, as fronteiras "NOT for … (agent)" foram preservadas, e o corpo e as saídas dos agents seguem em pt-br.

### CI

- **Seletivo contra o último verde.** O job `mudanca` compara a mudança com o último commit do próprio ramo cujo CI fechou verde, e não mais com o commit anterior ao push (`github.event.before`). Sem verde no ramo, compara com o ramo principal (PR ou push de outro ramo); no principal sem verde, em tag e em `workflow_dispatch`, roda tudo. Se a API falhar, a base fica vazia e o CI roda tudo.
- **Fail-fast nas matrizes.** A primeira falha cancela o resto da matriz de SO (`test`) e da matriz de contêineres (`test-distros`).

## [2.1.1] - 2026-11-24

Correção de eficácia e documentação. Sem mudança de agents, skills ou hooks.

### Fixed

- **Timer da `eficacia` em pasta fixa.** O `vigia.sh instalar` copia `vigia.sh` e `limpa_texto.py` para `${XDG_DATA_HOME:-$HOME/.local/share}/bigtech-eficacia` (modo 700) e grava nela um `VERSAO` com a versão do plugin. O service do systemd aponta para essa cópia, e não mais para a pasta da versão, que muda a cada atualização e é apagada depois. Os hooks continuam no plugin. `status` e `check` avisam `timer com copia da versao X` quando a cópia é mais velha que o plugin; a cópia no timer não avisa. `remover` mostra e apaga só os arquivos da cópia e do timer. Para atualizar a cópia depois de atualizar o plugin, rode `vigia.sh instalar` de novo.

### Docs

- **README (EN e PT) com como atualizar e instalar.** Três subseções novas: instalar pelo `/plugin` dentro da sessão, como atualizar (o update do `bigtech@petrinhu` sempre; o do `bigtech-completo@petrinhu` só para quem tem o pacote) e como ligar a `eficacia` (opcional), com o aviso de reinstalar o timer depois de atualizar.
- **`.claude/CLAUDE.md` interno** com a versão 2.1.1 e a linha de base da última tag publicada (`v2.1.0`).

## [2.1.0] - 2026-11-24

Release de eficácia: o máximo de trabalho útil pelo menor gasto. A constelação segue com **71 agents**; as skills passam a **16**, com a nova `eficacia`. O `hooks/hooks.json` passa a ter **12 entradas em 6 eventos** (SessionStart, UserPromptSubmit, PreToolUse, PermissionRequest, Stop e PostToolUse), servidas por **10 scripts**: os 7 em Python de antes e 3 em bash da `eficacia`. Entram também o piso de testes e as regras de trabalho pesado, orquestração, publicação e deploy seguro nos agents, nas skills e nos manuais.

### Added

- **Skill `eficacia`.** Aplica às sessões do Claude Code a conta Eficácia = Disponibilidade × Produtividade, em três modos: `--gerente` (uma sessão exclusiva de gerência, que só age no desvio), `--projeto` (a sessão de projeto se autogerencia, com pré-voo antes de o usuário sair, "enfileire e siga" e relato por exceção) e `--status` (disponibilidade, minutos em espera, tokens e entregas por sessão nas últimas 24 h). A referência traz a matriz de 3 classes de decisão, os detectores verificados e a verificar e a dieta de gasto da gerência.
- **Vigia sem modelo, por timer do sistema.** O `skills/eficacia/bin/vigia.sh` roda sem modelo de IA e offline. O `check` lê os JSONs de sessão e a hora da última mudança dos transcritos, marca cada sessão como ocupada, esperando resposta, travada, morta ou em parada ordenada, grava a passada no `log.tsv` e avisa só o desvio novo, no celular pareado pelo KDE Connect ou na área de trabalho. O `instalar` cria e liga o `bigtech-eficacia.timer` do `systemd --user` (a cada 5 min por padrão, com prioridade mínima), só com o sim do usuário; o `remover` desliga e apaga o timer e o serviço.
- **Trava "líder dormindo", com três hooks novos.** `vigia.sh dormir` liga a bandeira e `vigia.sh acordar` a apaga. Com ela, o hook PreToolUse de `AskUserQuestion` (`hook_lider_dormindo.sh`) nega a pergunta e a grava na fila; o hook PermissionRequest (`hook_permissao.sh`) nega o pedido de permissão e o grava na fila; e o hook Stop (`hook_fim_turno.sh`) bloqueia uma vez o fim do turno e manda a sessão trocar de trabalho (as três saídas do item a seguir), liberando na tentativa seguinte, sem laço. Sem a bandeira, os três saem em silêncio. A negação da pergunta foi verificada ao vivo em 24/11/2026.
- **Três saídas quando a fatia depende da resposta.** Com a pergunta à espera do usuário, a sessão (1) pega um item que não dependa dela, pela coluna Pré-requisito do `TODO.md`; (2) se a escolha for reversível, segue a opção recomendada num ramo próprio, sem merge, sem push no main e sem tag, para o usuário aprovar ou descartar depois, e nunca com o que é irreversível; (3) se nada sobrar, para. O motivo do hook Stop cita essas saídas.
- **Fila, `registrar` e resumo ao acordar.** A pergunta e o pedido de permissão barrados vão a `fila.md`, com hora, sessão e opções, gravados com `flock` para várias sessões ao mesmo tempo. `vigia.sh registrar "<texto>"` anota a decisão de C-level em `decisoes_clevel.md`. Com a bandeira, o `check` não avisa o celular e grava os desvios em `desvios_noite.md`. `vigia.sh acordar` mostra tudo agrupado por sessão e move os três arquivos para `arquivo/<data-hora>/`, sem apagar nada.
- **Bandeira automática pela tela bloqueada.** Com a tela bloqueada há mais de `bandeira_auto_min` minutos (padrão 30, lido pelo `loginctl`), o `check` liga a bandeira sozinho; no desbloqueio, apaga só a bandeira automática e roda o `acordar`. A bandeira manual nunca se apaga sozinha, e `"bandeira_auto_min": 0` desliga a automática.
- **Proteções da `eficacia`.** Um sanitizador único, `bin/limpa_texto.py`, tira todo caractere de controle, inclusive escape de terminal e override bidi, antes de qualquer texto chegar à fila, às decisões, aos desvios ou à tela do `acordar`. O `vigia.sh status` conta as entregas com `git` endurecido (sem fsmonitor, hooks nem verificação de assinatura) e só em `.git` do próprio usuário. Todo campo numérico é validado antes da aritmética do bash. Os testes ficam em `skills/eficacia/tests/`.
- **Deploy seguro** em `release-manager`, `devops-sre`, `proj_software` e `proj_jogo`: smoke curto depois do deploy, com rollback automático depois de duas falhas seguidas; erro em produção vira aviso ao usuário; o Dependabot abre a atualização de segurança, o CI a testa e o usuário aprova; a parte pela metade sobe desligada, atrás de uma chave de recurso; o ramo de cada parte dura no máximo um dia. (EFIC-2)
- **Máquina compartilhada por vários agentes.** A seção 11 de `docs/principles/hardware-resource-limits.md` traz um trabalho pesado por vez numa trava única, núcleos reservados ao sistema, teto de memória e de processos por trabalho, ajustável por projeto, prioridade mínima para agente, a publicação fora da fila e espera sem laço. Os 16 agents que planejam ou rodam build, suíte, teste de navegador e contêiner ganham o resumo dela, e o `docs/principles/anti-patterns.md` ganha "Diagnóstico e testes". (EFIC-1)
- **Ordem de serviço e entrega.** Os 12 C-levels ganham "Ordem de serviço": decidem e escrevem a ordem fechada, sem editar arquivo. Os 59 operacionais ganham "Entrega": entregam o SHA no ramo e param, pausam num ponto limpo e relatam curto. `bigtech`, `proj_software` e `proj_jogo` ganham orquestração, verificação seletiva (uma verificação não pode custar mais que a mudança que ela confere) e publicação uma parte por vez. (EFIC-1)
- **Build nativo (C/C++, CMake, Qt)** nos 11 agents de engenharia que compilam ou planejam código nativo e em `proj_software` e `proj_jogo`: ccache comum às worktrees, build fora da árvore, ctest seletivo pelo grafo do CMake, widget Qt offscreen no host e pacote só na tag. (EFIC-1)
- **CI: push só de docs pula os testes.** O job `mudanca` compara o push com a base e pula os testes quando só mudaram arquivos que nenhum teste nem portão lê; o job novo `privacidade` roda o `validate_plugin.py` em todo push, e o gitleaks segue sem filtro. A execução de tag nunca é cancelada. (EFIC-1)

### Changed

- **Piso de testes.** Teste só para lógica de produto. Com CI na nuvem, o CI é o portão, uma vez, depois do push; sem ele, o pré-CI seletivo é o portão. Mutação, sabotagem, auditoria e portão local novo ficam só para segurança, privacidade e deploy irreversível. Agents, skills e os manuais `TESTES`, `AUDITORIAS` e `CONTRACT` passam a dizer isso. A `tab_pendencias` deixa de injetar itens de teste e auditoria e de criar `TESTES.md` e `AUDITORIAS.md` por padrão (o `--add_tests_audit` os acrescenta a pedido), e o item passa a concluído quando o CI do ramo fica verde. (PISO-1)
- **CI do próprio plugin.** No job de testes, o Ubuntu roda só o `preci.sh`, e os passos de portão ficam no Windows; os contêineres Debian, Fedora e Arch rodam só na tag; saem os testes que só conferiam texto, contagem ou paridade de documentação, e os de lógica dos hooks ficam. O `preci.sh` fica com os 9 portões do CI e deixa de ser exigido antes do push. (PISO-1)
- **Merge por agente operacional.** Na "Entrega" dos agents e nas skills `bigtech`, `proj_software` e `proj_jogo`, o merge no principal passa a ser feito por um agente operacional, e o main revisa.
- **Lembrete por turno em no máximo 2 linhas.** O `bigtech_reinforce.py` injetava 942 caracteres a cada prompt no modo classificado e 877 no roteamento; agora cada um cabe em 2 linhas e 240 caracteres. O texto longo fica só no SessionStart, uma vez por sessão. (EFIC-2)
- **`olhe_agentes` cede ao timer.** Com o `bigtech-eficacia.timer` ativo, o `--on` não arma o tick de 5 minutos e sugere `/bigtech:eficacia --gerente`, para não haver dois ciclos.
- **Opções com `--` em quatro skills.** `/bigtech:eficacia --gerente|--projeto|--status`, `/bigtech:olhe_agentes --on|--off|--status`, `/bigtech:manter_ligado --on|--off|--status|--limpar` e `/bigtech:watchcode --on|--off|--status`. A forma antiga, sem `--`, continua aceita.
- **Agents de leitura.** `internal-auditor` e `revisor-textual` ficam só com ferramentas de leitura (o auditor também com WebFetch e WebSearch), sem Edit, Write nem Bash, no effort do grupo; o `linux-diag` ganha `effort: low` e mantém o Bash só para leitura. (EFIC-1)
- **Rito irreversível de 7 fases** só para login, permissão, token, segredo, apagar dado, schema de banco e rotação de chave, nos agents, nas skills e no `DEPLOY_CHECKLIST`; no `devops-sre`, também para firmware gravado em aparelho, sistema embarcado e contrato externo final. (EFIC-1)
- **Manuais em `docs/house`** sincronizados com o vault (`sync_house.py --write`, HMAC): piso de testes, trava com fila e teto, ordem de serviço, ramo de um dia, smoke com rollback e os agents de leitura no ORG. (PISO-1, EFIC-1)
- **Contagens e portões.** 16 skills no README, no LLM.md e no portão de drift (`EXPECTED_SKILL_COUNT` de 15 para 16); o smoke offline espera 12 hooks na forma exec, com `python3` ou `bash`.
- **Documentação.** O README (EN e PT) lista os hooks novos; o PRIVACY descreve o que o vigia lê e grava e o aviso ao celular; o SECURITY descreve os hooks novos, o timer permanente, o sanitizador e como desligar tudo.

## [2.0.0] - 2026-11-20

Release de consolidação do plugin. A constelação passa a ter **71 agents** (12 C-level e 59 operacionais) e **15 skills**. Esta versão absorve o bloco `[Unreleased]`, que estava sem tag: a versão 0.2.1 nunca foi publicada. Campanha 2026-08-16 fechada, tag de marco: [campanha/2026-08-16-fechada](https://github.com/petrinhu/bigtech_plugin/releases/tag/campanha/2026-08-16-fechada). Índice dos relatórios: [docs/campanha/README.md](docs/campanha/README.md).

### Breaking

- **`AGENTS.md` virou `LLM.md`.** Não há arquivo de ponte. Ferramentas que procuravam `AGENTS.md` sozinhas (Codex, Cursor e outras) deixam de encontrá-lo; atualize as referências.
- **Suporte ao Grok saiu do plugin.** Saem a seção de instalação do Grok, o selo "Grok-compatible" e as instruções de Grok de README, LLM.md, documentação, scripts e testes. O plugin passa a ser só para Claude Code. As entradas antigas deste changelog continuam citando o Grok como histórico.

- **`github-gossips` saiu do plugin.** Continua disponível fora do plugin; o plugin não registra mais o servidor dele. O `pubmed` saiu do bundle `bigtech-completo`.

### Added

- **Pacote `bigtech-completo` com o aviso de dependência.** Traz o `bigtech` mais `playwright`, `superpowers`, `frontend-design` (marketplace `claude-plugins-official`). Sem o marketplace adicionado antes, o pacote fica instalado e não carrega. Recusar as dependências é instalar só o `bigtech`. O aviso aparece no README (EN e PT), no LLM.md e na descrição do painel. (CONS-16)
- **Aviso de dependência no início da sessão.** O hook `bigtech_session_init` mostra só as dependências recomendadas que faltam, nomeando cada uma. (CONS-14)
- **Três skills novas:** `watchcode` (vigia journal e coredumps e captura crashes), `manter_ligado` (só Linux com systemd), `olhe_agentes` (monitor de agents). (CONS-09W, CONS-09G, CONS-09S)
- **20 agents novos:** o time de desenvolvimento de jogos (entre eles `gameplay-engineer`, antes `gameplay_engineer`), os agents médico-periciais e jurídicos, o pedagógico, o literário e os de diagnóstico. (CONS-06, CONS-07)
- **Skills que chamam os agents entram no plugin:** `dr-advogado`, `dr-medico-perito`, `dr-medico-psiquiatra`, `dr-medico-trabalho`, `learning-designer`, `pericia-medica`, `proj_jogo` e `suporte-linux`. (CONS-09)
- **Skill `tab_pendencias` de volta ao plugin**, sob Apache-2.0, com a escrita de estado endurecida (inbox, journal, lock e sync recusam symlink e diretório alheio). Desfaz a remoção descrita no bloco anterior. (CONS-05, CONS-05S)
- **Manuais em `docs/house/`**, cópia única do vault com transformação só de privacidade, e a regra de que as instruções do usuário prevalecem sobre o plugin. (CONS-10, CONS-04A)
- **Ícone do plugin** pelo art-director. (CONS-11A)

- **BT-8: evals offline de roteamento `/bigtech`.** Suite em `evals/bigtech_routing/` (`cases.json` CASE-A..D + portes, `run_evals.py` stdlib, README). Política pós-BT-5: perfis `early|scale|bigtech`, piso early, nunca `solo` como perfil, headcount peso 0, criticidade eleva agents (CISO/CLO). Gate no `scripts/preci.sh` e no CI multi-OS (`python3 evals/bigtech_routing/run_evals.py`). Não substitui eval LLM real; é harness de política de classificação.
- **BT-7: gate de drift semântico.** Registry/agents/skills alinhados; falha no CI/`preci` se o inventário canônico divergir do pacote.
- **BT-4: CI multi-OS no GitHub Actions.** Matrix ubuntu/windows + containers debian/fedora/arch + gitleaks; smoke offline e gates de campanha.
- **BT-1: ADR de fonte da verdade (SoT).** Classificação dual-authority e critério de o que é produto vs overlay pessoal.
- **BT-2: manuais da casa em `docs/house/`.** Sync dos 10 manuais canônicos do vault para quem consome o plugin sem vault local.
- **BT-6: inventário dual-authority + plano de cutover.** CSV/MD de inventário e plano de cutover opcional de `~/.claude` (canário; sem cutover automático na campanha).
- **BT-9: branch protection em `main`.** Gates de CI obrigatórios no remoto GitHub.
- **Docs de campanha.** Relatórios PHASE 0, verificações BT-0..BT-9, TST-BT-1, AUD-BT-1 em `docs/campanha/` (índice no README da pasta).

### Changed

- **Contagens e roteamento:** 71 agents, 15 skills, com o roteamento do Cósimo e os evals alinhados. (CONS-12, CONS-12C)
- **Versão 2.0.0** em `plugin.json`, `marketplace.json` e no `bigtech-completo`. (CONS-16)
- **`model: inherit`** nos agents: quem despacha escolhe o modelo, dentro das regras do usuário.
- **Padrões que mudam para todos** (decisões do líder): TDD em código de comportamento, sem número-meta de cobertura; biblioteca, modelo, extensão e navegador só com permissão; sem captura da tela nem navegador na sessão viva; sem emoji em modelos de documento; saídas de escape do `tdd_guard` removidas da mensagem ao modelo. (CONS-15)
- **Hook do `tab_pendencias`:** um só lembrete de `TODO.md`, sem comando inexistente. (CONS-14, CONS-14A)

- **BT-5: porte arquitetural sem solo/headcount (piso early).** Valores canônicos de porte = `early | scale | bigtech`. Headcount/capacity humana é nota auxiliar, não valor de `--porte` nem de `.bigtech-porte`. Skill `/bigtech`, hooks `bigtech_porte_reminder`/`bigtech_reinforce`, Cosimo, `docs/ORG.md`, `pipeline_release_1.0`, `lideranca_pipeline_release`, mapeamento em `/proj_software` e `/tab_pendencias` alinhados. Alias deprecado: `--porte solo` e marcador legado `porte=solo` normalizam para `early` (hooks expõem `early` sem reescrever o arquivo). Pipeline-Sprint renomeado operacionalmente para Pipeline-Early (early minimalista).
- **BT-3: host git só GitHub.** `origin` -> `github.com/petrinhu/bigtech_plugin`; remoção de `.forgejo` e purga operacional de Codeberg/Forgejo/Woodpecker em paths de produto e install.

### Fixed

- **`proj_software`: cópia do plugin alinhada à decisão do líder de 2026-08-18.** A thread principal nunca codifica, em nenhum nível (S0 incluído); a cópia do plugin ainda dizia "Main thread codifica direto" em S0, "main thread + 2-3 sob demanda" em S1 e mandava o deploy para a main thread no S1. Agora `skills/proj_software/SKILL.md` é cópia integral da versão global, e o plugin passa a ser a fonte única dessa skill.
- **`tab_pendencias_reminder`: fim do lembrete duplicado quando o produto standalone está ligado.** O `tab_pendencias` virou produto standalone (repo próprio, GPL-3.0) e o motor de sinais dele reescreveu, em 2026-08, os gatilhos 1 (CRIAR) e 2 (STALENESS) que nasceram neste hook em 2026-06. Com os dois registrados, cada `SessionStart` e cada `UserPromptSubmit` emitiam **duas** mensagens de mesmo teor. Agora o hook detecta se o produto está registrado nas settings do usuário e, nesse caso, **cede a ele os gatilhos 1 e 2**, mantendo só o que o produto não tem: o carimbo de sessão (3) e o nudge de tempo de sessão (4). Instalação **só-plugin** (sem o produto) mantém o comportamento legado integral. Override: `BIGTECH_TAB_REMINDER=full` (nunca cede) / `off` (não emite nada) / `auto` (padrão). Duas lacunas conhecidas da cessão estão documentadas no cabeçalho do hook em vez de perdidas em silêncio: projeto com `.bigtech-porte` fora de repo git, e `TODO.md` defasado sem nenhum item ⏳/🔄.
- **Privacidade na árvore:** `scripts/sync_house.py` e o portão de `docs/house` não carregam caminhos nem nomes pessoais. (CONS-04B)
- **`docs/principles/anti-patterns.md`:** a regra de amend local foi trocada por "sem reescrever commit; correção em commit novo". (CONS-17)

### Removed

- **Suporte ao Grok** (ver Breaking).
- **Remoção de `skills/tab_pendencias/`** descrita no bloco anterior: revertida; a skill volta ao plugin (ver Added).

### Verified (campanha)

- **TST-BT-1:** revalidação da suite de campanha - PASS.
- **AUD-BT-1:** auditoria de campanha W7 - APROVADO 96/100; sem cutover de `~/.claude`.

## [0.2.0] - 2026-06-21

Release de agnosticismo de sistema operacional (Linux, macOS e Windows nativo) e da política de ferramenta ausente como doutrina transversal. **As contagens não mudam: a constelação segue em 51 agents e 4 skills** (badges inalterados). Novo arquivo no pacote: `bin/python3.cmd` (shim de referência para Windows).

### Added

- **Shim `bin/python3.cmd` para Windows nativo.** Arquivo de referência que encaminha o comando `python3` para `py -3` (e, em falha, para `python`), cobrindo o caso do instalador do python.org, que provê `python`/`py` mas não garante o nome `python3` exigido pelos hooks. O usuário coloca o shim num diretório do PATH (ex.: `%LOCALAPPDATA%\Microsoft\WindowsApps`); o Python da Microsoft Store já registra o alias `python3` e dispensa o shim.
- **Doutrina "política de ferramenta ausente" (`docs/principles/missing-tool-policy.md`) propagada como regra transversal dos agents.** Híbrido por risco: o agent detecta o SO e autoinstala ferramentas FOSS de userland sem privilégio (`pip`/`uv`, `cargo`, `npm`/`pnpm`, binário no `$HOME`) ou oferece via AskUserQuestion as que exigem `sudo`/gerenciador do sistema, e **nunca recusa uma tarefa por falta de ferramenta** (a única não-execução é a recusa explícita do usuário, que pausa só aquele passo). O arquivo é autolistado no `SessionStart` pelo glob `principles/*.md`, então a doutrina entra em contexto no início de toda sessão. Fonte única do protocolo; o `docs/TOOLING.md` permanece como catálogo do comando de cada ferramenta.
- **Guia de instalação e dependências por SO, para usuários e para o LLM.** O `README.md` (EN+PT) ganha a nota "Pré-requisitos por SO" na seção de instalação; o `AGENTS.md` (EN+PT) ganha a seção "Dependências e instalação por OS" dirigida ao agente instalador; e a página `Instalacao` da wiki (EN+PT) ganha o "Passo 0: pré-requisitos por sistema operacional", em registro didático para iniciante. Os três cobrem o pré-requisito-chave: **`python3` resolvível no PATH**, com o caminho por SO - Linux (quase sempre presente; senão `apt`/`dnf`/`pacman`/`zypper`), macOS (`xcode-select --install` ou `brew install python`) e Windows nativo (Microsoft Store que registra o alias `python3`; instalador python.org mais o shim `bin/python3.cmd` no PATH; ou WSL), sempre com verificação por `python3 --version`. Documentam também que as dependências companion (`superpowers`, `playwright`, `frontend-design`) são instaladas pelo próprio Claude Code (cross-OS) e que as ferramentas de runtime dos agents são tratadas automaticamente pela missing-tool-policy.

### Changed

- **Hooks declarados na forma exec com `command: "python3"`.** O `hooks/hooks.json` invoca os 6 hooks chamando o interpretador pelo nome `python3` (decisão de portabilidade), o que torna **`python3` resolvível no PATH** o único pré-requisito de sistema do plugin. As notas de Plataforma do `README.md` e da wiki (EN+PT) passam a explicitar esse pré-requisito e a apontar para o guia por SO, em especial a nota de Windows, em vez de afirmar que nenhuma configuração de SO é necessária.
- **Notas de portabilidade agnóstica de SO reforçadas nos docs.** O `docs/TOOLING.md` mantém a nota de portabilidade dos comandos (adaptar `apt`/`dnf`/`pacman`/`zypper`/`brew`/`winget`/`scoop`/`choco`, preferir cross-platform `pip`/`uv`, `cargo`, `npm`/`pnpm`) e as marcas "Linux-only" nas ferramentas mono-OS (perf, valgrind, heaptrack, strace/ltrace) com o equivalente de mac/Windows ou WSL. As páginas user-facing passam a deixar claro que a constelação roda em Linux, macOS e Windows nativo, com TDD e design visual incluídos.

## [0.1.16] - 2026-06-20

Release de currency das ferramentas declaradas no frontmatter dos agents. **Nenhuma contagem muda: a constelação segue em 51 agents e 4 skills** (badges inalterados). Só a linha `tools:` de cada agent foi tocada; `claude plugin validate --strict` continua verde.

### Changed

- **Currency de ferramentas nos 51 agents - alinhamento com a tools-reference oficial do Claude Code.** A ferramenta `TodoWrite` (desabilitada por padrão desde a v2.1.142) foi substituída pelo quarteto `TaskCreate`/`TaskGet`/`TaskList`/`TaskUpdate`, e a `TaskOutput` (depreciada; a doc orienta "Prefer Read") foi removida. Achado da auditoria de conformidade contra a documentação oficial. A alteração é restrita à linha `tools:` do frontmatter de cada agent: nenhuma capacidade some, apenas passa a ser declarada com os nomes vigentes; o corpo dos agents, o roteamento dos C-level e as contagens (51 agents, 4 skills) seguem intactos.

## [0.1.15] - 2026-06-20

Release de frescor da tabela de pendências. **Não há novo agent nem nova skill: as contagens seguem em 51 agents e 4 skills** (badges inalterados). O frescor entra como **convenção** (status mecânico no commit, reordenar à parte), não como ferramenta: **o toolkit de git hooks de sincronização não foi incluído nesta release**.

### Added

- **Convenção "Frescor da TODO.md em commits" embarcada nos 12 agents de implementação.** Os agents `backend-engineer`, `frontend-engineer`, `mobile-engineer`, `embedded-firmware-engineer`, `hardware-engineer`, `software-architect`, `tech-lead`, `devops-sre`, `data-engineer`, `ml-engineer`, `applied-ai-engineer` e `qa-engineer` passam a declarar a regra: ao commitar trabalho que fecha ou avança um item da tabela de pendências (`TODO.md`), citar o ID do item (ex.: `V-12`, `F1.4`) na mensagem do commit (corpo ou footer do Conventional Commit) e tocar a coluna `Status` no mesmo commit (implementação entregue vira `🔍 Pendente verificação`, NUNCA `✅` direto; `✅` só após a onda de teste/auditoria). Marcar status é edição manual de uma célula e nunca dispara o time de agents.
- **Seção "Frescor" e INBOX na skill `tab_pendencias`.** A `SKILL.md` ganhou a seção "Frescor: manter a tabela viva no sprint", que separa as duas operações de naturezas opostas - sincronizar status (mecânico, barato, frequente, no commit) e reordenar (julgamento, caro, raro, só via `--reorder` quando um input de priorização muda) - mais a subseção INBOX (captura imediata de trabalho novo em 1 linha, drenada pelo `--create`/`--reorder`; arquivo-por-descoberta em `inbox/` sob worktrees paralelos; conflito resolvido sempre por união). Reforça que a convenção vale no `TODO.md` de projeto, não no hub agregador.
- **Documento `docs/tabela-pendencias-frescor.md`.** Novo doc de governança (Diátaxis: explanation + reference) que registra a causa-raiz da defasagem, a distinção status (mecânico) vs prioridade (julgamento), o Definition of Done de status (implementação entregue → `🔍 Pendente verificação`; `✅` só pós-teste/auditoria), a INBOX e uma escada de escalonamento opcional apresentada de forma genérica (aviso de frescor no CI, rotina agendada determinística, fonte-da-verdade em issues do repositório), cada camada condicional a evidência de que o mínimo falhou. README e `AGENTS.md` (EN e PT) passam a citar a convenção de frescor onde documentam a skill `/tab_pendencias`, com link para o novo doc.

### Changed

- **Fiação do `visual-design-director` nas tabelas de delegação de Capitolino/CPO e Caetano/CTO.** O agent de design visual (introduzido na 0.1.14) passa a constar explicitamente nas tabelas de delegação dos dois C-level que o acionam: Capitolino (CPO) para o design da Fase 3 e Caetano (CTO) para o handoff de implementação. Ajuste de consistência entre o catálogo e o roteamento dos C-level; nenhuma contagem muda.
- **Mensagens do hook `tab_pendencias_reminder` refinadas.** Os avisos passam a distinguir com clareza as duas ações: **atualizar o `Status`** (mecânico, barato, faça você mesmo no commit que fecha o item) versus **reordenar a tabela** (julgamento do time, só com input de priorização novo). O comportamento do hook não muda - continua somente-leitura e fail-open, só lembra, nunca bloqueia nem reordena -, apenas o texto fica alinhado à convenção de frescor.

## [0.1.14] - 2026-06-20

### Added

- **Novo agent `visual-design-director` (Diretor de Design Visual).** Operacional (cor azul), na família Produto/UX e Design. Conduz design visual de **alta fidelidade renderizado**: pesquisa tendências do domínio, faz brainstorm dirigido (uma pergunta por vez, opções A/B/C), escreve mockups HTML/CSS com conteúdo real do produto e os **abre no navegador do usuário**, itera por seção via screenshot (paleta, navegação, componentes, tabelas, gráficos, estados, tela a tela) e entrega spec versionada em `docs/` (tokens light+dark com hex, decisões e por tela) mais o handoff. Reporta a Capitolino/CPO (design, Fase 3) e a Caetano/CTO (handoff). Distinto do `ux-ui-designer` (jornada, IA, wireframe, design-system textual) e do `art-director` (identidade visual, mood board, style guide); aqui é pixel renderizado e validado no browser. Complementa ux-writer, ux-researcher e accessibility-specialist; delega a implementação ao `frontend-engineer`. Acionável pela skill `/bigtech` quando o porte do projeto pede design dedicado.
- **Nova skill `/visual-design-director`.** Atalho que delega ao subagent homônimo para design visual de alta fidelidade renderizado.
- **A constelação passa a ter 51 agents e 4 skills.** Os operacionais sobem de 38 para 39 (a família Produto/UX e Design vai de 7 para 8) e as skills de 3 para 4. Os badges do README (`agents-51`, `skills-4`), o catálogo de agents (README), o `AGENTS.md` (EN e PT) e a constelação no `docs/ORG.md` foram atualizados. As 3 skills de orquestração (`/bigtech`, `/proj_software`, `/tab_pendencias`) seguem como pontos de entrada principais; `/visual-design-director` é a 4ª skill, no formato de atalho de agent.

## [0.1.13] - 2026-06-17

### Changed

- **`tab_pendencias_reminder` vira detector de defasagem da tabela.** Antes o hook só lembrava de criar o `TODO.md` (via `/tab_pendencias --create`) num projeto classificado (`.bigtech-porte`) mas sem a tabela. Agora, com a tabela presente, ele mede a defasagem real rodando `git` em modo somente-leitura: conta quantos commits e quantos dias se passaram desde o último toque no `TODO.md` e avisa quando os limiares são ultrapassados. O lembrete histórico de criar a tabela continua igual. O hook nunca reordena a tabela sozinho (reordenar exige o time de agents da skill `/tab_pendencias`); tudo é fail-open (qualquer erro não avisa e nunca bloqueia). O número de hooks não muda (continuam 6; o badge `hooks-6` permanece).
- **Wiring do hook em `UserPromptSubmit`.** Além do `SessionStart`, o `tab_pendencias_reminder` passa a disparar também em `UserPromptSubmit` para dar, após uma sessão longa com `TODO.md` presente, um nudge único de higiene (revisar e reordenar a tabela).

### Added

- **Config opcional `.tab-staleness.json` na raiz do projeto.** Ajusta os limiares do detector de defasagem (defaults embutidos): `commits` e `dias` para o gatilho de staleness, `modo` (`"e"` exige os dois limiares, `"ou"` basta um), `horas_sessao` para o nudge de sessão longa e `off: true` para desligar os gatilhos de staleness e de sessão (o lembrete de criar a tabela continua ativo).
- **Testes da nova lógica do hook.** A suíte de testes do `tab_pendencias_reminder` foi reescrita para cobrir os três gatilhos (criar, staleness por `git`, nudge de sessão longa), a leitura da config `.tab-staleness.json` e os caminhos fail-open. A suíte total passou a ter 141 testes (os testes do hook antigo foram substituídos pelos 15 da reforma).

## [0.1.12] - 2026-06-17

### Fixed

- **Fail-open dos três reminders de sessão quando o `stdin` não é um dicionário.** Os hooks `bigtech_porte_reminder.py`, `tab_pendencias_reminder.py` e `bigtech_session_init.py` tratavam um payload de `stdin` não-dict (lista, número ou JSON malformado) como erro e saíam com código 1, gerando ruído de "hook error" no terminal; agora absorvem o caso e seguem o turno sem interromper. Achado da auditoria de corretude dos hooks.
- **`conftest.py` aninhado classificado como código de produção.** A heurística que distingue arquivo de teste de arquivo de produção marcava um `conftest.py` fora da raiz de testes (em subdiretório aninhado) como produção, fazendo o `tdd_guard` bloquear indevidamente a edição no modo TDD; a classificação passa a reconhecê-lo como suporte de teste.
- **Falso-bloqueio do `tdd_guard` por erro de I/O.** Uma falha ao ler ou gravar o estado do TDD (arquivo de estado inacessível, permissão negada) podia ser interpretada como ausência de teste vermelho e barrar a escrita de produção; o guard passa a fazer fail-open diante de erro de I/O, permitindo a edição em vez de travar o trabalho.
- **Falsos positivos do regex de roteamento do `bigtech_reinforce`.** O padrão que detecta ativação por linguagem natural para `/bigtech` casava trechos que apenas continham a substring (por exemplo dentro de outra palavra), roteando pedidos que não eram de ativação; o regex foi ancorado para casar só a intenção real. Achado da mesma auditoria.

### Added

- **Testes para os caminhos de falha antes sem cobertura.** A suíte ganhou casos para o fail-open dos reminders com `stdin` não-dict, a classificação do `conftest.py` aninhado, o fail-open do `tdd_guard` por erro de I/O e os limites do regex de roteamento, fechando as lacunas apontadas pela auditoria de corretude dos hooks.
- **Aviso de segurança no README (EN+PT) sobre o `tdd_runner`.** A seção de Segurança/Security explicita que o modo TDD é opt-in (só liga com `.claude/tdd-guard.json` presente) e que, quando ligado, o `fast_command`/`test_command` do projeto é executado como comando de shell após cada edição; orienta a tratar esse arquivo como código confiável e a não ativar o modo TDD em repositório de terceiro não-confiável. Linha equivalente espelhada no `SECURITY.md`.

## [0.1.11] - 2026-06-17

### Added

- **Campos `$schema` e `displayName` no `.claude-plugin/plugin.json`.** O `$schema` (`https://json.schemastore.org/claude-code-plugin-manifest.json`) habilita autocomplete e validação do manifesto no editor; o `displayName` (`"Bigtech"`) é o nome legível exibido no seletor `/plugin`. Ambos os campos são opcionais e não afetam o carregamento do plugin.

### Changed

- **Campo `$schema` do `.claude-plugin/marketplace.json` corrigido.** Antes apontava para `https://anthropic.com/claude-code/marketplace.schema.json`, uma URL que não resolvia; agora usa o schema canônico do SchemaStore (`https://json.schemastore.org/claude-code-marketplace.json`). O Claude Code ignora esse campo em runtime; o ganho é autocomplete e validação no editor. Ajuste cosmético e não-breaking, fruto da auditoria de conformidade contra os parâmetros oficiais da Anthropic (o validador `claude plugin validate --strict` já passava).

## [0.1.10] - 2026-06-16

### Added

- **Seção "Direção de design distintivo" no agent `frontend-engineer`.** Os princípios da skill `frontend-design` da Anthropic (pensar tom, tipografia, cor, motion, composição e fundos antes de codar; recusar o look genérico de IA) passam a estar embarcados no corpo do agent, porque um subagent não invoca skill nativamente. Aplicam-se sempre que a tarefa cria ou redesenha interface visível, em conjunto com os cuidados de performance, acessibilidade e responsividade (não como troca).

### Changed

- **README (EN+PT) passa a recomendar a skill `frontend-design` da Anthropic para trabalho de UI.** Quando a constelação constrói ou reformula interface (`ux-ui-designer`, `art-director`, `frontend-engineer`, `accessibility-specialist`), a skill ajuda a produzir design visual distintivo em vez de padrões genéricos de template. Recomendação bilíngue (inglês internacional e pt-br), com link canônico para `https://github.com/anthropics/skills` e os comandos `/plugin marketplace add anthropics/skills` + `/plugin install example-skills@anthropic-agent-skills`.
- **`AGENTS.md` e a wiki (Instalação) passam a recomendar a skill `frontend-design`.** A recomendação "instale se ainda não estiver instalada" entra junto das dependências sugeridas, em inglês e português, com os comandos de instalação a partir do plugin `example-skills` do marketplace `anthropic-agent-skills`. A página de wiki do agent `frontend-engineer` ganha o resumo didático da nova seção.

## [0.1.9] - 2026-06-14

### Added

- **Política "ferramenta ausente" canonizada.** Os manuais `TESTES.md` e `AUDITORIAS.md`, o catálogo da skill `tab_pendencias` (e os templates que ela gera) e a `SKILL.md` passam a declarar a regra: ao executar um teste (TST-*) ou auditoria (AUD-*) cuja ferramenta requerida não está instalada, o agente oferece instalá-la com a confirmação do usuário (via AskUserQuestion), nunca em silêncio e nunca pulando o item sem avisar.

### Changed

- **Portabilidade agnóstica de sistema operacional (Linux, macOS, Windows nativo ou WSL).** Os manuais e o `docs/TOOLING.md` passam a tratar detecção e instalação adequadas ao SO (apt/dnf/brew/winget/choco/scoop), preferindo gerenciadores cross-platform (pip/uv, cargo, npm/pnpm). O `README.md` e a wiki (Instalação, Uso) ganham nota de Plataforma e da política, em inglês e português.

## [0.1.8] - 2026-06-14

### Changed

- **README.md passa a recomendar o plugin companheiro `superpowers`.** A suíte de skills de engenharia da Anthropic é apresentada como complemento que se integra bem ao bigtech, com instrução de instalá-la antes do bigtech. A recomendação é bilíngue (inglês internacional e pt-br), com link canônico `https://claude.com/plugins/superpowers` e o comando `/plugin install superpowers@claude-plugins-official`.

## [0.1.7] - 2026-06-14

### Changed

- **Remediação completa da auditoria de 9 dimensões (31 achados).** Acentuação pt-br restaurada nos hooks, no `README-tdd.md`, nas skills e no catálogo de auditorias; índices dos manuais `AUDITORIAS.md` e `TESTES.md` reparados; `SECURITY.md` passa a refletir os 6 hooks de fato; em-dash de prosa removido do conteúdo distribuído. Sincronização com os fontes: a regra de porte "nunca rebaixa para solo / piso early" agora consta no Chief of Staff e nos agents, e a skill `tab_pendencias` ganhou o gate por complexidade.

### Added

- **Cobertura de testes dos hooks de governança e do `tab_pendencias_reminder`.** A suíte de testes cresceu para 97. CI com 8 gates, incluindo o `claude plugin validate --strict` oficial e a paridade de versão entre os manifestos (`plugin.json` == `marketplace.json`).
- **README e AGENTS.md bilíngues.** Ambos passam a trazer inglês internacional e pt-br no mesmo arquivo.
- **Acessibilidade dos docs.** Texto alternativo (`alt`) no badge de CI e alternativa textual aos diagramas Mermaid.
- **Releases formais retroativas 0.1.0 e 0.1.1.** Publicadas para fechar o histórico de tags do projeto.

## [0.1.6] - 2026-06-14

### Added

- **Hook `tab_pendencias_reminder` (SessionStart).** Lembra de gerar a tabela de pendências (`TODO.md`) via `/tab_pendencias` quando o projeto já foi classificado pelo `/bigtech` (marcador `.bigtech-porte`) mas ainda não tem a tabela. Sempre sai sem bloquear (só lembra). Agora são 6 hooks (badge `hooks 6` no README).
- **Pre-flight de tabela de pendências nos 50 agents.** Ao serem acionados, os agents checam o `TODO.md` na raiz: os C-level o exigem como pré-condição no mapa de ativação; os operacionais sinalizam caso falte e seguem com a tarefa.
- **Coluna Ferramentas no catálogo de auditorias** da skill `tab_pendencias` (ex.: lcov/gcov em AUD-COV).

### Changed

- **Pacote enxuto para distribuição.** Artefatos de construção e processo saíram do pacote público (agora gitignored, mantidos só localmente): `docs/superpowers/` (spec, template de higienização e relatório de auditoria, que continham nome do autor e wikilinks de exemplo) e os artefatos de planejamento `TODO.md`, `TESTES.md` e `AUDITORIAS.md` da raiz. Os manuais de governança em `docs/manuals/` permanecem. O distribuível passa a ter zero PII e zero wikilinks.

## [0.1.5] - 2026-06-13

### Fixed

- **Badge de release no README.** O badge de versão apontava para `v0.1.2` (não fora atualizado nos lançamentos 0.1.3 e 0.1.4). Na época passou a usar badge dinâmico de release no host anterior (legado, removido); o canônico é GitHub Releases.

### Changed

- **CI no runner lazy do host anterior.** O workflow de CI do host legado (removido) passou a rodar em pool lazy (carga flexível) após o runner standard ficar longos períodos em fila.

## [0.1.4] - 2026-06-13

### Changed

- **`AskUserQuestion` no `tools` dos 50 agents.** Todos os agents passam a declarar a ferramenta `AskUserQuestion` no frontmatter, corrigindo a inconsistência de o corpo já instruir "pergunte via AskUserQuestion" (regra de autoridade do líder supremo) sem a ferramenta estar disponível. Em foreground o agent pode perguntar ao usuário diante de dúvida ou decisão de alto valor; em background é no-op.

## [0.1.3] - 2026-06-13

### Added

- **Badges no README.** Conjunto curado em estilo `for-the-badge`: Claude Code, Python, licença, release, status de CI (vivo, via o CI do host da época; legado) e contadores de agents, skills e PRs.
- **Aviso de compatibilidade.** O README, o `AGENTS.md` e os 50 agents passam a destacar que o plugin é feito para o Claude Code (Anthropic) e que não há garantia de funcionamento em outros assistentes ou CLIs de código (por exemplo, Grok, Gemini CLI, GitHub Copilot CLI, OpenAI Codex, Cursor ou Aider).

## [0.1.2] - 2026-06-13

### Fixed

- **Conformidade 100% com `claude plugin validate --strict` e `claude plugin tag`.** Resolvidos os dois únicos avisos restantes do empacotamento.
- **`description` do marketplace.** Adicionado o campo `description` no nível raiz do `marketplace.json` (o aviso "No marketplace description provided" reprovava o `--strict`).

### Changed

- **`CLAUDE.md` da raiz renomeado para `DEVELOPMENT.md`.** Um `CLAUDE.md` na raiz de um plugin não é carregado como contexto e poluía o pacote distribuído (aviso do `claude plugin tag`); o conteúdo é doc de desenvolvimento/contribuição e segue versionado com nome honesto. As menções a "CLAUDE.md" nos manuais e skills são ao conceito genérico (o CLAUDE.md do projeto onde o plugin roda) e permanecem inalteradas.

## [0.1.1] - 2026-06-13

### Changed

- **Modelo de orquestração padronizado em `opus`.** Os agents orquestradores (Chief of Staff e COO) migram de `fable` para `opus`; agora os 50 agents usam `opus` (sempre o Opus mais recente, sem versão fixa). A orquestração roda em effort máximo (recomendado). O campo `model` continua modificável manualmente no cabeçalho de cada agent. Documentado no README.

### Fixed

- **CI verde.** Corrigidos 6 avisos do `ruff` (E402, E702, F841) nos testes dos hooks que reprovavam o workflow de CI do host anterior (legado, removido).

### Added

- Seção "Modelo de orquestração" no README e link para a Wiki do projeto.

## [0.1.0] - 2026-06-13

### Added

- **Constelação de 50 agents.** 12 C-level (CEO, CPO, CTO, CMO, COO, CISO, CDO, CAIO, CFO, CRO, CLO e Chief of Staff) e 38 operacionais cobrindo engenharia, dados e IA, produto, UX e design, gestão e pessoas, marketing, crescimento e receita, e suporte, docs, legal e i18n.
- **3 skills de orquestração.** `/bigtech` monta a constelação via Chief of Staff (classifica porte, escolhe a variante de pipeline e devolve o mapa de ativação); `/proj_software` toca o ciclo de vida de software em 5 macrofases com gatekeeper anti-over-engineering; `/tab_pendencias` cria a tabela de planejamento ordenada por valor (WSJF) e dependência (topológica).
- **Hooks de TDD.** `tdd_guard` (PreToolUse) e `tdd_runner` (PostToolUse) implementam o guard-rail do ciclo red, green, refactor, com opt-in por projeto.
- **Hooks de governança bigtech.** `bigtech_porte_reminder` (SessionStart) reavalia o porte do projeto e `bigtech_reinforce` (UserPromptSubmit) reforça o modo de operação e roteia ativação por linguagem natural.
- **Docs-bootstrap.** Hook `bigtech_session_init` (SessionStart) injeta o caminho dos manuais no contexto da sessão, avisa sobre incompatibilidade com o plugin `caveman` e sugere as dependências `playwright` e `superpowers` quando ausentes.
- **13 documentos de governança.** Manuais de organização, pipeline de release, liderança, ferramentas, contrato de qualidade, testes, agile, checklist de deploy, auditorias e princípios de arquitetura, higienizados para distribuição pública.
- **Marketplace `petrinhu`.** Distribuição via `/plugin marketplace add` e `/plugin install bigtech`, sob a licença Apache-2.0.

[0.2.0]: https://github.com/petrinhu/bigtech_plugin/releases/tag/bigtech--v0.2.0
[0.1.16]: https://github.com/petrinhu/bigtech_plugin/releases/tag/bigtech--v0.1.16
[0.1.15]: https://github.com/petrinhu/bigtech_plugin/releases/tag/bigtech--v0.1.15
[0.1.14]: https://github.com/petrinhu/bigtech_plugin/releases/tag/bigtech--v0.1.14
[0.1.13]: https://github.com/petrinhu/bigtech_plugin/releases/tag/bigtech--v0.1.13
[0.1.12]: https://github.com/petrinhu/bigtech_plugin/releases/tag/bigtech--v0.1.12
[0.1.11]: https://github.com/petrinhu/bigtech_plugin/releases/tag/bigtech--v0.1.11
[0.1.10]: https://github.com/petrinhu/bigtech_plugin/releases/tag/bigtech--v0.1.10
[0.1.9]: https://github.com/petrinhu/bigtech_plugin/releases/tag/bigtech--v0.1.9
[0.1.8]: https://github.com/petrinhu/bigtech_plugin/releases/tag/bigtech--v0.1.8
[0.1.7]: https://github.com/petrinhu/bigtech_plugin/releases/tag/bigtech--v0.1.7
[0.1.6]: https://github.com/petrinhu/bigtech_plugin/releases/tag/bigtech--v0.1.6
[0.1.5]: https://github.com/petrinhu/bigtech_plugin/releases/tag/bigtech--v0.1.5
[0.1.4]: https://github.com/petrinhu/bigtech_plugin/releases/tag/bigtech--v0.1.4
[0.1.3]: https://github.com/petrinhu/bigtech_plugin/releases/tag/bigtech--v0.1.3
[0.1.2]: https://github.com/petrinhu/bigtech_plugin/releases/tag/bigtech--v0.1.2
[0.1.1]: https://github.com/petrinhu/bigtech_plugin/releases/tag/bigtech--v0.1.1
[0.1.0]: https://github.com/petrinhu/bigtech_plugin/releases/tag/bigtech--v0.1.0
