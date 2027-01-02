# amv_core - release notes

amv_core is the ONE Frappe app for every Lantav addition to the ERPNext stack. Each need is its own module; pieces several
modules use live in a shared module. One version number for the whole app (the Git tag).

## 0.6.0 - Products come in from the PIM (December 2026)

### Stock (module AMV Stock, no icon of its own)
- Three lines in ERPNext's own Stock menu: **Stock Approvals**, **New arrivals**, **Inventory**.
- **New arrivals**: goods of the booked bills, in lines of products under our selling name. Every line has one button, **Place**: complete goods, products with parts, sections, single parts
  and accessories alike. **Split** opens a table: how many complete, how many of each part as a single part, and where. Products that share parts (chairs with the same seats and legs) stand
  in one line and draw on the same parts; the page shows how many can still be made and refuses more than arrived. What is not placed stays. A missing part is named, in short ("missing: Set of doors"): a part's name says the product first, then a comma and the part.
- **Inventory**: what we can sell, one line per product and colour, by location, brand, division, category, type and range; **Move** (to one place, or Split over several, where a product with parts can also send single parts elsewhere; a modular range moves its sections together in one table) and **Change**, parts with their codes. Cost, GST and
  purchase history only for the owner and accounts; they do not leave the server for anyone else. Samples are not for sale. Single parts and accessories stand in a group of their own.
- **Every code at every level**: a line shows its codes, and inside a complete code its parts (AMV Products field "Made of"), each with its share of the cost by list price, to the paisa; the
  accounts keep the billed code. The codes of the packages ("Piece codes", with a short name) have no cost. Buying shows the same codes, without dividing the cost.
- **An option may bring a second part** (" & " in a link field): a 258 high Kreation body takes one long door, or a 198 high door with the 60 high door above it, in Stock and in Selling.
- **Change**: one choice per part, the main part included, of what fits and lies in the same place. It swaps doors or a backrest (the name follows), fits or removes an accessory, makes a product
  from single parts, or takes one apart (None). What a product no longer holds is a single part in the same place. Cost and count by code stay as they are.
- **Three kinds, as on the quotation**: a fixed product is one code; a product with parts holds its codes; of a modular range Inventory shows one line, in it its sections, in them
  their codes. How sections stand together is decided on the quotation only. The sections stand under their own category (Wardrobes, Dressers, ...) and say Main or Add-on.
- Every line says what it is: **Complete** (or Complete section), **Part** with what it misses, or **Accessory**; an opened product shows place by
  place what stands there, its single parts too, each with its own buttons; the message after placing or moving says the same.
- **Make complete** on a single part that misses others: its parts come from any place of the location, New arrivals too, and the product or section stands where the person says; one change,
  one approval.
- **Accessories** keep a line of their own ("Fits: ...") until they are fitted with Change, to any kind, for what fits by the product records. A product sold without its fitted accessory leaves
  the accessory behind as its own line.
- A **location** is an address: a group warehouse of ERPNext, the first one Karnal 118/4. What goods lie there for is the Warehouse Type of the warehouses in it: New arrivals,
  Warehouse, Display, Display sample, R&D sample. They are made for every company; the place New arrivals moves into the location with its goods. A second location is added in
  ERPNext; the pages then offer the choice. Goods move between locations of one state only.
- **Deliveries**: a product made from parts leaves Inventory with its Delivery Note (or Sales Invoice that updates stock), and comes back when that is cancelled.
- New record **AMV Stock Change**: every arrival, move and change of parts. Once approved it books ERPNext's own Stock Entry; ERPNext goes on counting and costing by code.
  The AI only prepares one; the owner sees now and after, and approves or sends back.

### Range
- New field **Range** on AMV Product and Item, from the PIM: products of one design, whatever their type (Cinq, Kreation, Lumin). Empty where a product stands alone. It never changes
  a product's name. It is a filter in Inventory and on ERPNext's lists, and a step in "Add a product" when there is a range to choose; a range can be chosen first.
- **Modular ranges**: a range can be marked Modular in the list of ranges (Kreation X3, Kreation X2). Its modular products join each other on a quotation and arrive as one, though each
  stands under its own category: the Kreation X3 dresser under Dressers joins the Kreation X3 wardrobe, not Kreation X2. Under a chosen section stands where it may be placed.
