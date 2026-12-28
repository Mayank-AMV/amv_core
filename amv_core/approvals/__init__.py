"""Approvals - everything that waits for the owner (Lantav 15 Apps Rule Book C3).

areas.py       WHAT waits WHERE: one short list per area of ERPNext (Selling today). A new area is a new entry here.
page_rules.py  how a list, a page and a menu line look - no database, so it is tested on a PC too
area_page.py   makes each area's page (a standard Frappe Workspace) and its line "Approvals" in that area's own menu
ai_page.py     the icon and page "AI Approvals": what belongs to no single area - access requests, products, accounts drafts, settings
customer.py    the rule for customers, which have no Submit step: an AI-made one waits, switched off (customer_rules.py: the rule itself)

A record type without a Submit step needs a rule file of its own, as customer.py. What the AI may draft is not decided here but on the
AI Access page (amv_core/setup/ai_access.py).
"""
