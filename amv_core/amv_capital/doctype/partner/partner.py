# Copyright (c) 2026, AMV Sandbox and contributors
# For license information, please see license.txt

import frappe

from frappe.model.document import Document

from amv_core.amv_capital.accounts.partner_accounts import (
    ensure_partner_accounts,
)


class Partner(Document):
    def after_insert(self):
        ensure_partner_accounts(self)
