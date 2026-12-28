# Copyright (c) 2026, AMV LIVING and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document

from amv_core.amv_ai_approvals.ai_requests import check_request, log


class AIRequest(Document):
	def validate(self):
		check_request(self)

	def after_insert(self):
		log("Request made", role=self.role, entry_type=self.entry_type, request=self.name, detail=self.reason)

	def on_trash(self):
		frappe.throw("Requests are kept as the record of who asked for what - reject it instead.")
