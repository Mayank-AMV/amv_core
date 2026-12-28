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
AI_NEW_ONLY_RIGHTS = ("read", "create", "report", "print")  # 0.6.0: a type with its own lock - new ones only, no change afterwards
OWN_LOCK_TYPES = {"Customer"}  # no Submit step; an AI-made one is switched off until the owner approves it (approvals/customer.py)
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
	"AI Request", "AI Role Grant", "AI Access Log", "Has Role", "User Permission",
	"AMV Product", "AMV Product Log", "PIM Feed Run",  # 0.6.0: written by the app only
}

# 0.3.1: an area role also READS every list its entry types point to (Supplier, Item, Warehouse ...), else a draft cannot even be
# filled in (found 3 Dec 2026: Purchase Invoice refused for "Supplier"). Read only - never write, create, submit, cancel, delete.
# Never read through this: the NEVER_TYPES above, tables, single settings pages, and people's personal / HR data.
PRIVATE_TYPES = {"Employee"}
PRIVATE_MODULES = {"HR", "Payroll"}

# 0.5.0 (owner 9 Dec 2026, 15 Apps Rule Book C3: "everything through approvals" + "ai roles also for approvals"): the AI only ASKS -
# an "AI Request" (entry type or role) that the owner approves or rejects on the Approvals page; the app then makes the change.
# These limits are fixed here and no approval can widen them.
ROLE_AI_REQUESTER = "AI Requester"  # may make and read requests - nothing else; the owner ticks it once on the AI user per site
REQUEST = "AI Request"
ROLE_GRANT = "AI Role Grant"  # "AI roles now"
ACCESS_LOG = "AI Access Log"  # "Access history"
KIND_ADD_TYPE = "Add entry type"
KIND_REMOVE_TYPE = "Remove entry type"
KIND_GIVE_ROLE = "Give role"
KIND_REMOVE_ROLE = "Remove role"
TYPE_KINDS = (KIND_ADD_TYPE, KIND_REMOVE_TYPE)
ROLE_KINDS = (KIND_GIVE_ROLE, KIND_REMOVE_ROLE)
# the sandbox says so in its site settings (the server script sets it); a site WITHOUT the setting is treated as LIVE
SITE_KIND_KEY = "lantav_site_kind"
# test roles: SANDBOX only, always with an end, at most this many hours
SANDBOX_TEST_ROLES = ("Accounts User", "Sales User", "Purchase User", "Item Manager", "Stock User", "AMV Capital Manager")
MAX_TEST_HOURS = 24
# named only for a clear refusal message - the allowed lists above decide; anything not on them is refused anyway
ADMIN_ROLES = {"Administrator", "System Manager", "Workspace Manager", "Accounts Manager", "Stock Manager", "Sales Manager",
               "Purchase Manager", "HR Manager", "Website Manager", "Report Manager", "Script Manager"}

AI_APPROVALS = "AI Approvals"  # the icon, page and left menu; "Approvals" until 0.6.0 (owner 28 Dec 2026)
OLD_TEST_ICON = "Drafts for approval"  # the 2 Dec 2026 test icon; hidden, never removed
DEFAULT_ICON = "file-text"
