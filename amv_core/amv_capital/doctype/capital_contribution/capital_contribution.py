# Copyright (c) 2026, AMV Sandbox and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from amv_core.amv_capital.services.capital_contribution import (
    create_capital_contribution,
    cancel_capital_contribution,
)


class CapitalContribution(Document):

    def on_submit(self):
        create_capital_contribution(self)

    def before_cancel(self):
        self.ignore_linked_doctypes = ("GL Entry",)

    def on_cancel(self):
        cancel_capital_contribution(self)

    def before_amend(self):
        self.journal_entry = None
