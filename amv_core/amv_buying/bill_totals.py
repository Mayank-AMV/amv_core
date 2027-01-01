"""ERPNext's own sums, with the GST of the supplier's bill (hooks.py extend_doctype_class).

ERPNext rounds the GST once per bill, Godrej once per line: 5 of the first 13 bills would differ by 2 to 8 paise. Only on a bill with a printed
total each line's GST is worked out as Godrej does and compared with the paper (bill_rules.gst_of). Everything after it - total, outstanding,
advance, ledger - is ERPNext's own. Sales bills and other purchase invoices are not touched."""

import frappe
from erpnext.controllers.taxes_and_totals import calculate_taxes_and_totals

from amv_core.amv_buying.bill_rules import GST, BillError, gst_of


class BillTotals(calculate_taxes_and_totals):
	def calculate(self, *args, **kwargs):
		frappe.flags.round_off_applicable_accounts = []  # India Compliance can round GST to the rupee; the bill decides here
		return super().calculate(*args, **kwargs)

	def bill_gst(self, item, tax, rate, amount):
		kind = tax.get("gst_tax_type")
		if kind not in GST or tax.charge_type != "On Net Total":
			return amount
		try:
			return float(gst_of(item.net_amount, rate, item.get(f"lantav_bill_{kind}"))[0])
		except BillError as e:
			frappe.throw(f"Row {item.idx}, {item.item_name or item.item_code}, {kind.upper()}: {e}", title="GST does not match the bill")

	def get_current_tax_and_net_amount(self, item, tax, item_tax_map):
		net, amount = super().get_current_tax_and_net_amount(item, tax, item_tax_map)
		return net, self.bill_gst(item, tax, self._get_tax_rate(tax, item_tax_map), amount)

	def set_item_wise_tax(self, item, tax, tax_rate, current_tax_amount, current_net_amount):
		super().set_item_wise_tax(item, tax, tax_rate, self.bill_gst(item, tax, tax_rate, current_tax_amount), current_net_amount)


class SupplierBill:
	"""Added to ERPNext's Purchase Invoice."""

	def calculate_taxes_and_totals(self):
		if not self.get("lantav_bill_total") or self.get("is_return"):
			return super().calculate_taxes_and_totals()
		from india_compliance.gst_india.overrides.transaction import set_gst_tax_type

		set_gst_tax_type(self)  # which row is CGST, SGST or IGST; India Compliance itself sets it only later in the save
		BillTotals(self)
