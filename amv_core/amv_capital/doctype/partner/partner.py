# Copyright (c) 2026, AMV Sandbox and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from amv_core.amv_capital.accounts.partner_accounts import ensure_partner_accounts
from amv_core.amv_capital.validation.partner import validate_partner_share


class Partner(Document):
	def validate(self):
		validate_partner_share(self)

	def after_insert(self):
		ensure_partner_accounts(self)
