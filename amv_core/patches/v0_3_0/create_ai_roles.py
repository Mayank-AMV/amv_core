"""0.3.0, before the doctypes are updated: AI Reader is named in the new doctype permissions, so it must exist first.
(The area roles "AI Drafter - <area>" are made by the AI Access settings page after the migrate.)"""

import frappe


def execute():
	if not frappe.db.exists("Role", "AI Reader"):
		frappe.get_doc({"doctype": "Role", "role_name": "AI Reader", "desk_access": 1}).insert(ignore_permissions=True)
