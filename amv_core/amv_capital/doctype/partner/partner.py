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
		# safety net only: Frappe 16 resets Partner Name to the record name on every save (Document._sync_autoname_field, autoname
		# field:partner_name), so a name changes only through Rename (after_rename below); this keeps the accounts right if not
		# (sandbox check P5, 3 Dec 2026: an edited name went back to the record name, accounts unchanged)
		sync_partner_account_names(self)

	def before_rename(self, old, new, merge=False):
		if merge:
			frappe.throw("Partners cannot be merged - each partner keeps their own capital and current accounts.")

	def after_rename(self, old, new, merge=False):
		# Frappe has already written the new name into Partner Name (autoname field:partner_name)
		self.partner_name = new
		sync_partner_account_names(self)
