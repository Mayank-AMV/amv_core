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
- **Partnership Deed** (`PD-<year>-####`) - the deed's terms with the dates they are valid for: profit and loss shares,
  interest on capital (rate, ceiling of 12 %, only out of profit) and each working partner's remuneration method. A new deed
  never changes an earlier year's split.
- **Partner Interest and Remuneration** (`PIR-<year>-####`) - at year-end, before the year is closed: interest on each
  partner's capital counted by days, and remuneration within the Income-tax Act 2025 s.35(e) limit, booked as expenses through
  a linked Journal Entry and credited to the partners' current accounts less TDS (s.393(3): 10 % above 20,000 a year).
- **Profit Appropriation** - after the year is closed, shares the period's profit, or loss, by the deed's shares; a period
  can be shared only once.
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
