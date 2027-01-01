"""AMV Buying - what Lantav adds to ERPNext's own Buying. The bill is ERPNext's Purchase Invoice; nothing here is a type of its own.

bill_rules.py   what a bill has to satisfy and what its prices mean (no database)
bill_fields.py  our fields on the bill and its lines, and the receiving place "New arrivals"
bill_totals.py  ERPNext's sums with the GST of the bill, to the paisa
bill.py         the checks on saving and submitting, Approve, Send back, the HSN of the bill
bill_view.py    the bill as the page shows it (public/js/buying/bill_page.js)
approvals.py    what waits for the owner in Buying
"""
