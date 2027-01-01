"""Runs after every `bench migrate` on every site (hooks.py after_migrate) - so a new site, a sandbox refresh or a new image gets
the same set-up without any per-site script (amv_core 0.3.0).

A failure here is printed with its reason and written to the Error Log but does NOT stop the migrate or the next step: a broken
menu must never keep the ERP down.
"""

import frappe
from frappe.utils import strip_html

from amv_core.amv_ai_approvals.ai_access import seed_and_apply
from amv_core.amv_ai_approvals.ai_requests import check_roles
from amv_core.amv_buying.bill_fields import ensure_bill_fields
from amv_core.amv_selling.customer import ensure_customer_field
from amv_core.amv_selling.quotation import ensure_set_fields
from amv_core.amv_selling.quotation_print import ensure_quotation_print
from amv_core.amv_stock.changes import ensure_places

APP = "amv_core"


def ensure_modules():
	"""Frappe makes the record of a module when the app is installed, or with the module's first doctype. A module added later that
	has none (AMV Selling) needs it here, before a field or page can name it."""
	for name in frappe.get_module_list(APP):
		if not frappe.db.exists("Module Def", name):
			frappe.get_doc({"doctype": "Module Def", "module_name": name, "app_name": APP}).insert(ignore_permissions=True)


STEPS = (
	("Modules", ensure_modules),
	("Customer approval", ensure_customer_field),  # first: the list "Customers to approve" filters by this field
	("Purchase bills", ensure_bill_fields),  # before the list "Purchase bills to approve", which filters by a field of it
	("Stock locations", ensure_places),
	("AI Access + Approvals", seed_and_apply),
	("Quotation print layout", ensure_quotation_print),
	("Quotation page", ensure_set_fields),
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
