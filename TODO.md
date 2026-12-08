> **ESTRUTURA CANÔNICA DO ARQUIVO — NÃO QUEBRAR A TABELA:** (1) **Comentários e instruções** (só no cabeçalho, acima da tabela) · (2) **TABELA UNIFICADA** (exatamente uma tabela markdown de trabalho: `| ID | Onda | … | Status |`) · **EOF** imediatamente após a última linha da tabela. **Proibido:** segunda tabela; linha em branco **dentro** da tabela (o Markdown parte o arquivo em várias tabelas); qualquer seção de checklist/INBOX/WSJF **depois** da tabela (isso vai no cabeçalho).

# TODO — Plugin `bigtech`

Tabela ordenada **de cima para baixo na ordem de execução** que minimiza retrabalho.
A coluna **Onda** marca passos paralelizáveis (igual valor, sem dependência mútua).
Fonte de verdade do escopo: `docs/superpowers/specs/2026-06-13-bigtech-plugin-design.md`.
Método: topological sort (Pré-requisito) + WSJF. Reorder campanha 2026-08-16:
Cosimo → thread direta (anti-OE; 10 ativos BT-*, grafo linear). Tabela 1.0 histórica
foi consolidada por Cosmo/COO a partir de 4 lentes.

> **Estado atual:** Release 1.0 fechado (ondas W1-W8 + W-WIKI ✅). Campanha **2026-08-16** =
> IDs **`BT-*`** no topo (ondas **W1..W5**) + **`TST-BT-1` (W6) ✅** + **`AUD-BT-1` (W7) ✅**
> (auditoria em `docs/campanha/2026-08-16-aud-bt1-campaign-audit.md`) + plano
> `PLANO-MELHORIA-BIGTECH-CLAUDE-CODE-2026-08-16.md`. Legados **N9**, **OS-1..5** e **TOOL-1..4**
> cancelados 2026-08-16 (legacy/OE). Catálogo genérico T5/T12/AUD-DISC|ARCH|COV|DEPS|LANG: **skip**
> (cobertos por suite 1.0 ✅ ou anti-OE; ver nota add_tests_audit).

> Convenção de frescor: implementação entregue → `🔍 Pendente verificação` (nunca `✅` direto).
> `✅ Concluído` só após a onda de teste/auditoria correspondente. Citar o ID do item na mensagem
> do commit. Trabalho novo no meio do caminho → anexar na INBOX (no cabeçalho), não reordenar na hora.

## Legenda de Status

- **✅ Concluído** · finalizada.
- **🔄 Em andamento** · em progresso.
- **🟡 Parcial** · parte entregue, resto pendente.
- **⏳ Pendente** · não iniciado.
- **💡 Decisão tomada** · abordagem definida, ou cancelado (legacy/OE) sem emoji próprio.
- **🎨 Pendente design** · aguarda design antes de implementar.
- **🔍 Pendente verificação** · implementado, aguarda validação.
- **Pré-requisito cancelado:** uma linha cancelada por supersedência (🚫) conta como pré-requisito satisfeito (decisão do líder, 01/12/2026).

## Caminhos críticos, WIP e convenções

- **Caminho crítico (1.0, concluído):** `F1 → H3 → A2* → S1 → TST-ORFAOS → AUD-PRIV → R4`.
- **Caminho crítico (pós-1.0 histórico):** `N8` ✅; `N9` cancelado 2026-08-16 (legacy/OE, fora da campanha BT-*).
- **Caminho crítico (campanha BT-\*, fechado):** `BT-0` (W1) → `BT-3`/`BT-1`/`BT-2` (W2) → `BT-5`/`BT-6`/`BT-4` (W3) → `BT-7`/`BT-8` (W4) → `BT-9` (W5) → `TST-BT-1` (W6) → `AUD-BT-1` (W7) ✅. Sem ⏳/🔍 na campanha BT-\*. Reorder 16/08/26: Cosimo → thread direta.
- **WIP de paralelização:** campanha BT-\* (main despacha ≤2 agents/rodada). WIP pós-1.0 em N9 **encerrado** com o cancelamento legacy/OE. Era 3 durante o 1.0 (gargalo = 1 revisor humano), 4 só em janelas pontuais (W2, fatiamento de A2\*).
- **One-way-doors (decisão do líder supremo):** `F1` (nome/layout/`source` do marketplace = contrato público), `R4` (primeira publicação pública — host legado da época; canônico agora GitHub). `N9` (marketplace comunitário) permanece one-way-door **se reaberto**, mas está **cancelado** na tabela até go/no-go pós-campanha.
- **Abreviações de pré-requisito:** `D1* = D1a,D1b,D1c`; `A2* = A2a,A2b,A2c,A2d,A2e`.

## Scoring WSJF — itens-pai funcionais (1.0)

`CoD = Valor + Criticidade + Redução de Risco`; `WSJF = CoD / Job Size`. Rank = ordem decrescente de WSJF (justifica a prioridade *dentro* de cada nível topológico). `D1` e `A2` aparecem como item-pai (fatiados em D1a-c / A2a-e na execução; sub-lotes herdam o WSJF do pai).

- **R1** · Item LICENSE + NOTICE · Valor 13 · Criticidade 14 · Red. Risco 19 · CoD 46 · Job Size 1 · WSJF 46.0 · Rank 1
- **F1** · Item Estrutura + plugin.json + marketplace.json · Valor 18 · Criticidade 18 · Red. Risco 20 · CoD 56 · Job Size 2 · WSJF 28.0 · Rank 2
- **R3** · Item CHANGELOG · Valor 8 · Criticidade 9 · Red. Risco 7 · CoD 24 · Job Size 1 · WSJF 24.0 · Rank 3
- **H4** · Item hooks.json · Valor 13 · Criticidade 14 · Red. Risco 18 · CoD 45 · Job Size 2 · WSJF 22.5 · Rank 4
- **R4** · Item Publicar (gate; host legado→GitHub canônico) · Valor 17 · Criticidade 13 · Red. Risco 9 · CoD 39 · Job Size 2 · WSJF 19.5 · Rank 5
- **H2** · Item porte_reminder + reinforce · Valor 14 · Criticidade 9 · Red. Risco 11 · CoD 34 · Job Size 3 · WSJF 11.3 · Rank 6
- **D4** · Item ORG §0 (transferência de título) · Valor 16 · Criticidade 9 · Red. Risco 8 · CoD 33 · Job Size 3 · WSJF 11.0 · Rank 7
- **S2** · Item Skill /proj_software · Valor 13 · Criticidade 9 · Red. Risco 11 · CoD 33 · Job Size 3 · WSJF 11.0 · Rank 8
- **S3** · Item Skill /tab_pendencias · Valor 11 · Criticidade 8 · Red. Risco 10 · CoD 29 · Job Size 3 · WSJF 9.7 · Rank 9
- **R2** · Item README · Valor 16 · Criticidade 13 · Red. Risco 15 · CoD 44 · Job Size 5 · WSJF 8.8 · Rank 10
- **D3** · Item hardware-resource-limits · Valor 9 · Criticidade 7 · Red. Risco 10 · CoD 26 · Job Size 3 · WSJF 8.7 · Rank 11
- **S1** · Item Skill /bigtech · Valor 16 · Criticidade 11 · Red. Risco 13 · CoD 40 · Job Size 5 · WSJF 8.0 · Rank 12
- **D2** · Item 3 docs de princípios · Valor 11 · Criticidade 8 · Red. Risco 9 · CoD 28 · Job Size 5 · WSJF 5.6 · Rank 13
- **H3** · Item bigtech_session_init (docs-bootstrap) · Valor 17 · Criticidade 12 · Red. Risco 16 · CoD 45 · Job Size 8 · WSJF 5.6 · Rank 14
- **A1** · Item 12 agents C-level · Valor 18 · Criticidade 11 · Red. Risco 15 · CoD 44 · Job Size 8 · WSJF 5.5 · Rank 15
- **H1** · Item hooks TDD · Valor 12 · Criticidade 8 · Red. Risco 10 · CoD 30 · Job Size 8 · WSJF 3.8 · Rank 16
- **D1** · Item 9 docs canônicos *(→ D1a/b/c)* · Valor 17 · Criticidade 11 · Red. Risco 14 · CoD 42 · Job Size 13 · WSJF 3.2 · Rank 17
- **A2** · Item 38 agents operacionais *(→ A2a–e)* · Valor 17 · Criticidade 11 · Red. Risco 15 · CoD 43 · Job Size 20 · WSJF 2.2 · Rank 18

> Leitura: F1 e R1 são "small bets de alta alavancagem" (baratos, desbloqueiam tudo) → topo.
> D1 e A2 têm WSJF baixo só por serem grandes — por isso foram **fatiados** e entram cedo
> (W2/W3), pois são pré-requisito de quase tudo. O fatiamento encurta o caminho crítico.

## Scoring WSJF — pós-1.0 (histórico; N8/N10 ✅; N9 cancelado)

Os itens N1-N7, N8 e N10 já foram entregues. **N9 foi cancelado 2026-08-16 (legacy/OE)** e não pontua na campanha BT-\*. O ranking abaixo é **histórico** da faixa pós-1.0 (não é o backlog ativo).

- **N8** · Item Fechar 0.1.6 (CI + tag + Release) · CoD (qualitativo) Alto (fundação imutável; destrava N9/N10) · Job Size Baixo (fluxo já automatizado 4x) · WSJF (relativo) **Alto** · Rank (histórico) 1 ✅
- **N9** · Item Marketplace comunitário `claude-plugins-community` · CoD (qualitativo) Alto (alcance; gated por go/no-go) · Job Size Alto (gargalo externo Anthropic) · WSJF (relativo) **Médio** · Rank (histórico) 2 💡 cancelado legacy/OE
- **N10** · Item Releases retroativas 0.1.0 / 0.1.1 · CoD (qualitativo) Baixo (cosmético/histórico) · Job Size Baixo (mecânica repetida x2) · WSJF (relativo) **Baixo** · Rank (histórico) 3 ✅