- The type (ERPNext's item group) and our name now always follow the PIM, also for an item that stands on a document: the document keeps the name it was made with. Code and brand are still kept there.

### Printed quotation
- Print format **Lantav Quotation** (print, PDF, email): one row per product with its picture, the brand's logo and division, rate,
  quantity, price, GST and amount. It is offered first on Quotation, in place of the format ERPNext sets by itself; another choice of the site stays. The logo is the picture on
  the Brand record. The top shows logo, phone and email (with small icons) from the Company record, or the site's letterhead when there is no
  logo; the firm's name, GSTIN and address stand small at the end. An item without a price says so and is counted under the total.
- One piece of a range (a single seat) prints its colour and size. Rows of a run stand from left to right, with their short names; a row whose colour the line above
  does not say (a side panel, a table between two seats) says its own. Several different top units are called "top units" in the full name.
- A product that stands alone prints its size too, when it is known (never an estimate). A product with up to 20 parts is kept together on one page.
- The page carries its product pictures (small copies) and its font itself, so a PDF is complete also where the server cannot open its own web
  address (a login gate in front of it).
- Quotation has a new tab, **Preview**, right after Details: the saved quotation in this layout, made by the same call as ERPNext's print
  page. A submitted quotation opens on it, a draft on Details.
- Company has two new fields, WhatsApp number and Instagram name: each is printed as a code to scan when it is filled.
- A list opened from an approvals page no longer leaves its filter on the plain list.

### The quotation page, on ERPNext's own Quotation
- Right under the customer stands the page itself: the products as products (picture, full name, parts under it, quantity, Remove), the steps to
  add one, the discount, the totals, and the finished quotation as it will print, while it is made and before anything is saved.
- **Add a product**: brand, division, product type, product, size and colour, then its compulsory parts, accessories or sections; only what fits is
  shown. A name or code typed in the search fills these fields. Another item, such as delivery, can be added as well.
- **Discount**: none, on the whole quotation (percent or rupees), or per product (percent). A new kind replaces the old one, it is always taken off
  before GST, and saving refuses two at once. The print shows it only when one is given: a column Disc for discounts per product, and for both kinds
  the price before discount and the discount above the total.
- The tab Details uses the whole width of the screen: the customer block is one row, the finished quotation stands beside the products (below them on
  a small screen).
- ERPNext's own fields and rows hold everything and are folded away under the page; one click shows them. New field **Design** (not printed).
- Each part stays an item of its own. The rows of one product carry a mark (new read-only fields on the quotation's rows, block "Put together
  on the quotation page"), and the print layout shows them as one: one number, the full name, the parts or sections under it, a Product total.
- When a quotation is saved the same rules are checked again: a missing compulsory part, a part that does not fit or stands alone, a changed
  quantity and a code the brand has not confirmed are refused. A part without a price may be chosen.
- **AMV Product** keeps what fits together, the note and the words for the full name (block "Put together on the quotation"); they come from the
  feed files through the new door `feed.receive_fits` (role Price Feed).
- **Colour** stands on a small line of its own under the name, for every product on the print, the estimate and the preview; then the size.
- **Pictures**: a small star where the picture is not exactly the product, explained once at the end: "* Images only for reference".
- **Full names**: the pattern of each name and every product word come from the feed; the app only puts them together: the words of the chosen parts, what stands
  on top, armrests, the colour when it is the same all over, and the size of the whole (width by width round a corner, left out when a part of it is not known).
- **Sections**: the page lists the sections of a range by name and size, then single pieces, then spare parts. Seats joined to one sofa get one name, their rows stand from left
  to right, and a piece that can stand left or right is asked for before it can be added.
- **Options**: several quotations for one customer side by side at the top of the page, each with its total: Copy as a new option, or Add an empty
  option. **Customer chose this option** marks one; only that one can be submitted and ordered, the others stay as not chosen. The choice can be
  changed until an order exists. Each option is a Quotation of its own (three new hidden fields hold them together).
- **Add options from curations**: curation sheets are made outside ERPNext, one PDF for each option, with the product list attached inside the PDF.
  Uploaded together, each becomes an option with its products; prices come from ERPNext. The customer gets one PDF: cover, the sheets, the
  estimate. A PDF without a list is refused, and so is a sheet whose option was changed afterwards. Two new hidden fields hold name and file.
- **Estimate with all options**: one paper with every option, its products, GST and total, to give before the customer chooses (print format
  **Lantav Estimate**). It says "an estimate, not an offer" and shows no discount, quotation number or design name. The quotation and the estimate
  share one file for logo, contacts, icons and styles (`amv_selling/print_parts.html`).
- **Make sales order** on the approved quotation: ERPNext's own function, with the same products, prices and discount. The rows of the order have the
  same marks, so a product and its parts stay together there too. Only the chosen option is accepted.
- **Rounding off**: totals in whole rupees as ERPNext rounds them, with a line Round off, on the page and on the print.
- ERPNext's Update Items is off for quotations: it changed a submitted one without a new version.
- **Versions**: button **Revise** on an approved quotation closes it and opens the next version as a draft with the same products, prices and discount,
  dated today, in one step (ERPNext's own amendment: 00002, 00002-1, 00002-2). The page lists all versions and says which prices changed in the
  price list since; the print says Version 2, 3 and so on. Not possible once an order was made from it.

### Module AMV Buying (new): a supplier's bill on ERPNext's own Purchase Invoice
- **Our name and the name on the bill**: the item stands with our own name and colour; the column **Item name on bill** holds what the supplier calls it (also typed by hand), and below it the HSN, order number and packages of the bill. It is seen in
  Buying only; Stock, Selling and the printed quotation show our name.
- The bill stands on the form as one page: item, item name on bill, product / part of, MRP, CPL, dealer price, the three discounts, cost, GST and total of each line; packages with their codes; the original PDF.
- Under the lines stand Stock (items, packages), the price block (CPL, discount, cost, GST, total) and Payment; the effect of an approval is grouped: Accounting, Stock, GST, Total, Payment, Product, with the names of the accounts the bill is booked to, and the supplier beside advances and creditors. The words are kept to the minimum.
- Payment on the bill: one table with the advance (available, used, left), Pay now (mode, cash or bank account, amount, number, date) and the rest as credit; together they are the bill total. Approve books the bill and the payment (ERPNext's own Payment Entry) in one step, both or neither; a booked bill still open can be paid on its page. Only the owner can, never the AI. "Choose" opens ERPNext's own table of advances, to pick payment entry and amount by hand. Payment terms and due dates are ERPNext's own (supplier, order or bill); terms other than the supplier's usual ones are shown.
  ERPNext's own fields are folded away below it and open with one click.
- Cost, GST and total equal the printed bill to the paisa, or nothing is saved. The app works out the GST line by line; one paisa of difference on a line is set to the bill's figure and noted.
  Only bills with a printed total are treated so; sales bills and other purchase invoices keep ERPNext's own sums, and no setting of the site is changed.
- CPL and MRP are taken from the price list in force on the date of the bill and stay on the line. A price above the CPL, or a product without one, stops the draft.
- Buying Approvals: the owner approves a bill or sends it back with a reason. No approval without the PDF, which has to be a private file. On approval the HSN of the bill counts for the product.
- The AI can never submit, cancel, delete or rename a purchase invoice, whatever roles its user has.
- Every update makes the place "New arrivals" where it is missing; the goods of every bill enter there.

### Modules (each with its own rules, approvals and tests)
- **AMV Core** only connects the app to Frappe (`hooks.py`, the set-up after an update). New **AMV AI Approvals**: AI Access, AI Request, AI Role
  Grant, Access Log and the approvals pages (moved from AMV Core; records stay). New **AMV Selling**: what is added to ERPNext's Selling.
- What waits for the owner stands in each module's own `approvals.py`; `hooks.py` lists them (`amv_approval_areas`, `amv_approval_blocks`).
- `amv_core/tests/test_structure.py` holds the table of which module may use which.

### Approvals
- ERPNext's own **Selling** menu gets one line **Approvals** above Customer. It opens the page **Selling Approvals**: how many customers,
  quotations, sales orders and sales invoices wait, and the newest of each; a click on a number opens the full list. Approving is
  ERPNext's normal Submit. Standard Frappe parts only (Workspace, Number Card, Quick List); the menu line is the site's layer over
  the standard menu (Custom Sidebar), so ERPNext's menu itself and a site's own changes stay untouched.
- A further area (Buying, Accounts ...) is one `approvals.py` in its module and one line in `hooks.py`; its page and menu line are made from it.
- The icon, page and left menu **Approvals** are now called **AI Approvals** (address /desk/ai-approvals) and the icon has a picture of its
  own: the same records, taken over once per site. Types approved on an area's page keep only To cancel and All entries there.
- **Customer approval**: new field Approval on Customer. A customer made by the AI is Waiting for approval and switched off until the
  owner presses Approve (on the customer, or for ticked ones in the list); Reject keeps it off. A customer made by anyone else is
  approved at once, as are all present ones. A waiting customer cannot be quoted (ERPNext itself also refuses a switched-off customer).
  The AI can never change a decided customer, nor delete, rename or join one.
- Customer may be put on the AI Access page: the AI role then gets read and make-new only. No right is given by this release itself:
  the owner still adds each type (or approves the AI's request) on each site.

### Module AMV Products (new)
- New fields on **Item**, block "From the PIM": **Our own ID** (unique, links the item to the PIM), **Supply status** (Orderable,
  Ask Interio, Doubt), **HSN status** (Estimated, Provisional, Confirmed), **Price status** (Price list, Provisional, On request) and
  a note saying where HSN and price were taken from.
- New price list **MRP** (with GST, for reading); the price before GST goes to Standard Selling.
- New record **AMV Product**, one per sellable line: a product from the PIM waits here, also without HSN or price. The ERPNext item is
  made only when the owner approves; without an HSN it cannot be approved. A new HSN or price of an approved product waits again, old
  and new shown.
- Two doors, both only filling AMV Products and refusing anything they do not know: `feed.receive_item` for n8n (what the product is) and
  `feed.receive_facts` for unit, HSN, prices and supply status, up to 100 lines a call. Code, name, group and brand of an existing item
  change only while it is on no document (else flagged); an HSN confirmed with a bill or set by hand is kept; a new price is a new dated row.
- New page **Products** with its own icon and menu (AMV Products), for the owner only: the waiting products stand in groups: **Clean**,
  **To be confirmed** (a code, price or HSN is not known yet), **New price or HSN** (for an item that exists) and **Error** (a figure cannot be right, such as an MRP that is not price + GST).
  Each of the first three is approved all together, of every type or of one (the question before it names the number per type), or only the ticked ones; an error is never approved. Check the HSN with the brand's bill (same = confirmed, different = the owner decides);
  set an HSN by hand, also one for all products of a type that have none;
  add a dated price; suggest a correction (made at the source, comes back through the PIM); switch off; flagged changes and refused
  lines; the state of the last feed run. Its menu: Approvals (all of the above), Products (brand > division >
  category > type > product > variant, colour, code; new read-only fields on Item, block "Place in the PIM"), HSN codes (every HSN in use, how sure it is, its products) and
  Price list (price before GST and MRP: today's, the one before, the next one coming), and
  Product configuration (which parts and accessories go together, the full name, size and note, and what is not ready yet; only for looking),
  To be confirmed (every product with what is missing, also as an Excel sheet to ask the brand); then
  History. The lists are named as the folders of the feed. The Approvals page counts the waiting products and links here.
- ERPNext's bar at the far left shows **AMV Products** and stays on screen there, as on Approvals (the app's own `Dock` file, mounted on
  ERPNext); bars arranged by hand get the line once, at the end (patch `v0_6_0.products_on_bar`).
- A product without the brand's code becomes an item under our own number; the brand's code takes its place when it comes, also on quotations. An item whose
  code or price is still to be confirmed may stand on a quotation; Sales Order, Sales Invoice and Purchase Order (code only) refuse it and name the products.
- New field **Approval** on Item (Waiting, Approved, Switched off). New records **AMV Product Log** (history, never changed or deleted)
  and **PIM Feed Run** (one per run: `start_run`, `receive_item`, `finish_run`).
- New roles **PIM Feed** (n8n's login) and **Price Feed**: each may call its own door and has no right on any record.
- Tests: the rules without a database; the door against the real site, every test rolled back, on the sandbox only.
## 0.5.0 - The AI asks, the owner approves: access requests and AI roles (December 2026)

### Module AMV Core
- New **AI Request**: the AI asks to add or remove an entry type on the AI Access page, or to give or remove a role on its own
  user - with a reason. The owner (System Manager) presses **Approve** or **Reject**; on approval the app makes the change.
  The AI can only make and read requests (new role **AI Requester**, ticked once on the AI user per site).
- Fixed limits, whatever a request says: only the AI user of the AI Access page; LIVE - only AI Reader and AI Drafter roles;
  SANDBOX (site setting `lantav_site_kind = sandbox`; any site without it counts as live) - also the test roles, always ending
  within 24 hours; never admin or system roles. Checked when asked AND again when approved.
- New **AI roles now** (AI Role Grant): every role the AI user holds, with its end time and a **Remove now** button. Roles past
  their end time are removed by the app every few minutes; roles ticked or unticked by hand are found and listed.
- New **Access history** (AI Access Log): every request, approval, rejection, role given or removed and AI Access save - who,
  when, why. Never edited or deleted.
- Approvals page: new block **Access requests** (Entry types, Roles - count cards and menu rows) at the top; Settings now holds
  AI Access, AI roles now, Access history.
- Sandbox run 1 findings, fixed: (1) a request or role opened inside the AMV Core menu - the menu now has plain links to the
  three new record types ("All requests", "AI roles now", "Access history"), so Approvals stays open; (2) the sandbox runs with
  the scheduler off, so an ended test role was never removed there - the role check now also runs at most once a minute while
  the site is used (every call of the AI included), with or without the scheduler.
- New tests (read-only): every limit on live and sandbox, who may ask and who may decide, history never deletable, every AI role
  listed, menu order and cards.
## 0.4.2 - Approvals menu in Frappe 16.62's current records (December 2026)

### Module AMV Core
- Fix: saving the AI Access page failed with "Approvals is an archive of the previous navigation and can no longer be edited".
  Frappe 16.62 reads the left menu from the record type **Sidebar**; the old **Workspace Sidebar** is a read-only archive. The
  app now writes the menu to Sidebar "Approvals" (as a system step, the way Frappe's own v16 conversion made it) and never
  touches the archived record. A menu made earlier by the conversion or by hand is taken over in place (same name, same rows).
- Fix: the Approvals page and menu always sit in the app's own module "Approvals" (made if missing), so a page made new on a
  site no longer opens inside another module's menu.
- Each part (module, dashboard page, left menu, home icon) now says which part failed and why, instead of a bare refusal.
- Sales Invoice menu rows get an icon that exists in Frappe's set (they showed none); saving the page no longer pops up
  "Rule ... already exists" once for every right that was already in place.
- New tests: page and menu in module Approvals; every shown entry type appears in all four menu sections; the system-step mark
  is never left on.

## 0.4.1 - Approvals page on a new site (December 2026)

### Module AMV Core
- Fix: on a site that did not have the Approvals page yet, the after-migrate set-up failed with "[Workspace, Approvals]: module"
  (Frappe 16.62 requires a module on every Workspace). A new page now gets module "AMV Core" and is marked non-standard, so
  Frappe's migrate clean-up (which removes standard pages without an app file) leaves it alone. An existing page keeps its module.
- New test: the dashboard page, left menu and home icon are built as for a new site and checked for empty required fields.

## 0.4.0 - partnership firm complete: bank, deed, year-end (December 2026)

### Module AMV Capital
**Numbers + bank**
- Capital Contribution numbers become `CC-<year>-#####`; the migrate renames every existing entry (1, 2, 3 ... -> CC-<year>-00001
  ...) with its ledger lines, versions, comments and files; amended copies get `-1`, `-2`.
- Capital Contribution and Drawings post through a linked ERPNext **Journal Entry** (Bank Entry / Cash Entry) instead of their
  own ledger lines, so the Bank Reconciliation Tool, the General Ledger and every standard report see the partners' money. New
  fields Reference No. (the bank's UTR) and Reference Date - required for a bank entry. The migrate gives every submitted entry
  its Journal Entry (the reference taken from Remarks where one was typed); balances do not change. Cancelling the document
  cancels its Journal Entry; the Journal Entry cannot be cancelled on its own. Mode of Payment reaches the Journal Entry.
- Partner Ledger shows the Capital Contribution / Drawings behind each Journal Entry line.

**Partners**
- Renaming a partner renames their Capital and Current accounts; merging partners is refused.
- Status "Retired" and Date Retired go together; Date Retired not before Date Joined.
- Partner button **Capital / Current Transfer** makes a draft Journal Entry.

**Deed + year-end** (Indian Partnership Act 1932 s.13; Income-tax Act 2025 s.35(e) and s.393(3))
- New **Partnership Deed** (`PD-<year>-####`): profit and loss shares, interest on capital (rate within the deed's ceiling and
  12 %, only out of profit), each working partner's remuneration method, valid from / to; deeds may not overlap; the deed in
  force sets the Partner records' shares.
- New **Partner Interest and Remuneration** (`PIR-<year>-####`), made before the year is closed: interest counted day by day on
  each partner's capital, cut to the period's profit when the deed says so; remuneration within the s.35(e) limit; TDS 10 %
  once a partner's year total passes 20,000; booked as expenses through a linked Journal Entry; a period only once.
- **Profit Appropriation**: From / To dates, shares from the deed of the period, shares a **loss** too, a period only once;
  interest is no longer taken here (entries made before 0.4.0 keep their figures).
- New report **Partners Capital Statement**: per partner, capital and current accounts from opening to closing (brought in,
  interest, remuneration, TDS, profit / loss share, drawings, transfers), each amount opens the account's General Ledger.

### Other
- Publisher AMV LIVING; README describes the app.
- Tests: `test_journal.py`, `test_partner.py`, `test_deed.py` (no records are made).

## 0.3.1 - drafts can be filled in (December 2026)

### Module AMV Core (shared)
- Each area role now also **reads** the lists its entry types (and the tables inside them) point to - Supplier, Item, Warehouse,
  unit, currency, tax templates, and through "party type" Customer / Supplier. Found by the real drafter test of 3 Dec 2026: with
  only its AI roles, the AI could not even draft a Purchase Invoice ("no access to Supplier").
- Read only: the row ERPNext's own add_permission makes; an existing row is left as it is; the lock still runs on every AI row, so a
  read row someone widens loses write / create / amend again at the next apply (and submit / cancel / delete are always off).
- Never opened this way: rights, users, settings and code types, tables, single settings pages, Employee and HR / payroll data.
- The page's note says so; the apply report lists the lists opened per role.
- Tests: `TestLinkedLists` in `amv_core/amv_core/tests/test_setup.py` (read-only).

## 0.3.0 - safe + approvals (December 2026)

### Module AMV Core (shared) - new content
- New settings page **AI Access** (doctype AI Access Settings, only System Manager may open it - the AI never edits its own
  rights): a table of area -> entry type, plus the AI user. Each area has its own role **"AI Drafter - <area>"**.
- Saving the page (and every migrate, via `after_migrate`):
  - makes missing roles (AI Reader, the area roles);
  - gives each area role read / write / create / amend / report / print on its entry types (ERPNext's own permission
    functions; the standard rights are copied first, nobody loses access);
  - forces submit / cancel / delete OFF on every AI drafter row of the site - fixed in code, the table cannot change it;
  - a removed row: that role's write / create / amend are switched off (it keeps reading); no rights row is ever deleted;
  - rebuilds the **Approvals** page from the same rows ("On Approvals" ticked): dashboard "Pending approvals" with 3 count
    cards per type, left menu Drafts for approval / To cancel / Amendments for approval / All entries / Settings; hides the
    old 2 Dec test icon.
- Only entry types WITH a Submit step can be added; rights, users, settings and code types never.
- First run on a site with an empty table fills: Accounts -> Capital Contribution, Journal Entry, Payment Entry, Purchase Invoice.
- The single role "AI Drafter" of 2-3 Dec (sandbox only) loses its drafting rights (kept as a role; untick it on the AI user).
- A failure is written to the Error Log and does not stop the migrate.
- Role **AI Reader** is part of the app (Role fixture + a pre-migrate patch).
- Read-only tests: `amv_core/amv_core/tests/test_setup.py`.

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
  Manager, AMV Capital Viewer, AI Reader. AI drafting rights come from the AI Access page.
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
