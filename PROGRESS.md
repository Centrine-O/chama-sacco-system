# Progress

## Next step

Phase 1: confirm the first Git commit worked, then create
`backend/requirements.txt` and the Python virtual environment.

## Phases

- [ ] 1. Project setup, Git and database foundation
- [ ] 2. Login, roles and permissions (admin, treasurer, secretary, member)
- [ ] 3. Members, groups and next of kin
- [ ] 4. Contributions, shares and penalties
- [ ] 5. Double-entry ledger and chart of accounts
- [ ] 6. Loans: application, guarantors, approval, schedules, arrears
- [ ] 7. Simulated M-Pesa payments and reconciliation
- [ ] 8. Meetings, attendance, minutes and voting
- [ ] 9. Dividends and year-end closing
- [ ] 10. Dashboards, statements, and PDF and Excel exports
- [ ] 11. Notifications and audit log
- [ ] 12. Full testing, security review and deployment

## Done

- 2026-12-26: Checked tools: Python 3.14.4, Node 26.15.0, npm 11.21.3,
  Git 2.53.0, venv works.
- 2026-12-26: Created CLAUDE.md and PROGRESS.md.
- 2026-12-26: Created .gitignore.

## Decisions

- 2026-12-26: Work in WSL, in `/home/centy/l3`.
- 2026-12-26: Organise code by module: `backend/app/modules/<module>/` and
  `frontend/src/features/<module>/`. Shared backend code goes in
  `backend/app/core/`, tests in `backend/tests/`, and the SQLite file in
  `backend/data/`. Add each module's folder only when its phase starts.
- Money is stored as integer cents, never floats.