> Leitura (histórico): N8 fechou a fundação imutável. N9 era folha one-way-door externa e foi
> **cancelado** para não competir com a campanha BT-\* (fonte-de-verdade/CI/porte). N10 ✅.
> Backlog ativo e WSJF da campanha: IDs **BT-0..BT-9** (plano 2026-08-16).

## Scoring WSJF — campanha BT-* (2026-08-16, `--reorder`)

Régua Fibonacci `(1,2,3,5,8,13,20)`. `CoD = Valor + Criticidade + Red. Risco`; `WSJF = CoD / Job Size`.
Job Size = rótulo `Dificuldade` (early: Baixa=2, Média=5, Alta=8). Rank = WSJF **dentro do nível topológico**
(dependência sempre vence). `BT-9` fica em W5 por julgamento (go/no-go do líder), não por WSJF global.

Níveis topo: L0=`BT-0`; L1=`BT-1,BT-2,BT-3`; L2=`BT-4,BT-5,BT-6`; L3=`BT-7,BT-8,BT-9`.
Onda canônica (CHK-07: pré-req nunca na mesma onda): W1=L0; W2=L1; W3=L2; W4=`BT-7,BT-8`; W5=`BT-9`.

- **BT-0** · Item PHASE 0 freeze/baseline · Nível L0 · Valor 13 · Criticidade 13 · Red. Risco 13 · CoD 39 · Job Size 5 · WSJF 7.80 · Rank no nível 1
- **BT-3** · Item GitHub canônico + purge host legado · Nível L1 · Valor 13 · Criticidade 13 · Red. Risco 13 · CoD 39 · Job Size 5 · WSJF 7.80 · Rank no nível 1
- **BT-1** · Item FABLE ADR source-of-truth vault×plugin · Nível L1 · Valor 20 · Criticidade 13 · Red. Risco 20 · CoD 53 · Job Size 8 · WSJF 6.63 · Rank no nível 2
- **BT-2** · Item docs/house sync 10 manuais · Nível L1 · Valor 8 · Criticidade 8 · Red. Risco 8 · CoD 24 · Job Size 5 · WSJF 4.80 · Rank no nível 3
- **BT-5** · Item Eliminar solo/headcount (piso early) · Nível L2 · Valor 13 · Criticidade 8 · Red. Risco 13 · CoD 34 · Job Size 5 · WSJF 6.80 · Rank no nível 1
- **BT-6** · Item Inventário dual-authority + cutover · Nível L2 · Valor 13 · Criticidade 8 · Red. Risco 20 · CoD 41 · Job Size 8 · WSJF 5.13 · Rank no nível 2
- **BT-4** · Item CI multi-OS GitHub Actions · Nível L2 · Valor 13 · Criticidade 8 · Red. Risco 13 · CoD 34 · Job Size 8 · WSJF 4.25 · Rank no nível 3
- **BT-9** · Item Proteção de main + release gates · Nível L3 · Valor 13 · Criticidade 5 · Red. Risco 13 · CoD 31 · Job Size 5 · WSJF 6.20 · Rank no nível 1*
- **BT-7** · Item Drift gate semântico registry · Nível L3 · Valor 8 · Criticidade 5 · Red. Risco 13 · CoD 26 · Job Size 8 · WSJF 3.25 · Rank no nível 2
- **BT-8** · Item Evals de roteamento `/bigtech` · Nível L3 · Valor 8 · Criticidade 5 · Red. Risco 8 · CoD 21 · Job Size 8 · WSJF 2.63 · Rank no nível 3

> \* `BT-9` tem o maior WSJF do L3, mas a onda é **W5** (porta do líder no fim), não W4.
> `BT-1` sobe no L1 (fundação / one-way-door de SoT). Durante a execução, 🔍 não bloqueava
> dependentes de *código* da fatia já entregue; após W7 todos os BT-\* estão ✅.

## Fechamento da campanha (add_tests_audit 2026-08-16)

Os dois itens abaixo estão na TABELA UNIFICADA com o mesmo ID; aqui fica só o nível topológico deles.

- **TST-BT-1** · Item Revalidar suite campanha (preci+CI) · Nível L4 (após impl) · Pré-requisito BT-5,BT-6,BT-7,BT-8 · Onda W6 · Status ✅
- **AUD-BT-1** · Item Auditoria campanha (SoT/porte/CI/host) · Nível L5 (após teste) · Pré-requisito TST-BT-1, BT-1, BT-5, BT-6 · Onda W7 · Status ✅

**Skip catálogo (anti-OE / coberto 1.0):** `TST-T5`≈`TST-DEPS`✅; `TST-T12`≈`TST-DEPS`✅+CI/gitleaks;
`AUD-DISC`/`AUD-ARCH`/`AUD-COV`/`AUD-DEPS`/`AUD-LANG` — sem ⏳ cosmético (escopo campanha em `AUD-BT-1`);
`AUD-SEC`/`AUD-QUALITY`/`AUD-REPORT` já ✅; `W-WIKI` ✅ (CHK-14).

## Decisões one-way-door (go/no-go do líder supremo)

1. **`F1`** — congelar nome (`bigtech`), layout e `source` do marketplace antes de abrir a W2 (contrato público; mudar depois quebra quem já instalou). *(concluído)*
2. **`R4`** — go/no-go da primeira publicação pública (host legado na época; canônico agora GitHub; irreversível; usuários passam a executar os hooks Python na máquina deles). *(concluído)*
3. **`N9`** — go/no-go da submissão ao marketplace comunitário `claude-plugins-community` (3ª porta sem volta se reaberta). **Cancelado 2026-08-16 (legacy/OE)** — fora da campanha BT-\*; reabrir só com go/no-go explícito do líder **depois** da campanha.

## Decisões da auditoria (saída da auditoria de 9 dimensões)

- **AUD-D01 (canal de distribuição): DECIDIDO → GitHub único + community marketplace (ordem líder 2026-08-16 prevalece sobre “AMBOS” legado).** Submeter ao marketplace oficial `claude-plugins-community` (auto-update dinâmico); host de desenvolvimento e distribuição canônico = `github.com/petrinhu/bigtech_plugin`. Host legado (forja anterior + CI legada) **eliminados** do produto (BT-3).
- **AUD-D02 (GitHub canônico): DECIDIDO → GitHub é a origem.** Repo público GitHub para desenvolvimento, CI e submissão ao oficial (item `DIST-1` + BT-3). Resolve AUD-U01.
- **AUD-D03 (glifo de travessão em tabelas): DECIDIDO → MANTER (exceção documentada).** O travessão como valor de célula/estado nas tabelas é símbolo de dado, não prosa; documentar a exceção à regra "zero em-dash". Remediar apenas os 10 em-dash de PROSA real (em AUD-R3/AUD-R5).
- **AUD-D04 (empacotar testes): pendente** — default: manter `hooks/tests/` e `hooks/README-tdd.md` no pacote (úteis para CI/contribuição). Reavaliar se quiser pacote mínimo.
- **AUD-U01: RESOLVIDO por AUD-D02 + ordem 2026-08-16** — o GitHub é o único host canônico e o canal de submissão garantido.

## Notas de cadência (pós-1.0 → campanha BT-*)

- **Campanha ativa = BT-\*** no topo da tabela (ondas W1..W5; plano `PLANO-MELHORIA-BIGTECH-CLAUDE-CODE-2026-08-16.md`). Main orquestra-only; ≤2 agents/rodada.
- **N8 ✅, N10 ✅.** **N9, OS-1..5, TOOL-1..4 cancelados 2026-08-16** como legacy/OE (ver Cancelamentos).
- **Não há caminho crítico `N8 → N9` aberto.** WIP de manutenção pós-1.0 em N9 encerrou com o cancelamento; não reabrir N9 durante a campanha sem ordem do líder.
- **N10** já concluído (não é mais opcional pendente).

## Cancelamentos 2026-08-16 (legacy / anti-OE)

Os itens seguem na TABELA UNIFICADA com Status `💡 Decisão tomada`; o motivo detalhado fica aqui.

- **N9** · Motivo Marketplace `claude-plugins-community` (W22 pós-1.0). One-way-door externo; **fora** das fases BT-0..BT-9. Manter vivo = OE de distribuição paralela à campanha de fonte-de-verdade/CI/porte. Reabrir só com go/no-go explícito do líder **depois** da campanha.
- **OS-1..OS-5** · Motivo Auditoria OS-agnóstico jun/2026; v0.2.0 já marcou OS-agnosticismo; `bin/python3.cmd`, globs Windows, CI multi-OS (BT-4) cobrem o núcleo. Itens presos em 🔍 = **dívida de verificação legada**, não roadmap da campanha. Residual cosmético (OS-3/4/5 docs) = OE se forçado agora.
- **TOOL-1..TOOL-4** · Motivo Auditoria política-tools jun/2026; `docs/principles/missing-tool-policy.md` já existe; doutrina híbrida decidida. Presos em 🔍 = verification aging legado, **não** fase do plano BT. Reabrir só se campanha/auditoria nova exigir.

## INBOX

Trabalho novo que aparecer no meio do caminho entra aqui como bullet e só depois vira linha da tabela (com ID, Onda e Pré-requisito atribuídos). Entradas abaixo em 02/12/2026.

- Journal do intake do `tab_pendencias` sem falha no Windows quando o arquivo está aberto (retry de `os.replace`; ramo `fix/intake-journal-windows-rename`, a39829d). Sem linha na tabela: 🔍 Pendente verificação, nada de ✅.
- Corridas de gravação de severidade MÉDIO do TDD (estado, trust store, fd do lock, migração do TODO; ramo `fix/atomic-write-races`, 2cd36d1). Sem linha na tabela: 🔍 Pendente verificação, nada de ✅.
- TAB-DR1 (`--drain` misto: integrate + keep no mesmo arquivo falhava com `classifiable_inbox_present`; portão isenta só as linhas julgadas na chamada; sucesso parcial mantido por decisão do líder; ramo `fix/drain-mixed-judgments`, 7be2331). Sem linha na tabela: ✅ Concluído (CI da main verde, run 47962702286, merge 0c0287c).
- TAB-DR2 (`--drain`: bloco `[triage ...]` dependia do 1º `:` da linha e linhas sem ID perdiam texto no keep; ramo `fix/drain-mixed-judgments`, 12c6875). Sem linha na tabela: ✅ Concluído (CI da main verde, run 47962702286, merge 0c0287c).
- TAB-DR3 (`--drain --json`: relatório de texto sem chaves legíveis por máquina; ramo `fix/drain-mixed-judgments`, 7be2331; decisão do líder em 07/12: sem flag nova, a linha judgment_keys basta). Sem linha na tabela: ✅ Concluído (CI da main verde, run 47962702286, merge 0c0287c).


