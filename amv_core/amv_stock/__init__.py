"""AMV Stock - what Lantav adds to ERPNext's own Stock: New arrivals, Inventory and the approval of stock changes. ERPNext counts and costs every code.

stock_rules.py  which parts make a product, what we hold where, what a change may do (no database)
changes.py      the record AMV Stock Change: checked, approved, booked as ERPNext's own Stock Entry; the four locations
stock.py        what the pages show and what their buttons do
approvals.py    what waits for the owner in Stock, and the lines in ERPNext's menu
page/           New arrivals, Inventory (drawn by public/js/stock)
"""