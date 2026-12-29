# Consumo de tokens do plugin bigtech: plano final de redução

> **Tipo (Diátaxis):** Explanation + Reference (avaliação e plano). **Audiência:** o líder (seções 1, 2 e 4) e quem for executar (seções 3 e 7).
> **Escopo:** plugin bigtech 2.8.0 (71 agentes, 16 skills e os hooks) e a configuração de quem o usa. Substitui a primeira versão deste plano, não publicada. Junta quatro auditorias somente de leitura e quatro críticas independentes à primeira versão, de 29/12/2026.
> **Last-reviewed:** 2026-12-29 · **Owner:** mantenedor do projeto · **Estado:** aceito pelo líder em 29/12/2026; a onda 1 sai na versão 2.8.1 e as demais ainda não começaram a publicar. Economia realizada: zero.
> **Dados:** registros de sessão de uma única máquina, de 01/12 a 29/12/2026, só em números agregados, sem nome de pessoa ou de projeto nem conteúdo de sessão.

## 1. Resumo de uma tela

**Unidades.** **US$** é o custo que o próprio Claude Code grava nos registros, a preço de API. Não é a fatura da assinatura, mas separa modelo caro de modelo barato. **EE** (equivalente de entrada) soma os tokens com um preço único. M é milhão. **Despacho** é uma execução de um agente. **Hook** é um programa do plugin que roda num evento, sem modelo.

| Onde o gasto apareceu em dezembro | US$ | Parte | EE |
|---|---:|---:|---:|
| Conversa principal | 3.876 | 26% | 2.297 M |
| Agentes do plugin (3.600 despachos) | 8.016 | 55% | 4.433 M |
| Conselheiro (segundo modelo, consultado dentro desses despachos) | 2.772 | 19% | 520 M |
| **Soma: o que o plugin toca** | **14.664** | | 7.250 M |

A máquina inteira gastou US$ 18.721, contando os agentes de fora do plugin.

1. **O plugin, sozinho, corta pouco.** O que ele corta por construção (o corte em si já garante o ganho) soma cerca de US$ 345 por mês, ou 290 M de EE: 2,4% da tabela acima. Este plano pega cerca de US$ 200 (58%) com 4 versões. Os US$ 35 a 43 da trava do modo de sono saíram da conta: ela fica como está (decisão 2).
2. **Um item só responde por 44% dos US$ 345:** o despertar periódico do watchcode, a skill que vigia crash, falta de memória, disco e VRAM. Custa US$ 1,57 por hora de vigia armada, e 98,7% dos despertares só leram e rearmaram.
3. **Dezembro não é um mês típico.** O gasto do watchcode veio de 1 sessão, com 93,7% dos 2.023 despertares em 6 dias seguidos. Nos agentes, a semana de 22 a 28/12 fez 61% do custo. Por isso os critérios são por unidade de uso, não por mês.
4. **O gasto grande está fora do plugin** (seção 4). 534 despachos pedidos com esforço máximo custaram US$ 4.833, 60% do custo dos agentes, mais US$ 1.516 de conselheiro. A causa foi apurada: 90% desse valor escreveu prosa para leitor humano, como manda uma regra pessoal do dono. O plugin não pede nível nenhum.
5. **Há defeitos reais, e eles entram primeiro.** O watchcode diz "vigiando" mesmo quando o daemon (o programa que vigia em segundo plano) não subiu. A trava do mínimo de agentes cobra a cada queda da frota, e três textos prometem "uma vez por pedido". Três travas do modo de sono não funcionam onde falta o programa `timeout`.

| Onda | Versão | O que entra | Ganho por mês, neste uso | Decisão |
|---|---|---|---|---|
| 1 | 2.8.1 | Defeitos reais; `--agentes` aceito como sinônimo de `--agents` | US$ 10 a 16 | 1 |
| 2 | 2.9.0 | watchcode sem despertar periódico | US$ 153 | nenhuma nova |
| 3 | 2.10.0 | Uma passada nos 71 agentes | US$ 34 | 3 |
| 4 | 2.11.0 | Mínimo de agentes: pedido de timer deixa de contar como digitado, depois de uma semana de uso medido | não medido | 1 |
| Fecho | 3.0.0 | Uma medição, a tag e a lista do que ficou | nenhum | ordem da tag |

Os números de versão seguem a sequência normal. Versões de correção entre as ondas são esperadas: desde 20/11 foram 23, para 9 versões menores. A documentação é atualizada em cada versão.

## 2. Decisões do líder sobre o plugin

São três, com a opção recomendada primeiro, e foram tomadas em 29/12/2026. As de fora do plugin estão na seção 4.

### Decisão 1. Como a trava do mínimo de agentes cobra (onda 1)

**Decidido:** opção 1.

