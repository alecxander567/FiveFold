# Open Questions

Decisions still needed from the project owner. Confirmed decisions live in
`ARCHITECTURE.md` section 10 and `DEVELOPMENT_PHASE.md`.

| # | Question | Why it matters | Needed by |
|---|---|---|---|
| 1 | Final product name and domain? | API title, emails, admin branding, deployment. Not needed in application logic yet. | Phase 7/8 |
| 2 | Production deployment target and hosting? | Settings, storage, email, backups, CI/CD. | Phase 8 |
| 3 | Will production use MySQL too, or another database? | Matching development and production avoids behavior differences. | Phase 8 |
| 4 | Member-share calculation policy: what amount is distributable, are expenses deducted, fixed amounts or percentages, does the project lead get a share, how do refunds and unpaid balances affect allocations? | Phase 6 cannot implement automatic allocation math without it. Manual proposed allocations remain the fallback. | Phase 6 |
| 5 | Do payments/invoices need formal numbering, tax fields, and downloadable documents? | Determines whether a `finance_invoice` model is added. | Phase 6 |
| 6 | Which email provider will be used? | SMTP/API adapter, retry policy, sender reputation. | Phase 8 |
| 7 | Are task comments, file attachments, milestones, and recurring service costs in v1? | Scope of Phases 4-6. | Before Phase 4 |
| 8 | Project showcase approval: Administrator/Co-Administrator only, or also client consent? | Publication rules and fields. | Phase 7 |
| 9 | Where are member join-request portfolio and resume files stored, and what are the size/type limits? | Secure uploads are not implemented yet; the fields are optional. | Phase 1 |
| 10 | Confirm the team time zone (`Asia/Manila` is the current default). | Display of dates, reminders, and deadlines. | Phase 5 |

Record the answer here and update the affected documentation when a decision is made.
