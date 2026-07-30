import frappe
from frappe.model.document import Document

from amv_core.accounting.balance import get_business_balance

from amv_core.amv_capital.services.drawings import (
    create_drawing,
    cancel_drawing,
)


class Drawings(Document):

    def validate(self):
        self.update_balances()

        if self.amount <= 0:
            frappe.throw("Amount must be greater than zero.")

        if self.amount > self.partner_account_balance:
            frappe.throw(
                "Insufficient partner account balance."
            )

        if self.amount > self.funds_available:
            frappe.throw(
                "Insufficient funds available in the selected payment account."
            )

    def update_balances(self):
        self.partner_account_balance = get_business_balance(
            account=self.partner_account,
            company=self.company,
            as_on_date=self.posting_date,
        )

        self.funds_available = get_business_balance(
            account=self.paid_from,
            company=self.company,
            as_on_date=self.posting_date,
        )

        self.partner_account_balance_after_drawing = (
            self.partner_account_balance - self.amount
        )

    def on_submit(self):
        create_drawing(self)

    def before_cancel(self):
        self.ignore_linked_doctypes = ("GL Entry",)

    def on_cancel(self):
        cancel_drawing(self)

    def before_amend(self):
        self.journal_entry = None
