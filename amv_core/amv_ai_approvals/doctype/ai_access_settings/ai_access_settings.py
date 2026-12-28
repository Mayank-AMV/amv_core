# Copyright (c) 2026, AMV LIVING and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document

from amv_core.amv_ai_approvals.ai_access import apply_settings, clean_area, drafter_role, refusal_reason


class AIAccessSettings(Document):
	def validate(self):
		seen = set()
		for row in self.rules:
			row.area = clean_area(row.area)
			if not row.area:
				frappe.throw(f"Row {row.idx}: Area may hold only letters, digits, spaces and '&'.")
			reason = refusal_reason(row.entry_type)
			if reason:
				frappe.throw(f"Row {row.idx}: {row.entry_type} cannot be given to the AI - {reason}")
			if row.entry_type in seen:
				frappe.throw(f"Row {row.idx}: {row.entry_type} is listed twice - one area per entry type.")
			seen.add(row.entry_type)
			row.ai_role = drafter_role(row.area)

	def on_update(self):
		if self.flags.in_apply:
			return
		report = apply_settings(self)
		from amv_core.amv_ai_approvals.ai_requests import log  # 0.5.0: every save of the page is in Access history

		log("AI Access saved", detail="\n".join(report))
		frappe.msgprint("<br>".join(report) or "Nothing to change.", title="AI Access applied")