**Fato.** A trava devolve o turno que termina com menos agentes que o mínimo pedido. O código cobra de novo toda vez que a frota chega ao mínimo e cai, e um teste fixa esse comportamento. A resposta à ordem, o texto do bloqueio e o README dizem "uma vez por pedido". No primeiro uso foram 13 bloqueios em 112 minutos para 2 pedidos digitados: de 8 a 10 por queda e 1 por um pedido de timer contado como digitado. Em 8 dos 11 primeiros a frota foi reposta; depois a sessão passou a responder só com a linha de motivo. O bloqueio custa US$ 0,04. O trabalho lançado em seguida custa mais: 17 despachos em 28 minutos, US$ 13,70, sem dar para separar o que sairia de qualquer jeito.

1. **Cobrar a cada queda, como o código faz, e corrigir os três textos (recomendada).** Nenhuma função se perde. Com "uma vez por pedido", em horas de trabalho autônomo a trava age uma vez e se cala.
2. **Cobrar uma vez por pedido digitado, como os textos dizem.** Muda o código e o teste. Gasta menos e deixa de repor a frota.
3. **A cada queda, com um teto de cobranças por hora** escolhido pelo líder.

Nas três, `--agentes` passa a valer como sinônimo de `--agents`, e o pedido de timer deixa de rearmar a cobrança (onda 4, porque pede mecanismo novo). A base tem 112 minutos; a onda 4 revê a escolha com uma semana de uso.

### Decisão 2. Trava "líder dormindo" com agente trabalhando (fica como está)

**Decidido:** opção 3, pela contagem que a opção 1 pedia.

**Fato.** No modo de sono do autopilot, todo fim de turno é devolvido uma vez, para a sessão não parar esperando o líder. Em 11 dias foram 2.081 bloqueios, a US$ 0,04 cada. 1.863 (90%) não tiveram efeito: o modelo respondeu com 43 tokens e parou de novo. De 881 a 1.083 desses tinham agente vivo, que acordaria a sessão ao terminar. Mas de 148 a 173 das 218 retomadas com ferramenta também tinham agente vivo (a mediana das 218 foi de 1 chamada de ferramenta).

**Contagem.** Dessas retomadas, lançaram agente, editaram arquivo ou fizeram commit de 57 em 148 (38,5%) a 71 em 173 (41,0%), conforme a regra que diz se havia agente vivo. O limite era 1 em 5. O que passa dele é o lançamento de agente: só edição e commit dariam de 6% a 7%, abaixo do limite.

1. **Contar primeiro, nos registros que já existem, o que essas retomadas fizeram (recomendada; feita).** O limite ficou fixado antes de contar. Se menos de 1 em 5 lançou agente, editou arquivo ou fez commit, vale a opção 2. Se foi mais, vale a opção 3.
2. **Não bloquear enquanto houver subagente, companheiro de time ou workflow vivo na sessão.** Comando em segundo plano e monitor não contam, porque podem nunca terminar. Passado um teto de tempo sem bloqueio, a trava bloqueia mesmo assim; se a lista de tarefas faltar, também. Ganho: US$ 35 a 43 por mês neste uso. Perda: a sessão deixa de adiantar outro item enquanto espera.
3. **Manter como está.** Custa de US$ 7 a 8 por dia de modo de sono e não perde trabalho.

### Decisão 3. Duas trocas nos 71 agentes que mexem em escolha antiga (onda 3)

**Decidido:** as duas foram aceitas. A primeira dependia da prova ao vivo, que passou em 29/12/2026: um companheiro de time no mesmo terminal, sem as quatro na lista, criou e listou uma tarefa.

1. **Tirar da lista de ferramentas de cada agente as quatro ferramentas de tarefa** (`TaskCreate`, `TaskGet`, `TaskList`, `TaskUpdate`). Nenhum dos 2.093 despachos conferidos as recebeu, e elas custam 1,7 mil tokens em toda sessão principal (US$ 18 por mês aqui). Muda para quem roda um agente como conversa principal e talvez para companheiro de time; uma prova ao vivo decide antes. Recomendada: tirar, se a prova passar. `AskUserQuestion` fica.
2. **Tirar a nota de compatibilidade do topo de 52 corpos de agente.** O modelo não tem o que fazer com ela, e o README já a traz nas duas línguas. Ela entrou por decisão antiga do líder. Recomendada: tirar.

## 3. Ondas

### 3.1 Execução segura

**Por quê.** A pasta de trabalho do plugin é a instalação que as sessões abertas usam: os links de manual dos agentes apontam para ela, e o serviço que mantém a máquina ligada roda dela. Quando o plano foi escrito, o ramo principal local estava na 2.7.0, sem um script que as sessões chamam em toda ferramenta. Trocar para um ramo assim nessa pasta apagaria o script: o `python3` sairia com código 2, que o Claude Code trata como bloqueio, em toda ferramenta de toda sessão.

