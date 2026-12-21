"""AMV Products - the ONE door for products coming from the PIM. n8n calls receive_item once per sellable line:

    POST /api/method/amv_core.amv_products.feed.start_run      {"expected": 8}            -> the run's name
    POST /api/method/amv_core.amv_products.feed.receive_item   {"item": {...}, "run": "..."}
    POST /api/method/amv_core.amv_products.feed.finish_run     {"run": "..."}

The caller needs the role "PIM Feed", which itself has no right to change anything: every change goes through the rules in rules.py.
A new item is always disabled. Nothing here enables, deletes or submits. One line = one transaction: an error leaves nothing behind.
"""

import json

import frappe
from frappe import _
from frappe.model.rename_doc import get_link_fields, rename_doc
from frappe.utils import cint, strip_html
from frappe.utils.nestedset import get_root_of

from amv_core.amv_products import notes
from amv_core.amv_products.rules import APPROVAL_WAITING, PLACE, FeedError, clean, plan_changes, plan_price

ROLE = "PIM Feed"
ITEM_FIELDS = ("name", "item_code", "item_name", "item_group", "brand", "stock_uom", "gst_hsn_code", "disabled", "lantav_id",
               "lantav_hsn_status", "lantav_supply_status", "lantav_price_status", "lantav_source_note", *PLACE)
# records that belong to the item itself; everything else that points to it counts as "the item is on a document"
OWN_RECORDS = {"Item", "Item Price", "Bin"}


@frappe.whitelist(methods=["POST"])
def receive_item(item, run=None):
	_feed_only(run)
	lantav_id = ""
	try:
		if isinstance(item, str):
			try:
				item = json.loads(item)
			except ValueError:
				raise FeedError("the item is not readable JSON") from None
		if isinstance(item, dict):
			lantav_id = str(item.get("lantav_id") or "")[:140]
		result = take(item)
	except Exception as e:
		# nothing of the line stays; only the refusal is kept, so the owner sees it on the Products page
		reason = strip_html(str(e)) or type(e).__name__
		frappe.db.rollback()
		notes.note(notes.REFUSED, reason, lantav_id=lantav_id)
		if run:
			notes.count(run, "refused")
		_keep()
		if isinstance(e, FeedError):
			frappe.throw(str(e), title=_("PIM feed"))
		raise
	for flag in result["flags"]:
		notes.note(notes.FLAG, flag, result["item"], result["lantav_id"])
	notes.close_refusals(result["lantav_id"])
	if run:
		notes.count(run, result["result"], *(["flagged"] if result["flags"] else []))
	return result


@frappe.whitelist(methods=["POST"])
def start_run(expected):
	_feed_only()
	if cint(expected) < 1:
		frappe.throw(_("Say how many lines will come"), title=_("PIM feed"))
	return notes.start(cint(expected))


@frappe.whitelist(methods=["POST"])
def finish_run(run):
	_feed_only(run)
	notes.finish(run)
	return run


def _feed_only(run=None):
	frappe.only_for((ROLE, "System Manager"))
	if run and (not isinstance(run, str) or frappe.db.get_value(notes.RUN, run, ["name", "finished_on"]) != (run, None)):
		frappe.throw(_("This feed run is not open"), title=_("PIM feed"))


def _keep():
	frappe.db.commit()


def take(payload):
	fields, prices = clean(payload)
	_check_site(fields, prices)
	name = frappe.db.get_value("Item", {"lantav_id": fields["lantav_id"]})
	result = _update(name, fields) if name else _make(fields)
	for price in prices:
		_take_price(result, price)
	if result["result"] == "unchanged" and result["changes"]:
		result["result"] = "changed"
	return result


