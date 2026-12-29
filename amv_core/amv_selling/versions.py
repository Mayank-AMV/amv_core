"""Versions of a quotation: ERPNext's own amendments (00002, 00002-1, 00002-2) read as version 1, 2, 3, and the button Revise that makes the
next one (public/js/selling/versions.js). Closing the old one and making the new draft is one step: both happen, or neither."""

import frappe
from frappe.utils import add_days, date_diff, flt, nowdate

from amv_core.amv_selling.quotation_print import QUOTATION

RIGHTS = ("cancel", "amend", "create")
MOST = 100  # a chain never runs in a circle


def amv_quotation_version(doc):
	"""1 for the first quotation, 2 for its first revision. Also for the print layout."""
	number, before = 1, doc.get("amended_from")
	while before and number < MOST:
		number += 1
		before = frappe.db.get_value(QUOTATION, before, "amended_from")
	return number


def next_of(name):
	return frappe.db.get_value(QUOTATION, {"amended_from": name}, "name", order_by="creation desc")


def chain_of(name):
	"""Every version of this quotation, the first one first."""
	chain = [name]
	while len(chain) < MOST and (before := frappe.db.get_value(QUOTATION, chain[0], "amended_from")):
		chain.insert(0, before)
	while len(chain) < MOST and (after := next_of(chain[-1])):
		chain.append(after)
	return chain


def order_of(name):
	return frappe.db.get_value("Sales Order Item", {"prevdoc_docname": name, "docstatus": ["<", 2]}, "parent")


def why_not(doc):
	"""Why this quotation cannot be revised, in plain words. Empty when it can."""
	if doc.docstatus == 0:
		return "It is still a draft: change it directly."
	if after := next_of(doc.name):
		return f"There is a newer version already: {after}."
	if order := order_of(doc.name):
		return f"The order {order} was made from it, so the change belongs in the order."
	return ""


def changed_prices(doc):
	"""The lines whose price in the price list is another one today."""
	today = nowdate()
	found = {}
	for p in frappe.get_all(
		"Item Price",
		filters={"price_list": doc.selling_price_list, "selling": 1, "item_code": ["in", list({r.item_code for r in doc.items if r.item_code})]},
		fields=["item_code", "uom", "currency", "price_list_rate", "valid_from", "valid_upto", "customer"],
		order_by="valid_from asc",
	):
		if p.customer or (p.valid_from and str(p.valid_from) > today) or (p.valid_upto and str(p.valid_upto) < today):
			continue
		found[p.item_code, p.uom or "", p.currency] = flt(p.price_list_rate)
	out, seen = [], set()
	for r in doc.items:
		now = found.get((r.item_code, r.uom or "", doc.price_list_currency), found.get((r.item_code, "", doc.price_list_currency)))
		was = flt(r.price_list_rate)
		if now and abs(now - was) > 0.005 and r.item_code not in seen:
			seen.add(r.item_code)
			out.append({"name": r.item_name or r.item_code, "was": was, "now": now})
	return out


@frappe.whitelist()
def about(name):
	"""What the quotation page shows: all versions, whether this one can be revised, and changed prices on a new version in draft."""
	doc = frappe.get_doc(QUOTATION, name)
	doc.check_permission("read")
	chain = chain_of(name)
	seen = {r.name: r for r in frappe.get_list(
		QUOTATION, filters={"name": ["in", chain]}, fields=["name", "transaction_date", "grand_total", "rounded_total", "docstatus", "status"], limit_page_length=0)}
	return {
		"version": chain.index(name) + 1,
		"all": [{"version": n, **seen[x]} for n, x in enumerate(chain, 1) if x in seen],
		"why": why_not(doc),
		"may": all(frappe.has_permission(QUOTATION, right, doc=None if right == "create" else doc) for right in RIGHTS),
		"prices": changed_prices(doc) if doc.docstatus == 0 and doc.amended_from else [],
	}


@frappe.whitelist(methods=["POST"])
def revise(name):
	"""Closes this quotation and opens its next version as a draft with the same products, prices and discount. Returns the new number."""
	old = frappe.get_doc(QUOTATION, name, for_update=True)
	for right in ("cancel", "amend"):
		old.check_permission(right)
	if why := why_not(old):
		frappe.throw(why, title="Not revised")
	new = next_version(old)
	if old.docstatus == 1:
		old.cancel()  # ERPNext's own cancel, with all its checks
	new.insert()
	return new.name


def next_version(old):
	new = copy_of(old)
	new.amended_from = old.name  # the option it belongs to comes along by this (options.py, check_option)
	return new


def copy_of(old):
	"""A new draft of today with the same products, prices and discount."""
	new = frappe.copy_doc(old, ignore_no_copy=False)
	new.update({"amended_from": None, "docstatus": 0, "naming_series": old.naming_series, "transaction_date": nowdate(), "valid_till": None})
	for row in new.get_all_children():
		row.docstatus = 0
	if old.valid_till:  # as many days as the old one had
		new.valid_till = add_days(new.transaction_date, max(date_diff(old.valid_till, old.transaction_date), 0))
	return new
