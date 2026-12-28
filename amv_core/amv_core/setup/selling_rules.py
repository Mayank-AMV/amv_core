"""0.6.0 - approvals in ERPNext's own Selling menu: the fixed rules, without any database (so they are tested on a PC too).

Standard Frappe first: no page, no icon and no module of our own. The Selling menu gets one group "Approvals" with four filtered
views of the normal records, and Customer - which has no Submit step - gets a status that keeps an AI-made customer switched off
until the owner approves it.
"""

import json

CUSTOMER = "Customer"
SELLING = "Selling"
GROUP = "Approvals"
GROUP_KEY = "amv_approvals"  # the group's fixed key in the site's menu layer

WAITING, APPROVED, REJECTED = "Waiting for approval", "Approved", "Rejected"
CUSTOMER_STATUSES = (WAITING, APPROVED, REJECTED)

# (menu label, record type, icon) - in this order
LISTS = (
	("Customers to approve", CUSTOMER, "user-check"),
	("Quotations to approve", "Quotation", "file-text"),
	("Sales Orders to approve", "Sales Order", "shopping-cart"),
	("Sales Invoices to approve", "Sales Invoice", "receipt"),  # credit notes are Sales Invoices, so they are here too
)
SELLING_TYPES = tuple(dt for _label, dt, _icon in LISTS)


# ---------- the menu ----------

def list_filter(doctype, ai_user):
	"""What waits: a customer by its status, any other type as a draft the AI made (a changed version of a cancelled entry too)."""
	if doctype == CUSTOMER:
		return [[CUSTOMER, "lantav_approval", "=", WAITING]]
	return [[doctype, "docstatus", "=", "0"], [doctype, "owner", "=", ai_user]]


def approval_rows(ai_user, before_key, types=SELLING_TYPES):
	"""The group and its lists as rows of a site's menu layer. An anchor says where a row goes: the group before the menu's
	Customer line, each list inside the group."""
	rows = [{"added": 1, "item_type": "Section", "label": GROUP, "icon": "inbox", "key": GROUP_KEY, "child": 0, "collapsible": 1,
	         "keep_closed": 0, "anchors": json.dumps([{"before": before_key}] if before_key else [])}]
	for label, doctype, icon in LISTS:
		if doctype in types:
			rows.append({"added": 1, "item_type": "DocType", "link_doctype": "DocType", "link_to": doctype, "label": label,
			             "icon": icon, "child": 1, "filters": json.dumps(list_filter(doctype, ai_user)),
			             "anchors": json.dumps([{"parent_key": GROUP_KEY}])})
	return rows


def is_ours(row):
	"""One of our rows in the menu layer (a customization the owner made himself is never touched)."""
	if not row.get("added"):
		return False
	return row.get("key") == GROUP_KEY or row.get("label") in {label for label, _dt, _icon in LISTS}


def merged_rows(present, ours):
	"""The layer's rows with ours put in fresh. If the site's own rows carry no anchors, Frappe reads the layer as one full
	arrangement from top to bottom: ours then carry none either and simply come first."""
	others = [row for row in present if not is_ours(row)]
	if any(row.get("anchors") is None for row in others):
		ours = [{k: v for k, v in row.items() if k != "anchors"} for row in ours]
	return ours + others


# ---------- customers ----------

def customer_state(is_new, by_ai, before):
	"""(status, must be switched off, refusal) for a customer being saved in the normal way - not by Approve or Reject.

	before = the saved status ("" for a customer from before this rule, which counts as approved)."""
	if is_new:
		return (WAITING, True, None) if by_ai else (APPROVED, False, None)
	before = before or APPROVED
	if by_ai and before != WAITING:
		return before, before == REJECTED, "the AI may not change a customer that is already decided."
	return before, before != APPROVED, None


def quotation_refusal(status):
	"""Why a customer with this status may not be quoted, or None. (ERPNext itself refuses a switched-off customer on a Sales
	Order and a Sales Invoice, but not on a Quotation.)"""
	if status == WAITING:
		return "is waiting for approval. Approve the customer first (Selling > Approvals > Customers to approve)."
	if status == REJECTED:
		return "was rejected."
	return None
