# Progress

## Next step

Phase 4, one step at a time: fines for late contributions, which the group
admin can cancel with a reason (ask the user how fines are paid); share counts.

Any future change to a contribution (new amount, or stopping it) must first call
`record_group_dues`, so that what was already owed is kept.

## Phases

- [x] 1. Project setup, Git and database foundation
- [x] 2. Login, roles and permissions (admin, treasurer, secretary, member)
- [x] 3. Members, groups and next of kin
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
- 2026-12-26: Set up Git (branch `main`) and made the first commit.
- 2026-12-26: Created backend/requirements.txt and installed the packages in
  `backend/.venv`.
- 2026-12-26: Created the API with a health check at `/api/health`. Its test
  passes and `/docs` opens in the browser.
- 2026-12-26: Created the public GitHub repo:
  https://github.com/Centrine-O/chama-sacco-system
- 2026-12-26: Added settings and the SQLite connection (foreign keys on) in
  `backend/app/core/`, and set up Alembic. No tables yet.
- 2026-12-26: Added a foreign key test, and money helpers with tests in
  `backend/app/core/money.py`. All 29 tests pass.
- 2026-12-27: Set up the frontend with React, TypeScript, Vite and Tailwind CSS.
  Its first page shows whether the API is running. Phase 1 complete.
- 2026-12-27: Created the users table with its first migration.
- 2026-12-27: Added Argon2 password hashing with tests.
- 2026-12-27: Created the login sessions table and the login rules in
  `backend/app/modules/auth/service.py`.
- 2026-12-27: Added the login, logout and "who am I" API routes.
- 2026-12-27: Added the command that creates a system admin. All 62 tests pass.
- 2026-12-27: Built the login page and a simple home page with a log out button.
  Login, logout and refresh were checked in the browser.
- 2026-12-27: Added blocking of repeated wrong passwords.
- 2026-12-27: Created the groups and memberships tables, and the permission
  checks in `backend/app/modules/groups/dependencies.py`. All 82 tests pass.
  Phase 2 complete.
- 2026-12-27: Added one-time setup codes for new members, and the API route
  where they choose their first password.
- 2026-12-27: Added the rules and API routes for creating and listing groups. All
  107 tests pass.
- 2026-12-27: Built the groups page, where a system admin creates a group and sees
  the setup code. Checked in the browser with a fake group, Umoja Chama.
- 2026-12-27: Built the page where a new person uses their setup code to choose a
  password. Checked in the browser as the fake group admin, Wanjiku Test.
- 2026-12-27: Login now explains when a phone number has a missing or extra digit.
- 2026-12-27: Added the API routes for listing and adding members. All 121 tests
  pass.
- 2026-12-27: Built the members page. Checked in the browser by adding a fake
  treasurer, Otieno Test, to Umoja Chama.
- 2026-12-28: Added replacing a lost setup code, with a "New code" button on the
  members page. Checked in the browser.
- 2026-12-28: Added changing roles and removing members, for the group admin only.
  Checked in the browser.
- 2026-12-28: Added next of kin: table, rules, API and page. Checked in the
  browser. All 150 tests pass. Phase 3 complete.
- 2026-12-28: Phase 4 started. Added the contribution plans table, the group share
  price, and the rules for setting them up. All 176 tests pass.
- 2026-12-28: Added the API and page for setting up contributions and the share
  price. All 185 tests pass. Checked in the browser by adding "Monthly savings" to
  Umoja Chama; setting a share price has not been tried in the browser yet.
- 2026-12-28: Added due dates and the record of what each member owes, including
  people who leave or come back. Nothing shows it in the app yet. All 202 tests pass.
- 2026-12-28: Added the payments table and the rules for recording and cancelling
  payments (`contributions/payments.py`). All 216 tests pass.
- 2026-12-31: Added working out who has paid, who is behind and who has paid ahead
  (`contributions/accounts.py`). All 231 tests pass.
- 2026-12-31: Added the API routes for payments and accounts. All 246 tests pass.
- 2026-12-31: Added the payments page. Otieno Test (treasurer) now has a password.
  Recording and cancelling a payment were checked in the browser.

## To do later

- Forgotten passwords: there is no way to reset one yet.
- Lost setup codes for people in two groups: only the system admin should be able
  to replace these, and there is no page for it yet.

## How to start the app

Use two terminals, then open http://localhost:5173

- Backend: `cd /home/centy/l3/backend && .venv/bin/python -m uvicorn app.main:app --reload`
- Frontend: `cd /home/centy/l3/frontend && npm run dev`

