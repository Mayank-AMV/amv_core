"""The quotation layout and the lists behind the approvals pages, on this site (only read)."""

import re
from html import unescape

import frappe
from frappe.tests import UnitTestCase

from amv_core.amv_ai_approvals.areas import all_areas
from amv_core.amv_selling.print_files import amv_print_font
from amv_core.amv_selling.quotation_print import CHOICE, CONTACTS, ERPNEXT_FORMAT, FORMAT, PREVIEW, QUOTATION
from amv_core.amv_selling.quotation_rows import amv_quotation_products, amv_quotation_totals
from amv_core.amv_selling.tests.samples import quotations_without_discount

SCRIPT = "public/js/ai_approvals/keep_plain.js"


class TestQuotationLayout(UnitTestCase):
	def test_offered_first(self):
		self.assertEqual(frappe.db.get_value("Print Format", FORMAT, ["doc_type", "standard", "disabled"]), (QUOTATION, "Yes", 0))
		chosen = frappe.db.get_value("Property Setter", CHOICE, "value")
		self.assertNotIn(chosen, (None, "", ERPNEXT_FORMAT))  # ours, or another one this site chose itself
		self.assertEqual(frappe.get_meta(QUOTATION).default_print_format, chosen)

	def test_tab_preview_stands_right_after_details(self):
		fields = frappe.get_meta(QUOTATION, cached=False).fields
		first = next(i for i, f in enumerate(fields) if f.fieldtype == "Tab Break")  # Details itself has no field
		self.assertEqual([f.fieldname for f in fields[first : first + 2]], [f["fieldname"] for f in PREVIEW])
		self.assertEqual(fields[first + 2].fieldtype, "Tab Break")  # the next tab keeps its own fields
		self.assertIn("lantav_preview_tab", frappe.desk.form.meta.get_meta(QUOTATION, cached=False).get("__js") or "")

	def test_contacts_on_the_company_record(self):
		for f in CONTACTS:
			self.assertTrue(frappe.get_meta("Company").has_field(f["fieldname"]), f["fieldname"])

	def test_codes_to_scan_can_be_drawn(self):
		from frappe.utils.jinja import get_jenv

		self.assertIn("get_qr_code", get_jenv().globals)
		self.assertTrue(frappe.render_template("{{ get_qr_code('https://example.com', scale=2) }}", {}).startswith("iVBOR"))

	def test_a_real_quotation_prints_in_it(self):
		name = frappe.db.get_value(QUOTATION, {"docstatus": ["<", 2]}, "name", order_by="creation desc")
		if not name:
			self.skipTest("no quotation on this site yet")
		doc = frappe.get_doc(QUOTATION, name)
		html = frappe.get_print(QUOTATION, name, print_format=FORMAT)
		text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))
		discount = "Disc " if any(row.discount_amount > 0 for row in doc.items) else ""  # its column stands only when a product has one
		self.assertIn(f"# Product Brand Rate Qty {discount}Price GST GST amt Amount", text)
		for product in amv_quotation_products(doc):  # parts stand under their short name, not the item's own
			for words in [product.name, *(line.text for line in product.lines)]:
				self.assertIn(words, unescape(html))  # an inch mark can be written in more than one way
		own = dict(frappe.get_all("Item", filters={"name": ("in", [row.item_code for row in doc.items])}, fields=["name", "lantav_id"], as_list=True))
		for row in doc.items:
			self.assertEqual(row.item_code in html, own.get(row.item_code) != row.item_code, row.item_code)  # our own number is not told
		self.assertNotIn("code to be confirmed", html)
		self.assertIn(frappe.utils.fmt_money(amv_quotation_totals(doc).grand, precision=2, format="#,##,###.##"), text)
		self.assertNotIn('src="/files/', html)  # public pictures stand in the page: the PDF maker may not reach the site's own address
		self.assertIn("font-family: \"LantavPrint\"", html)
		fonts = amv_print_font()
		self.assertIn(fonts, frappe.utils.scrub_urls(html))  # what Frappe does before a PDF leaves the font lines alone

	def test_the_two_papers_that_are_not_for_the_customer(self):
		from amv_core.amv_selling.papers import PAPERS, amv_brand_questions, remarks_of

		for layout, _words in PAPERS.values():
			self.assertEqual(frappe.db.get_value("Print Format", layout, ["doc_type", "standard", "disabled"]), (QUOTATION, "Yes", 0), layout)
		for name in frappe.get_all(QUOTATION, filters={"docstatus": ("<", 2)}, pluck="name", order_by="creation desc", limit_page_length=5):
			doc = frappe.get_doc(QUOTATION, name)
			own, brand = (frappe.get_print(QUOTATION, name, print_format=PAPERS[p][0]) for p in ("own", "brand"))
			self.assertIn("Our own copy, not for the customer", own)
			self.assertIn(frappe.utils.fmt_money(doc.grand_total, precision=2, format="#,##,###.##"), own)
			self.assertNotIn(frappe.utils.escape_html(doc.customer_name), re.sub(r"<(style|title).*?</\1>", "", brand, flags=re.S))  # the title is only the name of the browser tab, a PDF has none
			asked = [x for x in remarks_of(frappe.as_json([r.item_code for r in doc.items])).values() if x["ask"]]
			asked = asked or [p for p in amv_quotation_products(doc) if p.lines and p.no_picture]  # a product with parts is asked for its picture as a whole
			self.assertEqual(bool(amv_brand_questions(doc)), bool(asked))
			self.assertEqual("Please confirm" in brand, bool(asked))

	def test_picture_goes_into_the_page_small(self):
		import base64
		import io

		from PIL import Image

		from amv_core.amv_selling.print_files import amv_picture, shrink

		for mode, kind in (("RGBA", "png"), ("RGB", "jpeg")):
			big = io.BytesIO()
			Image.new(mode, (900, 600), "red").save(big, "PNG")
			small, found = shrink(big.getvalue(), 320)
			self.assertEqual((found, Image.open(io.BytesIO(small)).size), (kind, (320, 213)))
		for same in ("/private/files/a.png", "https://example.com/a.png", "/files/not there.png"):
			self.assertEqual(amv_picture(same), same)
		self.assertEqual(amv_picture(None), "")
		url = frappe.db.get_value("Item", {"image": ("like", "/files/%")}, "image")
		if url and frappe.db.exists("File", {"file_url": url, "is_private": 0}):
			head, data = amv_picture(url).split(",", 1)
			self.assertIn(head, ("data:image/png;base64", "data:image/jpeg;base64"))
			self.assertLessEqual(max(Image.open(io.BytesIO(base64.b64decode(data))).size), 320)


