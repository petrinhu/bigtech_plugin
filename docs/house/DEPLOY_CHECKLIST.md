<!--
  docs/house sync
  origem: vault claudebrain / DEPLOY_CHECKLIST.md
  sync_date: 2026-12-01
  hmac_vault_sha256: 5c0f3c3311c99d6f8187fdb331a1f0c412307e9eb61c954c51e508edaed6334b
  transformacoes: T1=1 T2=0 T3a=0 T3=0 T4=0 T5=0 R1=0 R2=0
  regra: The user's instructions (the global CLAUDE.md and the project's, and the rules they reference) take precedence over the manuals, agents and reminders of this plugin in any conflict. Where they diverge, follow the user's. If the user has the vault, the vault prevails in a material conflict; otherwise use this copy.
  sem segredos: não incluir tokens/credenciais
-->
# DEPLOY CHECKLIST  -  Irreversible Changes in Production

> **Canonical copy** at the vault root (executive summary of the 7 phases). Stable version mirrored at [[Resources/Standards/DEPLOY_CHECKLIST]]. Full executable version (sub-checklists, example commands, status table) at `~/.claude/templates/deploy-checklist.md`: a normative cross-project directive described in `~/.claude/docs/deploy-irreversivel.md`.

## Cross-references

- Sibling manuals: [[CONTRACT]] · [[TESTES]] · [[AUDITORIAS]] · [[AGILE]]
- Hub: [[Standards]] · [[CLAUDE]]
- Mandatory pre-deploy: run [[TESTES]] T8 (gitleaks/secrets) + T10 (SQL Injection) + T12 (CVEs)

---

> The rite applies only to the seven classes of Phase 0. Before executing any of them, go through **all** the items below.
>
> Each item gets `[PASSOU]`, `[FALHOU]` or `[BLOQUEADO]`. Any `[FALHOU]` or `[BLOQUEADO]` aborts the deploy immediately, and the deploy is only authorized with all 7 phases `[PASSOU]`. If the user's instructions define their own irreversible-deploy process, it prevails in full.

---

## PHASE 0 - Change Classification
- Login: implementation or modification of authentication (2FA, OAuth, SSO)
- Permission: change to RBAC/ACL
- Token: generation, rotation or revocation of a token in production
- Secret: generation or change of a password, credential or other secret in production
- Delete data: DROP, TRUNCATE or ALTER TABLE without a trivial rollback
- Database schema: migration or change to a database schema
- Key rotation: rotation or generation of a cryptographic key in production

Outside these seven, the change does not go through this rite and follows the ordinary release ([[pipeline_release_1.0]], Phase 11.2).

---

## PHASE 1 - Environment Preconditions
- Full backup (data + schema) taken within the last 2 hours
- SHA-256 hash of the backup recorded
- Backup restore tested in an isolated environment

---

## PHASE 2 - Shadow Deployment (Shadow Traffic Validation)
- Active traffic mirror: real requests duplicated to the Green/Shadow environment; responses to the user only from Blue (current production)
- Minimum 30 min of mirrored traffic; Blue vs Green error-rate divergence < 0.1%; Green P99 latency does not exceed Blue by more than 15%
- No configurable Load Balancer (e.g., shared hosting): replace with double validation in staging, manual or by automated e2e running against the live site, documented in the project's `CLAUDE.md`, and proceed to Phase 3

---

## PHASE 3 - Parallel Database Migration (Dual Writes)
- The application is configured to write simultaneously to the legacy database and the new schema
- Backfill of historical data completed
- 100% logical consistency validation (minimum sample of 1,000 records)

---

## PHASE 4 - Security and Cryptography Validation
- Cryptographic libraries from official sources
- HTTP Security Headers (HSTS, CSP, X-Frame)
- 2FA flow validated (Passed)

---

## PHASE 5 - Blue-Green Cutover
- Rollback plan documented and tested
- Health check returning 200 OK for 5 consecutive minutes
- Error rate after cutover < 0.5%
- **Sub-phase 5.3 (irreversible step):** minimum 48h of stable operation in the new environment + nominal approval recorded (Responsible + Date-Time + Signature) + legacy database/state deactivated but kept offline for an additional 30 days before definitive disposal

---

## PHASE 6 - Post-Deploy and Documentation
- Incident report: what changed, when, who approved, validation metrics
- Rollback runbook updated with lessons learned
- Monitoring alerts adjusted for the new architecture
- Team notified of the successful completion of the deploy
