"""Shared settings of the AMV Core module (used by every amv_core module, not only AMV Capital).

The AI works on live ERPNext through ONE user that may save drafts but never submit, cancel or delete (Lantav 15 Apps Rule Book
C3). Adding a new entry type for the AI = add it to AI_DRAFTER_ERPNEXT_DOCTYPES (ERPNext's own types) or to the app doctype's
permissions, and to APPROVAL_TYPES; the next migrate does the rest on every site.
"""

AI_USER = "ai-assistant@lantav.in"

ROLE_AI_READER = "AI Reader"
ROLE_AI_DRAFTER = "AI Drafter"

# ERPNext's own document types the AI Drafter may draft. App doctypes (Capital Contribution ...) carry their rights in their
# own doctype file instead.
AI_DRAFTER_ERPNEXT_DOCTYPES = ("Journal Entry", "Payment Entry", "Purchase Invoice")
AI_DRAFTER_RIGHTS = ("read", "write", "create", "report", "print", "amend")
AI_DRAFTER_NEVER = ("submit", "cancel", "delete")

# Approvals page: (entry type, route, icon)
APPROVAL_TYPES = (
	("Capital Contribution", "capital-contribution", "arrow-down-from-line"),
	("Journal Entry", "journal-entry", "book-open"),
	("Payment Entry", "payment-entry", "banknote"),
	("Purchase Invoice", "purchase-invoice", "receipt"),
)
APPROVALS = "Approvals"
OLD_TEST_ICON = "Drafts for approval"  # the 2 Dec 2026 test icon; hidden, never removed
