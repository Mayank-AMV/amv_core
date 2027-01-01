"""The approvals pages and menus on this site's real ERPNext (only read)."""

import frappe
from frappe.tests import UnitTestCase

from amv_core.amv_ai_approvals.ai_page import OLD_NAME, PICTURE
from amv_core.amv_ai_approvals.area_page import LAYER, site_layer, types_on_area_pages
from amv_core.amv_ai_approvals.areas import all_areas
from amv_core.amv_ai_approvals.constants import AI_APPROVALS


class TestAreaPages(UnitTestCase):
	def test_one_line_right_above_its_place(self):
		from frappe.desk.doctype.sidebar.sidebar import resolve_sidebar

		for area in all_areas():
			items = resolve_sidebar(area.menu, "Administrator").items
			labels = [i.get("label") for i in items]
			self.assertEqual(labels.count(area.line), 1)
			at, pages = labels.index(area.line), [page for _label, page, _icon in area.pages]
			self.assertEqual([i.get("link_to") for i in items[at:at + 2 + len(pages)]], [area.page, *pages, area.above])
			for w in area.waiting:  # the first version's rows are gone
				self.assertNotIn(w.label, labels)

	def test_page(self):
		for area in all_areas():
			page = frappe.get_doc("Workspace", area.page)
			labels = [w.label for w in area.waiting]
			self.assertEqual((page.module, page.public, page.standard), (area.module, 1, 0))
			self.assertEqual([r.label for r in page.quick_lists], labels)
			self.assertEqual([r.number_card_name for r in page.number_cards], labels)
			for w in area.waiting:
				self.assertEqual(frappe.db.get_value("Number Card", w.label, "document_type"), w.doctype)

	def test_every_list_can_be_read(self):
		for area in all_areas():
			for row in frappe.get_doc("Workspace", area.page).quick_lists:
				filters = [f[:4] for f in frappe.parse_json(row.quick_list_filter)]
				frappe.get_list(row.document_type, filters=filters, limit_page_length=4)  # an unknown field would stop it

	def test_the_standard_menu_is_untouched_and_one_layer(self):
		for area in all_areas():
			labels = frappe.get_all("Sidebar Item", filters={"parent": area.menu, "parenttype": "Sidebar"}, pluck="label")
			self.assertFalse({area.line, *(label for label, _page, _icon in area.pages)} & set(labels))
			self.assertTrue(site_layer(area))
			self.assertEqual(frappe.db.count(LAYER, {"sidebar": area.menu, "user": ["in", ["", None]]}), 1)

	def test_types_are_approved_in_one_place(self):
		self.assertEqual(types_on_area_pages(), {w.doctype for area in all_areas() for w in area.waiting})


class TestAIApprovals(UnitTestCase):
	def test_the_old_name_is_gone(self):
		for doctype in ("Workspace", "Sidebar", "Desktop Icon"):
			self.assertTrue(frappe.db.exists(doctype, AI_APPROVALS), doctype)
			self.assertFalse(frappe.db.exists(doctype, OLD_NAME), doctype)

	def test_icon_opens_the_page_and_has_its_picture(self):
		icon = frappe.db.get_value("Desktop Icon", AI_APPROVALS, ["label", "link_to", "icon_image"], as_dict=True)
		self.assertEqual((icon.label, icon.link_to, icon.icon_image), (AI_APPROVALS, AI_APPROVALS, PICTURE))
		title = frappe.db.get_value("Sidebar", AI_APPROVALS, "title")
		self.assertEqual(title, AI_APPROVALS)