- **Antes da onda 1, sem versão (feito).** Scripts de medição guardados (seção 7). Contagem da decisão 2 feita. Ramo principal local atualizado sem trocar de ramo na pasta viva. Cada onda registrada na tabela de pendências em duas linhas: entrega e medição.
- **Onde trabalhar.** Cada onda numa cópia de trabalho própria (worktree do git), dentro da subpasta `.worktrees/` do projeto, que já está no `.gitignore`. Na pasta viva ninguém edita, troca de ramo ou atualiza.
- **Como trocar.** A pasta viva só anda por avanço rápido (`git merge --ff-only`) para um commit com CI verde e autorizado pelo líder; por isso o PR entra por commit de merge, como hoje. Antes, conferir que nenhum script registrado em `hooks/hooks.json` some no destino. Os scripts de guarda mantêm nome e caminho até a 3.0.0. Script registrado que sair deixa, por uma versão, um arquivo no caminho antigo que termina com 0.
- **Passos de cada publicação.** (1) Desarmar o watchcode nas sessões. (2) Avançar a pasta viva. (3) Rodar nela `python3 scripts/smoke_offline.py` e `claude plugin validate .`, que não usam modelo. (4) Reiniciar as sessões abertas: sessão antiga mantém o registro de hooks e o texto de skill já carregados. (5) Reiniciar o guardião do `manter_ligado` e reinstalar a cópia fixa do monitor de sessão, que hoje está na 2.6.0. (6) Rearmar o que estava armado.
- **Rollback (volta à versão anterior).** Um commit de reversão, publicado como versão de correção, e os mesmos passos. Nunca reescrever histórico. Cada onda diz o que a reversão não desfaz e qual é o sinal para voltar.
- **Dois portões por onda.** "Pode publicar": CI verde, testes de vida (falham se a função morrer) e prova ao vivo. "Fica no ar": o critério de ganho, medido em sessões abertas depois da publicação. Nenhum portão novo entra no repositório.
- **Fila e documentação.** Prepara-se em paralelo e publica-se uma onda por vez. Os 8 arquivos de versão só são tocados na hora de publicar, por um agente só. Cada versão atualiza o changelog nas duas línguas, o README, os textos de segurança quando uma trava muda e a wiki, que é outro repositório. Suíte de testes local roda uma por vez, pela fila de trabalho pesado da máquina.
- **Ordem de serviço.** Arquivos permitidos e proibidos; teste de lógica vermelho antes do conserto; relatório de 3 a 6 linhas. Teste só por `pytest`, numa linha; nunca rodar um hook direto, porque a guarda do plugin nega; parar na primeira negação. Textos fixados por teste (linhas da 2.8.0): `smoke_offline.py:160` (16 hooks), `test_watchcode.sh:972` (marca de dado não confiável), `test_tab_pendencias_produto_hook_formato.py:124` (texto do sinal), `test_neutralidade_regras_usuario.py:37` e `:154` (frases em 3 agentes), `test_agentes_minimo.py:301` e `:315`.
- **Nível de esforço.** A regra do dono prevalece onde disser outra coisa. Código de hook e de trava, script de troca, revisão e segurança: modelo grande, nível alto. Arquivos de versão, conferências e contagens: modelo pequeno, nível médio. Documentação: conforme o item 4.1. Fora dela, nenhum despacho no nível máximo. Despacho mecânico com mais de 80 chamadas é sinal para parar e rever a ordem.
- **Custo e retorno (estimativa).** De 30 despachos, no mínimo, a 140, pelo ritmo de dezembro (35 por versão). Com o conselheiro, um despacho custou em dezembro, em média, US$ 0,61 no modelo pequeno em nível médio, US$ 4,61 no modelo grande em nível alto e US$ 11,79 no máximo. No nível proposto, o plano custa de US$ 70 a 340 (de 40 a 200 M de EE) e se paga em 0,35 a 1,7 mês de uso igual ao de dezembro. Com tudo no máximo, custa de US$ 360 a 1.680 e leva de 1,8 a 8,4 meses. A onda 2 se paga em 15 a 55 horas de vigia armada; dezembro teve 97,5.

### 3.2 Onda 1, versão 2.8.1: defeitos reais

Sem dependência. Donos: `backend-engineer` (scripts e hook), `applied-ai-engineer` (texto de skill), `security-engineer` (revisão dos itens 3 e 4), `tech-lead`, `technical-writer`, `release-manager`. Se o ramo crescer demais, parte em duas versões de correção: itens 1 a 5 e itens 6 a 8.

