"""AMV AI Approvals - the AI prepares, the owner approves (Lantav 15 Apps Rule Book C3): what the AI may do, what it asks for, and how
everything that waits for the owner is shown. Shared by all modules.

ai_access.py    what the AI may draft: the page AI Access and the rights that follow from it (fixed limits: constants.py)
ai_requests.py  the AI asks for an entry type or a role, the owner approves or rejects; temporary roles end by themselves
areas.py        the words a module uses to say what waits
page_rules.py   how a list, a page and a menu line look - no database, so it is tested on a PC too
area_page.py    makes each area's page (a standard Frappe Workspace) and its line "Approvals" in that area's own menu
ai_page.py      the icon and page "AI Approvals": what belongs to no single area - access requests, modules' blocks, accounts drafts, settings

WHAT waits, and under which rule, stands in each module's own folder (amv_selling/approvals.py, amv_products/approvals.py); hooks.py
lists them. This module never imports another one (amv_core/tests/test_structure.py checks it).
"""