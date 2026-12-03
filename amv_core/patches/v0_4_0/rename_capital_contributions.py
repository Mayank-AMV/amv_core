"""0.4.0 (before the doctype files are synced): Capital Contribution moves from plain numbers to CC-<year>-#####.

Frappe refuses to change a doctype away from "autoincrement" while it holds records ("Can only change to/from Autoincrement naming
rule when there is no data"), so this patch does the change itself, BEFORE the new doctype file is synced:
1. the name column (and every Link column pointing to Capital Contribution, e.g. Amended From) becomes text (varchar);
2. the doctype record says naming_series: - so the sync that follows sees no autoname change and does not refuse;
3. every entry is renamed with Frappe's own rename (it also renames the ledger lines' voucher no., versions, comments, files, tags);
4. the series counters CC-<year>- continue after the last number.
Safe to run twice: it does nothing once the doctype is no longer autoincrement."""

import frappe
from frappe.model.rename_doc import get_link_fields

from amv_core.amv_capital.services.renumber import plan_new_names

DT = "Capital Contribution"


def execute():
	if not frappe.db.table_exists(DT) or frappe.db.get_value("DocType", DT, "autoname") != "autoincrement":
		return
	text = f"varchar({frappe.db.VARCHAR_LEN})"
	frappe.db.change_column_type(DT, "name", text)
	for lf in get_link_fields(DT):
		if not lf.get("issingle") and frappe.db.has_column(lf.parent, lf.fieldname):
			frappe.db.change_column_type(lf.parent, lf.fieldname, text, nullable=True)
	frappe.db.set_value(
		"DocType", DT, {"autoname": "naming_series:", "naming_rule": 'By "Naming Series" field'}, update_modified=False
	)
	frappe.clear_cache(doctype=DT)

	rows = frappe.get_all(DT, fields=["name", "posting_date", "amended_from"])
	plan, counters = plan_new_names(rows)
	for old, new in plan:
		# migrate runs as Administrator, so no permission flag is needed (Frappe 16's rename_doc has none - 3 Dec run 1 stopped on it)
		frappe.rename_doc(DT, old, new, force=True, show_alert=False, rebuild_search=False)
	for key, last in counters.items():
		found = frappe.db.sql("select `current` from `tabSeries` where `name` = %s", key)
		current = found[0][0] if found else None
		if current is None:
			frappe.db.sql("insert into `tabSeries` (`name`, `current`) values (%s, %s)", (key, last))
		elif int(current) < last:
			frappe.db.sql("update `tabSeries` set `current` = %s where `name` = %s", (last, key))
	print(f"amv_core 0.4.0: {len(plan)} Capital Contribution(s) renamed: " + ", ".join(f"{o}->{n}" for o, n in plan))
