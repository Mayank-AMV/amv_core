"""AMV Products on bars that were arranged by hand (0.6.0, once per site).

The app's own Dock file (amv_core/dock) puts AMV Products on ERPNext's bar at the far left. A bar somebody arranged keeps exactly the
lines it was saved with, so the new line is added to those once, at the end. Nothing else on them changes; whoever hides the line
later keeps it that way, because a patch runs only once.
"""

import frappe

HOST = "erpnext"
LINE = {"link_type": "Sidebar", "link_to": "AMV Products", "icon": "package", "title": "AMV Products"}


def missing(rows):
	"""True when none of the rows names the line yet (a hidden row counts as named)."""
	return not any(r.get("link_type") == LINE["link_type"] and r.get("link_to") == LINE["link_to"] for r in rows)


def execute():
	for name in frappe.get_all("Dock", filters={"app": HOST, "standard": 0}, pluck="name"):
		dock = frappe.get_doc("Dock", name)
		# an empty layer is no arrangement: the line then comes from the app's file
		if dock.items and missing(dock.items):
			dock.append("items", dict(LINE))
			dock.save(ignore_permissions=True)
