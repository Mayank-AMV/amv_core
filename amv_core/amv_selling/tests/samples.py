"""Quotations of this site that the tests may copy."""

import frappe


def quotations_without_discount(limit=20):
	"""Names, newest first, of quotations that are not cancelled and have no discount at all, neither on the whole nor on a product."""
	with_one = set(frappe.get_all("Quotation Item", filters={"discount_amount": (">", 0)}, pluck="parent", limit_page_length=0))
	names = frappe.get_all("Quotation", filters={"docstatus": ("<", 2), "discount_amount": 0}, pluck="name", order_by="creation desc", limit_page_length=0)
	return [n for n in names if n not in with_one][:limit]
