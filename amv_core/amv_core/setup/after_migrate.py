"""Runs after every `bench migrate` on every site (hooks.py after_migrate) - so a new site, a sandbox refresh or a new image applies
the "AI Access" settings page (area roles, their draft rights, the Approvals page) without any per-site script (amv_core 0.3.0).

A failure here is printed and written to the Error Log but does NOT stop the migrate: a broken menu must never keep the ERP down.
"""

import frappe

from amv_core.amv_core.setup.ai_access import seed_and_apply


def run():
	try:
		report = seed_and_apply()
		frappe.db.commit()
		print("amv_core after_migrate - AI Access + Approvals: OK")
		for line in report:
			print("   " + line)
	except Exception:
		frappe.db.rollback()
		frappe.log_error(title="amv_core after_migrate: AI Access failed")
		print("amv_core after_migrate - AI Access + Approvals: FAILED (see Error Log)")
