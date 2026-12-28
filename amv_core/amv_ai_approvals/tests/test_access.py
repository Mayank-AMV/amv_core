"""AMV AI Approvals - checks that the AI Access set-up is in place on this site. READ-ONLY: nothing is made or changed.

Run after a migrate: bench --site <site> run-tests --app amv_core --skip-before-tests
"""

import frappe
from frappe.tests import UnitTestCase

from amv_core.amv_ai_approvals.ai_access import (
	clean_area,
	drafter_role,
	is_ai_drafter_role,
	linked_types,
	read_refusal,
	refusal_reason,
	rights_of,
)
from amv_core.amv_ai_approvals.ai_page import (
	APPROVALS_MODULE,
	card_names,
	icon_values,
	module_values,
	route_of,
	sidebar_values,
	types_in,
	workspace_values,
)
from amv_core.amv_ai_approvals.constants import AI_APPROVALS, AI_DRAFTER_NEVER, OWN_LOCK_TYPES, ROLE_AI_READER
from amv_core.amv_ai_approvals.area_page import types_on_area_pages

APP_DOCTYPES = (
	"Partner",
	"Capital Contribution",
	"Drawings",
	"Profit Appropriation",
	"Partnership Deed",
	"Partner Interest and Remuneration",
)
SETTINGS = "AI Access Settings"


def _rights(doctype, role):
	"""The rights a role has on a doctype as Frappe applies them: custom rows if the doctype has any, else the standard rows."""
	table = "Custom DocPerm" if frappe.db.exists("Custom DocPerm", {"parent": doctype}) else "DocPerm"
	return frappe.db.get_value(
		table, {"parent": doctype, "role": role, "permlevel": 0},
		["read", "write", "create", "submit", "cancel", "delete", "amend", "report", "print"], as_dict=True,
	)


def _rules():
	return frappe.get_single(SETTINGS).rules


def _shown():
	"""The entry types on the Approvals page: ticked in the table, with a Submit step (Customer is on Selling Approvals)."""
	return [row.entry_type for row in _rules() if row.show_on_approvals and row.entry_type not in OWN_LOCK_TYPES
	        and refusal_reason(row.entry_type) is None]


class TestHelpers(UnitTestCase):
	def test_area_names(self):
		self.assertEqual(clean_area("  sales  "), "Sales")
		self.assertEqual(clean_area("Buying & Stock"), "Buying & Stock")
		self.assertEqual(clean_area("HR; drop"), "")
		self.assertEqual(drafter_role("Accounts"), "AI Drafter - Accounts")
		self.assertTrue(is_ai_drafter_role("AI Drafter"))
		self.assertFalse(is_ai_drafter_role("Accounts User"))

	def test_refused_types(self):
		self.assertIsNotNone(refusal_reason("User"))  # rights / users never
		self.assertIsNotNone(refusal_reason("Partner"))  # no Submit step
		self.assertIsNotNone(refusal_reason("Profit Sharing Detail"))  # a table inside another entry
		self.assertIsNone(refusal_reason("Journal Entry"))

	def test_routes_and_cards(self):
		self.assertEqual(route_of("Capital Contribution"), "capital-contribution")
		self.assertEqual(len(card_names(["A", "B"])), 6)
		# 0.6.0: a type approved on its area's own page keeps only its To cancel card here
		self.assertEqual(card_names(["Quotation"], {"Quotation"}), ["To cancel - Quotation"])


class TestSettingsPage(UnitTestCase):
	def test_only_system_manager_may_change_ai_rights(self):
		# the AI must never be able to edit its own rights
		roles = set(frappe.get_all("DocPerm", filters={"parent": SETTINGS}, pluck="role"))
		self.assertEqual(roles, {"System Manager"})
		self.assertFalse(frappe.db.exists("Custom DocPerm", {"parent": SETTINGS}))

	def test_table_filled(self):
		self.assertTrue(_rules(), "the AI Access table is empty")


