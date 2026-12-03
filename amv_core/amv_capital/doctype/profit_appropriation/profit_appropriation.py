import frappe
from frappe.model.document import Document
from frappe.utils import flt

from amv_core.amv_capital.services.profit_appropriation import (
	calculate_profit_appropriation,
	cancel_profit_appropriation,
	create_profit_appropriation,
)


class ProfitAppropriation(Document):
	def validate(self):
		# always recalculated on the server: Submit can never post stale or browser-supplied figures (0.3.0)
		calculate_profit_appropriation(self)

	def before_submit(self):
		if not flt(self.total_profit_appropriated):
			frappe.throw("Nothing to appropriate: the total is zero.")  # 0.4.0: a loss (minus) is shared too

	def on_submit(self):
		create_profit_appropriation(self)

	def before_cancel(self):
		self.ignore_linked_doctypes = ("GL Entry",)

	def on_cancel(self):
		cancel_profit_appropriation(self)


@frappe.whitelist()
def calculate(doc):
	if isinstance(doc, str):
		doc = frappe.parse_json(doc)
	doc = frappe.get_doc(doc)

	# rights: the caller must be allowed to make or change Profit Appropriations (0.3.0)
	ptype = "write" if doc.name and frappe.db.exists("Profit Appropriation", doc.name) else "create"
	doc.check_permission(ptype)

	calculate_profit_appropriation(doc)
	return doc.as_dict()
