"""AMV Core 0.5.0 - checks of AI Requests (the AI asks, the owner approves). READ-ONLY: nothing is made or changed.

Every fixed limit is checked as a pure rule (no database), so each case - live and sandbox - is tested on any site.
Run after a migrate: bench --site <site> run-tests --app amv_core --skip-before-tests
"""

import frappe
from frappe.tests import UnitTestCase
from frappe.utils import add_to_date, get_datetime

from amv_core.amv_ai_approvals.ai_access import refusal_reason
from amv_core.amv_ai_approvals.ai_requests import NOT_LISTED, ai_user, approve, reject, remove_now, role_refusal, site_kind, user_roles
from amv_core.amv_ai_approvals.ai_page import ALL_REQUESTS, access_parts, settings_links
from amv_core.amv_ai_approvals.constants import (
	ACCESS_LOG,
	AI_APPROVALS,
	MAX_TEST_HOURS,
	REQUEST,
	ROLE_AI_READER,
	ROLE_AI_REQUESTER,
	ROLE_GRANT,
	SANDBOX_TEST_ROLES,
)

NOW = get_datetime("2026-12-09 20:00:00")


def _in(hours):
	return add_to_date(NOW, hours=hours)


def _perm(doctype, role):
	return frappe.db.get_value("DocPerm", {"parent": doctype, "role": role, "permlevel": 0},
	                           ["read", "write", "create", "delete", "submit", "cancel"], as_dict=True)


class TestSiteKind(UnitTestCase):
	def test_live_unless_the_site_says_sandbox(self):
		self.assertEqual(site_kind({}), "live")
		self.assertEqual(site_kind({"lantav_site_kind": ""}), "live")
		self.assertEqual(site_kind({"lantav_site_kind": "live"}), "live")
		self.assertEqual(site_kind({"lantav_site_kind": "test"}), "live")
		self.assertEqual(site_kind({"lantav_site_kind": "sandbox"}), "sandbox")
		self.assertEqual(site_kind({"lantav_site_kind": " Sandbox "}), "sandbox")


class TestRoleLimits(UnitTestCase):
	"""15 Apps Rule Book C3 (0.5.0): live = AI Reader + AI Drafter roles only; sandbox = also test roles, ending within 24 h."""

	def test_ai_roles_allowed_on_both_sites(self):
		for site in ("live", "sandbox"):
			self.assertIsNone(role_refusal(ROLE_AI_READER, None, site, NOW))
			self.assertIsNone(role_refusal("AI Drafter - Sales", None, site, NOW))
			self.assertIsNone(role_refusal("AI Drafter - Accounts", _in(3), site, NOW))

	def test_test_roles_refused_on_live(self):
		for role in SANDBOX_TEST_ROLES:
			self.assertIsNotNone(role_refusal(role, _in(2), "live", NOW), role)

	def test_test_roles_in_sandbox_need_an_end_within_24_hours(self):
		for role in SANDBOX_TEST_ROLES:
			self.assertIsNone(role_refusal(role, _in(6), "sandbox", NOW), role)
			self.assertIsNone(role_refusal(role, _in(MAX_TEST_HOURS), "sandbox", NOW), role)
			self.assertIsNotNone(role_refusal(role, None, "sandbox", NOW), f"{role} without an end")
			self.assertIsNotNone(role_refusal(role, _in(MAX_TEST_HOURS + 1), "sandbox", NOW), f"{role} over 24 h")

	def test_past_end_refused(self):
		self.assertIsNotNone(role_refusal(ROLE_AI_READER, _in(-1), "live", NOW))
		self.assertIsNotNone(role_refusal("Sales User", NOW, "sandbox", NOW))

	def test_admin_and_system_roles_never(self):
		for role in ("System Manager", "Administrator", "Accounts Manager", "Workspace Manager", "All", "Guest",
		             ROLE_AI_REQUESTER):
			for site in ("live", "sandbox"):
				self.assertIsNotNone(role_refusal(role, _in(1), site, NOW), f"{role} on {site}")

	def test_any_other_role_refused(self):
		for role in ("Blogger", "Employee", "HR User", "Maintenance User", ""):
			for site in ("live", "sandbox"):
				self.assertIsNotNone(role_refusal(role, _in(1), site, NOW), f"{role!r} on {site}")