class TestAIDrafterLock(UnitTestCase):
	"""The lock of 15 Apps Rule Book C3: the AI may draft, never submit, cancel or delete."""

	def test_every_table_row_has_draft_rights(self):
		for row in _rules():
			r = _rights(row.entry_type, drafter_role(row.area))
			self.assertTrue(r, f"{row.entry_type}: {drafter_role(row.area)} has no rights row")
			for right in rights_of(row.entry_type):
				self.assertEqual(r[right], 1, f"{row.entry_type}: {right} missing")

	def test_no_ai_drafter_row_anywhere_can_submit_cancel_delete(self):
		rows = frappe.get_all("Custom DocPerm", fields=["parent", "role"] + list(AI_DRAFTER_NEVER))
		for r in rows:
			if is_ai_drafter_role(r.role):
				for right in AI_DRAFTER_NEVER:
					self.assertEqual(r[right], 0, f"{r.parent}: {r.role} must not {right}")


class TestLinkedLists(UnitTestCase):
	"""0.3.1: an area role reads the lists its entries point to - read only, never personal or settings types."""

	def test_lists_found(self):
		pi = linked_types("Purchase Invoice")
		for dt in ("Supplier", "Item", "Warehouse", "UOM", "Currency"):
			self.assertIn(dt, pi)
		for dt in ("Employee", "User", "DocType", "Purchase Invoice Item", "Purchase Invoice"):
			self.assertNotIn(dt, pi)
		pe = linked_types("Payment Entry")
		self.assertIn("Supplier", pe)  # through party_type + party
		self.assertIn("Customer", pe)
		self.assertNotIn("Employee", pe)

	def test_never_opened(self):
		for dt in ("Employee", "User", "Role", "System Settings", "AI Access Settings", "Purchase Invoice Item"):
			self.assertIsNotNone(read_refusal(dt), dt)
		self.assertIsNone(read_refusal("Supplier"))

	def test_every_area_role_reads_its_lists_and_only_reads(self):
		allowed = {(row.entry_type, drafter_role(row.area)) for row in _rules() if refusal_reason(row.entry_type) is None}
		for entry_type, role in allowed:
			for dt in linked_types(entry_type):
				if (dt, role) in allowed:
					continue
				r = _rights(dt, role)
				self.assertTrue(r and r.read, f"{role} cannot read {dt} (pointed to by {entry_type})")
				self.assertFalse(r.write or r.create or r.submit or r.cancel or r.delete or r.amend,
				                 f"{role} on {dt} must only read")


class TestAppRights(UnitTestCase):
	def test_standard_roles_never_lost(self):
		# if a doctype holds custom rows (made by the AI Access page), every role of the doctype file must be among them
		for dt in APP_DOCTYPES:
			custom = set(frappe.get_all("Custom DocPerm", filters={"parent": dt}, pluck="role"))
			if not custom:
				continue
			standard = set(frappe.get_all("DocPerm", filters={"parent": dt}, pluck="role"))
			self.assertFalse(standard - custom, f"{dt}: roles lost {standard - custom}")

	def test_system_manager_keeps_full_access(self):
		for dt in APP_DOCTYPES:
			r = _rights(dt, "System Manager")
			self.assertTrue(r and r.read and r.write, dt)

	def test_readers_can_read_but_not_write(self):
		for role in (ROLE_AI_READER, "AMV Capital Viewer"):
			for dt in APP_DOCTYPES:
				r = _rights(dt, role)
				self.assertTrue(r and r.read and r.report, f"{role} on {dt}")
				self.assertFalse(r.write or r.submit or r.cancel or r.delete, f"{role} on {dt}")

	def test_reports_open_for_the_capital_roles(self):
		for report in ("Partner Balance Summary", "Partner Ledger", "Partners Capital Statement"):
			roles = set(frappe.get_all("Has Role", filters={"parent": report, "parenttype": "Report"}, pluck="role"))
			for role in ("AMV Capital Manager", "AMV Capital Viewer", ROLE_AI_READER):
				self.assertIn(role, roles, f"{report}: {role}")


