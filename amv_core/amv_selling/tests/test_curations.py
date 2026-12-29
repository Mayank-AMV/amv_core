"""Two curation sheets become two options and one PDF, played through on this site and taken back at the end: nothing stays."""

import io
import json
from pathlib import Path
from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase
from pypdf import PdfReader, PdfWriter

from amv_core.amv_selling.choose import _startable, options as steps_of
from amv_core.amv_selling.curations import LIST, make, pack, read
from amv_core.amv_selling.options import about
from amv_core.amv_selling.quotation_print import QUOTATION
from amv_core.amv_selling.versions import copy_of

get_print = frappe.get_print
POINT = "amv_test_curations"


def plain_product():
	"""The number of a product that stands on a quotation by itself."""
	for entry in _startable([]):
		if not entry["modular"]:
			recs = steps_of(entry["id"])["recs"]
			if entry["id"] in recs and not any(s["required"] for s in recs[entry["id"]]["steps"]):
				return entry["id"]


class TestCurations(UnitTestCase):
	def setUp(self):
		name = frappe.db.get_value(QUOTATION, {"docstatus": ["<", 2], "discount_amount": 0}, "name", order_by="creation desc")
		self.product = plain_product()
		if not name or not self.product:
			self.skipTest("no quotation or no product on this site yet")
		self.count = (frappe.db.count(QUOTATION), frappe.db.count("File"))
		frappe.db.savepoint(POINT)
		self.addCleanup(self.take_back)
		self.first = copy_of(frappe.get_doc(QUOTATION, name)).insert().name

	def take_back(self):
		frappe.db.rollback(save_point=POINT)
		self.assertEqual((frappe.db.count(QUOTATION), frappe.db.count("File")), self.count)

	def pdf(self, width, pages=1, attached=None):
		pdf = PdfWriter()
		for _ in range(pages):
			pdf.add_blank_page(width, 700)
		if attached:
			pdf.add_attachment(LIST, attached)
		out = io.BytesIO()
		pdf.write(out)
		return out.getvalue()

	def sheet(self, name, qty=1, with_list=True):
		attached = None
		if with_list:
			products = [{"room": "Bedroom", "qty": qty, "modular": 0, "sections": [{"ids": [self.product], "qty": 1}]}]
			attached = json.dumps({"lantav_curation": 1, "name": name, "products": products}).encode()
		file = frappe.get_doc({"doctype": "File", "file_name": f"{frappe.generate_hash(length=10)}.pdf", "content": self.pdf(300, attached=attached), "is_private": 1}).insert()
		self.addCleanup(Path(file.get_full_path()).unlink, missing_ok=True)  # taking back the records leaves the file on the disk
		return file.name

	def paper(self, *args, as_pdf, **more):
		"""The real page, but two empty ones as its PDF: in a test run the PDF maker cannot reach the site for its styles."""
		self.html = get_print(*args, **more)
		return self.pdf(500, 2)

	def test_two_sheets_two_options_one_pdf(self):
		files = [self.sheet("Light test room"), self.sheet("Dark test room", qty=2)]
		self.assertEqual([x["name"] for x in read(json.dumps(files))], ["Light test room", "Dark test room"])
		light, dark = make(self.first, json.dumps(files))
		self.assertEqual([(x["name"], x["curation"]) for x in about(self.first)["options"]], [(self.first, ""), (light, "Light test room"), (dark, "Dark test room")])
		one, two = (frappe.get_doc(QUOTATION, n) for n in (light, dark))
		self.assertEqual([r.qty for r in two.items], [2])
		self.assertAlmostEqual(two.net_total, 2 * one.net_total, 2)
		self.assertEqual(len(one.taxes), len(frappe.get_doc(QUOTATION, self.first).taxes))
		self.assertRaises(frappe.ValidationError, make, self.first, json.dumps(files))  # they belong to their options now

		with patch.object(frappe, "get_print", self.paper):
			pack(self.first)
		for words in ("Your curations", "Option 2, Light test room", "Option 3, Dark test room"):
			self.assertIn(words, self.html)
		pdf = PdfReader(io.BytesIO(frappe.local.response.filecontent))
		self.assertEqual([round(p.mediabox.width) for p in pdf.pages], [500, 300, 300, 500])  # cover, two sheets, estimate
		self.assertFalse(dict(pdf.attachments))  # our numbers do not go out

		two.items[0].qty = 3
		two.save()
		self.assertRaises(frappe.ValidationError, pack, self.first)

	def test_a_pdf_without_a_list_is_refused(self):
		with self.assertRaisesRegex(frappe.ValidationError, "no product list"):
			read(json.dumps([self.sheet("Scan", with_list=False)]))
