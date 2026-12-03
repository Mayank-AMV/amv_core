# Copyright (c) 2026, AMV Sandbox and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from amv_core.amv_capital.services.capital_contribution import (
	cancel_capital_contribution,
	create_capital_contribution,
)
from amv_core.amv_capital.validation.capital_contribution import validate_capital_contribution


class CapitalContribution(Document):
	def validate(self):
		validate_capital_contribution(self)

	def on_submit(self):
		create_capital_contribution(self)

	def before_cancel(self):
		self.ignore_linked_doctypes = ("GL Entry",)

	def on_cancel(self):
		cancel_capital_contribution(self)

	def before_amend(self):
		# journal_entry is kept for release 0.4.0 (linked Journal Entry for bank reconciliation); an amended copy starts empty
		self.journal_entry = None