## TABELA UNIFICADA

| ID | Onda | Grupo | Descrição Técnica | Prioridade | Pré-requisito | Dificuldade | Status | Estado Auditado |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| BT-0 | W1 | Campanha | PHASE 0 freeze/baseline/inventario campanha 2026-08-16: medir e fechar DoD (SHA repos + agents/skills/hooks + modelos) <!-- intake:cand-BT-0-2026-08-16 --> | Alta | — | Média | ✅ Concluído | ✓ |
| BT-3 | W2 | Distribuição | Remote GitHub canônico + purgar CI/host legado (`.forgejo`) e refs operacionais; oficial `github.com/petrinhu/bigtech_plugin` (sem apagar histórico git) <!-- intake:cand-BT-3-2026-08-16 --> | Alta | BT-0 | Média | ✅ Concluído | ✓ |
| BT-1 | W2 | Arquitetura | FABLE-ORG-ARCH: ADR source-of-truth dual-authority vault×plugin (PHASE 1) <!-- intake:cand-BT-1-2026-08-16 --> | Alta | BT-0 | Alta | ✅ Concluído | ✓ |
| BT-2 | W2 | Docs | docs/house: sync 10 manuais vault + README de navegação (cópia produto) <!-- intake:cand-BT-2-2026-08-16 --> | Alta | BT-0 | Média | ✅ Concluído | ✓ |
| BT-5 | W3 | Porte | Eliminar solo/headcount como porte (skill /bigtech + hooks + Cosimo alinhados; piso early) <!-- intake:cand-BT-5-2026-08-16 --> | Alta | BT-1 | Média | ✅ Concluído | ✓ |
| BT-6 | W3 | Governança | Inventário dual-authority agents: classificar CORE/OVERLAY/STALE/EXCLUSION + plano cutover <!-- intake:cand-BT-6-2026-08-16 --> | Alta | BT-1 | Alta | ✅ Concluído | ✓ |
| BT-4 | W3 | CI | CI multi-OS GitHub Actions (matrix espelho tab_pendencias: Ubuntu/Windows + containers) <!-- intake:cand-BT-4-2026-08-16 --> | Alta | BT-3 | Alta | ✅ Concluído | ✓ |
| BT-7 | W4 | Qualidade | Drift gate semântico registry/agents/skills (CI/hook; PHASE posterior) <!-- intake:cand-BT-7-2026-08-16 --> | Média | BT-6 | Alta | ✅ Concluído | ✓ |
| BT-8 | W4 | Evals | Evals de roteamento da skill /bigtech (constelação + porte) <!-- intake:cand-BT-8-2026-08-16 --> | Média | BT-5 | Alta | ✅ Concluído | ✓ |
| BT-9 | W5 | Release | Proteção de main + release gates (go/no-go do líder) (protecao remota GitHub, tag/PR) <!-- intake:cand-BT-9-2026-08-16 --> | Alta | BT-4 | Média | ✅ Concluído | ✓ |
| F1 | W1 | Fundação | Estrutura de diretórios + `.claude-plugin/plugin.json` (name=bigtech, Apache-2.0) + `marketplace.json` (name=petrinhu, 1 plugin, `source: "./"`). **One-way-door.** | Alta | — | Baixa | ✅ Concluído | — |
| R1 | W2 | Release | `LICENSE` Apache-2.0 + `NOTICE` (pull-early: desbloqueia AUD-LICENSE). | Alta | F1 | Baixa | ✅ Concluído | — |
| D3 | W2 | Docs | Gerar `docs/principles/hardware-resource-limits.md` **generalizado** (sem specs da máquina); ~20 agents dependem. | Média | F1 | Média | ✅ Concluído | — |
| D1a | W2 | Docs | Higienizar `TOOLING.md` (40 wikilinks — o doc mais pesado). **Piloto: gerou `docs/superpowers/higienizacao-template.md`.** | Alta | F1 | Alta | ✅ Concluído | — |
| D1b | W2 | Docs | Higienizar `ORG` + `pipeline_release_1.0` + `lideranca_pipeline_release` (core da constelação). | Alta | F1 | Alta | ✅ Concluído | — |
| D1c | W2 | Docs | Higienizar manuais: `DEPLOY_CHECKLIST`, `CONTRACT`, `TESTES`, `AGILE`, `AUDITORIAS`. | Média | F1 | Média | ✅ Concluído | — |
| D2 | W2 | Docs | Higienizar 3 docs de princípios (`arquitetura-principios`, `agile-methodology`, `anti-patterns`). | Média | F1 | Média | ✅ Concluído | — |
| H1 | W2 | Hooks | Portar hooks TDD (`tdd_guard`+`tdd_common`+`tdd_runner`+`tests/`); paths → `${CLAUDE_PLUGIN_ROOT}`. **51 testes passando.** | Média | F1 | Alta | ✅ Concluído | — |
| H2 | W2 | Hooks | Portar `bigtech_porte_reminder` + `bigtech_reinforce` (paths/marcador `.bigtech-porte`). | Média | F1 | Média | ✅ Concluído | — |
| H3 | W2 | Hooks | Criar `bigtech_session_init.py` (SessionStart: docs-bootstrap + aviso caveman via settings.json + sugestão deps). **Caminho crítico (§4.3).** | Alta | F1, D3 | Alta | ✅ Concluído | — |
| D4 | W3 | Docs | Reescrever ORG §0 — transferência do título de líder supremo/CEO ao usuário que instala. *(feito junto do D1b)* | Média | D1b | Média | ✅ Concluído | — |
| H4 | W3 | Hooks | `hooks/hooks.json` — registro central de todos os hooks (eventos + `${CLAUDE_PLUGIN_ROOT}`). *(antecipado para W2)* | Média | H1, H2, H3 | Baixa | ✅ Concluído | — |
| A1 | W3 | Agents | Higienizar 12 agents C-level (zero-wikilink→links relativos, instrução imperativa de leitura, refs só aos 50, despersonalizar). | Alta | D1*, D2, D3 | Média | ✅ Concluído | — |
| A2a | W3 | Agents | Higienizar 14 agents de Engenharia (architect, tech-lead, back/front/mobile/embedded/hardware, devops, perf, network, net-sec, security, qa, release). | Alta | D1*, D2, D3 | Alta | ✅ Concluído | — |
| A2b | W3 | Agents | Higienizar 4 agents de Dados/IA (data-engineer, data-scientist, ml-engineer, applied-ai-engineer). | Média | D1*, D2, D3 | Baixa | ✅ Concluído | — |
| A2c | W3 | Agents | Higienizar 7 agents de Produto/UX/Design (PM, BA, ux-researcher, ux-ui, ux-writer, a11y, art-director). | Média | D1*, D2, D3 | Média | ✅ Concluído | — |
| A2d | W3 | Agents | Higienizar 8 agents de Gestão+Marketing (eng-manager, scrum-master, content-seo, pr-comms, growth, community, customer-success, revenue-ops). | Média | D1*, D2, D3 | Média | ✅ Concluído | — |
| A2e | W3 | Agents | Higienizar 5 agents de Suporte/Docs/Legal/i18n (support, technical-writer, compliance-legal, internal-auditor, i18n-l10n). | Média | D1*, D2, D3 | Média | ✅ Concluído | — |
| S3 | W4 | Skills | Higienizar `/tab_pendencias` (zero-wikilink, `references/`). | Média | D1*, D2 | Média | ✅ Concluído | — |
| S1 | W4 | Skills | Higienizar `/bigtech` (listar só os 50, remover `/proj_jogo`, orquestração repassa path de docs aos subagents). | Alta | A1, A2*, D1* | Alta | ✅ Concluído | — |
| S2 | W4 | Skills | Higienizar `/proj_software` (refs só aos incluídos, zero-wikilink). | Média | A1, A2*, D1* | Média | ✅ Concluído | — |
| TST-T2 | W4 | Testes | Análise estática (ruff/mypy nos hooks + markdownlint + validação de schema JSON). | Média | H3, A2* | Baixa | ✅ Concluído | — |
| TST-T8 | W4 | Testes | Verificação de secrets (gitleaks/trufflehog) em todo o repo. | Alta | H4, A2*, D1* | Baixa | ✅ Concluído | — |
| TST-ORFAOS | W5 | Testes | **Validação ZERO-ÓRFÃOS** (gate §4.1): wikilinks=0 fora de código, paths locais=0, refs aos 20 excluídos=0, termos pessoais=0, links Markdown órfãos=0. | Alta | D1*, D2, D3, D4, A1, A2*, S1, S2, S3 | Alta | ✅ Concluído | — |
| TST-DEPS | W5 | Testes | Scanning de dependências + CVEs (pip-audit / trivy / OSV) dos hooks. | Baixa | H1, H4 | Baixa | ✅ Concluído | — |
| TST-T14 | W5 | Testes | Smoke test de instalação: marketplace local → `/plugin install` → carregar 50 agents + 3 skills + hooks; agent resolve e lê um manual. | Alta | H4, A1, A2*, S1, S2, S3, R1 | Média | ✅ Concluído | — |
| R2 | W5 | Release | `README.md` (instalação via marketplace, ritual de boas-vindas/CEO, compat caveman, deps playwright/superpowers, lista de agents/skills). | Alta | D4, H3, S1 | Média | ✅ Concluído | — |
| R3 | W5 | Release | `CHANGELOG.md` v0.1.0. | Baixa | F1 | Baixa | ✅ Concluído | — |
| AUD-SEC | W6 | Auditoria | Segurança dos hooks Python (silent-fail, sem exec inseguro/path traversal, não bloqueia) + secrets. | Alta | H4, TST-T2, TST-T8 | Alta | ✅ Concluído | ✓ |
| AUD-PRIV | W6 | Auditoria | Privacidade/despersonalização: zero dados pessoais (nome/títulos/infra/specs de máquina). **Gate de publicação.** | Alta | TST-ORFAOS | Média | ✅ Concluído | ✓ |
| AUD-LICENSE | W6 | Auditoria | Licença/atribuição: Apache-2.0 correta + `NOTICE` + compatibilidade da origem dos docs. | Alta | R1, D1* | Baixa | ✅ Concluído | ✓ |
| AUD-QUALITY | W6 | Auditoria | Qualidade/consistência de docs/agents/skills (sem god-doc, refs coerentes, terminologia única CEO). | Média | D1*, A1, A2*, S1 | Média | ✅ Concluído | ✓ |
| TST-T15 | W7 | Testes | Pré-CI: rodar a suíte local (estática + pytest dos hooks + zero-órfãos) antes do push. | Média | TST-T2, TST-ORFAOS, TST-T14 | Baixa | ✅ Concluído | — |
| AUD-REPORT | W7 | Auditoria | Relatório final consolidado (score, sumário de achados, remediação) antes do gate. | Alta | AUD-SEC, AUD-PRIV, AUD-LICENSE, AUD-QUALITY | Média | ✅ Concluído | ✓ |
| R4 | W8 | Release | `git init` + primeira publicação pública (host legado da época; canônico agora `github.com/petrinhu/bigtech_plugin`). **Gate de publicação / one-way-door — go/no-go do líder supremo.** | Alta | TST-T14, TST-T15, TST-ORFAOS, AUD-REPORT | Baixa | ✅ Concluído | — |
| W-WIKI | W8 | Release | Wiki do repo (GitHub wiki-native) + doc `.md` extensa em registro didático para INICIANTE (explica jargão, passo-a-passo). Deriva de `docs/` (linka, não duplica). Execução via `technical-writer`/`ux-writer`. | Baixa | R4 | Média | ✅ Concluído | ✓ |
| N1 | W9 | Manutenção | Conformidade 100% (`validate --strict` + `tag`): marketplace description + migração `CLAUDE.md` → `DEVELOPMENT.md`. *(release 0.1.2)* | Alta | R4 | Baixa | ✅ Concluído | — |
| N2 | W9 | Manutenção | Badges no `README` + badge de release dinâmico (endpoint shields do host da época; canônico agora GitHub). *(releases 0.1.2/0.1.3/0.1.5)* | Média | R4 | Baixa | ✅ Concluído | — |
| N3 | W9 | Manutenção | Aviso de compatibilidade só-Claude (`README` + `AGENTS.md` + os 50 agents). *(release 0.1.3)* | Média | R4 | Baixa | ✅ Concluído | — |
| N4 | W9 | Manutenção | `AskUserQuestion` no campo `tools` dos 50 agents (alinhamento com a autoridade do líder supremo). *(release 0.1.4)* | Média | R4 | Média | ✅ Concluído | — |
| N5 | W9 | Manutenção | Integração `tab_pendencias`: hook `tab_pendencias_reminder` + pre-flight de `TODO.md` nos 50 agents + coluna Ferramentas no catálogo. *(release 0.1.6)* | Alta | R4, N4 | Média | ✅ Concluído | — |
| N6 | W9 | Distribuição | Higienização de distribuição: `docs/superpowers` + `TODO`/`TESTES`/`AUDITORIAS` fora do pacote (gitignored); zero PII/wikilinks no tracked. *(release 0.1.6)* | Alta | R4 | Média | ✅ Concluído | — |
| N7 | W9 | Manutenção | CI resiliente no runner lazy do host anterior (legado, removido; pipeline tolerante a flaky). *(releases 0.1.5/0.1.6)* | Média | R4 | Média | ✅ Concluído | — |
| N8 | W10 | Release | Fechar 0.1.6: CI verde + tag `bigtech--v0.1.6` (imutável) + Release formal. **One-way-door técnico (tag); destravou N9 e N10.** Concluído: CI verde no lazy (1m4s), tag e Release publicadas. | Alta | N1, N5, N6, N7 | Baixa | ✅ Concluído | — |
| N10 | W12 | Release | Releases formais retroativas 0.1.0 / 0.1.1 (mecânica de Release repetida x2). **Two-way-door; paralelizável com W11. Opcional: dropar com razão registrada se não for puxado.** | Baixa | N8 | Baixa | ✅ Concluído | — |
| N11 | W13 | Sincronização | Portar dos fontes a regra "porte nunca rebaixa para solo" (piso early; anti-OE calibrado por complexidade): no `cosimo-chief-of-staff` remover a faixa Solo da tabela de porte e renomear o Pipeline-Sprint para early minimalista; nos ~19 agents trocar "projeto solo" por "projeto pequeno". Espelha o commit `a2d68212`. | Média | — | Média | ✅ Concluído | — |
| N12 | W13 | Sincronização | Confirmar fallback de modelo para `opus` e zero resíduo indevido de `fable` (espelha `e9056515`). Os orquestradores do plugin já usam `opus`; a única menção a `fable` é histórica no `CHANGELOG`. Verificação. | Baixa | — | Baixa | ✅ Concluído | — |
| N13 | W13 | Sincronização | Portar a atualização da skill `tab_pendencias` (gate por complexidade + determinação de agente; espelha `e68cc7e3` do submodule) para `skills/tab_pendencias/`. | Média | — | Baixa | ✅ Concluído | — |
| N14 | W14 | Auditoria | **Re-higienização de PII e wikilinks pós-sincronização (DoD recorrente).** Rodar o gate zero-órfãos (`validate_plugin.py`) + verificação de PII/wikilinks no conteúdo tracked, garantindo que os portes N11-N13 não reintroduziram nome do autor, paths locais, wikilinks `[[ ]]` nem links órfãos no distribuível. | Alta | N11, N12, N13 | Baixa | ✅ Concluído | — |
| AUD-R1 | W15 | Auditoria | 🔴 Remediar críticos de conteúdo (via technical-writer): SECURITY.md para 6 hooks (F01); acentuação pt-br completa de `hooks/README-tdd.md`, `skills/tab_pendencias/SKILL.md` e `references/catalogo-testes-auditorias.md` (F02-F04); reparar os índices dos manuais distribuídos `AUDITORIAS.md` e `TESTES.md` (âncoras mortas + salto de heading) (F05-F06). | Alta | — | Alta | ✅ Concluído | ✓ |
| AUD-R2 | W15 | Auditoria | 🔴 Cobertura de testes dos hooks (via qa-engineer): criar testes de `tab_pendencias_reminder` + `bigtech_session_init`/`porte_reminder`/`reinforce`; exercitá-los no smoke; desfixar "52 testes" nos comentários (F07, F08, F20). | Alta | — | Média | ✅ Concluído | ✓ |
| AUD-R3 | W16 | Auditoria | 🟠 Conteúdo/acentuação pontual (secao/ate/criterios), em-dash de prosa (10 ocorrências) e comando de instalação consistente entre README e AGENTS (F09-F17). | Média | AUD-D01, AUD-D03 | Média | ✅ Concluído | ✓ |
| AUD-R4 | W16 | Auditoria | 🟠 Acessibilidade (via accessibility-specialist): alt descritivo do badge de CI + alternativa textual dos diagramas Mermaid em ORG/lideranca/pipeline (F18, F19). | Média | — | Baixa | ✅ Concluído | ✓ |
| AUD-R5 | W17 | Auditoria | 🟢 Cosméticos de conteúdo (via technical-writer): AGENTS.md versão para 0.1.6 (F21), ORG inclui CAIO na lista histórica (F22), naming "OpenAI Codex" uniforme (F28), over-engineering hifenizado (F29), travessão em heading do cosimo (F30), a11y menores (F31). | Baixa | AUD-D03 | Baixa | ✅ Concluído | ✓ |
| AUD-R6 | W17 | Auditoria | 🟢 Cosméticos de CI/build (via devops-sre): comentário do CI cita o smoke (F23), `claude plugin validate --strict` oficial no preci/CI (F24), trava de sync de versão entre os 2 manifestos (F25), remover `.gitkeep` redundantes (F26), faixa de ano no NOTICE (F27). | Baixa | — | Baixa | ✅ Concluído | ✓ |
| I18N-1 | W18 | i18n | **Tradução bilíngue (1-eng-intl + 2-pt-br no MESMO arquivo)** de README, wiki e demais docs user-facing (AGENTS, docs/), via i18n-l10n-specialist: inglês internacional primeiro, pt-br em seguida, no mesmo arquivo. Habilita alcance internacional no marketplace oficial. | Média | AUD-R1, AUD-R3, AUD-R5 | Alta | ✅ Concluído | — |
| AUD-R7 | W19 | Auditoria | **Re-auditoria final pós-remediação** (internal-auditor): rodar N14 (re-higienização PII/wikilinks) + re-testar os achados; virar Estado Auditado para ✓; gate final antes da submissão ao marketplace. | Alta | AUD-R1, AUD-R2, AUD-R3, AUD-R4, AUD-R5, AUD-R6, I18N-1 | Média | ✅ Concluído | ✓ |
| DIST-1 | W20 | Distribuição | Estabelecer GitHub público (`github.com/petrinhu/bigtech_plugin`) para submissão ao marketplace oficial (AUD-D02; resolve AUD-U01). Host legado deixou de ser origem. | Alta | AUD-R7 | Média | ✅ Concluído | — |
| SUB-1 | W21 | Distribuição | Preparar o material de submissão ao marketplace oficial `claude-plugins-community` (via product-marketing-manager + technical-writer): descrição de loja em inglês internacional, keywords/categoria, checklist de prontidão (`validate --strict`, repo público GitHub, LICENSE/SECURITY/README bilíngue), link do repo GitHub e dossiê de revisão para o líder aprovar antes do envio. | Alta | DIST-1, AUD-R7 | Baixa | ✅ Concluído | — |
| N9 | — | Distribuição | [CANCELADO 2026-08-16: legacy/OE — fora da campanha BT-*; marketplace community = one-way-door externo W22 pós-1.0, não fase BT-0..9. Reabrir só com go/no-go do líder pós-campanha.] Submissão a `claude-plugins-community` (PR); canal canônico GitHub + community (AUD-D01). | Alta | SUB-1, AUD-R7, DIST-1 | Alta | 🚫 Cancelado | — |
| OS-1 | — | OS-Agnóstico | [CANCELADO 2026-08-16: legacy/OE — fora da campanha BT-*; dívida de verificação legada jun/2026; núcleo coberto por `bin/python3.cmd` + CI multi-OS BT-4.] Auditoria OS: `hooks.json`/`python3` no Windows. Decisão 2026-06-20: Windows nativo. | Alta | — | Média | 🚫 Cancelado | — |
| OS-2 | — | OS-Agnóstico | [CANCELADO 2026-08-16: legacy/OE — fora da campanha BT-*; verificação legada TDD Windows; núcleo globs/separadores + CI multi-OS BT-4.] TDD no Windows: shell/glob/preset php. | Média | OS-1 | Média | 🚫 Cancelado | — |
| OS-3 | — | OS-Agnóstico | [CANCELADO 2026-08-16: legacy/OE — fora da campanha BT-*; residual cosmético visual-design-director Linux-only = OE se forçado agora.] Gêmeos macOS/Windows para open/screenshot. | Média | — | Baixa | 🚫 Cancelado | — |
| OS-4 | — | OS-Agnóstico | [CANCELADO 2026-08-16: legacy/OE — fora da campanha BT-*; residual cosmético docs portabilidade = OE se forçado agora.] Notas OS em hardware-resource-limits/CONTRACT/TOOLING. | Média | — | Média | 🚫 Cancelado | — |
| OS-5 | — | OS-Agnóstico | [CANCELADO 2026-08-16: legacy/OE — fora da campanha BT-*; residual cosmético hooks (ValueError/exit/encoding) = OE se forçado agora.] Robustez cross-OS fail-open. | Baixa | — | Baixa | 🚫 Cancelado | — |
| TOOL-1 | — | Política-Tools | [CANCELADO 2026-08-16: legacy/OE — fora da campanha BT-*; doutrina híbrida já decidida 2026-06-20; verification aging legado, não fase BT.] Conflito TOOLING vs TESTES/AUDITORIAS (auto-instalar vs AskUserQuestion). | Alta | — | Média | 🚫 Cancelado | — |
| TOOL-2 | — | Política-Tools | [CANCELADO 2026-08-16: legacy/OE — fora da campanha BT-*; `docs/principles/missing-tool-policy.md` já existe; aging de verificação legado.] Promover missing-tool-policy cross-cutting. | Alta | TOOL-1 | Média | 🚫 Cancelado | — |
| TOOL-3 | — | Política-Tools | [CANCELADO 2026-08-16: legacy/OE — fora da campanha BT-*; propagação residual agents = verification aging legado.] Propagar missing-tool-policy aos agents. | Média | TOOL-2 | Média | 🚫 Cancelado | — |
| TOOL-4 | — | Política-Tools | [CANCELADO 2026-08-16: legacy/OE — fora da campanha BT-*; alinhamento TOOLING/TESTES residual = OE se forçado agora.] Install OS-aware no TOOLING.md. | Baixa | TOOL-2 | Baixa | 🚫 Cancelado | — |
| TST-BT-1 | W6 | Testes | Revalidar suite campanha: `preci.sh` + pytest hooks + validate_plugin + smoke + CI multi-OS verde no SHA final (pós BT-5..BT-8; espelha T15/T14 no escopo da campanha). Ver `TESTES.md` § Campanha 2026-08-16. | Alta | BT-5,BT-6,BT-7,BT-8 | Média | ✅ Concluído | ✓ |
| AUD-BT-1 | W7 | Auditoria | Auditoria de campanha bigtech 2026-08-16: dual-authority, porte solo/headcount, source-of-truth, CI matrix, zero host legado operacional. Consolida no espírito de AUD-REPORT (sem recriar REPORT). Ver `AUDITORIAS.md` § Campanha 2026-08-16. Relatório: `docs/campanha/2026-08-16-aud-bt1-campaign-audit.md`. | Alta | TST-BT-1, BT-1, BT-5, BT-6 | Alta | ✅ Concluído | ✓ |
| CONS-00 | W0 | Consolidação | Consolidação v2.0.0: Descartar a edição alheia de docs/house/CONTRACT.md, com cópia prévia e corpo igual ao vault (decisão do líder P7=B). Sem documento versionado; plano CONS do CTO de 20/11/2026. Evidência: commit 5e93091, tag v2.3.9, CI run 46780806660. <!-- intake:cand-CONS-00 --> | Alta | — | Média | ✅ Concluído | — |
| CONS-01 | W0 | Consolidação | Consolidação v2.0.0: Linha de base: detalhes do plugin, md5 das cópias globais, pré-CI e contagens de privacidade. Sem documento versionado; plano CONS do CTO de 20/11/2026 Superada: pela v2.0.0 publicada e pela v2.3.9; artefato local não versionado. Decisão do líder, 01/12/2026. <!-- intake:cand-CONS-01 --> | Alta | CONS-00 | Média | 🚫 Cancelado | — |
| CONS-02 | W0 | Consolidação | Consolidação v2.0.0: Worktree do ramo consolidacao-plugin e .worktrees/ ignorado pelo git. Sem documento versionado; plano CONS do CTO de 20/11/2026. Evidência: commit 5e93091, tag v2.3.9, CI run 46780806660. <!-- intake:cand-CONS-02 --> | Alta | CONS-00 | Média | ✅ Concluído | — |
| CONS-03 | W0 | Consolidação | Consolidação v2.0.0: Portões primeiro: zero-órfãos sem lista de excluídos, termos pessoais novos, varredura vazia reprova. Sem documento versionado; plano CONS do CTO de 20/11/2026. Evidência: commit 5e93091, tag v2.3.9, CI run 46780806660. <!-- intake:cand-CONS-03 --> | Alta | CONS-02 | Média | ✅ Concluído | — |
| CONS-04 | W0 | Consolidação | Consolidação v2.0.0: Spec §2.2 do plugin alinhada às decisões do líder de 20/11/2026 (arquivo local, sem commit). Sem documento versionado; plano CONS do CTO de 20/11/2026 Superada: pela v2.0.0 publicada e pela v2.3.9; artefato local não versionado. Decisão do líder, 01/12/2026. <!-- intake:cand-CONS-04 --> | Alta | CONS-02 | Média | 🚫 Cancelado | — |
| CONS-04A | W0 | Consolidação | Consolidação v2.0.0: Declaração de que as instruções do usuário prevalecem sobre o plugin: hooks, ORG, manuais, README, agents e skills. Sem documento versionado; plano CONS do CTO de 20/11/2026. Evidência: commit 5e93091, tag v2.3.9, CI run 46780806660. <!-- intake:cand-CONS-04A --> | Alta | CONS-03 | Média | ✅ Concluído | — |
| CONS-04B | W0 | Consolidação | Consolidação v2.0.0: Privacidade na árvore: scripts/sync_house.py sem caminhos e nomes pessoais, e portão que varre docs/house. Sem documento versionado; plano CONS do CTO de 20/11/2026 <!-- intake:cand-CONS-04B --> | Alta | CONS-03 | Média | ✅ Concluído | Verificado: commit 5cea004 (DA-87); CI verde na v2.3.10. |
| CONS-05 | W1 | Consolidação | Consolidação v2.0.0: tab_pendencias atual para dentro do plugin, sob Apache-2.0. Sem documento versionado; plano CONS do CTO de 20/11/2026 <!-- intake:cand-CONS-05 --> | Alta | CONS-04A, CONS-04B | Média | ✅ Concluído | Verificado: skill em c5d6b35/5e93091 e LICENSE Apache em 0818aec; CI verde na v2.1.0. |
| CONS-06 | W1 | Consolidação | Consolidação v2.0.0: Agents de jogo para dentro do plugin (gameplay_engineer renomeado para gameplay-engineer). Sem documento versionado; plano CONS do CTO de 20/11/2026 <!-- intake:cand-CONS-06 --> | Alta | CONS-04A, CONS-04B | Média | ✅ Concluído | Verificado: agents/gameplay-engineer.md em 5e93091; CI verde na v2.1.0. |
| CONS-07 | W1 | Consolidação | Consolidação v2.0.0: Agents forenses, pedagógico, literário e de diagnóstico para dentro do plugin. Sem documento versionado; plano CONS do CTO de 20/11/2026 <!-- intake:cand-CONS-07 --> | Alta | CONS-04A, CONS-04B | Média | ✅ Concluído | Verificado: agents dr-advogado, learning-designer, narrative-writer, linux-diag em 5e93091; CI verde na v2.1.0. |
| CONS-08 | W1 | Consolidação | Consolidação v2.0.0: Agents de sobreposição e fronteiras de roteamento. Sem documento versionado; plano CONS do CTO de 20/11/2026 <!-- intake:cand-CONS-08 --> | Alta | CONS-04A, CONS-04B | Média | ✅ Concluído | — |
| CONS-09 | W1 | Consolidação | Consolidação v2.0.0: As 8 skills consumidoras dos agents para dentro do plugin (P3=A). Sem documento versionado; plano CONS do CTO de 20/11/2026 <!-- intake:cand-CONS-09 --> | Alta | CONS-06, CONS-07, CONS-08 | Média | 🔍 Pendente verificação | Prova: Lista em CHANGELOG.md:320 (2.0.0); 8 skills presentes em skills/ (commit 5e93091). |
| CONS-09V | W1 | Consolidação | Consolidação v2.0.0: Corrigir os manuais na raiz do vault contra as regras do líder, com cópia prévia (Q-V=B). Sem documento versionado; plano CONS do CTO de 20/11/2026 <!-- intake:cand-CONS-09V --> | Alta | CONS-04B | Média | ✅ Concluído | — |
| CONS-10 | W1 | Consolidação | Consolidação v2.0.0: Manuais do vault em docs/house com transformação só de privacidade, mais audit-seo.md e CLAUDE.md. Sem documento versionado; plano CONS do CTO de 20/11/2026 <!-- intake:cand-CONS-10 --> | Alta | CONS-09V | Média | ✅ Concluído | — |
| CONS-11 | W1 | Consolidação | Consolidação v2.0.0: Spike de dependências do plugin: bundle com opt-out e resolução de versão sem tag bigtech--v2.0.0. Sem documento versionado; plano CONS do CTO de 20/11/2026 <!-- intake:cand-CONS-11 --> | Alta | CONS-03 | Média | ✅ Concluído | — |
| CONS-11A | W1 | Consolidação | Consolidação v2.0.0: Ícone do plugin pelo art-director (P8=A). Sem documento versionado; plano CONS do CTO de 20/11/2026 Superada: ícone em 5e93091, atribuição pelo CHANGELOG 2.0.0. Ratificado pelo líder em 01/12/2026. <!-- intake:cand-CONS-11A --> | Alta | CONS-03 | Média | 🚫 Cancelado | — |
| CONS-12 | W2 | Consolidação | Consolidação v2.0.0: Roteamento e contagens para 71 agents. Sem documento versionado; plano CONS do CTO de 20/11/2026 <!-- intake:cand-CONS-12 --> | Alta | CONS-05, CONS-09 | Média | ✅ Concluído | Verificado: 71 agents em 5e93091; CI verde na v2.1.0. |
| CONS-12A | W2 | Consolidação | Consolidação v2.0.0: Texto final do aviso de dependência, pelo ux-writer. Sem documento versionado; plano CONS do CTO de 20/11/2026 <!-- intake:cand-CONS-12A --> | Alta | CONS-11 | Média | ✅ Concluído | — |
| CONS-13 | W2 | Consolidação | Consolidação v2.0.0: Cópia única dos manuais em docs/house e reaponte dos links (P4=A). Sem documento versionado; plano CONS do CTO de 20/11/2026 <!-- intake:cand-CONS-13 --> | Alta | CONS-10 | Média | ✅ Concluído | ✓ conferido no plugin em 02/12 (5e93091): único conjunto de manuais em docs/house; sem link quebrado para os caminhos antigos (docs/manuals removido) |
| CONS-14 | W2 | Consolidação | Consolidação v2.0.0: Hooks: lembrete único de TODO.md, sem comando inexistente. Sem documento versionado; plano CONS do CTO de 20/11/2026 <!-- intake:cand-CONS-14 --> | Alta | CONS-05 | Média | ✅ Concluído | ✓ conferido no plugin em 02/12 (5e93091; texto em inglês em 80bf07b): lembrete único por sessão; /bigtech:tab_pendencias e --reorder existem; sem comando inexistente nas docs vivas |
| CONS-15 | W2 | Consolidação | Consolidação v2.0.0: Neutralizar os conflitos com as regras do usuário apontados pelas auditorias, com padrão novo para todos. Sem documento versionado; plano CONS do CTO de 20/11/2026 <!-- intake:cand-CONS-15 --> | Alta | CONS-12, CONS-13 | Média | ✅ Concluído | Verificado: commits 6e7b5b3, b9b096f e 1897f4d (primeira tag v2.3.10); CI verde na v2.3.10. |
| CONS-16 | W2 | Consolidação | Consolidação v2.0.0: Bundle bigtech-completo 2.0.0 com aviso forte de dependência, e versão 2.0.0 em todos os manifestos. Sem documento versionado; plano CONS do CTO de 20/11/2026 Superada: entregue em 5e93091 e Release v2.0.0; manifestos seguem a versão corrente. Decisão do líder, 01/12/2026. <!-- intake:cand-CONS-16 --> | Alta | CONS-11, CONS-12A | Média | 🚫 Cancelado | — |
| CONS-17 | W3 | Consolidação | Consolidação v2.0.0: Documentação do plugin: README EN e PT, AGENTS, CLAUDE, CHANGELOG [2.0.0] e notas do Release. Sem documento versionado; plano CONS do CTO de 20/11/2026 <!-- intake:cand-CONS-17 --> | Alta | CONS-14, CONS-15, CONS-16 | Média | ✅ Concluído | Verificado: commit 5e93091 (CHANGELOG [2.0.0]); primeira tag com CI verde v2.1.0. |
| CONS-18 | W3 | Consolidação | Consolidação v2.0.0: Verificação do conjunto e auditoria independente. Sem documento versionado; plano CONS do CTO de 20/11/2026 Superada: o snapshot da 2.0.0 não existe mais; dez releases posteriores verificados. Decisão do líder, 01/12/2026. <!-- intake:cand-CONS-18 --> | Alta | CONS-17 | Média | 🚫 Cancelado | — |
| CONS-19 | W3 | Consolidação | Consolidação v2.0.0: Merge local em main e verificação do plugin vivo, com OK do líder. Sem documento versionado; plano CONS do CTO de 20/11/2026 Superada: merge da 2.0.0 ratificado pelo líder em 01/12/2026; CI verde no run 46780806660. <!-- intake:cand-CONS-19 --> | Alta | CONS-18 | Média | 🚫 Cancelado | — |
| CONS-20 | W3 | Consolidação | Consolidação v2.0.0: Wiki do plugin conferida por clone fresco (W-WIKI). Sem documento versionado; plano CONS do CTO de 20/11/2026 Evidência: wiki commit 4b6c04c (branch master do wiki; 77b4ee7 versão 2.3.9 e contagens reconciliadas; 8178f39 skills que só rodam digitadas). <!-- intake:cand-CONS-20 --> | Alta | CONS-19 | Média | ✅ Concluído | — |
| CONS-09V2 | W1 | Consolidação | Consolidação v2.0.0: Corrigir no vault as linhas que a CONS-09V deixou de fora (regra geral do líder e Q-V=B). Sem documento versionado; plano CONS do CTO de 20/11/2026 <!-- intake:cand-CONS-09V2 --> | Alta | CONS-09V | Média | ⏳ Pendente | Plugin: regra geral feita (CONTRACT.md:7, 71/71 agents; teste scripts/tests/test_neutralidade_regras_usuario.py, 19 passed). Falta: confirmar no vault (fora do repo); pontos ANPD de CHANGELOG.md:79 abertos no plugin. |
| CONS-09V3 | W1 | Consolidação | Consolidação v2.0.0: Igualar os espelhos de Resources/Standards do vault aos manuais da raiz corrigidos, com cópia prévia. Sem documento versionado; plano CONS do CTO de 20/11/2026 <!-- intake:cand-CONS-09V3 --> | Alta | CONS-09V2 | Média | ⏳ Pendente | Reaberto pelo líder: sem evidência no vault em 02/12. Não verificável no repo: artefato no vault, fora do origin/main. Depende de CONS-09V2; plugin ainda com pontos ANPD abertos (CHANGELOG.md:79). ⚠ falta: cópia prévia dos espelhos não localizada no vault; a igualdade dos espelhos existentes foi conferida. |
| CONS-12B | W2 | Consolidação | Consolidação v2.0.0: Agents existentes: descriptions na faixa de 800 a 900 caracteres com orçamento de tokens medido, PubMed, MCP no tools, fallback do AskUserQuestion e prazo da ANPD conferido na fonte oficial. Sem documento versionado; plano CONS do CTO de 20/11/2026 <!-- intake:cand-CONS-12B --> | Alta | CONS-12 | Média | ✅ Concluído | — |
| CONS-05S | W2 | Consolidação | Consolidação v2.0.0: Endurecer a escrita de estado do tab_pendencias (inbox, journal, lock e sync recusam symlink e diretório alheio, temporário por mkstemp). Sem documento versionado; plano CONS do CTO de 20/11/2026 <!-- intake:cand-CONS-05S --> | Alta | CONS-05 | Média | ✅ Concluído | Verificado: concurrent_inbox.py, intake_journal.py e teste em 5e93091; CI verde na v2.1.0. |
| CONS-10A | W2 | Consolidação | Consolidação v2.0.0: Caminho do vault por config local no gate do sync e link para fora de docs/house vira texto simples (decisão do líder). Desvio aceito pelo líder em 02/12: os 4 wikilinks em bloco de código (C++ `[[nodiscard]]`, exemplo `[[X]]`) ficam. Sem documento versionado; plano CONS do CTO de 20/11/2026 <!-- intake:cand-CONS-10A --> | Alta | CONS-10 | Baixa | 🔍 Pendente verificação | Entregue: transformação T6 no sync_house.py (wikilink para fora de docs/house vira rótulo ou nome do alvo; código fica). docs/house regenerado: 46 wikilinks externos fora de código viraram texto; 123 internos mantidos; 4 externos em código (`[[nodiscard]]` C++, `[[X]]` exemplo) preservados por desenho. Gate PASS com vault e chave. Falta: CI verde para ✅. |
| CONS-14A | W2 | Consolidação | Consolidação v2.0.0: Hook do tab_pendencias devolve additionalContext dentro de hookSpecificOutput, como a doc oficial de hooks exige, e ruff limpo no teste de escrita segura. Sem documento versionado; plano CONS do CTO de 20/11/2026 <!-- intake:cand-CONS-14A --> | Alta | CONS-14, CONS-05S | Baixa | ✅ Concluído | Verificado: commit 5e93091; hookSpecificOutput.additionalContext; primeira tag com CI verde v2.1.0. |
| CONS-09W | — | Consolidação | Consolidação v2.0.0: watchcode, manter_ligado e olhe_agentes dentro do plugin, sem dado pessoal, com caminho pela pasta da skill e baseline local (ordem do líder). Sem documento versionado; plano CONS do CTO de 20/11/2026 Skill fora do plugin; vive na config do usuário. <!-- intake:cand-CONS-09W --> | Alta | CONS-04B | Média | 🚫 Cancelado | — |
| CONS-09G | W1 | Consolidação | Consolidação v2.0.0: github-gossips dentro do plugin, com repo do barramento em config local, dependências opcionais com aviso e registro MCP opt-in (ordem do líder). Sem documento versionado; plano CONS do CTO de 20/11/2026 Superada: 5e93091, gossips global. Ratificado pelo líder em 01/12/2026. <!-- intake:cand-CONS-09G --> | Alta | CONS-04B | Alta | 🚫 Cancelado | — |
| CONS-12C | W2 | Consolidação | Consolidação v2.0.0: Contagem de 12 para 16 skills no drift, no smoke e nos evals (ordem do líder). Sem documento versionado; plano CONS do CTO de 20/11/2026 Superada: pela fusão da 2.2.0, 15 skills. Ratificado pelo líder em 01/12/2026. <!-- intake:cand-CONS-12C --> | Alta | CONS-09W, CONS-09G | Baixa | 🚫 Cancelado | — |
| CONS-15p | W2 | Consolidação | Consolidação v2.0.0: Auditoria de conflito com as regras do usuário nos arquivos que entraram depois das auditorias (20 agents, 13 skills), só leitura. Sem documento versionado; plano CONS do CTO de 20/11/2026 Superada: auditoria do conjunto 2.0.0 substituída pelos dez releases posteriores verificados. Decisão do líder, 01/12/2026. <!-- intake:cand-CONS-15p --> | Alta | CONS-09 | Baixa | 🚫 Cancelado | — |
| CONS-03B | W2 | Consolidação | Consolidação v2.0.0: Validador varre só arquivos versionados (git ls-files), ignorando node_modules e o que o git ignora. Sem documento versionado; plano CONS do CTO de 20/11/2026. Evidência: commit 5e93091, tag v2.3.9, CI run 46780806660. <!-- intake:cand-CONS-03B --> | Alta | CONS-03 | Baixa | ✅ Concluído | — |
| CONS-09V4 | W2 | Consolidação | Consolidação v2.0.0: Levar ao vault o que só as cópias antigas do plugin tinham, porte early/scale/bigtech e sem dado de máquina (decisões do líder). Sem documento versionado; plano CONS do CTO de 20/11/2026 <!-- intake:cand-CONS-09V4 --> | Alta | CONS-09V3 | Média | ✅ Concluído | ✓ conferido no vault em 02/12 |
| CONS-09S | — | Consolidação | Consolidação v2.0.0: Segurança das skills watchcode, manter_ligado e github-gossips: estado privado, entrada não confiável validada, log sanitizado e conteúdo do GitHub marcado como não confiável. Sem documento versionado; plano CONS do CTO de 20/11/2026 Skill fora do plugin; vive na config do usuário. <!-- intake:cand-CONS-09S --> | Alta | CONS-09W, CONS-09G | Alta | 🚫 Cancelado | — |
| CONS-10B | W2 | Consolidação | Consolidação v2.0.0: Ressincronizar docs/house a partir do vault atualizado. Sem documento versionado; plano CONS do CTO de 20/11/2026 <!-- intake:cand-CONS-10B --> | Alta | CONS-09V4 | Baixa | ✅ Concluído | ✓ conferido no vault em 02/12 |
| CONS-09S2 | W2 | Consolidação | Consolidação v2.0.0: github-gossips: tipo de evento cruzado com o corpo assinado e entrega repetida descartada. Sem documento versionado; plano CONS do CTO de 20/11/2026. Superada: github-gossips saiu do plugin na 2.0.0 (CHANGELOG.md:202); commit 5e93091, tag v2.3.9, CI run 46780806660. <!-- intake:cand-CONS-09S2 --> | Alta | CONS-09S | Baixa | 🚫 Cancelado | — |
| CONS-15d | W2 | Consolidação | Consolidação v2.0.0: Scripts e tools do tab_pendencias com mensagens e comentários neutros, sem citar regras pessoais. Sem documento versionado; plano CONS do CTO de 20/11/2026 <!-- intake:cand-CONS-15d --> | Alta | CONS-15 | Baixa | ✅ Concluído | Verificado: commit 5e93091 (test_neutralidade_regras_usuario.py); primeira tag com CI verde v2.1.0. |
| CONS-17b | W3 | Consolidação | Consolidação v2.0.0: Sobras do segundo host nos agents, plano de campanha em docs/campanha e superfície de segurança da 2.0.0 no SECURITY e no PRIVACY. Sem documento versionado; plano CONS do CTO de 20/11/2026 <!-- intake:cand-CONS-17b --> | Alta | CONS-17 | Baixa | ✅ Concluído | Verificado: commit 5e93091; primeira tag com CI verde v2.1.0. |
| CONS-14B | W3 | Consolidação | Consolidação v2.0.0: Carimbo de sessão do hook do tab_pendencias em diretório privado e links do CLAUDE.md de desenvolvimento. Sem documento versionado; plano CONS do CTO de 20/11/2026 <!-- intake:cand-CONS-14B --> | Alta | CONS-14 | Baixa | ✅ Concluído | Verificado: commit 5e93091; carimbo em diretório 0700; primeira tag com CI verde v2.1.0. |
| CONS-R1 | W3 | Consolidação | Consolidação v2.0.0: Commit do banner do pré-CI e cabeçalho com o número real de gates. Sem documento versionado; plano CONS do CTO de 20/11/2026 Evidência: commit 5e93091, scripts/preci.sh:56 (TOTAL_GATES=9), 9 chamadas de gate nas linhas 96 a 214, banner nas linhas 234 a 239. <!-- intake:cand-CONS-R1 --> | Alta | CONS-18 | Média | ✅ Concluído | — |
| CONS-R2 | W3 | Consolidação | Consolidação v2.0.0: Avisos dos hooks de TDD em JSON lido pelo Claude Code e README-tdd sem ensinar a desligar o guard ao modelo. Sem documento versionado; plano CONS do CTO de 20/11/2026 Evidência: commit 5e93091, hooks/tdd_guard.py:99-110 (aviso em JSON com systemMessage e additionalContext), hooks/README-tdd.md:147 (seção 'Para o usuário (não para o modelo)') e :218. <!-- intake:cand-CONS-R2 --> | Alta | CONS-18 | Média | ✅ Concluído | — |
| CONS-R3 | W3 | Consolidação | Consolidação v2.0.0: Lembrete do TODO sem duplicidade, matcher inexistente fora e aviso de dependência sem pubmed. Sem documento versionado; plano CONS do CTO de 20/11/2026 Evidência: commit 5e93091, hooks/tab_pendencias_reminder.py:264 e :279 (aviso único por sessão), hooks/hooks.json (matcher MultiEdit removido), hooks/bigtech_session_init.py:63-67 (DEPENDENCIAS sem pubmed). <!-- intake:cand-CONS-R3 --> | Alta | CONS-18 | Média | ✅ Concluído | — |
| CONS-R4 | W3 | Consolidação | Consolidação v2.0.0: Pacote bigtech-completo sem pubmed, retirado do marketplace de origem. Sem documento versionado; plano CONS do CTO de 20/11/2026 Evidência: pubmed fora do bundle bigtech-completo (commit 5e93091; CHANGELOG 2.0.0 linha 217). 'Marketplace de origem' refere-se ao host legado, que o plugin já deixou. Prova: verificação local (registro não versionado). <!-- intake:cand-CONS-R4 --> | Alta | CONS-18 | Média | ✅ Concluído | - |
| CONS-R5 | W3 | Consolidação | Consolidação v2.0.0: Catálogo dos 71 agents no Cósimo, teste de roteamento pela prosa e PubMed opcional nos agents médicos. Sem documento versionado; plano CONS do CTO de 20/11/2026 Concluído: catálogo dos 71 agents entregue (diff vazio). Teste de roteamento pela prosa cortado pelo líder em 01/12/2026. <!-- intake:cand-CONS-R5 --> | Alta | CONS-18 | Média | ✅ Concluído | — |
| CONS-R6 | W3 | Consolidação | Consolidação v2.0.0: Prefixo bigtech: e contagens nas docs, e TODO.md sem citação de lei. Sem documento versionado; plano CONS do CTO de 20/11/2026 <!-- intake:cand-CONS-R6 --> | Alta | CONS-R1, CONS-R7 | Média | ✅ Concluído | ✓ conferido no plugin em 02/12 (591cafe): TODO.md sem citação de lei; prefixo /bigtech: resolve para skills existentes; 71 agents e 15 skills conferem; hooks 6 eventos e 12 entradas conferem |
| CONS-R7 | W3 | Consolidação | Consolidação v2.0.0: github-gossips sai do plugin; correções de segurança levadas à cópia global. Sem documento versionado; plano CONS do CTO de 20/11/2026 Evidência: commit 5e93091 (github-gossips fora de skills/), correções de segurança na configuração global do usuário, nos commits 9899bac e f51123f. <!-- intake:cand-CONS-R7 --> | Alta | CONS-18 | Média | ✅ Concluído | - |
| CONS-R8 | W3 | Consolidação | Consolidação v2.0.0: docs/campanha sem hash cru do vault e sem sobras do segundo host. Sem documento versionado; plano CONS do CTO de 20/11/2026 <!-- intake:cand-CONS-R8 --> | Alta | CONS-18 | Média | ✅ Concluído | — |
| CONS-R9 | W3 | Consolidação | Consolidação v2.0.0: Triagem das 73 linhas removidas dos manuais antigos sem registro de destino. Sem documento versionado; plano CONS do CTO de 20/11/2026 <!-- intake:cand-CONS-R9 --> | Alta | CONS-18 | Média | ⏳ Pendente | Reaberto pelo líder: sem evidência no vault em 02/12. Não confirmado: nenhum registro da triagem das 73 linhas no repo. 3 regras com destino em CHANGELOG.md:91-94 (7aad5af); registro das 73 linhas não versionado. |
| CONS-R10 | W3 | Consolidação | Consolidação v2.0.0: Config inválida do TDD avisa em JSON em vez de desligar o guard em silêncio, e as docs citam Write e Edit como matcher dos hooks. Sem documento versionado; plano CONS do CTO de 20/11/2026 Evidência: commit 89ff497 (ancestral da tag v2.3.9, c26406c), merge 1c18573 de test/cons-r10-tdd-invalid-config, CI run 46780806660 (success). <!-- intake:cand-CONS-R10 --> | Alta | CONS-18 | Média | ✅ Concluído | — |
| CONS-R11 | W3 | Consolidação | CI do plugin verde no Windows (`validate (windows-latest)` em py3.11 e 3.12, runs 44836330904 e posteriores): defeitos de produto (stdout cp1252 mudo, bits POSIX do modo 0700/600 tratados como recusa, CRLF do vault divergindo, `Path.home()` sem perfil, comando ausente que cmd.exe reporta com código 1) e suposições POSIX dos testes pulados com motivo. Triagem em cons_r11. Evidência: CI run 46780405248 (headSha c26406c; commits 599def6, e46b0e9 e 16f7567): validate (windows-latest) py3.11 e py3.12 success, 381 passed, 14 skipped, ruff ok. Prova: verificação local (registro não versionado). | Alta | CONS-R10 | Média | ✅ Concluído | - |
| CONS-R12 | W3 | Consolidação | Consolidação v2.0.0: Divergências de documentação conferidas no código antes da tag: PRIVACY sem o canal de rede e o carimbo no diretório temporário, que não existem mais, e com o estado local real; README com 15 skills, 4 eventos de hook, link da wiki que existe, pre-flight em 63 dos 71 agents, hooks da tabela como funcionam hoje e conflito de nomes que inclui os dr-* e o time de jogos; LLM.md com o caveman como decisão do usuário e a checagem de skills pelo nome sem prefixo; watchcode e olhe_agentes sem detalhe de uma máquina específica; lembretes dos hooks com /bigtech:bigtech e /bigtech:proj_software. Sem documento versionado; divergências apontadas pelo escritor da wiki em 20/11/2026 | Alta | CONS-R11 | Média | ✅ Concluído | Verificado: 13 commits (primeira tag v2.0.0, sem CI); primeira tag com CI verde v2.1.0. |
| EFI-1 | W1 | Eficácia | Eficácia/vigia: descobrir o significado do status `shell` de sessão do Claude Code (visto nos arquivos de sessão do Claude Code, ao lado de `busy`) e classificá-lo em `vigia.sh`, que hoje o põe em `ocupada` ou `travada` sem base. Documentar em `skills/eficacia/references/eficacia.md`. Evidência: branch `fix/vigia-shell-status` em cda4441. <!-- intake:cand-EFI-1 --> | Média | - | Baixa | ✅ Concluído | - |
| EFI-2 | W1 | Eficácia | Eficácia/vigia: ponto cego quando `statusUpdatedAt` falta ou é zero, então `waiting` e `idle` nunca alarmam (idade 0 cai no ramo recente). Avaliar o mtime do arquivo de sessão como fallback de idade, com teste vermelho antes. Evidência: branch `fix/vigia-shell-status` em cda4441. <!-- intake:cand-EFI-2 --> | Média | — | Baixa | ✅ Concluído | — |
| I18N-227-OPT | W1 | Githooks | Githooks: portar o opt-in (`carregar_optin`, `decidir` e o bloco `excluidos`) da cópia global do hook `no_mdash_staged.py` para `skills/tab_pendencias/tools/hooks/no_mdash_staged.py`, gêmeo do plugin que ainda não o tem. Muda o comportamento de quem instala o plugin, por isso exige teste. Evidência: branch `feat/no-mdash-optin` em 891623a. <!-- intake:cand-I18N-227-OPT --> | Média | - | Média | ✅ Concluído | - |
| TDS-1 | W1 | TDD | Skills proj_software e proj_jogo armam o guarda de TDD quando o projeto tem código de produto, via hooks/tdd_init.py. Ramo de entrega: feat/tdd-sempre. | Alta | — | Média | ✅ Concluído | — |
| TDS-2 | W2 | TDD | Armar o guarda de TDD nos projetos Python e leves já existentes; parte armada, o resto depende de ambiente de teste. | Média | — | Baixa | 🟡 Parcial | — |
| TDS-3 | W2 | TDD | Armar o guarda de TDD nos projetos C/C++ existentes, com o comando de teste rodado pela fila de trabalho pesado; build dir seguro propagado aos projetos C++ armados; um projeto C++ teve correção de compatibilidade com OpenSSL 3 para poder ser armado. | Média | — | Média | 🟡 Parcial | — |
| TDS-4 | W3 | TDD | Runner seletivo por alvo CMake, sem janela e sem GPU, para projetos C++ com testes de interface ou build incremental lento. | Baixa | TDS-3 | Alta | ⏳ Pendente | não auditado: resíduo da revisão final 2.3.14 |
| TDS-5 | W3 | TDD | Presets e configs para outras linguagens e para projetos sem testes registrados no CTest. | Baixa | — | Média | ✅ Concluído | ✓ 2.3.12 (CI 46925859347) |
| PES-1 | W1 | Pesado | Docs e agents ensinam a fila de trabalho pesado (comando pesado) no lugar de flock em arquivo de lock. | Alta | — | Média | ✅ Concluído | — |
| REL-2311 | W1 | Release | CHANGELOG da 2.3.11, incluindo as 5 exceções novas do .gitleaksignore (decisão OT-GL). | Média | — | Baixa | ✅ Concluído | — |
| REL-2312 | W1 | Release | CHANGELOG da 2.3.12 (SEC-EF1, TDS-5, TAB-RD1); SEC-CF1 sai para a 2.3.13. | Média | — | Baixa | ✅ Concluído | ✓ 2.3.12 (CI 46925859347) |
| REL-2313 | W1 | Release | CHANGELOG da 2.3.13 (SEC-EF1b, CONS-10A, journal e corridas do TDD); SEC-CF1 sai para a 2.3.14. | Média | - | Baixa | 🔍 Pendente verificação | - |
| SEC-CF1 | W4 | Segurança | chk_frescor: flags de endurecimento do git. chk_frescor.py roda git e todo_sync.py no repositório auditado sem as flags de endurecimento (core.fsmonitor, hooksPath, external diff). MEDIUM, pré-existente; triagem de segurança após 2.3.10. Alvo 2.3.14, ramo fix/sec-cf1-plumbing (pasta-sombra). | Média | - | Média | 🔍 Pendente verificação | candidato 2.3.14 (release/2.3.14), ramo fix/sec-cf1-plumbing (pasta-sombra) |
| SEC-ES1 | W4 | Segurança | E/S confinada do `tab_pendencias` contra repositório hostil: um único módulo `es_confinada.py` (e `es_confinada_win.py` no Windows) lê, grava e lista arquivos só a partir de pasta-raiz conhecida, sem seguir link. Fecha a trava de escrita, o journal do intake e o log de frescor, que gravavam fora do repositório por link no `.git` (2.0.0 a 2.3.13). | Alta | - | Alta | 🔍 Pendente verificação | integ/es-onda2 (80c6f58); falta CI verde e verificação |
| SEC-EF1 | W4 | Segurança | hook_permissao.sh: TOCTOU. Em skills/eficacia/bin/hook_permissao.sh, a checagem `[ -L ]` de fila.md e a abertura `: >>` com `chmod 600` por caminho deixam uma janela em que um symlink criado no meio é seguido. Correção: abrir com O_NOFOLLOW ou comparar st_ino/st_dev após abrir. LOW, aceito para 2.3.10 pela revisão da fila; sem documento. | Média | — | Baixa | ✅ Concluído | ✓ 2.3.12 (CI 46925859347) |
| SEC-EF1b | W4 | Segurança | skills/eficacia/bin/vigia.sh: abrir o lock da fila sem seguir symlink (mesmo padrão do SEC-EF1); vigia.sh tem exceção do líder (DA-89), então a mudança precisa de decisão dele | Média | SEC-EF1 | Baixa | 🔍 Pendente verificação | Entregue em 2d9e778 (lock sem seguir symlink, pass_fds) e gêmeo abre_regular em 5df3c83 (fd fechado quando fstat falha). Falta: CI verde para ✅. |
| TAB-RD1 | W4 | Tab pendências | scripts/recovery_drill.py não está no plugin e 3 testes de test_recovery_drill.py ficam skipped; decisão do líder: portar ou descartar. decisão do líder em 02/12: descartar o teste test_recovery_drill.py. | Baixa | — | Baixa | ✅ Concluído | ✓ 2.3.12 (CI 46925859347) |
| RACE-WR1 | W22 | Segurança | Corridas de gravação de severidade BAIXO (last-writer-wins e OSError engolido, mesmo padrão do fix/atomic-write-races): todo_sync.py:137 (_save_sync_ref), concurrent_inbox.py:141 (TOCTOU lexists/replace no mesmo segundo e sessão) e tab_pendencias_reminder.py:222 (_save_emitted). Fonte: revisão local (registro não versionado); todo_sync.py:~254 open(...,"w") também listado. Onda depois da 2.3.13. Sem documento versionado. | Baixa | - | Baixa | 🔍 Pendente verificação | candidato 2.3.14 (release/2.3.14) |
| SEC-CF2 | W4 | Segurança | Aceitar pastas de objetos (alternates) que o usuário listar como confiáveis numa configuração fora do repositório (decisão do líder em 02/12: fica para depois da 2.3.14). Hoje o gate recusa todo repo com objects/info/alternates (SEC-CF1, opção C). Spec: sem documento. | Baixa | SEC-CF1 | Média | ⏳ Pendente | - |
| SEC-ES1-RES | W4 | Segurança | session_signals.py:262 ainda usa mtime fora da porta (resíduo da revisão final 2.3.14). Já estava corrigido quando o item nasceu: o 897cd9a (03/12 08:22) trocou o os.path.getmtime pelo es.info; o item é do 113902d (12:27). O mesmo ID também nomeia o e0f88a0 (todo_audit --todo, CHANGELOG 2.3.15), que fica como está. Conferido pelo main em 08/12/2026 com a main do plugin verde (f0a7a7d) | Baixa | — | Baixa | ✅ Concluído | não auditado: resíduo da revisão final 2.3.14 |
