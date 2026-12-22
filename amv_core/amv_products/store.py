"""AMV Products - the waiting place (record type AMV Product, one per sellable line) and the step from there into ERPNext.

An AMV Product may lack its HSN and price. The ERPNext Item is made by put_into_erpnext, which only the owner's approval calls.
Once the item exists, the HSN and prices on the AMV Product are what was last proposed; ERPNext's own records are what counts.
"""

import frappe
from frappe.utils.nestedset import get_root_of

from amv_core.amv_products.rules import (
	APPROVAL_APPROVED,
	APPROVAL_WAITING,
	COMBINATION,
	IDENTITY,
	PIECES_WAITING,
	LABELS,
	PLACE,
	PRICE_LISTS,
	FeedError,
	plan_price,
	proposed_price,
	waiting_change,
)

PRODUCT = "AMV Product"


def get(name):
	if not isinstance(name, str) or not frappe.db.exists(PRODUCT, name):
		raise FeedError(f"{name} is not in AMV Products")
	return frappe.get_doc(PRODUCT, name)


def price_rows(items):
	"""{(item, kind): [{rate, valid_from}]} - ERPNext's own selling prices."""
	kinds = {price_list: kind for kind, price_list in PRICE_LISTS.items()}
	rows = {}
	if items:
		for r in frappe.get_all("Item Price", filters={"item_code": ("in", items), "price_list": ("in", list(kinds))},
		                        fields=["item_code", "price_list", "price_list_rate as rate", "valid_from"], limit_page_length=0):
			rows.setdefault((r.item_code, kinds[r.price_list]), []).append(r)
	return rows


def rows_of(product, kind, prices):
	"""The dated prices of one kind: ERPNext's once the item exists, before that the one that waits on the product."""
	if product.get("item"):
		return prices.get((product.item, kind), [])
	waiting = proposed_price(product, kind)
	return [{"rate": waiting["rate"], "valid_from": waiting["valid_from"]}] if waiting else []


def settle(doc):
	"""Save the product: work out what waits for the owner, and carry the plain labels to its item."""
	change = ""
	if doc.item and doc.lantav_approval == APPROVAL_APPROVED:
		prices = price_rows([doc.item])
		change = waiting_change(doc, frappe.db.get_value("Item", doc.item, "gst_hsn_code"),
		                        {kind: prices.get((doc.item, kind), []) for kind in PRICE_LISTS})
	doc.change_waiting = change
	doc.to_decide = 1 if change or doc.lantav_approval == APPROVAL_WAITING else 0
	doc.save(ignore_permissions=True)
	if doc.item:
		change_item(doc.item, _labels(doc))


def _labels(doc):
	labels = {k: doc.get(k) for k in (*LABELS, *PLACE, "lantav_source_note", "lantav_approval", "image")}
	if doc.gst_hsn_code == frappe.db.get_value("Item", doc.item, "gst_hsn_code"):
		labels["lantav_hsn_status"] = doc.lantav_hsn_status
	return labels


def set_picture(doc, picture):
	"""The line's main picture from the PIM (owner 22 Dec 2026 "Add pictures first"): kept as a public file of the product;
	the same picture again changes nothing (False). An older picture's file stays. The item, once it exists, follows (settle)."""
	if not picture or doc.get("lantav_picture_hash") == picture["check"]:
		return False
	f = frappe.get_doc({"doctype": "File", "file_name": picture["name"], "content": picture["content"], "is_private": 0,
	                    "attached_to_doctype": PRODUCT, "attached_to_name": doc.name, "attached_to_field": "image"})
	f.insert(ignore_permissions=True)
	doc.image, doc.lantav_picture_hash = f.file_url, picture["check"]
	return True


def change_item(name, values):
	item = frappe.get_doc("Item", name)
	different = {k: v for k, v in values.items() if (item.get(k) or "") != (v or "")}
	if different:
		item.update(different)
		item.save(ignore_permissions=True)


