import frappe
from frappe.model.document import Document

from amv_core.amv_capital.services.profit_appropriation import (
    calculate_profit_appropriation,
    create_profit_appropriation,
    cancel_profit_appropriation,
)


class ProfitAppropriation(Document):

    def on_submit(self):
        create_profit_appropriation(self)

    def before_cancel(self):
        self.ignore_linked_doctypes = ("GL Entry",)

    def on_cancel(self):
        cancel_profit_appropriation(self)

    def before_amend(self):
        self.journal_entry = None


@frappe.whitelist()
def calculate(doc):
    if isinstance(doc, str):
        doc = frappe.parse_json(doc)

    doc = frappe.get_doc(doc)

    calculate_profit_appropriation(doc)

    return doc.as_dict()
