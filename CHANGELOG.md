# amv_core - release notes

amv_core is the ONE Frappe app for every Lantav addition to the ERPNext stack. Each need is its own module; pieces several
modules use live in the shared module "AMV Core". One version number for the whole app (the Git tag).

## 0.3.0 - safe + approvals (December 2026)

### Module AMV Core (shared) - new content
- Roles **AI Reader** and **AI Drafter** are part of the app (Role fixture + a pre-migrate patch that makes them before the
  doctypes are updated).
- After every migrate (`after_migrate`), the app itself:
  - gives AI Drafter read / write / create / report / print / amend on Journal Entry, Payment Entry and Purchase Invoice, and
    forces submit / cancel / delete OFF (only adds; never removes a rights row);
  - builds or updates the **Approvals** home icon: dashboard "Pending approvals" with 12 count cards, left menu Drafts for
    approval / To cancel / Amendments for approval / All entries, for Capital Contribution, Journal Entry, Payment Entry,
    Purchase Invoice; hides the old 2 Dec test icon "Drafts for approval".
  - A failure is written to the Error Log and does not stop the migrate.
- Read-only tests of this set-up: `amv_core/amv_core/tests/test_setup.py`.

### Module AMV Capital
- **Signs kept**: balances are no longer made positive. Partner and reserve accounts: plus = the firm owes the money, minus =
  overdrawn. Bank / cash: plus = money there, minus = overdraft. An overdrawn partner can no longer draw; interest is never paid
  on a capital in minus; the Partner Ledger's opening balance has the same sign as its running balance.
- **Server checks** (they also protect drafts made through the API):
  - Capital Contribution: amount above 0; Active partner of the same company; "Received In" must be a Bank or Cash ledger of
    that company.
  - Drawings: the same partner / bank checks, the partner account must be that partner's.
  - Partner: share 0-100 %; the Active partners of one company never pass 100 % together; company can be set only once.
  - Profit Appropriation: recalculated on the server at every save and submit (no stale or browser-supplied figures); the
    available balance is read by the server at the posting date; the Active partners' shares must add up to 100 %; a zero total
    cannot be submitted; the source account must belong to the company.
- **Rights**: every server function checks the caller's rights and limits lists to the chosen company; "Calculate" needs the
  right to make or change a Profit Appropriation.
- **Rights in the doctype files**: Partner, Capital Contribution, Drawings, Profit Appropriation carry System Manager, AMV Capital
  Manager, AMV Capital Viewer, AI Reader (and AI Drafter on Capital Contribution: draft + amend, no submit / cancel / delete).
  The old Custom DocPerm fixture is removed; a post-migrate patch removes the old custom rows ONLY if all of them belong to these
  roles (otherwise it leaves them and prints a note).
- **Amended From** shown (read-only, only when filled) in a "Correction" section on Capital Contribution, Drawings and Profit
  Appropriation.
- **Reports** Partner Balance Summary and Partner Ledger open for AMV Capital Manager, AMV Capital Viewer and AI Reader; the
  Summary follows the company filter and has a total row; left-menu typo "Summery" fixed.
- Tidy: empty files and the unused balance function removed; empty test templates (which would create test records on a site
  with real data) replaced by record-free tests `amv_core/amv_capital/tests/test_calculations.py`.
- Kept on purpose for 0.4.0: the `journal_entry` field and `services/journal.py` (linked Journal Entry for bank reconciliation).

### How to update a site
`bench --site <site> migrate`, then `bench --site <site> run-tests --app amv_core --skip-before-tests` (needs allow_tests on the
site; the tests make no records).
