"""0.6.0 - approvals in ERPNext's own Selling menu and the approval of customers (rules: selling_rules.py).

- ensure_selling(): the group "Approvals" with its lists in the Selling menu, kept as the SITE's layer over the standard menu
  (Frappe's record type Custom Sidebar). ERPNext's own menu is never changed, so an update of ERPNext keeps working; made again by
  every migrate and every save of the AI Access page, so each site gets the same.
- Customer: the field "Approval"; a customer the AI makes waits and is switched off; Approve / Reject are for the owner only.
- Quotation: refused for a customer that waits or was rejected.
"""

import json

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.utils import strip_html

from amv_core.amv_core.setup.selling_rules import (
	APPROVED,
	CUSTOMER,
	CUSTOMER_STATUSES,
	REJECTED,
	SELLING,
	SELLING_TYPES,
	WAITING,
	approval_rows,
	customer_state,
	merged_rows,
	quotation_refusal,
)

FIELD = "lantav_approval"
LAYER = "Custom Sidebar"
SKIP = {"name", "parent", "parenttype", "parentfield", "doctype", "creation", "modified", "owner", "modified_by", "idx", "docstatus"}


def customer_fields():
	return [{
		"fieldname": FIELD, "label": "Approval", "fieldtype": "Select", "options": "\n" + "\n".join(CUSTOMER_STATUSES),
		"insert_after": "customer_type", "read_only": 1, "no_copy": 1, "in_standard_filter": 1, "module": "AMV Core",
		"description": "A customer made by the AI waits here, switched off, until the owner approves it.",
	}]


def ensure_customer_field():
	"""The field, and "Approved" on customers from before it. Safe to run any number of times."""
	create_custom_fields({CUSTOMER: customer_fields()}, update=True)
	table = frappe.qb.DocType(CUSTOMER)
	field = table[FIELD]
	frappe.qb.update(table).set(field, APPROVED).where(field.isnull() | (field == "")).run()


# ---------- the menu ----------

def site_layer():
	return frappe.db.get_value(LAYER, {"sidebar": SELLING, "user": ["in", ["", None]]}, "name")


def _customer_line_key():
	"""The name Frappe gives the standard menu's Customer line; None if ERPNext ever drops it (the group then stands at the end)."""
	from frappe.desk.doctype.sidebar.sidebar import item_key

	for row in frappe.get_doc("Sidebar", SELLING).items:
		if row.link_to == CUSTOMER and not row.filters:
			return item_key(row)
	return None


def _save_layer(ai_user):
	types = [dt for dt in SELLING_TYPES if frappe.db.exists("DocType", dt)]
	name = site_layer()
	doc = frappe.get_doc(LAYER, name) if name else frappe.get_doc({"doctype": LAYER, "sidebar": SELLING, "user": ""})
	present = [{k: v for k, v in row.as_dict().items() if k not in SKIP} for row in doc.get("sidebar_items", [])]
	doc.set("sidebar_items", [])
	for row in merged_rows(present, approval_rows(ai_user, _customer_line_key(), types)):
		doc.append("sidebar_items", row)
	doc.save(ignore_permissions=True)


def ensure_selling(ai_user):
	"""(done, report line). If Frappe refuses the menu, nothing of it stays and the selling types remain on the Approvals page."""
	if not (frappe.db.exists("DocType", LAYER) and frappe.db.exists("Sidebar", SELLING)):
		return False, "Selling menu: not on this site - selling types stay on the Approvals page"
	frappe.db.savepoint("amv_selling_menu")
	try:
		_save_layer(ai_user)
	except Exception as e:
		frappe.db.rollback(save_point="amv_selling_menu")
		frappe.log_error(title="amv_core: Selling approvals menu failed")
		return False, f"Selling menu: FAILED - {strip_html(str(e)) or type(e).__name__} (see Error Log)"
	return True, "Selling menu: group Approvals updated"


# ---------- customers (hooks.py doc_events) ----------

def by_ai():
	from amv_core.amv_core.setup.ai_requests import ai_user  # here: that module loads this one through ai_access

	return frappe.session.user == ai_user()


def check_customer(doc, method=None):
	if doc.flags.amv_decision:
		return  # Approve / Reject below
	before = doc.get_doc_before_save()
	status, off, refusal = customer_state(doc.is_new(), by_ai(), before.get(FIELD) if before else None)
	if refusal:
		frappe.throw(f"{doc.name}: {refusal}", title="Not allowed")
	doc.set(FIELD, status)  # whatever was sent: the status changes only through Approve or Reject
	if off:
		doc.disabled = 1


def keep_from_ai(doc, method=None, *args):
	"""Deleting, renaming and joining customers: never by the AI."""
	if by_ai():
		frappe.throw(f"{doc.name}: the AI may not delete, rename or join customers.", title="Not allowed")


def check_quotation(doc, method=None):
	if doc.quotation_to != CUSTOMER or not doc.party_name:
		return
	why = quotation_refusal(frappe.db.get_value(CUSTOMER, doc.party_name, FIELD))
	if why:
		frappe.throw(f"Customer {doc.party_name} {why}", title="Customer not approved")


@frappe.whitelist()
def decide_customers(names, approve=1):
	"""The owner's buttons on the customer and on the list. Only customers that wait (or were rejected, to approve them after all)."""
	frappe.only_for("System Manager")
	names = json.loads(names) if isinstance(names, str) else names
	approve = frappe.utils.cint(approve)
	done = []
	for name in names:
		doc = frappe.get_doc(CUSTOMER, name)
		if doc.get(FIELD) not in ((WAITING, REJECTED) if approve else (WAITING,)):
			continue
		doc.set(FIELD, APPROVED if approve else REJECTED)
		doc.disabled = 0 if approve else 1
		doc.flags.amv_decision = True
		doc.save()
		doc.add_comment("Info", "approved this customer" if approve else "rejected this customer")
		done.append(name)
	return done
