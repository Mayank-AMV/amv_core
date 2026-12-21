# Copyright (c) 2026, AMV LIVING and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class PIMFeedRun(Document):
	def on_trash(self):
		frappe.throw("Feed runs are never deleted.")