| # | Defeito e conserto | Arquivos | Teste que falha se a função morrer |
|---|---|---|---|
| 1 | `watchcode on` e `pin` dizem "vigiando" sem conferir se o daemon subiu. Passam a conferir e a dizer "NÃO ARMOU", com código de erro e sem registrar a sessão | `skills/watchcode/bin/watchcode.sh` | Partida que falha: "NÃO ARMOU" e nenhum registro. Partida boa: "vigiando" e daemon ativo |
| 2 | `manter_ligado on` diz "armado" sem guardião, e o aviso de bateria ilegível só existe no texto da skill | `skills/manter_ligado/bin/manter_ligado.sh` | Os mesmos dois casos; bateria ilegível aparece na saída |
| 3 | Mínimo de agentes: textos e código passam a dizer o mesmo (decisão 1). `--agentes` é aceito na ordem, na leitura e na guarda | `hooks/agentes_minimo.py`, `skills/eficacia/SKILL.md`, README | `--agentes 3` grava 3 e responde a nota; a guarda nega a ordem repassada nas duas grafias; a sequência "atinge, cai, termina" cobra como o texto promete |
| 4 | As três travas do modo de sono chamam `timeout 9`; onde o programa não existe, não bloqueiam. O limite do hook já é de 5 s, então a chamada sai | `hook_fim_turno.sh`, `hook_lider_dormindo.sh` e `hook_permissao.sh`, em `skills/eficacia/bin/` | Sem `timeout` no caminho e com o líder dormindo: o fim de turno bloqueia, a pergunta e a permissão são negadas |
| 5 | O sinal da tabela manda rodar `python3 tools/todo_sync.py`, caminho que não existe no projeto do usuário (2 falhas em 9 execuções) | `skills/tab_pendencias/tools/session_signals.py` e o teste que fixa o texto | O caminho impresso no sinal existe |
| 6 | A busca de manuais casa com 0 arquivos. Passa a usar o caminho pela raiz do plugin | `skills/bigtech/SKILL.md`, `skills/proj_software/SKILL.md` | `validate_plugin.py` resolve os links |
| 7 | Depois de uma compactação (quando a conversa é resumida para caber), o texto de cada skill volta cortado perto de 20.000 caracteres: o `tab_pendencias` (28.799) perde os comandos mais usados; `proj_software` e `proj_jogo`, as regras permanentes. Eles sobem para o começo, e o texto raro vai para referências | Os três `SKILL.md` e `skills/tab_pendencias/references/` | Testes de leitor da skill verdes. Conferência única: o esquema da tabela e as 27 linhas de proibição seguem no corpo |
| 8 | A listagem de skills corta cada descrição numa mediana de 433 caracteres. 5 skills do plugin são cortadas, e os gatilhos (as frases que fazem o modelo escolher a skill) ficam no fim. Eles vão para os primeiros 400 | Cabeçalho de 10 `SKILL.md` | `claude plugin validate .` sem erro nem aviso; mesmos gatilhos antes e depois |

**Nada aqui é vendido como "sem mudança".** Os itens 1 a 6 consertam uma saída errada. O item 7 move texto para referências: os comandos raros (`--create`, `--reorder`, `--add_tests_audit`) passam a ler um arquivo a mais. O item 8 muda o roteamento onde a listagem está cheia, para melhor.

**Critério de ganho.** Item 7: corpo do `tab_pendencias` em 15.000 caracteres ou menos, e nenhuma regra dos comandos frequentes depois do caractere 19.000 nas três skills. Vale US$ 10 a 16 por mês aqui; o ganho maior é a regra não sumir. Nos outros itens o critério é o teste: vermelho antes, verde depois.

**Prova ao vivo.** O líder digita `/bigtech:eficacia --agentes 3`: a nota aparece sem turno de modelo, e `--agents` sozinho mostra 3.

**Rollback.** Uma reversão resolve. Não desfaz o texto de skill já carregado em sessão aberta. Sinal para voltar: erro no `claude plugin validate`, skill fora da listagem ou sinal da tabela apontando caminho que não existe.

### 3.3 Onda 2, versão 2.9.0: watchcode sem despertar periódico

Depende do item 1 da onda 1. Donos: `software-architect` (nota de desenho curta), `backend-engineer`, `security-engineer`, `applied-ai-engineer` (corpo da skill), `technical-writer`, `release-manager`.

**O que muda.** A skill deixa de armar o despertar de 120 s. O daemon continua detectando sem modelo. Um hook entrega o achado quando a sessão já está rodando: em todo evento de pedido (texto digitado, retorno de agente, aviso de tarefa) e no fim de turno. `--on`, `--off` e `--status` continuam com o modelo.

**O que se perde.** O aviso com a sessão totalmente parada: o achado espera o próximo evento, que em dezembro veio em 157 s de mediana e levou mais de 1 hora em 2% dos casos. E o resumo verde espontâneo: a vigia dura até o `--off` ou o fim da sessão, e o resumo sai no `--off` ou no `--status`.

**Regras de desenho.**

- A entrega no fim de turno entra na cadeia única de `hook_fim_turno.sh`, que já junta os textos num só JSON. Uma segunda entrada de fim de turno desarmaria as outras travas.
- O texto do hook leva só campos fechados (tipo, hora, nível, classe), o caminho do detalhe e a marca de dado não confiável. O campo livre do journal do sistema nunca sai.
- O cursor de "entregue" é separado do de "lido" e só avança depois da saída do hook. Fica em arquivo próprio: a versão antiga segue lendo o dela.
- Os achados ficam em disco, por sessão. A cor do resumo passa a ser calculada por código, com a tabela de hoje. Depois de um vermelho, o resumo nunca é verde.
- O daemon grava um batimento. Sem batimento recente, o estado é "vigia parada", nunca verde.
- A sessão sai do registro no `--off` e no evento de fim de sessão. Sessão viva e ociosa continua registrada, o que hoje falha.
- `--on` numa sessão que não carregou o hook de entrega responde "NÃO ARMOU".
- Nada que varra disco dentro do hook: o fim de turno tem 5 s. Hooks síncronos, sem processo novo por checagem.
- O corpo da skill perde a explicação de engenharia (12.584 caracteres, que vão para o `DESIGN.md`) e mantém comandos, regras de honestidade e o protocolo do vermelho.

