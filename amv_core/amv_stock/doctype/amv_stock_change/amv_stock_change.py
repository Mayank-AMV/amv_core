"""The record only; what it checks and books stands in amv_stock/changes.py."""

from frappe.model.document import Document

from amv_core.amv_stock import changes


class AMVStockChange(Document):
	def validate(self):
		changes.prepare(self)

	def before_submit(self):
		changes.check_submit(self)

	def on_submit(self):
		changes.book(self)

	def before_cancel(self):
		changes.check_cancel(self)

	def on_cancel(self):
		changes.take_back(self)

	def on_trash(self):
		changes.keep_from_ai(self)