To create another system admin (the password is typed privately):

- `cd /home/centy/l3/backend && .venv/bin/python -m app.modules.auth.create_admin`

To view the database, use the Linux copy of DB Browser. The Windows copy says
"database is locked" because the file is inside WSL.

- `sqlitebrowser --read-only /home/centy/l3/backend/data/sacco.db`

## Decisions

- 2026-12-26: Work in WSL, in `/home/centy/l3`.
- 2026-12-26: Organise code by module: `backend/app/modules/<module>/` and
  `frontend/src/features/<module>/`. Shared backend code goes in
  `backend/app/core/`, tests in `backend/tests/`, and the SQLite file in
  `backend/data/`. Add each module's folder only when its phase starts.
- 2026-12-26: No `Co-Authored-By` or Claude attribution in commit messages.
- 2026-12-26: Give the user only one action per message.
- 2026-12-26: Use `httpx2` for tests, because Starlette deprecated `httpx`.
- 2026-12-26: Keep the project in a public GitHub repo and push after every
  commit. Never commit secrets or real people's data. The user will delete the local copy when the project is finished.
  Before that, check that everything is pushed, and back up the database
  separately because Git ignores it.
- 2026-12-27: Login uses server sessions: a random code in a protected cookie,
  checked against a sessions table, so access can be cut off at once.
- 2026-12-27: Roles belong to each group, stored on the person's membership. A
  separate `is_system_admin` flag on the user is for running the whole system.
- 2026-12-27: People log in with their phone number (matches M-Pesa).
- 2026-12-27: A login lasts 12 hours. Only Kenyan mobile numbers are accepted.
- 2026-12-27: Service functions never commit; the API route commits once
  everything succeeds.
- 2026-12-27: Passwords must be 10 to 128 characters.
- 2026-12-27: 5 wrong passwords within 15 minutes block that phone number until
  the 15 minutes have passed, whether or not it has an account.
- 2026-12-27: Every route must list each role it allows. A group admin does not
  automatically pass a treasurer check, and a system admin cannot open a group's
  records without a role in it.
- 2026-12-27: People who leave a group are deactivated, never deleted.
- 2026-12-27: Members are added without a password. The officer passes on a
  one-time setup code, shown once, and the member chooses their own password.
  Codes last 7 days, and cannot be made for someone who already has a password.
- 2026-12-27: Someone who already has an account joins another group without a new
  setup code. Otherwise that group's officer could take over their account.
- 2026-12-27: Group admins add anyone with any role. Secretaries add ordinary
  members only. Only officers see members' phone numbers.
- 2026-12-27: Group admins can replace anyone's lost setup code, and secretaries
  only an ordinary member's. It is refused if the person is in another group.
- 2026-12-28: A group must always keep an admin who has chosen a password. Removing
  a member ends their access but keeps their history.
- 2026-12-28: Next of kin can be seen and changed by the member, the group admin
  and the secretary, nobody else. The app shows who last changed it and when. Each
  group keeps its own record. The full change history comes in Phase 11.
- 2026-12-28: Each group sets up its own contributions, each with a name, a fixed
  amount that everyone owes, and a due date. Members can pay in parts or ahead.
- 2026-12-28: Shares are separate from savings. The group sets a share price and
  marks which contributions buy shares. Dividends (Phase 9) are paid on shares.
- 2026-12-28: Each contribution has one fixed fine, charged once if it is not fully
  paid within the group's extra days. The group admin can cancel a fine but must
  give a reason, and the record is kept.
- 2026-12-28: Contributions are weekly or monthly. Monthly due dates are limited to
  day 1 to 28, because every month has those days.
- 2026-12-28: Only the group admin sets up contributions and the share price. Every
  member of the group can see them.
- 2026-12-28: Someone who joins later owes only what falls due after the day they
  join. They can still pay extra to catch up.
- 2026-12-28: The treasurer picks which contribution a payment is for, and it clears
  the oldest debt first. Anything extra counts towards the next due date.
- 2026-12-28: A wrong payment is cancelled with a reason, never edited or deleted.
- 2026-12-31: Officers see everyone's payments and debts. Ordinary members see only
  their own. Group totals for members can come with the dashboards in Phase 10.
- 2026-12-31: Only the treasurer records payments. The treasurer or the group admin
  can cancel one, with a reason.
- Money is stored as integer cents, never floats.
- 2026-12-26: Typed amounts with more than 2 decimals or misplaced commas are
  rejected, never rounded. Currency is KES.
