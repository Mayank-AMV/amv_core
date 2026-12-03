"""0.3.0, before the doctypes are updated: the roles named in the new doctype permissions must exist first."""

import frappe

ROLES = ("AI Reader", "AI Drafter")


def execute():
	for role in ROLES:
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": 1}).insert(ignore_permissions=True)
