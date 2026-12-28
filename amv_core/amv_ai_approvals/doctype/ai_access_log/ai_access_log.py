# Copyright (c) 2026, AMV LIVING and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class AIAccessLog(Document):
	def validate(self):
		if not self.is_new():
			frappe.throw("Access history is never changed.")

	def on_trash(self):
		frappe.throw("Access history is never deleted.")
