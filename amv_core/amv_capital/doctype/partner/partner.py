# Copyright (c) 2026, AMV LIVING and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document

from amv_core.amv_capital.accounts.partner_accounts import ensure_partner_accounts, sync_partner_account_names
from amv_core.amv_capital.validation.partner import validate_partner_share, validate_retirement


class Partner(Document):
	def validate(self):
		validate_partner_share(self)
		validate_retirement(self)

	def after_insert(self):
		ensure_partner_accounts(self)

	def on_update(self):
		# the title (partner name) can be edited without a rename: the accounts follow the name either way
		sync_partner_account_names(self)

	def before_rename(self, old, new, merge=False):
		if merge:
			frappe.throw("Partners cannot be merged - each partner keeps their own capital and current accounts.")

	def after_rename(self, old, new, merge=False):
		# Frappe has already written the new name into Partner Name (autoname field:partner_name)
		self.partner_name = new
		sync_partner_account_names(self)