def ensure_lists(fields):
	"""fields: a dict or a record - a Frappe record has .get but not [ ]."""
	if not frappe.db.exists("Brand", fields.get("brand")):
		frappe.get_doc({"doctype": "Brand", "brand": fields.get("brand")}).insert(ignore_permissions=True)
	if not frappe.db.exists("Item Group", fields.get("item_group")):
		top = get_root_of("Item Group")
		if not top:
			raise FeedError("ERPNext has no top item group")
		frappe.get_doc({"doctype": "Item Group", "item_group_name": fields.get("item_group"), "parent_item_group": top,
		                "is_group": 0}).insert(ignore_permissions=True)


def add_item_price(item, price):
	unit = frappe.db.get_value("Item", item, "stock_uom")  # ERPNext refuses a price without a unit
	frappe.get_doc({"doctype": "Item Price", "item_code": item, "price_list": price["price_list"], "uom": unit,
	                "price_list_rate": price["rate"], "valid_from": price["valid_from"]}).insert(ignore_permissions=True)


def piece_items(doc):
	"""A combination's pieces in ERPNext: {items: [{item, qty}], waiting: [pieces not yet an approved, switched-on item]}."""
	items, waiting = [], []
	for p in doc.get("pieces") or []:
		row = frappe.db.get_value(PRODUCT, p.piece_id, ["item", "lantav_approval"], as_dict=True)
		on = row and row.item and row.lantav_approval == APPROVAL_APPROVED and not frappe.db.get_value("Item", row.item, "disabled")
		if on:
			items.append({"item": row.item, "qty": p.qty})
		else:
			waiting.append(p.piece_id)
	return {"items": items, "waiting": waiting}


def put_into_erpnext(doc):
	"""The owner approved: make the item (or bring the waiting HSN and prices to it) and switch it on."""
	if not doc.gst_hsn_code:
		raise FeedError("HSN missing")
	if (frappe.db.get_single_value("Stock Settings", "item_naming_by") or "Item Code") != "Item Code":
		raise FeedError("Stock Settings: items must be named by Item Code")
	combination = doc.lantav_kind == COMBINATION
	if combination:
		pieces = piece_items(doc)
		if pieces["waiting"]:
			raise FeedError(f"{PIECES_WAITING}: " + ", ".join(pieces["waiting"]))
	doc.lantav_approval = APPROVAL_APPROVED
	values = {"gst_hsn_code": doc.gst_hsn_code, "lantav_hsn_status": doc.lantav_hsn_status, "disabled": 0,
	          "lantav_approval": APPROVAL_APPROVED}
	if doc.item:
		change_item(doc.item, values)
	else:
		if frappe.db.exists("Item", doc.item_code):
			raise FeedError(f"item {doc.item_code} exists already in ERPNext - look at it by hand")
		ensure_lists(doc)
		# a combination is sold as one but kept in stock as its pieces: its item holds no stock (ERPNext's Product Bundle rule)
		item = frappe.get_doc({"doctype": "Item", "is_stock_item": 0 if combination else 1, "lantav_id": doc.lantav_id,
		                       "stock_uom": doc.stock_uom, "image": doc.image,
		                       **{k: doc.get(k) for k in (*IDENTITY, *LABELS, *PLACE, "lantav_source_note")}, **values})
		doc.item = item.insert(ignore_permissions=True).name
	if combination and not frappe.db.exists("Product Bundle", {"new_item_code": doc.item}):
		frappe.get_doc({"doctype": "Product Bundle", "new_item_code": doc.item, "description": doc.item_name,
		                "items": [{"item_code": p["item"], "qty": p["qty"]} for p in pieces["items"]]}).insert(ignore_permissions=True)
	prices = price_rows([doc.item])
	for kind in PRICE_LISTS:
		price = proposed_price(doc, kind)
		if price and plan_price(prices.get((doc.item, kind), []), price) == "add":
			add_item_price(doc.item, price)
	settle(doc)
