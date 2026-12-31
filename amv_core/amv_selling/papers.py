"""Three papers from one quotation: the customer's (print_format/lantav_quotation), the open questions for the brand (lantav_to_be_confirmed) and our own
complete copy (lantav_our_copy). Remarks are only for us; nothing here is sent to anyone, a paper is only downloaded.

with_remarks and to_ask work without a database; the functions below them are named in hooks.py for the print layouts or called by the quotation page."""

import frappe
from frappe.utils import today

from amv_core.amv_products.missing import papers_came
from amv_core.amv_products.questions import SEND_PICTURE, is_not_final, questions, remarks
from amv_core.amv_selling.quotation_print import FORMAT, QUOTATION
from amv_core.amv_selling.quotation_rows import arrange_rows, codes_of, dressed, read_info

PAPERS = {"customer": (FORMAT, ""), "brand": ("Lantav To Be Confirmed", " to be confirmed"), "own": ("Lantav Our Copy", " our copy, not for the customer")}
SOURCES = ("list_words", "list_name", "catalogue_words", "catalogue_name", "brief_words", "brief_name")
MORE = ("item_code", "lantav_variant", "basic_rate", "mrp_rate", "image", *SOURCES)


def _lines(product):
	return [product["single"]] if product["single"] else product["lines"]


def _facts(line, info):
	"""The product of a line that is exactly one; {} for a section of several and for an item that did not come from the PIM."""
	one = info.get(line["items"][0], {}) if len(line["items"]) == 1 else {}
	return one if one.get("lantav_id") else {}


def _of_the_whole(product, asked):
	"""What is asked once for a product with parts: a part needs no picture of its own, the product does."""
	return [SEND_PICTURE] if product["lines"] and product["no_picture"] and not any(SEND_PICTURE in x for x in asked) else []


def with_remarks(products, info):
	"""Our own copy: on each line its remarks, its HSN and, where the brand's code is missing, our own number."""
	for p in products:
		for x in _lines(p):
			one = _facts(x, info)
			hsn = one.get("gst_hsn_code") or "to be confirmed"
			x.update({"remarks": remarks(one) if one else [], "hsn": f"HSN {hsn}{' (estimated)' if one.get('lantav_hsn_status') == 'Estimated' else ''}" if one else ""})
			if one and not x["code"]:
				x["code"] = f"No code, our number {one['lantav_id']}"
		p["remarks"] = _of_the_whole(p, [x["remarks"] for x in _lines(p)])
		p["not_final"] = any(is_not_final(info.get(i, {})) for x in _lines(p) for i in x["items"])
	return products


def _papers(facts, name):
	"""{names: [...], words: [...]} of one kind of paper over all parts of a product, each said once."""
	pick = lambda key: list(dict.fromkeys(f[key] for f in facts if f.get(key)))
	return {"names": pick(f"{name}_name"), "words": pick(f"{name}_words")}


def to_ask(products, info):
	"""Only the products with something open, each once and with all its parts: what the brand wrote about them and what we ask."""
	out, seen = [], set()
	for p in products:
		key = tuple(i for x in _lines(p) for i in x["items"])
		facts = [_facts(x, info) for x in _lines(p)]
		asked = [questions(one) if one else [] for one in facts]
		whole = _of_the_whole(p, asked)
		if key in seen or not (any(asked) or whole):
			continue
		seen.add(key)
		came = any(papers_came(one) for one in facts)  # the feed tells of all parts together, so a part it says nothing about stands in no paper
		for x, one, ask in zip(_lines(p), facts, asked):
			x.update({"questions": ask, "cpl": one.get("basic_rate"), "mrp": one.get("mrp_rate"), "listed": one.get("list_words") or "", "in_list": bool(one.get("list_name")),
			          "known": bool(one), "came": came, "code": x["code"] or ("No code" if one else "")})
		out.append({**p, "no": len(out) + 1, "asked": whole, "came": came, **{name: _papers(facts, name) for name in ("list", "catalogue", "brief")}})
	return out


# ---------- for the print layouts ----------

def amv_own_products(doc):
	info = read_info(codes_of(doc), MORE)
	return dressed(with_remarks(arrange_rows(doc.items, info, ours=True), info), info)


def amv_brand_questions(doc):
	"""[{brand, products}], one page for each brand."""
	from amv_core.amv_products.rules import current_price
	from amv_core.amv_products.store import price_rows

	info = read_info(codes_of(doc), MORE)
	prices = price_rows(list(info))
	for code, one in info.items():
		for field, kind in (("basic_rate", "basic"), ("mrp_rate", "mrp")):
			one[field] = current_price(prices.get((code, kind), []), today()) or one.get(field)
	products, brands = to_ask(arrange_rows(doc.items, info, ours=True), info), {}
	for p in products:
		brands.setdefault(p["brand"] or "", []).append(p)
	return [frappe._dict(brand=b, products=dressed([{**p, "no": n} for n, p in enumerate(found, 1)], info)) for b, found in brands.items()]


# ---------- for the quotation page ----------

@frappe.whitelist()
def remarks_of(codes):
	"""{item code: {remarks, ask, not_final}} for our own screen; only the items with something open."""
	frappe.has_permission(QUOTATION, "read", throw=True)
	codes = frappe.parse_json(codes)
	if not isinstance(codes, list) or len(codes) > 500 or not all(isinstance(c, str) for c in codes):
		frappe.throw("A list of item codes is needed")
	found = {c: one for c, one in read_info(codes, MORE).items() if one.get("lantav_id")}
	return {c: {"remarks": said, "ask": bool(questions(one)), "not_final": is_not_final(one)} for c, one in found.items() if (said := remarks(one))}


@frappe.whitelist()
def download(name, paper):
	"""One of the PAPERS as a PDF, each with a file name of its own, so ours is not sent to a customer by mistake."""
	if paper not in PAPERS:
		frappe.throw("This paper is not known")
	doc = frappe.get_doc(QUOTATION, name)
	doc.check_permission("print")
	layout, words = PAPERS[paper]
	frappe.local.response.filename = f"{doc.name}{words}.pdf"
	frappe.local.response.filecontent = frappe.get_print(QUOTATION, doc.name, layout, doc=doc, as_pdf=True, no_letterhead=0)
	frappe.local.response.type = "download"
