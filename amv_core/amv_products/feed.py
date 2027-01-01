"""AMV Products - the doors for products. They only fill AMV Products; none makes, enables or prices an ERPNext item.

From the PIM, by n8n (role "PIM Feed"), once per sellable line:
    POST /api/method/amv_core.amv_products.feed.start_run      {"expected": 8}            -> the run's name
    POST /api/method/amv_core.amv_products.feed.receive_item   {"item": {...}, "run": "..."}
    POST /api/method/amv_core.amv_products.feed.finish_run     {"run": "..."}
Unit, HSN, prices and supply status, sent from the PC (role "Price Feed"), up to 100 lines in one call:
    POST /api/method/amv_core.amv_products.feed.receive_facts  {"lines": [{...}, ...]}
What fits together and the words for the full name on a quotation, from the same feed files (role "Price Feed"), up to 100 lines:
    POST /api/method/amv_core.amv_products.feed.receive_fits   {"lines": [{...}, ...]}

Where a product stands in the brand's own papers, for our questions to it (role "Price Feed"), up to 100 lines:
    POST /api/method/amv_core.amv_products.feed.receive_sources {"lines": [{...}, ...]}

What the PIM door changes in ERPNext: the item's type (item group) and labels, and a corrected name, code or brand while it is on no document yet.
The roles themselves have no right on any record: every change goes through the rules in rules.py. An error leaves nothing of its line.
"""

import json

import frappe
from frappe import _
from frappe.model.rename_doc import get_link_fields, rename_doc
from frappe.utils import cint, strip_html

from amv_core.amv_products import notes, store
from amv_core.amv_products.rules import (
	APPROVAL_WAITING,
	IDENTITY,
	FeedError,
	clean_facts,
	clean_fits,
	clean_picture,
	clean_product,
	clean_sources,
	plan_facts,
	plan_price,
	plan_product,
)
from amv_core.amv_products.store import PRODUCT

ROLE = "PIM Feed"
PRICE_ROLE = "Price Feed"
LINES_AT_ONCE = 100
# records that belong to the item itself; everything else that points to it counts as "the item is on a document"
OWN_RECORDS = {"Item", "Item Price", "Bin", PRODUCT, notes.LOG}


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
		# nothing of the line stays; only the refusal is kept, so the owner sees it on the page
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
def receive_facts(lines):
	"""Each line stands alone: a refused one is noted and named in the answer, the others are taken."""
	frappe.only_for((PRICE_ROLE, "System Manager"))
	return [_one_line(line, take_facts) for line in _lines(lines)]


@frappe.whitelist(methods=["POST"])
def receive_fits(lines):
	"""Labels only, no price and no approval: they count at once."""
	frappe.only_for((PRICE_ROLE, "System Manager"))
	return [_one_line(line, take_fits) for line in _lines(lines)]


@frappe.whitelist(methods=["POST"])
def receive_sources(lines):
	"""Words only, no price and no approval: they count at once."""
	frappe.only_for((PRICE_ROLE, "System Manager"))
	return [_one_line(line, take_sources) for line in _lines(lines)]


def _lines(lines):
	if isinstance(lines, str):
		try:
			lines = json.loads(lines)
		except ValueError:
			lines = None
	if not isinstance(lines, list) or not 0 < len(lines) <= LINES_AT_ONCE:
		frappe.throw(_("Send a list of 1 to {0} lines").format(LINES_AT_ONCE), title=_("Price feed"))
	return lines


def _one_line(line, take_it):
	lantav_id = str(line.get("lantav_id") or "")[:140] if isinstance(line, dict) else ""
	frappe.db.savepoint("amv_facts")
	try:
		result = take_it(line)
	except (FeedError, frappe.ValidationError) as e:
		frappe.db.rollback(save_point="amv_facts")
		frappe.clear_messages()
		reason = strip_html(str(e)) or type(e).__name__
		notes.note(notes.REFUSED, notes.FACTS_MARK + reason, lantav_id=lantav_id)
		return {"lantav_id": lantav_id, "result": "refused", "why": reason}
	for flag in result["flags"]:
		notes.note(notes.FLAG, flag, result["item"], lantav_id)
	notes.close_refusals(result["lantav_id"], facts=True)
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


def _result(doc, result, changes=(), flags=()):
	return {"lantav_id": doc.lantav_id, "item": doc.item, "result": result, "changes": sorted(changes), "flags": list(flags),
	        "waiting": doc.change_waiting or ""}