**Arquivos.** Em `skills/watchcode/`: `SKILL.md`, `bin/watchcode.sh`, `bin/lib.sh`, `bin/watchcode_daemon.sh` e `tests/test_watchcode.sh`. Fora dela: um hook novo e os testes dele, `skills/eficacia/bin/hook_fim_turno.sh`, `hooks/hooks.json`, `scripts/smoke_offline.py` (contagem de hooks no mesmo commit) e o README.

**Critério de ganho.** Chamadas ao modelo por hora armada sem achado: de 49 para 0. Um hook morto também marcaria zero; os testes de vida abaixo o reprovam.

**Testes de vida.** (1) Achado plantado de cada classe chega no próximo evento de pedido e no próximo fim de turno, com a cor que a regra de hoje daria. (2) Hook morto entre ler e escrever: o achado vem de novo. (3) Daemon morto: "vigia parada". (4) Duas sessões: o `--off` de uma não apaga a outra, ociosa; sessão encerrada sem `--off` não deixa registro. (5) Vermelho seguido de resumo: não é verde. (6) Campo livre do journal fora da saída. (7) Líder dormindo, mínimo cobrando e achado novo: um só JSON com os três textos.

**Prova ao vivo**, em sessão aberta depois da publicação. Armar e derrubar um programa de teste dentro do projeto: o achado aparece no evento seguinte. Depois, uma hora armada sem achado: zero chamadas da vigia no registro.

**Rollback.** Reversão mais passos manuais: `--off` em todas as sessões, parar o daemon, voltar a pasta viva, reiniciar e rearmar. A reversão não derruba o daemon no ar nem acorda sessão armada sem despertar. Sinal para voltar: achado plantado não entregue no evento seguinte, ou "vigia parada" com o daemon vivo.

### 3.4 Onda 3, versão 2.10.0: uma passada nos 71 agentes

Sem dependência de código; publica depois da onda 2, pela fila. Donos: `tech-lead` (troca por script e revisão dos diffs), `applied-ai-engineer` (descrições), `qa-engineer` (comparação única), `technical-writer` (71 páginas da wiki), `release-manager`. Arquivos: os 71 `agents/*.md`.

| Corte | Muda comportamento? | Como se confere |
|---|---|---|
| Nota de compatibilidade em 52 corpos (decisão 3) | Não: o modelo não age sobre ela | 19 agentes já funcionam sem ela |
| Frase "o caminho é injetado pelo docs-bootstrap" em 50 corpos | Não: é falsa na primeira chamada (0 de 400 despachos), e o caminho já está escrito no corpo | A busca que casa com 0 arquivos sai junto |
| 61 links relativos em 29 corpos, trocados pela raiz do plugin | Conserta: hoje chegam quebrados ao agente | `validate_plugin.py` confere os 61 na forma nova |
| Seção "Technical reference scope" em 9 corpos | Não, se nenhuma regra viver só ali | Leitura dos 9, um a um; regra achada sobe para o mandato |
| Pre-flight da tabela de pendências mais curto, em 63 corpos | Não: a mesma regra, em duas formas (operacional e C-level) | Diff por classe |
| Descrições: frase de idioma (13), comando de barra (4), prefixo (2), cabeçalho curto que mantém a variante de cada agente ("Use proactively when" em 63, "Use when" em 8) e fatos de organograma (23) | Não tira gatilho nem fronteira (o aviso "NOT for", que manda ao agente vizinho) | Comparação única: 509 gatilhos entre aspas, 182 fronteiras, gatilhos sem aspas e variante do cabeçalho iguais antes e depois |
| Quatro ferramentas de tarefa fora da lista (decisão 3) | Sim, para agente rodado como conversa principal | Prova ao vivo com companheiro de time, antes |

**Ficam como estão** as seções de entrega, de trabalho pesado e de autoridade, que diferem entre agentes. Ficam também as frases próprias de `ml-engineer`, `security-engineer` e `qa-engineer`, e a primeira frase da descrição dos seis agentes que dizem ali o próprio limite.

**Critério de ganho.** Corpo por despacho, ponderado pelos despachos de dezembro e medido nos arquivos: de 19.746 para 19.100 caracteres ou menos. Descrições: de 38.617 para 36.500 ou menos, com a projeção oficial (`claude plugin details`) caindo de 15.840 para perto de 14.900 tokens, abaixo do aviso oficial de 15.000. Lista de ferramentas na listagem: de 8.785 para 5.750 caracteres ou menos. Vale cerca de US$ 34 por mês aqui (US$ 6, 10 e 18).

