"""Runs after every `bench migrate` on every site (hooks.py after_migrate) - so a new site, a sandbox refresh or a new image gets
the same set-up without any per-site script (amv_core 0.3.0).

A failure here is printed with its reason and written to the Error Log but does NOT stop the migrate or the next step: a broken
menu must never keep the ERP down.
"""

import frappe
from frappe.utils import strip_html

from amv_core.amv_core.setup.ai_access import seed_and_apply
from amv_core.amv_core.setup.ai_requests import check_roles
from amv_core.amv_core.setup.quotation_print import ensure_quotation_print
from amv_core.approvals.customer import ensure_customer_field

STEPS = (
	("Customer approval", ensure_customer_field),  # first: the list "Customers to approve" filters by this field
	("AI Access + Approvals", seed_and_apply),
	("Quotation print layout", ensure_quotation_print),
	("AI roles now", check_roles),  # every role the AI user holds is listed, ended roles removed (then every few minutes)
)


def run():
	for name, step in STEPS:
		try:
			report = step()
			frappe.db.commit()
			print(f"amv_core after_migrate - {name}: OK")
			for line in report if isinstance(report, list) else []:
				print(f"   {line}")
		except Exception as e:
			# the reason in the printed report too: whoever reads it may not be allowed to open the Error Log (issue 571)
			why = f"{type(e).__name__}: {strip_html(str(e))[:600]}"
			frappe.db.rollback()
			frappe.log_error(title=f"amv_core after_migrate: {name} failed")
			print(f"amv_core after_migrate - {name}: FAILED (see Error Log)\n   reason: {why}")
