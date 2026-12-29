"""Options for one customer and the way to the sales order, played through on this site and taken back at the end: nothing stays."""

import json

import frappe
from frappe.tests import UnitTestCase
from frappe.utils import add_days, nowdate

from amv_core.amv_products import order_stop
from amv_core.amv_selling.options import about, add, choose
from amv_core.amv_selling.quotation_print import QUOTATION
from amv_core.amv_selling.versions import copy_of, revise

POINT = "amv_test_options"
ORDER = "Sales Order"


class TestOptions(UnitTestCase):
	def setUp(self):
		names = frappe.get_all(QUOTATION, filters={"docstatus": ["<", 2], "discount_amount": 0}, pluck="name", order_by="creation desc", limit_page_length=20)
		# one that may become an order: nothing on it waits for a code or price
		name = next((n for n in names if not order_stop.open_lines(frappe.get_doc(QUOTATION, n), selling=True)), None)
		if not name:
			self.skipTest("no quotation on this site yet that may become an order")
		self.count = (frappe.db.count(QUOTATION), frappe.db.count(ORDER))
		frappe.db.savepoint(POINT)
		self.addCleanup(self.take_back)
		first = copy_of(frappe.get_doc(QUOTATION, name))
		first.update({"valid_till": add_days(nowdate(), 10), "additional_discount_percentage": 5, "apply_discount_on": "Net Total"})
		first.insert()
		self.first = first.name

	def take_back(self):
		frappe.db.rollback(save_point=POINT)
		self.assertEqual((frappe.db.count(QUOTATION), frappe.db.count(ORDER)), self.count)

	def submit(self, name):
		doc = frappe.get_doc(QUOTATION, name)
		doc.submit()
		return doc

	def seen(self):
		return [(x["name"], x["number"], x["chosen"], x["version"]) for x in about(self.first)["options"]]

	def test_choose_one_of_two(self):
		self.assertEqual(self.seen(), [(self.first, 1, 0, 1)])
		second = add(self.first)["name"]
		self.assertEqual(self.seen(), [(self.first, 1, 0, 1), (second, 2, 0, 1)])
		self.assertRaises(frappe.ValidationError, self.submit, second)  # none is chosen yet
		choose(second)
		self.assertRaises(frappe.ValidationError, add, self.first)
		self.assertRaises(frappe.ValidationError, self.submit, self.first)
		self.submit(second)
		third = revise(second)
		self.assertEqual(self.seen(), [(self.first, 1, 0, 1), (third, 2, 1, 2)])
		self.submit(third)
		choose(self.first)
		self.assertEqual([x[2] for x in self.seen()], [1, 0])
		self.assertRaises(frappe.ValidationError, self.order, third)

	def test_the_estimate_has_every_option_and_no_discount(self):
		from frappe.www.printview import get_html_and_style

		from amv_core.amv_selling.estimate import amv_estimate_options

		second = add(self.first)["name"]
		frappe.db.set_value(QUOTATION, second, "lantav_design", "Only for us")
		doc = frappe.get_doc(QUOTATION, second)
		options = amv_estimate_options(doc)
		self.assertEqual([o.number for o in options], [1, 2])
		self.assertGreater(options[1].pay, doc.rounded_total)  # the copy carries 5% discount, which the estimate leaves out
		html = get_html_and_style(doc=QUOTATION, name=second, print_format="Lantav Estimate", no_letterhead=0)["html"]
		for words in ("Option 1", "Option 2", "not an offer", frappe.utils.fmt_money(options[1].pay, precision=2, format="#,##,###.##")):
			self.assertIn(words, html)
		for words in ("Only for us", second, "Discount"):
			self.assertNotIn(words, frappe.utils.strip_html(html))

	def test_a_form_cannot_choose(self):
		add(self.first)
		doc = frappe.get_doc(QUOTATION, self.first)
		doc.update({"lantav_chosen": 1, "lantav_option_no": 9, "lantav_options": ""})
		doc.save()
		doc.reload()
		self.assertEqual((doc.lantav_chosen, doc.lantav_option_no, doc.lantav_options), (0, 1, self.first))

	def order(self, name):
		from erpnext.selling.doctype.quotation.quotation import make_sales_order

		order = make_sales_order(name)
		order.delivery_date = add_days(nowdate(), 7)
		for row in order.items:
			row.delivery_date = order.delivery_date
		order.insert()
		return order

	def test_the_order_has_the_same_products_and_total(self):
		quotation = self.submit(self.first)
		order = self.order(self.first)
		same = ("item_code", "qty", "rate", "lantav_set", "lantav_set_name", "lantav_section", "lantav_part_name", "lantav_set_qty")
		self.assertEqual([[r.get(k) or "" for k in same] for r in order.items], [[r.get(k) or "" for k in same] for r in quotation.items])
		money = ("discount_amount", "net_total", "total_taxes_and_charges", "grand_total", "rounded_total")
		self.assertEqual([order.get(k) for k in money], [quotation.get(k) for k in money])
		self.assertEqual((order.docstatus, about(self.first)["options"][0]["order"]), (0, order.name))
		self.assertRaises(frappe.ValidationError, revise, self.first)

	def test_update_items_is_refused(self):
		from erpnext.controllers.accounts_controller import update_child_qty_rate

		doc = self.submit(self.first)
		rows = [{"docname": r.name, "name": r.name, "item_code": r.item_code, "qty": r.qty + 1, "rate": r.rate, "uom": r.uom, "conversion_factor": r.conversion_factor, "idx": r.idx} for r in doc.items]
		with self.assertRaisesRegex(frappe.ValidationError, "Revise"):
			update_child_qty_rate(QUOTATION, json.dumps(rows), self.first)
