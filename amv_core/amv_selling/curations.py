"""Curation sheets as options (public/js/selling/curations.js). A curation is a PDF made outside ERPNext, one per option. Its product list is
a small file attached inside the PDF; the list says which products and how many, prices always come from ERPNext:

{"lantav_curation": 1, "name": "Light oak bedroom",
 "products": [{"room": "Master bedroom", "qty": 1, "modular": 0, "sections": [{"ids": ["<main>", "<part>"], "qty": 1}]}]}

ids are the numbers in AMV Products; sections as in choose.py. The customer gets one PDF: cover, the sheets of every option, the estimate."""

import io
import json
from collections import Counter
from pathlib import Path

import frappe
from frappe.utils import cint, flt

from amv_core.amv_selling.choose import put_together
from amv_core.amv_selling.estimate import amv_estimate_options
from amv_core.amv_selling.options import add
from amv_core.amv_selling.parts_rules import NotPossible
from amv_core.amv_selling.quotation_print import QUOTATION
from amv_core.amv_selling.versions import copy_of

LIST = "lantav-products.json"
ESTIMATE = "Lantav Estimate"
TITLE = "Curation sheets"


# ---------- reading a sheet ----------

def read_list(content):
	"""The product list inside a curation PDF, with nothing in it but what we use."""
	from pypdf import PdfReader

	try:
		found = PdfReader(io.BytesIO(content)).attachments.get(LIST)
	except Exception as e:
		raise NotPossible("this is not a PDF that can be read") from e
	if not found:
		raise NotPossible("there is no product list in it. Use the curation PDF as it was made, not a scan or a print of it")
	try:
		data = json.loads(found[0])
		if data["lantav_curation"] != 1:
			raise ValueError
		products = [{
			"sections": [{"ids": [str(i) for i in s["ids"]], "qty": flt(s.get("qty")) or 1} for s in p["sections"]],
			"qty": cint(p.get("qty")) or 1, "modular": cint(p.get("modular")),
		} for p in data["products"]]
		name = str(data["name"]).strip()[:140]
	except (KeyError, TypeError, ValueError, AttributeError) as e:
		raise NotPossible("its product list cannot be read") from e
	if not name or not products:
		raise NotPossible("its product list is empty")
	return {"name": name, "products": products}


def _sheet(file):
	"""An uploaded curation: its file, its name and the rows for the quotation."""
	doc = frappe.get_doc("File", file)
	doc.check_permission("read")
	content = Path(doc.get_full_path()).read_bytes()
	try:
		data = read_list(content)
		rows = [r for p in data["products"] for r in put_together(p["sections"], p["qty"], p["modular"])["rows"]]
	except NotPossible as e:
		frappe.throw(f"{doc.file_name}: {e}.", title=TITLE)
	return frappe._dict(file=doc, content=content, name=data["name"], rows=rows, products=len(data["products"]))


def _new_sheet(file):
	"""A sheet just uploaded, which no quotation has yet."""
	sheet = _sheet(file)
	if sheet.file.attached_to_name:
		frappe.throw(f"{sheet.file.file_name} belongs to {sheet.file.attached_to_name} already. Upload it again.", title=TITLE)
	return sheet


def _keep(name, sheet):
	"""The sheet belongs to this quotation from now on."""
	sheet.file.update({"attached_to_doctype": QUOTATION, "attached_to_name": name})
	sheet.file.save(ignore_permissions=True)  # the right to write the quotation was checked
	frappe.db.set_value(QUOTATION, name, {"lantav_curation": sheet.name, "lantav_curation_file": sheet.file.name}, update_modified=False)


# ---------- for the page ----------

@frappe.whitelist(methods=["POST"])
def read(files):
	"""What is in the uploaded sheets. Nothing is made; one sheet that is not right refuses all."""
	frappe.has_permission(QUOTATION, "create", throw=True)
	return [{"file": s.file.name, "name": s.name, "products": s.products, "rows": s.rows} for s in map(_new_sheet, frappe.parse_json(files))]


@frappe.whitelist(methods=["POST"])
def make(name, files, first=None):
	"""One further option for each sheet in files, for the customer of this quotation. first = the sheet whose products are in this one already."""
	doc = frappe.get_doc(QUOTATION, name)
	doc.check_permission("write")
	first = first and _new_sheet(first)
	sheets = [_new_sheet(f) for f in frappe.parse_json(files)]
	if first:
		_keep(name, first)
	if not sheets:
		return []
	mark = add(name, copy=0)["mark"]  # refuses when an option is chosen already
	out = []
	for sheet in sheets:
		new = copy_of(doc)  # customer, addresses, price list and GST as on this one
		new.update({"lantav_options": mark, "lantav_design": "", "additional_discount_percentage": 0, "discount_amount": 0, "items": []})
		for row in sheet.rows:
			new.append("items", dict(row))
		new.insert()
		_keep(new.name, sheet)
		out.append(new.name)
	return out


# ---------- one PDF for the customer ----------

def join(paper, sheets):
	"""paper = cover on page 1, then the estimate. The sheets go in between; the product lists inside them stay out."""
	from pypdf import PdfReader, PdfWriter

	paper, writer = PdfReader(io.BytesIO(paper)), PdfWriter()
	pages = [paper.pages[0], *(p for s in sheets for p in PdfReader(io.BytesIO(s)).pages), *paper.pages[1:]]
	for page in pages:
		writer.add_page(page)
	out = io.BytesIO()
	writer.write(out)
	return out.getvalue()


def _count(rows):
	found = Counter()
	for r in rows:
		found[r.get("item_code")] += flt(r.get("qty"))
	return found


def sheets_of(doc):
	"""The curation PDFs of all options, in their order. A sheet that no longer shows what is on its option is refused."""
	out = []
	for option in amv_estimate_options(doc):
		quotation = frappe.get_doc(QUOTATION, option.name)
		file = quotation.get("lantav_curation_file")
		if not file or not frappe.db.exists("File", {"name": file, "attached_to_doctype": QUOTATION, "attached_to_name": option.name}):
			continue
		sheet = _sheet(file)
		if _count(sheet.rows) != _count(quotation.items):
			frappe.throw(f"Option {option.number or 1} was changed after its curation sheet was made, so the sheet shows other products than the estimate. "
			             "Change the sheet and add it as a new option, or give the estimate alone.", title=TITLE)
		out.append(sheet.content)
	return out


@frappe.whitelist()
def pack(name):
	doc = frappe.get_doc(QUOTATION, name)
	doc.check_permission("read")
	sheets = sheets_of(doc)
	if not sheets:
		frappe.throw("No option has a curation sheet.", title=TITLE)
	doc.flags.amv_cover = True  # lantav_estimate.html puts the cover in front
	paper = frappe.get_print(QUOTATION, name, ESTIMATE, doc=doc, as_pdf=True, no_letterhead=0)
	frappe.local.response.filename = f"{name}-curations-and-estimate.pdf"
	frappe.local.response.filecontent = join(paper, sheets)
	frappe.local.response.type = "pdf"
