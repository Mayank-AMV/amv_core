"""The products block on the page AI Approvals (listed in hooks.py): counted there, decided on the AMV Products page."""

import frappe

from amv_core.amv_ai_approvals.areas import Block

PRODUCTS_CARD = "Waiting - Products"
PRODUCTS_PAGE = "product-desk"
PRODUCT = "AMV Product"


def products_block():
	"""None on a site that has no products page yet."""
	if not (frappe.db.exists("Page", PRODUCTS_PAGE) and frappe.db.exists("DocType", PRODUCT)):
		return None
	return Block(heading="Products", label="Products to approve", icon="package", card=PRODUCTS_CARD, doctype=PRODUCT,
	             filters=[[PRODUCT, "to_decide", "=", "1", False]], url=f"/desk/{PRODUCTS_PAGE}")