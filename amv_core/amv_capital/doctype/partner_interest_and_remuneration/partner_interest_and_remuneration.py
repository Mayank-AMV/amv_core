# Copyright (c) 2026, AMV LIVING and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from frappe.utils import flt

from amv_core.amv_capital.services.journal import cancel_linked_journal_entry, create_linked_journal_entry
from amv_core.amv_capital.services.partner_charges import calculate_partner_charges, journal_rows


class PartnerInterestandRemuneration(Document):
	def validate(self):
		calculate_partner_charges(self)  # always from the books, never browser figures
		for field, root in (("interest_expense_account", "Expense"), ("remuneration_expense_account", "Expense"), ("tds_account", "Liability")):
			acc = self.get(field)
			if not acc:
				continue
			a = frappe.db.get_value("Account", acc, ["company", "root_type", "is_group"], as_dict=True)
			if a.company != self.company or a.root_type != root or a.is_group:
				frappe.throw(f"{self.meta.get_label(field)} must be a {root} ledger account of {self.company}.")
		if flt(self.total_tds) and not self.tds_account:
			frappe.throw("TDS is due - choose the TDS Payable Account.")

	def before_submit(self):
		if not flt(self.total_interest) and not flt(self.total_remuneration):
			frappe.throw("Nothing to book: interest and remuneration are both zero for this period.")

	def on_submit(self):
		remark = f"{self.doctype} {self.name}: interest on capital + remuneration {self.from_date} to {self.to_date}"
		create_linked_journal_entry(self, journal_rows(self), None, remark, voucher_type="Journal Entry")

	def on_cancel(self):
		cancel_linked_journal_entry(self.journal_entry)

	def before_amend(self):
		self.journal_entry = None


@frappe.whitelist(methods=["POST"])
def calculate(doc):
	doc = frappe.get_doc(frappe.parse_json(doc) if isinstance(doc, str) else doc)
	doc.check_permission("write" if doc.name and frappe.db.exists(doc.doctype, doc.name) else "create")
	calculate_partner_charges(doc)
	return doc.as_dict()