**Testes de vida.** `claude plugin validate .` sem erro nem aviso: um cabeçalho malformado carrega mudo, com descrição vazia, e melhoraria a métrica. `check_semantic_drift.py` (71 agentes), `smoke_offline.py` e o teste da frase de precedência verdes.

**Prova ao vivo**, depois de publicar. Despachar um agente C-level, um operacional e um só de leitura, num projeto sem tabela de pendências: cada um abre o manual pelo link novo, cobra a tabela e devolve o relatório.

**Rollback.** Uma reversão resolve; agente já carregado fica até a sessão reiniciar. Sinal para voltar: descrição vazia ou genérica na listagem, contagem de gatilhos ou de fronteiras diferente, ou agente usado que zera nos 14 dias seguintes.

### 3.5 Onda 4, versão 2.11.0: pedido de timer no mínimo de agentes

Depende da decisão 1 e de uma semana de uso real da trava do mínimo de agentes; publica depois da onda 3, pela fila. Donos: `backend-engineer`, `security-engineer`, `tech-lead`, `technical-writer`, `release-manager`. Arquivos: `hooks/agentes_minimo.py` e os testes dele. A trava "líder dormindo" não entra: fica como está (decisão 2).

- **Conserto.** Pedido de timer deixa de contar como digitado. O hook guarda, no fim de turno, os pedidos agendados da sessão e compara pelo prefixo de até 1.000 caracteres: o campo corta aí, e 32% dos pedidos agendados passam disso.
- **Revisão da decisão 1.** O modo de cobrar é revisto com os dados da semana, por duas medidas: bloqueios por hora e fração das quedas em que a frota foi reposta.

**Critério de ganho.** Bloqueios rearmados por pedido de timer: de 1 em 13, no primeiro uso, para zero. Controle: pedido digitado continua rearmando a cobrança.

**Testes de vida.** Pedido de timer com mais de 1.000 caracteres não rearma; pedido digitado rearma. Sequência autônoma longa continua cobrando no modo escolhido.

**Prova ao vivo**, com ordens digitadas pelo líder. Um pedido agendado longo não rearma o mínimo; o pedido digitado em seguida rearma.

**Rollback.** Uma reversão resolve; sobram arquivos de estado por sessão, inofensivos. Sinal para voltar: depois de um pedido digitado, com a frota abaixo do mínimo, o fim de turno não cobra nem registra motivo.

### 3.6 Fecho, versão 3.0.0

Uma medição com os scripts guardados (seção 7). Item sem uso no período sai como "não medido", não como ganho. A lista da seção 6 é decidida de novo, com a base nova. A tag 3.0.0 sai por ordem do líder, com tudo ajustado. O changelog dela junta as mudanças de comportamento das versões 2.9.0 a 2.11.0 e o que cada uma perdeu.

## 4. Fora do plugin

Gasto da configuração e do uso do dono. Cada item é decidido sozinho e fica fora das versões do plugin. Os valores são de dezembro e se sobrepõem: não some.

### 4.1 Esforço máximo pedido em cada despacho

**O que foi conferido nos registros.** 538 chamadas de despacho levaram o nível máximo de esforço escrito na própria chamada, 533 delas pedindo também o modelo grande. A sessão estava em nível médio ou alto: o nível não foi herdado. Os 534 despachos que rodaram assim custaram US$ 4.833, mais US$ 1.516 de conselheiro. Nenhum agente do plugin pede nível. A causa é uma regra pessoal do dono, relembrada por um hook dele em todo evento de pedido: prosa para leitor humano vai no modelo grande e no nível máximo.

**Para que serviram** (leitura dos 534 registros; só contagens):

| O que o despacho escreveu | Despachos | US$ | Parte do custo |
|---|---:|---:|---:|
| Prosa para leitor humano, 6.000 caracteres ou mais | 332 | 3.942 | 82% |
| Prosa, de 1.500 a 6.000 caracteres | 91 | 415 | 9% |
| Conserto de menos de 1.500 caracteres de prosa | 46 | 126 | 3% |
| Sem prosa: código, dados ou arquivo de registro (changelog, tabela) | 40 | 252 | 5% |
| Só texto lido pelo modelo, ou nada (leu e relatou) | 25 | 98 | 2% |

Os despachos obedeceram à regra em 90% do custo. Os outros 111 (US$ 476, mais US$ 242 de conselheiro) caem no que a própria regra exclui ou não cobre. Por papel: documentação técnica, 231 despachos e US$ 1.688; escrita narrativa, 113 e US$ 888. No modelo grande, a média por despacho foi de 38 chamadas e US$ 3,76 em nível alto e de 78 chamadas e US$ 8,93 no máximo, sem o conselheiro. A documentação oficial avisa que o nível máximo "may show diminishing returns and is prone to overthinking, so test before adopting it broadly".

**Opções.** A regra é do dono; mudar é decisão só dele.

