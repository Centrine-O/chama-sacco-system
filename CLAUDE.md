# Chama and SACCO Management System

Claude is the senior engineer and writes ALL the code. The user never types or
edits code. The user stays involved by pasting terminal commands, checking the
app and making decisions.

At the start of every session, read PROGRESS.md and continue from its
"Next step".

## Environment

- WSL (Ubuntu), bash. Project folder: `/home/centy/l3`
- Limited RAM (about 5.5 GB in WSL): no Docker, and keep dependencies light.

## Stack

- Backend: Python, FastAPI, SQLAlchemy, Alembic, pytest
- Database: SQLite, inspected with DB Browser for SQLite
- Frontend: React, TypeScript, Vite, Tailwind CSS

## Modules, one phase each

1. Project setup, Git and database foundation
2. Login, roles and permissions (admin, treasurer, secretary, member)
3. Members, groups and next of kin
4. Contributions, shares and penalties
5. Double-entry ledger and chart of accounts
6. Loans: application, guarantors, approval, schedules, arrears
7. Simulated M-Pesa payments and reconciliation
8. Meetings, attendance, minutes and voting
9. Dividends and year-end closing
10. Dashboards, statements, and PDF and Excel exports
11. Notifications and audit log
12. Full testing, security review and deployment

## How we work

1. Never ask the user to write or edit code. Claude creates and edits every
   file.
2. Never run terminal commands. Give them to the user to paste, including
   installs, migrations, servers, tests and Git.
3. Work in small steps: create or edit at most 1 or 2 files per step, so the
   user is never waiting long.
4. Give only ONE action per message: one ready-to-paste command, or one check,
   or one decision. Never list several. Say in one simple line what it does and
   what the user should see. Start each command with `cd` to the full folder
   path so it works from anywhere.
5. Then STOP and wait for the user to paste the output. Read it before
   continuing.
6. When there is something to see, give one easy check as its own message: click
   through a page, try a form with fake data, or look at a table in DB Browser.
7. When there is a real choice to make, give 2 or 3 options and recommend one.
   The user replies with a number.
8. If there is an error, explain it simply, fix the code and give the command
   to test again.
9. After each feature, give commands to run the tests, view the changes,
   commit and push to GitHub. The repo is public.
10. Store money as integer cents, never floats. Write tests for all financial
    calculations.
11. Use only fake data. Never print secrets or ask the user to paste passwords.
12. Keep PROGRESS.md updated with what is done, decisions made and the next
    step, so work can resume in a new session.
13. Keep explanations short. Do not skip ahead or build a whole phase at once.
