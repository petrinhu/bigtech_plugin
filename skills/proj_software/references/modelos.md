# Quick templates per level

> Moved from the `SKILL.md` of `proj_software`. Read it before writing a PRD, an ADR or a threat model.
> Section numbers refer to `SKILL.md`.

## 6. Quick templates per level

### S0/S1: one-page PRD
```markdown
# [Produto]
## Problema (1 frase)
## Quem sente isso (1 frase)
## Solução em 3-5 bullets
## Não-objetivos (o que NÃO vai fazer)
## Métrica de sucesso (1 número)
## Riscos top-3
```

### S2+: full PRD
[Invoke `bigtech:product-manager`: full template embedded there]

### S1+: minimal ADR
```markdown
# ADR-NNN: Título
Status: Accepted | Date: YYYY-MM-DD
## Contexto (3-5 linhas)
## Decisão (1-2 linhas)
## Opções consideradas (bullets)
## Consequências (positivas + negativas)
## Reversibilidade: one-way | two-way
```

### S2+: light threat model
```markdown
# Threat Model: [Sistema]
## Assets
## Atores (legítimo + adversário)
## STRIDE por componente principal
## Top 5 riscos + mitigação
```