class TestRecords(UnitTestCase):
	def test_records_exist(self):
		for dt in (REQUEST, ROLE_GRANT, ACCESS_LOG):
			self.assertTrue(frappe.db.exists("DocType", dt), dt)
		self.assertTrue(frappe.db.exists("Role", ROLE_AI_REQUESTER))

	def test_ai_may_only_ask(self):
		r = _perm(REQUEST, ROLE_AI_REQUESTER)
		self.assertTrue(r and r.read and r.create, "AI Requester must be able to make a request")
		self.assertFalse(r.write or r.delete or r.submit or r.cancel, "AI Requester must not change or delete requests")
		for dt in (ROLE_GRANT, ACCESS_LOG):
			r = _perm(dt, ROLE_AI_REQUESTER)
			self.assertTrue(r and r.read, dt)
			self.assertFalse(r.write or r.create or r.delete, f"AI Requester on {dt} must only read")

	def test_nobody_deletes_or_edits_the_history(self):
		for dt in (REQUEST, ROLE_GRANT, ACCESS_LOG):
			for row in frappe.get_all("DocPerm", filters={"parent": dt}, fields=["role", "delete"]):
				self.assertFalse(row.delete, f"{row.role} may delete {dt}")
		for row in frappe.get_all("DocPerm", filters={"parent": ACCESS_LOG}, fields=["role", "write", "create"]):
			self.assertFalse(row.write or row.create, f"{row.role} may change {ACCESS_LOG}")
		self.assertFalse(frappe.db.exists("Custom DocPerm", {"parent": ["in", [REQUEST, ROLE_GRANT, ACCESS_LOG]]}))

	def test_request_records_never_given_through_ai_access(self):
		for dt in (REQUEST, ROLE_GRANT, ACCESS_LOG):
			self.assertIsNotNone(refusal_reason(dt), dt)

	def test_only_the_owner_decides(self):
		# approve / reject / remove now refuse anyone without System Manager BEFORE reading anything (nothing is changed)
		who = ai_user() if frappe.db.exists("User", ai_user()) else "Guest"
		before = frappe.session.user
		try:
			frappe.set_user(who)
			for call in (lambda: approve("AIR-NONE"), lambda: reject("AIR-NONE"), lambda: remove_now("AIG-NONE")):
				self.assertRaises(frappe.PermissionError, call)
		finally:
			frappe.set_user(before)

	def test_role_end_check_is_scheduled(self):
		self.assertIn("amv_core.amv_ai_approvals.ai_requests.check_roles", frappe.get_hooks("scheduler_events").get("all", []))
		# run 2: also on use, because the sandbox's scheduler is off
		self.assertIn("amv_core.amv_ai_approvals.ai_requests.check_roles_on_request", frappe.get_hooks("before_request"))

	def test_no_ended_role_left_active(self):
		# the role check has run at the migrate (and on every use since): no active grant is past its end time
		# run 2 lesson: Frappe's "<=" on a date field counts an EMPTY date as the oldest date, so "until done" roles matched
		late = frappe.get_all(ROLE_GRANT, filters=[["status", "=", "Active"], ["until", "is", "set"],
		                                           ["until", "<=", frappe.utils.now_datetime()]], pluck="role")
		self.assertEqual(late, [], f"ended roles still active: {late}")


class TestAIRolesNow(UnitTestCase):
	def test_every_role_of_the_ai_user_is_listed(self):
		# true after the role check has run once (the sandbox script runs it before the tests; then the scheduler)
		user = ai_user()
		if not frappe.db.exists("User", user):
			self.skipTest("no AI user on this site")
		held = user_roles(user) - NOT_LISTED
		listed = set(frappe.get_all(ROLE_GRANT, filters={"user": user, "status": "Active"}, pluck="role"))
		self.assertEqual(held, listed)


class TestApprovalsMenu(UnitTestCase):
	def _menu(self):
		items = frappe.get_all("Sidebar Item", filters={"parent": AI_APPROVALS, "parenttype": "Sidebar"},
		                       fields=["type", "label"], order_by="idx")
		order, seen, section = [], {}, None
		for i in items:
			if i.type == "Section Break":
				section = i.label
				order.append(section)
				continue
			seen.setdefault(section, []).append(i.label)
		return order, seen

	def test_menu_order_and_rows(self):
		order, seen = self._menu()
		self.assertEqual(order[:3], ["Access requests", "Products", "Drafts for approval"])  # 0.6.0: + Products
		self.assertEqual(order[-1], "Settings")
		self.assertEqual(seen.get("Access requests"), [p[0] for p in access_parts()] + [ALL_REQUESTS[0]])
		self.assertEqual(seen.get("Settings"), [s[0] for s in settings_links()])

	def test_every_new_record_type_has_a_doctype_row(self):
		# 0.5.0 run 1 (owner): a request opened inside the AMV Core menu - Frappe keeps Approvals open only for types it links to
		linked = set(frappe.get_all("Sidebar Item", filters={"parent": AI_APPROVALS, "parenttype": "Sidebar", "link_type": "DocType"},
		                            pluck="link_to"))
		for dt in (REQUEST, ROLE_GRANT, ACCESS_LOG):
			self.assertIn(dt, linked, f"Approvals menu has no DocType row for {dt}")

	def test_access_cards_on_the_dashboard(self):
		linked = set(frappe.get_all("Workspace Number Card", filters={"parent": AI_APPROVALS}, pluck="number_card_name"))
		for _label, _icon, card, _f, _url in access_parts():
			self.assertIn(card, linked)
			self.assertEqual(frappe.db.get_value("Number Card", card, "document_type"), REQUEST)
