"""Runs after every `bench migrate` on every site (hooks.py after_migrate) - so a new site, a sandbox refresh or a new image gets
the AI roles' rights and the Approvals page without any per-site script (amv_core 0.3.0).

A failure here is printed and written to the Error Log but does NOT stop the migrate: a broken menu must never keep the ERP down.
"""

import frappe

from amv_core.amv_core.setup.ai_roles import ensure_ai_drafter_rights, ensure_ai_roles
from amv_core.amv_core.setup.approvals import ensure_approvals


def run():
	for title, step in (
		("AI roles", ensure_ai_roles),
		("AI Drafter rights", ensure_ai_drafter_rights),
		("Approvals page", ensure_approvals),
	):
		try:
			result = step() or []
			frappe.db.commit()
			print(f"amv_core after_migrate - {title}: OK" + (" | " + "; ".join(result) if result else ""))
		except Exception:
			frappe.db.rollback()
			frappe.log_error(title=f"amv_core after_migrate: {title} failed")
			print(f"amv_core after_migrate - {title}: FAILED (see Error Log)")