1. **Teste cego antes de mexer (recomendada; em andamento).** Seis textos já entregues, dos tipos que o líder escolheu, são refeitos nos dois níveis, alto e máximo, com a mesma ordem. Os originais são de uma versão anterior do modelo grande: compará-los com um texto novo misturaria modelo e nível. O líder lê os pares sem saber qual é qual. São 12 despachos. Se preferir o máximo em 4 pares ou mais, a regra fica; senão, vale a opção 2.
2. **Estreitar a regra:** máximo só para os tipos de texto que o líder escolher; documentação técnica em nível alto. Teto do ganho, se o custo cair ao dos despachos em nível alto: US$ 800 por mês só na documentação e US$ 2.800 em tudo. As tarefas diferem, e o efeito na qualidade não foi medido.
3. **Só fazer valer as exclusões que a regra já tem:** US$ 476, mais US$ 242 de conselheiro, por mês, sem mudar a regra.
4. **Manter.** Nesse caso, a documentação deste plano custa cerca de US$ 12 por despacho, e não US$ 4,60.

### 4.2 Os outros itens

| Item | Dezembro | Opções, com a recomendada primeiro |
|---|---|---|
| **Conselheiro** | US$ 2.772 nos despachos do plugin; US$ 1,11 por consulta | A página oficial diz que ele desliga em 05/01/2027 (UTC) nas contas de assinatura. (1) Deixar desligar e observar a qualidade. (2) Manter, pela variável de ambiente que a página indica; pede cliente mais novo que o instalado |
| **Pedidos agendados pelo dono** | US$ 475; 3.225 turnos | (1) Rever a cadência de cada um. (2) Manter. O plano não mediu quais voltam vazios |
| **Hook pessoal que injeta 436 tokens em todo evento de pedido** | 25.506 vezes; cerca de US$ 150 | (1) Injetar no início da sessão e depois de cada compactação, não em todo evento. (2) Encurtar o texto. (3) Manter |
| **Orçamento da listagem de skills no dobro do padrão** | cerca de US$ 117; 148 skills na listagem | (1) Voltar ao padrão depois da onda 1, que põe os gatilhos do plugin nos primeiros 400 caracteres. (2) Listar menos skills. (3) Manter |
| **Sessões longas** | US$ 72 em cópias de skills que já nem existem, recolocadas a cada compactação; 3 sessões pagam 90% | (1) Reiniciar as sessões longas; cada publicação já pede isso. (2) Manter |
| **Instruções de servidores MCP e arquivos de instrução do dono dentro de cada despacho** | 13,6% do contexto dos agentes (medido na auditoria; não recontado) | (1) Desligar servidor sem uso, ou ligá-lo por projeto. (2) Manter |
| **A máquina roda o plugin da pasta de trabalho** | sem custo direto; é o maior risco da execução | (1) Manter e seguir a seção 3.1. (2) Rodar de cópia instalada por versão: edição em curso não chega a sessão aberta, e o rollback é reinstalar; perde o efeito imediato da edição local |

## 5. Críticas: aceitas e recusadas

As quatro críticas foram julgadas pela evidência; as objeções aceitas vêm agrupadas. Onde duas se chocavam, a coluna da direita diz como foi resolvido.

| Crítica | Veredito | Evidência, ou como foi resolvido |
|---|---|---|
| **Recontagem.** EE com preço único esconde o modelo; dezembro são duas rajadas; metas já cumpridas antes de mexer; um terço do texto de skill recolocado não é do plugin | Aceita | O cliente grava o custo: as partes mudam de 33/60/7 para 26/55/19. Critérios por unidade de uso, sobre base medida e com folga |
| Esforço máximo não é "herdado da sessão" | Aceita e ampliada | Nível escrito em 538 chamadas; causa apurada (4.1) |
| Cache de 1 hora em 2 agentes ainda vale US$ 34 | Recusada | Campo experimental, calibrado numa máquina; encarece para quem não retoma agente |
| **Advogado do diabo.** Quatro pacotes, 3 perguntas, lado do dono primeiro, sem canário | Aceita | Com os números corrigidos e sem os cortes que caíram, o ganho é de 58%, não de 78% |
| `--on` do watchcode respondido por hook | Recusada | Chocava com a perda silenciosa. Lido no código: o script já esconde a falha de partida; US$ 11 contra um modo de falha novo |
| Descrições sem a suíte de roteamento | Aceita em parte | Chocava com o piso de testes, que veda portão novo. Entram 5 cortes, com comparação única |
| Versão 3.0.0 sem quebra de compatibilidade | Recusada | Decisão do líder; o changelog junta as mudanças de comportamento |
| **Perda silenciosa.** Achado lido e não entregue; verde depois de vermelho; daemon morto dito verde; sessão ociosa apagada; segunda entrada de fim de turno; travas de sono mortas sem `timeout` | Aceita | Regras e testes das ondas 1 e 2. Conferido em `hook_fim_turno.sh` (a cadeia única já junta os textos) e nos três arquivos das travas |
| A trava "líder dormindo" pararia de bloquear a noite inteira | Aceita | Chocava com a primeira versão e com o advogado. A contagem prévia resolveu: a trava fica como está (decisão 2) |
| "Texto único" apaga regra de papel; modelos genéricos guardam padrões de segurança; lembrete em todo evento ensina a saída barata | Aceita | Só 5 dos 10 cortes de corpo; modelos adiados; lembrete no rearme fica fora |
| A cobrança repetida do mínimo de agentes seria defeito de código (primeira versão) | Aceita em parte | Mudar o código faria a trava parar de cobrar. Um teste fixa o rearme por queda: é desenho. O defeito provado são os três textos e o timer |
| **Pré-mortem.** A pasta de trabalho é a instalação viva; nenhuma onda tinha rollback; a execução rodaria na configuração cara; cabeçalho malformado carrega mudo | Aceita | Conferido pelos links, pelo serviço do guardião e pelo ramo principal local (3.1). `claude plugin validate .` vira teste de vida |

