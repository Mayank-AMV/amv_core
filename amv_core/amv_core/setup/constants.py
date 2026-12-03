"""Shared settings of the AMV Core module (used by every amv_core module, not only AMV Capital).

The AI works on ERPNext through ONE user that may save drafts but never submit, cancel or delete (Lantav 15 Apps Rule Book C3).
WHAT the AI may draft is not here: it is the table on the settings page "AI Access" (doctype AI Access Settings), edited by the
owner on each site. Only the fixed parts live in code: the rights an AI role gets, the rights it never gets, and the first rows.
"""

ROLE_AI_READER = "AI Reader"
DRAFTER_PREFIX = "AI Drafter - "  # + area, e.g. "AI Drafter - Accounts"
OLD_DRAFTER_ROLE = "AI Drafter"  # the single role of 2-3 Dec 2026 (sandbox); its rights are switched off, the role is kept

AI_DRAFTER_RIGHTS = ("read", "write", "create", "report", "print", "amend")
AI_DRAFTER_NEVER = ("submit", "cancel", "delete")
REVOKE_ON_REMOVE = ("write", "create", "amend")  # a removed row: the role keeps reading, drafting stops

DEFAULT_AI_USER = "ai-assistant@lantav.in"
# first rows on a site whose table was never filled (owner 2 Dec 2026: the four accounting types tested in the sandbox)
SEED_RULES = (
	("Accounts", "Capital Contribution"),
	("Accounts", "Journal Entry"),
	("Accounts", "Payment Entry"),
	("Accounts", "Purchase Invoice"),
)

# never given to an AI role, even if someone picks them (rights, users, settings, code)
NEVER_TYPES = {
	"User", "Role", "Role Profile", "DocType", "Custom DocPerm", "DocPerm", "Module Def", "Custom Field",
	"Property Setter", "Server Script", "Client Script", "System Settings", "AI Access Settings", "AI Access Rule",
}

# 0.3.1: an area role also READS every list its entry types point to (Supplier, Item, Warehouse ...), else a draft cannot even be
# filled in (found 3 Dec 2026: Purchase Invoice refused for "Supplier"). Read only - never write, create, submit, cancel, delete.
# Never read through this: the NEVER_TYPES above, tables, single settings pages, and people's personal / HR data.
PRIVATE_TYPES = {"Employee"}
PRIVATE_MODULES = {"HR", "Payroll"}

APPROVALS = "Approvals"
OLD_TEST_ICON = "Drafts for approval"  # the 2 Dec 2026 test icon; hidden, never removed
DEFAULT_ICON = "file-text"
