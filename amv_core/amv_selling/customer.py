"""The approval of customers (the rule: customer_rules.py).

- The field "Approval" on Customer; a customer the AI makes waits and is switched off; Approve / Reject are for the owner only.
- Quotation: refused for a customer that waits or was rejected.
"""

import json

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from amv_core.amv_ai_approvals.ai_requests import ai_user
from amv_core.amv_selling.customer_rules import APPROVED, REJECTED, STATUSES, WAITING, customer_state, quotation_refusal

CUSTOMER = "Customer"
FIELD = "lantav_approval"


def customer_fields():
	return [{
		"fieldname": FIELD, "label": "Approval", "fieldtype": "Select", "options": "\n" + "\n".join(STATUSES),
		"insert_after": "customer_type", "read_only": 1, "no_copy": 1, "in_standard_filter": 1, "module": "AMV Selling",
		"description": "A customer made by the AI waits here, switched off, until the owner approves it.",
	}]


def ensure_customer_field():
	"""The field, and "Approved" on customers from before it. Safe to run any number of times."""
	create_custom_fields({CUSTOMER: customer_fields()}, update=True)
	table = frappe.qb.DocType(CUSTOMER)
	field = table[FIELD]
	frappe.qb.update(table).set(field, APPROVED).where(field.isnull() | (field == "")).run()

# ---------- hooks.py doc_events ----------

def by_ai():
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