class TestApprovalsPage(UnitTestCase):
	def test_new_parts_have_every_required_field(self):
		# 0.4.1: a NEW Approvals page failed on live ("[Workspace, Approvals]: module") - the sandbox only ever updated its old page.
		# Builds each part as it would be made on a new site and asks Frappe which required fields are empty; nothing is saved.
		ws_values, ws_new = workspace_values([], [])
		self.assertEqual(ws_new["standard"], 0)  # a standard page without an app file is deleted by every migrate
		self.assertEqual(ws_values["module"], APPROVALS_MODULE)  # 0.4.2: set every time (issue 157)
		for doctype, values in (
			("Module Def", module_values()),
			("Workspace", {**ws_values, **ws_new}),
			("Sidebar", sidebar_values([{"type": "Link", "label": "x", "link_type": "URL", "url": "/desk"}])),
			("Desktop Icon", icon_values()),
		):
			doc = frappe.get_doc({"doctype": doctype, **values})
			missing = [f"{d.fieldname}" for d in doc.meta.get("fields", {"reqd": 1}) if doc.get(d.fieldname) in (None, "", [])]
			self.assertEqual(missing, [], f"new {doctype} lacks required fields")

	def test_parts_exist(self):
		# 0.4.2: the menu is the NEW record type "Sidebar" (Frappe 16.62); "Workspace Sidebar" is an archive nobody reads
		self.assertTrue(frappe.db.exists("Module Def", APPROVALS_MODULE))
		self.assertTrue(frappe.db.exists("Workspace", AI_APPROVALS))
		self.assertTrue(frappe.db.exists("Sidebar", AI_APPROVALS))
		self.assertTrue(frappe.db.exists("Desktop Icon", AI_APPROVALS))

	def test_page_and_menu_in_the_approvals_module(self):
		# issue 157: a page in another module opens inside that module's menu (live opened Approvals in the AMV Core menu)
		self.assertEqual(frappe.db.get_value("Workspace", AI_APPROVALS, "module"), APPROVALS_MODULE)
		self.assertEqual(frappe.db.get_value("Sidebar", AI_APPROVALS, "module"), APPROVALS_MODULE)

	def test_menu_follows_the_table(self):
		# issue 289: the menu was frozen (written to the archive). Every shown entry type is in all four sections of the LIVE menu.
		shown = _shown()
		items = frappe.get_all("Sidebar Item", filters={"parent": AI_APPROVALS, "parenttype": "Sidebar"},
		                       fields=["type", "label", "link_type", "link_to", "url"], order_by="idx")
		section, seen = None, {}
		for i in items:
			if i.type == "Section Break":
				section = i.label
				continue
			seen.setdefault(section, set()).add(i.label)
		for sec in ("Drafts for approval", "To cancel", "Amendments for approval", "All entries"):
			for dt in (shown if sec == "All entries" else types_in(sec, shown, types_on_area_pages())):
				self.assertIn(dt, seen.get(sec, set()), f"menu '{sec}' lacks {dt}")
		self.assertIn("AI Access", seen.get("Settings", set()))
		self.assertFalse(frappe.flags.in_patch, "the system-step mark must never stay on after the menu is saved")

	def test_cards_follow_the_table(self):
		shown = _shown()
		linked = set(frappe.get_all("Workspace Number Card", filters={"parent": AI_APPROVALS}, pluck="number_card_name"))
		for name in card_names(shown, types_on_area_pages()):
			self.assertIn(name, linked, f"{name} missing on the Approvals dashboard")
			f = frappe.parse_json(frappe.db.get_value("Number Card", name, "filters_json"))
			docstatus = [x[3] for x in f if x[1] == "docstatus"][0]
			self.assertIsInstance(docstatus, str, f"{name}: docstatus must be text")