def take(payload):
	"""One line from the PIM into AMV Products."""
	fields = clean_product(payload)
	picture = clean_picture(payload)  # owner 22 Dec 2026 "Add pictures first": the line's main picture, or None
	if frappe.db.get_value("Item Group", fields["item_group"], "is_group"):
		raise FeedError(f"item group {fields['item_group']} holds other groups, not items")
	if not frappe.db.exists(PRODUCT, fields["lantav_id"]):
		_code_is_free(fields["item_code"], fields["lantav_id"])
		doc = frappe.get_doc({"doctype": PRODUCT, **fields, "lantav_approval": APPROVAL_WAITING, "to_decide": 1})
		doc.insert(ignore_permissions=True)
		if store.set_picture(doc, picture):
			doc.save(ignore_permissions=True)
		return _result(doc, "made")
	doc = store.get(fields["lantav_id"])
	changes, flags = plan_product(doc, fields, lambda: bool(doc.item) and is_used(doc.item))
	new_picture = bool(picture) and doc.get("lantav_picture_hash") != picture["check"]
	if not changes and not new_picture:
		return _result(doc, "unchanged", flags=flags)
	if "item_code" in changes:
		_code_is_free(changes["item_code"], doc.name, doc.item)
	if doc.item and set(changes) & set(IDENTITY):
		_correct_item(doc.item, changes)
		doc.reload()  # a rename also changed the link on the product
	doc.update(changes)
	if new_picture and store.set_picture(doc, picture):
		changes["image"] = doc.image
	store.settle(doc)
	return _result(doc, "changed", changes, flags)


def _code_is_free(code, lantav_id, own_item=None):
	other = frappe.db.get_value(PRODUCT, {"item_code": code, "name": ("!=", lantav_id)})
	if other:
		raise FeedError(f"code {code} stands on {other} already")
	if code != own_item and frappe.db.exists("Item", code):
		raise FeedError(f"item {code} exists already in ERPNext - look at it by hand")


def _correct_item(name, changes):
	"""What plan_product allowed: name, code and brand only for an item on no document, the type always."""
	item = frappe.get_doc("Item", name)
	values = {k: changes[k] for k in IDENTITY if k in changes and k != "item_code"}
	if values:
		store.ensure_lists({"brand": item.brand, "item_group": item.item_group, **values})
		store.change_item(name, values)
	if "item_code" in changes:
		rename_doc("Item", name, changes["item_code"], ignore_permissions=True, show_alert=False)


def take_facts(payload):
	"""Unit, HSN, prices and supply status of one product. They wait on it; an existing item keeps its HSN and prices until approved."""
	fields, prices = clean_facts(payload)
	if fields["gst_hsn_code"] and not frappe.db.exists("GST HSN Code", fields["gst_hsn_code"]):
		raise FeedError(f"HSN {fields['gst_hsn_code']} is not in ERPNext's list")
	if not frappe.db.exists("UOM", fields["stock_uom"]):
		raise FeedError(f"unit {fields['stock_uom']} is not in ERPNext")
	doc = store.get(fields["lantav_id"])
	changes, flags = plan_facts(doc, fields)
	standing = store.price_rows([doc.item] if doc.item else [])
	for price in prices:
		plan = plan_price(store.rows_of(doc, price["kind"], standing), price)
		if plan not in ("add", "same"):
			flags.append(plan)
		elif plan == "add" or doc.item:  # "same" as ERPNext's: an older proposal that still waits is taken back
			now = store.proposed_price(doc, price["kind"])
			if not now or (now["rate"], now["valid_from"]) != (price["rate"], price["valid_from"]):
				changes.update({f"{price['kind']}_rate": price["rate"], f"{price['kind']}_from": price["valid_from"]})
	if not changes:
		return _result(doc, "unchanged", flags=flags)
	doc.update(changes)
	store.settle(doc)
	return _result(doc, "changed", changes, flags)


def take_fits(payload):
	return _take_words(*clean_fits(payload))


def take_sources(payload):
	return _take_words(*clean_sources(payload))


def _take_words(name, fields):
	doc = store.get(name)
	changes = {k: v for k, v in fields.items() if (doc.get(k) or "") != v}
	if changes:
		frappe.db.set_value(PRODUCT, name, changes)
	return _result(doc, "changed" if changes else "unchanged", changes)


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
