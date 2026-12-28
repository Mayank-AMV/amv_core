"""Runs after every `bench migrate` on every site (hooks.py after_migrate) - so a new site, a sandbox refresh or a new image applies
the "AI Access" settings page (area roles, their draft rights, the Approvals page) without any per-site script (amv_core 0.3.0).

A failure here is printed and written to the Error Log but does NOT stop the migrate: a broken menu must never keep the ERP down.
"""

import frappe
from frappe.utils import strip_html

from amv_core.amv_core.setup.ai_access import seed_and_apply
from amv_core.approvals.customer import ensure_customer_field


def _why(e):
	"""The reason in the printed report too: whoever reads the report may not be allowed to open the Error Log."""
	return f"   reason: {type(e).__name__}: {strip_html(str(e))[:600]}"


def run():
	try:  # 0.6.0: first - the list "Customers to approve" filters by this field
		ensure_customer_field()
		frappe.db.commit()
		print("amv_core after_migrate - Customer approval: OK")
	except Exception as e:
		why = _why(e)
		frappe.db.rollback()
		frappe.log_error(title="amv_core after_migrate: Customer approval failed")
		print("amv_core after_migrate - Customer approval: FAILED (see Error Log)")
		print(why)
	try:
		report = seed_and_apply()
		frappe.db.commit()
		print("amv_core after_migrate - AI Access + Approvals: OK")
		for line in report:
			print("   " + line)
	except Exception as e:
		why = _why(e)
		frappe.db.rollback()
		frappe.log_error(title="amv_core after_migrate: AI Access failed")
		print("amv_core after_migrate - AI Access + Approvals: FAILED (see Error Log)")
		print(why)
	# 0.5.0: AI roles now - every role the AI user holds is listed, ended roles removed (then every few minutes by the scheduler)
	try:
		from amv_core.amv_core.setup.ai_requests import check_roles

		check_roles()
		print("amv_core after_migrate - AI roles now: OK")
	except Exception as e:
		why = _why(e)
		frappe.db.rollback()
		frappe.log_error(title="amv_core after_migrate: AI roles check failed")
		print("amv_core after_migrate - AI roles now: FAILED (see Error Log)")
		print(why)