## 6. Adiado ou cortado

**Adiado até a medição do fecho** (valor por mês):

- Reforço, roteamento e banner só em pedido digitado (US$ 26): hook mais sensível do plugin; falta comparar com injetar uma vez por compactação.
- Corpos de `autopilot` e `eficacia` e ordens do autopilot por hook (cerca de US$ 20): nove arquivos de teste citam esses textos.
- `manter_ligado` respondido por hook (US$ 9 a 12): primeiro o conserto da partida.
- Monitor de sessão sem despertar vazio: bloquear o despertar para o próprio relógio dele; falta desenho.
- Leitura obrigatória, modelos de saída e catálogos sob demanda nos corpos (US$ 30): uso não medido; os modelos guardam padrões de segurança.
- Três regras de contexto nos agentes (saída longa em arquivo, ler por trecho, buscar na tabela): maior ganho estimado, adesão não medida.
- Retomar agente parado ou despachar de novo (487 M de EE regravados): analisar os registros antes; as skills se contradizem.
- Janela de compactação: a conversa principal roda com 277 mil tokens em média por chamada.
- Títulos e termos repetidos nas descrições, dieta de gatilhos, skill duplicada do diretor de design: mexem no texto que roteia.
- Pacotes opcionais por domínio: 22 agentes nunca despachados aqui ocupam 30% da listagem, mas a troca quebra o prefixo dos nomes.

**Cortado**, além das recusas da seção 5:

- Deixar passar o fim de turno com agente vivo, no modo de sono (US$ 35 a 43): a contagem da decisão 2 mandou manter a trava.
- Regra de quando consultar o conselheiro: a ferramenta desliga em 05/01/2027.
- Canário por subitem e onda própria de provas: não separam 5% de ruído.
- Texto novo de trabalho pesado: reescreve regra de segurança por cerca de US$ 4.
- Teto de tamanho do relatório final: contradiz a instrução do ambiente; três agentes não têm ferramenta de escrita.
- Filtro de ferramenta nas guardas e processo único por evento: testes de segurança proíbem.
- Portão de tamanho de texto no CI: o piso de testes veda portão novo.
- Textos de início de sessão, um anexo por evento, chamada vencida do fim de turno: menos de US$ 6 somados.

## 7. Como repetir a medição

- **Fonte.** Os registros locais de sessão do Claude Code, da conversa principal e dos subagentes. Ficam 90 dias nesta máquina, por configuração: a base de dezembro começa a sumir em março de 2027. Os scripts e os números agregados já estão numa pasta durável e privada, fora do repositório. A base foi refeita uma vez com eles em 29/12/2026: os custos da tabela da seção 1, os despertares do watchcode e os bloqueios da decisão 2 bateram. As horas de vigia armada e o custo por bloqueio não foram refeitos.
- **Regras que evitam os erros já cometidos.** Uma linha por identificador de requisição. Ler a linha inteira: filtrar pelo começo perdeu 46% dos registros. Despertar do watchcode só quando o pedido começa como despertar: a busca pela palavra contou 79 a mais. Custo em US$ pela diferença entre linhas de custo seguidas, por modelo. Custo de um bloqueio é o da primeira requisição depois dele. Texto de skill recolocado separado por origem.
- **Controle positivo.** Contar um texto pela assinatura cega a medição quando a onda reescreve o texto. Toda métrica que tem de cair precisa de outra que prove a função viva.
- **Por taxa de uso e por sessão nova.** US$ por hora de vigia armada (1,57); por bloqueio (0,04); por 1.000 tokens sempre carregados, por mês (10,68, ou 7,19 M de EE); por despacho, por modelo e nível. O registro não diz que versão do plugin a sessão carregou: o corte é por sessão aberta depois da publicação.
- **Calibrar a unidade.** O peso da leitura de cache nos limites da assinatura não é publicado. Anotar o percentual de uso da linha de status, num dia com vigia armada e num dia sem, converte US$ em percentual do limite.
- **Limites.** Uma máquina e um usuário. O US$ recalculado por janela ficou 11% acima do gravado. Toda economia supõe o uso de dezembro.
