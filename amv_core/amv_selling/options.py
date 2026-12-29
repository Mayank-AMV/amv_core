"""Options for one customer: two or more quotations side by side, of which the customer chooses one (public/js/selling/options.js).
Each option is a Quotation of its own; the hidden mark lantav_options holds them together. Only the chosen one can be submitted and ordered."""

import frappe
from frappe.utils import cint, flt

from amv_core.amv_selling.quotation_print import QUOTATION
from amv_core.amv_selling.versions import amv_quotation_version, copy_of, order_of

MARKS = ("lantav_options", "lantav_option_no", "lantav_chosen")
FIELDS = ["name", "amended_from", "party_name", "docstatus", "status", "grand_total", "rounded_total", "lantav_design", "lantav_curation", "lantav_option_no", "lantav_chosen"]


def options_of(mark):
	"""The options that belong together, each in its newest version."""
	if not mark:
		return []
	rows = frappe.get_all(QUOTATION, filters={"lantav_options": mark}, fields=FIELDS, order_by="lantav_option_no asc, creation asc")
	older = {r.amended_from for r in rows}
	return [r for r in rows if r.name not in older]


def not_chosen(name):
	"""The option number when this quotation is one of several options and not the chosen one, else 0."""
	marks = frappe.db.get_value(QUOTATION, name, MARKS, as_dict=True)
	if not marks or not marks.lantav_options or cint(marks.lantav_chosen):
		return 0
	return cint(marks.lantav_option_no) if len(options_of(marks.lantav_options)) > 1 else 0


# ---------- checks on saving (hooks.py) ----------

def check_option(doc, method=None):
	"""The marks are kept by the server: what a form or a login sends for them does not count."""
	before = doc.get("amended_from") if doc.is_new() else doc.name
	if before:
		doc.update(frappe.db.get_value(QUOTATION, before, MARKS, as_dict=True) or {})
	else:
		rows = options_of(doc.get("lantav_options"))
		if any(cint(r.lantav_chosen) for r in rows):
			frappe.throw("The customer has chosen an option already. Take back the choice first, then add another one.", title="Options")
		doc.lantav_options = doc.get("lantav_options") if rows else ""
		doc.lantav_option_no = max((cint(r.lantav_option_no) for r in rows), default=-1) + 1
		doc.lantav_chosen = 0
	for r in options_of(doc.get("lantav_options")):
		if r.name not in (doc.name, before) and r.party_name != doc.party_name:
			frappe.throw(f"All options are for one customer: {r.party_name}.", title="Options")


def check_submit(doc, method=None):
	if number := not_chosen(doc.name):
		frappe.throw(f"Option {number} is not the chosen one. Press Customer chose this option first.", title="Not submitted")


def check_order(doc, method=None):
	"""A sales order comes only from the chosen option."""
	for name in {r.get("prevdoc_docname") for r in doc.items} - {None, ""}:
		if number := not_chosen(name):
			frappe.throw(f"{name} is option {number}, which the customer did not choose.", title="Sales order")


# ---------- for the page ----------

@frappe.whitelist()
def about(name=None, mark=None):
	"""What the page shows: every option with its total and state, and what can be done with this one."""
	if name:
		doc = frappe.get_doc(QUOTATION, name)
		doc.check_permission("read")
		mark = doc.get("lantav_options")
	rows = options_of(mark)
	if not rows and name:
		rows = [frappe._dict({k: doc.get(k) for k in FIELDS})]
	may_see = set(frappe.get_list(QUOTATION, filters={"name": ["in", [r.name for r in rows]]}, pluck="name", limit_page_length=0))
	return {
		"options": [{
			"name": r.name,
			"number": cint(r.lantav_option_no) or 1,
			"design": r.lantav_design or r.lantav_curation or "",
			"curation": r.lantav_curation or "",
			"total": flt(r.rounded_total) or flt(r.grand_total),
			"docstatus": r.docstatus,
			"status": r.status,
			"chosen": cint(r.lantav_chosen),
			"version": amv_quotation_version(r),
			"order": order_of(r.name) or "",
		} for r in rows if r.name in may_see],
		"may_add": bool(frappe.has_permission(QUOTATION, "create")),
		"may_choose": bool(frappe.has_permission(QUOTATION, "submit")),
	}


@frappe.whitelist(methods=["POST"])
def add(name, copy=1):
	"""A further option for the same customer: a copy of this one as a draft ({name}), or only the mark for an empty one ({mark})."""
	doc = frappe.get_doc(QUOTATION, name, for_update=True)
	doc.check_permission("write")
	frappe.has_permission(QUOTATION, "create", throw=True)
	if doc.docstatus:
		frappe.throw("This quotation is not a draft any more. Make options before one is chosen.", title="Options")
	if any(cint(r.lantav_chosen) for r in options_of(doc.lantav_options)):
		frappe.throw("The customer has chosen an option already. Take back the choice first, then add another one.", title="Options")
	mark = doc.lantav_options
	if not mark:
		mark = doc.name
		frappe.db.set_value(QUOTATION, doc.name, {"lantav_options": mark, "lantav_option_no": 1}, update_modified=False)
	if not cint(copy):
		return {"mark": mark}
	new = copy_of(doc)
	new.update({"lantav_options": mark, "lantav_design": ""})
	new.insert()
	return {"name": new.name}


@frappe.whitelist(methods=["POST"])
def choose(name, yes=1):
	"""The customer's choice, or with yes=0 taken back while it is still a draft. The other options are kept."""
	doc = frappe.get_doc(QUOTATION, name, for_update=True)
	doc.check_permission("submit")
	yes = cint(yes)
	rows = options_of(doc.lantav_options)
	if len(rows) < 2 or name not in [r.name for r in rows]:
		frappe.throw("This is not one of several options in its newest version.", title="Options")
	if doc.docstatus == 2:
		frappe.throw("This option is cancelled.", title="Options")
	if doc.docstatus and not yes:
		frappe.throw("It is submitted already. Choose another option instead.", title="Options")
	for r in rows:
		if order := order_of(r.name):
			frappe.throw(f"The order {order} was made from option {r.lantav_option_no}, so the choice stays.", title="Options")
	for r in rows:
		frappe.db.set_value(QUOTATION, r.name, "lantav_chosen", int(yes and r.name == name), update_modified=False)
	doc.add_comment("Info", "marked as the customer's choice" if yes else "took back the customer's choice")
