"""0.3.0: the four AMV Capital doctypes now carry their full rights in their own doctype files. The old "Custom DocPerm" rows
(from the removed custom_docperm.json fixture and the old ai-drafter-role.sh) would keep overriding them - in Frappe, ANY custom
row makes all standard rows of that doctype ignored. They are removed ONLY when every one of them belongs to a role the doctype
file now covers; if any other role has a custom row (a hand-made right), nothing is touched for that doctype and a note is printed.
"""

import frappe

COVERED = {"System Manager", "AMV Capital Manager", "AMV Capital Viewer", "AI Reader", "AI Drafter"}
DOCTYPES = ("Partner", "Capital Contribution", "Drawings", "Profit Appropriation")
# AI drafter rows ("AI Drafter" of 2 Dec, "AI Drafter - <area>") are given again right after the migrate by the AI Access page


def execute():
	for doctype in DOCTYPES:
		roles = set(frappe.get_all("Custom DocPerm", filters={"parent": doctype}, pluck="role"))
		if not roles:
			continue
		extra = {r for r in roles - COVERED if not r.startswith("AI Drafter - ")}
		if extra:
			print(f"amv_core 0.3.0: {doctype} keeps its custom rights - other roles found: {sorted(extra)}")
			continue
		frappe.db.delete("Custom DocPerm", {"parent": doctype})
		frappe.clear_cache(doctype=doctype)
		print(f"amv_core 0.3.0: {doctype} - old custom rights removed ({sorted(roles)}); the doctype file's rights apply")
