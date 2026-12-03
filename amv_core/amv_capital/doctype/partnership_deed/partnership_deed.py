# Copyright (c) 2026, AMV LIVING and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from frappe.utils import flt, getdate

from amv_core.amv_capital.services.deed import check_no_overlap, deed_problems


class PartnershipDeed(Document):
	def validate(self):
		for row in self.partners:
			if row.loss_share in (None, "") and row.profit_share is not None:
				row.loss_share = row.profit_share
			company = frappe.db.get_value("Partner", row.partner, "company")
			if company != self.company:
				frappe.throw(f"Partner {row.partner} belongs to {company}, not {self.company}.")
		self.total_profit_share = flt(sum(flt(r.profit_share) for r in self.partners), 4)
		self.total_loss_share = flt(sum(flt(r.loss_share) for r in self.partners), 4)
		self._check_dates()
		problems = deed_problems([r.as_dict() for r in self.partners], self.interest_rate, self.interest_cap)
		if problems:
			frappe.throw("<br>".join(problems), title="Partnership Deed terms")

	def _check_dates(self):
		if self.signed_on and self.valid_from and getdate(self.valid_from) < getdate(self.signed_on):
			frappe.throw("Valid From cannot be before the signing date - a deed counts only from when it is signed.")
		if self.valid_to and getdate(self.valid_to) < getdate(self.valid_from):
			frappe.throw("Valid To cannot be before Valid From.")

	def before_submit(self):
		check_no_overlap(self.doctype, self, "valid_from", "valid_to", "Partnership Deed")

	def on_submit(self):
		self._copy_shares_to_partners()

	def on_update_after_submit(self):
		# only Valid To may change after submit (a newer deed takes over)
		self._check_dates()
		check_no_overlap(self.doctype, self, "valid_from", "valid_to", "Partnership Deed")

	def _copy_shares_to_partners(self):
		"""The deed in force is the source; the Partner records show its profit shares (one source per fact)."""
		if self.valid_to and getdate(self.valid_to) < getdate():
			return
		for row in self.partners:
			frappe.db.set_value("Partner", row.partner, "profit_share_percentage", row.profit_share, update_modified=False)
