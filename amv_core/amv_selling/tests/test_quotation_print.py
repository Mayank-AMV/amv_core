"""The quotation layout and the lists behind the approvals pages, on this site (only read)."""

import re

import frappe
from frappe.tests import UnitTestCase

from amv_core.amv_ai_approvals.areas import all_areas
from amv_core.amv_selling.quotation_print import CHOICE, CONTACTS, ERPNEXT_FORMAT, FORMAT, PREVIEW, QUOTATION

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
		self.assertIn("# Product Brand Rate Qty Price GST GST amt Amount", text)
		for row in doc.items:
			self.assertIn(frappe.utils.escape_html(row.item_name), html)
		self.assertIn(frappe.utils.fmt_money(doc.grand_total, precision=2, format="#,##,###.##"), text)


class TestApprovalLists(UnitTestCase):
	def test_every_list_on_an_area_page_has_the_script(self):
		scripts = frappe.get_hooks("doctype_list_js")
		for area in all_areas():
			for w in area.waiting:
				self.assertIn(SCRIPT, scripts.get(w.doctype, []), w.doctype)
				self.assertIn("amv_keep_plain", frappe.get_meta(w.doctype, cached=False).as_dict() and frappe.desk.form.meta.get_meta(w.doctype, cached=False).get("__list_js") or "", w.doctype)
