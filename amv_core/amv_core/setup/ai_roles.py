"""Rights of the AI Drafter role on ERPNext's own document types.

Why not fixtures: as soon as a document type has ANY "Custom DocPerm" row, Frappe ignores all its standard rows. A fixture holding
only the AI Drafter rows would lock everyone else out of Journal Entry on a fresh site. ERPNext's own add_permission() first copies
the standard rows into custom rows, so nothing is lost - the same call the Role Permissions Manager makes.
This function only ADDS what is missing and forces submit / cancel / delete OFF for the AI Drafter. It never removes a row.
"""

import frappe
from frappe.permissions import add_permission, update_permission_property

from amv_core.amv_core.setup.constants import (
	AI_DRAFTER_ERPNEXT_DOCTYPES,
	AI_DRAFTER_NEVER,
	AI_DRAFTER_RIGHTS,
	ROLE_AI_DRAFTER,
	ROLE_AI_READER,
)


def ensure_ai_roles():
	"""The two roles exist (normally made by the pre-model patch and the Role fixture; kept here as a safety net)."""
	for role in (ROLE_AI_READER, ROLE_AI_DRAFTER):
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": 1}).insert(ignore_permissions=True)


def ensure_ai_drafter_rights():
	changed = []
	for doctype in AI_DRAFTER_ERPNEXT_DOCTYPES:
		if not frappe.db.exists("DocType", doctype):
			continue
		add_permission(doctype=doctype, role=ROLE_AI_DRAFTER, permlevel=0)  # returns at once if the row exists
		row = frappe.db.get_value(
			"Custom DocPerm",
			{"parent": doctype, "role": ROLE_AI_DRAFTER, "permlevel": 0, "if_owner": 0},
			list(AI_DRAFTER_RIGHTS + AI_DRAFTER_NEVER),
			as_dict=True,
		)
		for right in AI_DRAFTER_RIGHTS:
			if not row or not row.get(right):
				update_permission_property(doctype=doctype, role=ROLE_AI_DRAFTER, permlevel=0, ptype=right, value=1)
				changed.append(f"{doctype}: {right} on")
		for right in AI_DRAFTER_NEVER:
			if row and row.get(right):
				update_permission_property(doctype=doctype, role=ROLE_AI_DRAFTER, permlevel=0, ptype=right, value=0)
				changed.append(f"{doctype}: {right} OFF")
		frappe.clear_cache(doctype=doctype)
	return changed
