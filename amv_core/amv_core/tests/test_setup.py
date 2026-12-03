"""AMV Core - checks that the after-migrate set-up is in place on this site. READ-ONLY: nothing is made or changed.

Run after a migrate: bench --site <site> run-tests --app amv_core --skip-before-tests
"""

import frappe
from frappe.tests import UnitTestCase

from amv_core.amv_core.setup.constants import (
	AI_DRAFTER_ERPNEXT_DOCTYPES,
	AI_DRAFTER_NEVER,
	AI_DRAFTER_RIGHTS,
	APPROVAL_TYPES,
	APPROVALS,
	ROLE_AI_DRAFTER,
	ROLE_AI_READER,
)

APP_DOCTYPES = ("Partner", "Capital Contribution", "Drawings", "Profit Appropriation")


def _rights(doctype, role):
	"""The rights a role has on a doctype as Frappe applies them: custom rows if the doctype has any, else the standard rows."""
	table = "Custom DocPerm" if frappe.db.exists("Custom DocPerm", {"parent": doctype}) else "DocPerm"
	return frappe.db.get_value(
		table, {"parent": doctype, "role": role, "permlevel": 0},
		["read", "write", "create", "submit", "cancel", "delete", "amend", "report", "print"], as_dict=True,
	)


class TestRoles(UnitTestCase):
	def test_roles_exist(self):
		for role in (ROLE_AI_READER, ROLE_AI_DRAFTER, "AMV Capital Manager", "AMV Capital Viewer"):
			self.assertTrue(frappe.db.exists("Role", role), role)


class TestAIDrafterLock(UnitTestCase):
	"""The lock of 15 Apps Rule Book C3: the AI may draft, never submit, cancel or delete."""

	def test_erpnext_doctypes(self):
		for dt in AI_DRAFTER_ERPNEXT_DOCTYPES:
			r = _rights(dt, ROLE_AI_DRAFTER)
			self.assertTrue(r, f"{dt}: AI Drafter has no rights row")
			for right in AI_DRAFTER_RIGHTS:
				self.assertEqual(r[right], 1, f"{dt}: {right} missing")
			for right in AI_DRAFTER_NEVER:
				self.assertEqual(r[right], 0, f"{dt}: AI Drafter must not {right}")

	def test_capital_contribution(self):
		r = _rights("Capital Contribution", ROLE_AI_DRAFTER)
		self.assertTrue(r)
		self.assertEqual((r.write, r.create, r.amend), (1, 1, 1))
		self.assertEqual((r.submit, r.cancel, r.delete), (0, 0, 0))

	def test_ai_drafter_only_on_capital_contribution_among_app_entries(self):
		for dt in ("Drawings", "Profit Appropriation"):
			r = _rights(dt, ROLE_AI_DRAFTER)
			self.assertFalse(r and (r.write or r.create or r.submit), dt)


class TestAppRights(UnitTestCase):
	def test_no_custom_rows_left_on_app_doctypes(self):
		# the doctype files carry the rights (0.3.0); a leftover custom row would silently override them
		for dt in APP_DOCTYPES:
			extra = frappe.get_all("Custom DocPerm", filters={"parent": dt}, pluck="role")
			self.assertFalse(extra, f"{dt}: custom rights still present for {extra}")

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
		for report in ("Partner Balance Summary", "Partner Ledger"):
			roles = set(frappe.get_all("Has Role", filters={"parent": report, "parenttype": "Report"}, pluck="role"))
			for role in ("AMV Capital Manager", "AMV Capital Viewer", ROLE_AI_READER):
				self.assertIn(role, roles, f"{report}: {role}")


class TestApprovalsPage(UnitTestCase):
	def test_parts_exist(self):
		self.assertTrue(frappe.db.exists("Workspace", APPROVALS))
		self.assertTrue(frappe.db.exists("Workspace Sidebar", APPROVALS))
		self.assertTrue(frappe.db.exists("Desktop Icon", APPROVALS))

	def test_twelve_cards_with_text_docstatus(self):
		for short in ("Drafts", "To cancel", "Amendments"):
			for dt, _route, _icon in APPROVAL_TYPES:
				name = f"{short} - {dt}"
				self.assertTrue(frappe.db.exists("Number Card", name), name)
				f = frappe.parse_json(frappe.db.get_value("Number Card", name, "filters_json"))
				docstatus = [x[3] for x in f if x[1] == "docstatus"][0]
				self.assertIsInstance(docstatus, str, f"{name}: docstatus must be text")
