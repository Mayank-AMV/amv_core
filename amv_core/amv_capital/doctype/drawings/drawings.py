import frappe
from frappe.model.document import Document
from frappe.utils import flt

from amv_core.accounting.balance import get_normal_balance
from amv_core.amv_capital.services.drawings import cancel_drawing, create_drawing
from amv_core.amv_capital.validation.drawings import validate_drawing


class Drawings(Document):
	def validate(self):
		validate_drawing(self)
		self.update_balances()

		if flt(self.amount) > flt(self.partner_account_balance):
			frappe.throw(
				f"Insufficient partner account balance: the account holds {flt(self.partner_account_balance)} "
				"(a minus figure means the partner already owes the firm)."
			)

		if flt(self.amount) > flt(self.funds_available):
			frappe.throw("Insufficient funds available in the selected payment account.")

	def update_balances(self):
		# signed balances: partner account plus = firm owes the partner; bank plus = money in the bank (0.3.0 sign fix)
		self.partner_account_balance = get_normal_balance(self.partner_account, self.company, self.posting_date)
		self.funds_available = get_normal_balance(self.paid_from, self.company, self.posting_date)
		self.partner_account_balance_after_drawing = flt(self.partner_account_balance) - flt(self.amount)

	def on_submit(self):
		create_drawing(self)

	def before_cancel(self):
		self.ignore_linked_doctypes = ("GL Entry",)

	def on_cancel(self):
		cancel_drawing(self)

	def before_amend(self):
		self.journal_entry = None  # 0.4.0: an amended copy gets its own Journal Entry on submit