def _check_site(fields, prices):
	if (frappe.db.get_single_value("Stock Settings", "item_naming_by") or "Item Code") != "Item Code":
		raise FeedError("Stock Settings: items must be named by Item Code")
	if not frappe.db.exists("GST HSN Code", fields["gst_hsn_code"]):
		raise FeedError(f"HSN {fields['gst_hsn_code']} is not in ERPNext's list")
	if not frappe.db.exists("UOM", fields["stock_uom"]):
		raise FeedError(f"unit {fields['stock_uom']} is not in ERPNext")
	for price in prices:
		if not frappe.db.exists("Price List", price["price_list"]):
			raise FeedError(f"price list {price['price_list']} is missing")
	if frappe.db.get_value("Item Group", fields["item_group"], "is_group"):
		raise FeedError(f"item group {fields['item_group']} holds other groups, not items")


def _ensure_lists(fields):
	if not frappe.db.exists("Brand", fields["brand"]):
		frappe.get_doc({"doctype": "Brand", "brand": fields["brand"]}).insert(ignore_permissions=True)
	if not frappe.db.exists("Item Group", fields["item_group"]):
		top = get_root_of("Item Group")
		if not top:
			raise FeedError("ERPNext has no top item group")
		frappe.get_doc({"doctype": "Item Group", "item_group_name": fields["item_group"], "parent_item_group": top,
		                "is_group": 0}).insert(ignore_permissions=True)


def _result(name, fields, result):
	return {"lantav_id": fields["lantav_id"], "item": name, "result": result, "changes": [], "flags": []}


def _make(fields):
	if frappe.db.exists("Item", fields["item_code"]):
		raise FeedError(f"item {fields['item_code']} exists already, with another or no own ID - look at it by hand")
	_ensure_lists(fields)
	doc = frappe.get_doc({"doctype": "Item", "is_stock_item": 1, **fields, "disabled": 1,
	                      "lantav_approval": APPROVAL_WAITING})
	doc.insert(ignore_permissions=True)
	return _result(doc.name, fields, "made")


def _update(name, fields):
	current = frappe.db.get_value("Item", name, ITEM_FIELDS, as_dict=True)
	changes, flags = plan_changes(current, fields, lambda: is_used(name))
	result = _result(name, fields, "unchanged")
	result["flags"] = flags
	if not changes:
		return result
	new_code = changes.pop("item_code", None)
	if new_code and frappe.db.exists("Item", new_code):
		raise FeedError(f"item {new_code} exists already - {name} was not given that code")
	if changes:
		_ensure_lists({**fields, **changes} if {"brand", "item_group"} & set(changes) else current)
		doc = frappe.get_doc("Item", name)
		doc.update(changes)
		doc.save(ignore_permissions=True)
	if new_code:
		result["item"] = rename_doc("Item", name, new_code, ignore_permissions=True, show_alert=False)
		changes["item_code"] = new_code
	result["changes"] = sorted(changes)
	return result


def _take_price(result, price):
	rows = frappe.get_all("Item Price", filters={"item_code": result["item"], "price_list": price["price_list"]},
	                      fields=["price_list_rate as rate", "valid_from"])
	plan = plan_price(rows, price)
	if plan == "same":
		return
	if plan != "add":
		result["flags"].append(plan)
		return
	unit = frappe.db.get_value("Item", result["item"], "stock_uom")  # ERPNext refuses a price without a unit
	frappe.get_doc({"doctype": "Item Price", "item_code": result["item"], "price_list": price["price_list"], "uom": unit,
	                "price_list_rate": price["rate"], "valid_from": price["valid_from"]}).insert(ignore_permissions=True)
	result["changes"].append(f"price {price['price_list']} from {price['valid_from']}")


def is_used(item):
	"""True if any document line or submittable document points to the item (draft, submitted or cancelled)."""
	for link in get_link_fields("Item"):
		doctype = link["parent"]
		if link.get("issingle") or doctype in OWN_RECORDS or not frappe.db.table_exists(doctype):
			continue
		meta = frappe.get_meta(doctype)
		if meta.get("is_virtual"):
			continue
		filters = {link["fieldname"]: item}
		if meta.istable:
			filters["parenttype"] = ("not in", list(OWN_RECORDS))
		elif not meta.is_submittable:
			continue
		if frappe.db.exists(doctype, filters):
			return True
	return False
