# Copyright (c) 2026, AMV LIVING and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class AMVProductLog(Document):
	def validate(self):
		if self.is_new():
			return
		if self.get_doc_before_save().status != "Open":
			frappe.throw("Products history is never changed.")
		for field in ("logged_on", "kind", "item", "lantav_id", "by_user", "detail"):
			if self.has_value_changed(field):
				frappe.throw("Products history is never changed.")

	def on_trash(self):
		frappe.throw("Products history is never deleted.")
