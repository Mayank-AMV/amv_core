### AMV Core

Custom Frappe / ERPNext (v16) app for a partnership firm in India.

#### What it adds

**AMV Capital** - partners' money, kept the way the Indian Partnership Act and a partnership deed expect:

- **Partner** - each partner gets a Capital account and a Current account (made automatically under *Partners' Capital*).
  Renaming a partner renames both accounts. A Retired partner needs a Date Retired. The *Capital / Current Transfer* button
  makes a draft Journal Entry that moves money between the two accounts.
- **Capital Contribution** (`CC-<year>-#####`) and **Drawings** - money a partner brings in or takes out. On submit each one
  makes and links an ERPNext Journal Entry (Bank Entry or Cash Entry), so the Bank Reconciliation Tool, the General Ledger and
  every standard report see it. A bank entry needs the bank's reference number (UTR) and date. Cancelling the document
  cancels its Journal Entry; the Journal Entry cannot be cancelled on its own.
- **Profit Appropriation** - shares the year's profit among the partners by their profit share.
- Reports: **Partner Ledger**, **Partner Balance Summary**.

**AI Access** - an *AI Access Settings* page that says which entry types an AI helper user may draft, and an *AI Drafter*
role per area. AI-made drafts wait for a person to approve and submit them.

#### Installation

```bash
cd $PATH_TO_YOUR_BENCH
bench get-app $URL_OF_THIS_REPO --branch main
bench install-app amv_core
bench --site <site> migrate
```

#### Tests

```bash
bench --site <site> set-config allow_tests true
bench --site <site> run-tests --app amv_core --skip-before-tests
```

The app's tests make no records, so they can run on a site that holds real data.

#### Contributing

This app uses `pre-commit` for code formatting and linting (ruff, eslint, prettier, pyupgrade):

```bash
cd apps/amv_core
pre-commit install
```

#### License

mit
