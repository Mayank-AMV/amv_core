# Copyright (c) 2026, AMV LIVING and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class AIRoleGrant(Document):
	def on_trash(self):
		frappe.throw("AI roles are kept as a record - use Remove now instead.")