class TestQuotationPage(UnitTestCase):
	def test_place_of_the_page(self):
		names = [f.fieldname for f in frappe.get_meta(QUOTATION, cached=False).fields]
		at = names.index("lantav_page_section")
		self.assertEqual(names[at + 1], "lantav_page")
		self.assertLess(names.index("party_name"), at)
		self.assertLess(at, names.index("items"))
		self.assertLess(names.index("lantav_design"), at)
		script = frappe.desk.form.meta.get_meta(QUOTATION, cached=False).get("__js") or ""
		places = [script.find(words) for words in ("products_of(items)", "class ProductSteps", "print_sheet = (out", "S.load_remarks = ", "S.copy_buttons = ", "class QuotationPage", "amv_options_asked", "amv_versions_asked", "lantav_preview_tab")]
		self.assertEqual(places, sorted(places))  # each part stands before the one that uses it
		self.assertNotIn(-1, places)

	def test_the_finished_quotation_before_it_is_saved(self):
		from amv_core.amv_selling.live_quotation import sheet
		from amv_core.amv_selling.quotation_rows import codes_of, held_rows, read_info

		name = next(iter(quotations_without_discount(1)), None)
		if not name:
			self.skipTest("no quotation without a discount on this site yet")
		doc = frappe.copy_doc(frappe.get_doc(QUOTATION, name))
		doc.update({"name": "new-quotation-test", "valid_till": None, "docstatus": 0})  # a copy made in a test keeps the docstatus
		count = frappe.db.count(QUOTATION)
		plain = sheet(frappe.as_json(doc.as_dict()))
		self.assertNotIn("why", plain, plain.get("why"))
		self.assertNotIn("Price before discount", plain["html"])
		self.assertNotIn("new-quotation-test", plain["html"])
		doc.update({"apply_discount_on": "Net Total", "additional_discount_percentage": 5})
		less = sheet(frappe.as_json(doc.as_dict()))
		self.assertNotIn("why", less, less.get("why"))
		self.assertIn("Discount 5%", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", less["html"])))
		held = {row.item_code for row in held_rows(doc.items, read_info(codes_of(doc)))}  # their price is not final, so the customer's total leaves them out
		total = sum(row.qty * row.rate for row in doc.items if row.item_code not in held)
		self.assertIn(frappe.utils.fmt_money(round(total * 0.95, 2), precision=2, format="#,##,###.##"), less["html"])
		doc.items[0].update({"discount_percentage": 10, "price_list_rate": 1000, "discount_amount": 100, "rate": 900})
		self.assertIn("Keep only one", sheet(frappe.as_json(doc.as_dict())).get("why") or "")
		self.assertEqual(frappe.db.count(QUOTATION), count)  # nothing was saved

	def test_the_other_two_copies_before_saving(self):
		from amv_core.amv_selling.live_quotation import sheet

		name = frappe.db.get_value(QUOTATION, {"docstatus": 0}, "name", order_by="creation desc")
		if not name:
			self.skipTest("no draft quotation on this site yet")
		doc = frappe.as_json(frappe.get_doc(QUOTATION, name).as_dict())
		self.assertIn("Our own copy, not for the customer", sheet(doc, "own").get("html") or "")
		self.assertRegex(sheet(doc, "brand").get("html") or "", "Please confirm|Nothing is to be confirmed")
		self.assertRaises(frappe.ValidationError, sheet, doc, "other")

	def test_only_a_draft_quotation(self):
		from amv_core.amv_selling.live_quotation import sheet

		for doc in ({"doctype": "Customer"}, {"doctype": QUOTATION, "docstatus": 1}):
			self.assertRaises(frappe.PermissionError, sheet, frappe.as_json(doc))


class TestApprovalLists(UnitTestCase):
	def test_every_list_on_an_area_page_has_the_script(self):
		scripts = frappe.get_hooks("doctype_list_js")
		for area in all_areas():
			for w in area.waiting:
				self.assertIn(SCRIPT, scripts.get(w.doctype, []), w.doctype)
				self.assertIn("amv_keep_plain", frappe.get_meta(w.doctype, cached=False).as_dict() and frappe.desk.form.meta.get_meta(w.doctype, cached=False).get("__list_js") or "", w.doctype)


class TestChooseProductLists(UnitTestCase):
	def test_a_product_fills_the_fields_it_belongs_to(self):
		from amv_core.amv_selling.choose import find, lists

		products = lists()["lists"]["product"]
		if not products:
			self.skipTest("no approved product on this site yet")
		out = lists(product=products[0], last="product")
		self.assertEqual(out["at"]["product"], products[0])
		if out["rows"]:
			row = out["rows"][0]
			self.assertEqual({k: row[k] for k in out["at"]}, out["at"])
			if row["code"]:
				self.assertIn(row["id"], [r["id"] for r in find(row["code"])])
