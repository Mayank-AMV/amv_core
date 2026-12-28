"""Applies the "AI Access" settings page: area roles, their draft rights, and the approvals pages - all from ONE table.

Rights are set with ERPNext's own permission functions (as the Role Permissions Manager does). add_permission() first copies the
doctype's standard rows into custom rows, so nobody loses access. Rules that never change, whatever the table says:
- an AI role never gets submit, cancel or delete (forced off on every AI role row on every apply);
- a removed row switches write / create / amend off for that role (it keeps reading) - no rights row is ever deleted;
- only entry types with a Submit step, and never rights / users / settings / code types; 0.6.0: also types with a lock of their own
  (Customer: the AI may only make new ones, which wait switched off until the owner approves - amv_selling/customer.py);
- 0.3.1: each area role also READS the lists its entry types point to (Supplier, Item, Warehouse ...) - read only, never rights,
  settings or personal / HR data; a read row someone widens loses write / create / amend again at the next apply.
"""

import re

import frappe
from frappe.permissions import add_permission, update_permission_property
from frappe.utils import now_datetime

from amv_core.amv_ai_approvals.constants import (
	AI_DRAFTER_NEVER,
	AI_DRAFTER_RIGHTS,
	AI_NEW_ONLY_RIGHTS,
	DEFAULT_AI_USER,
	DRAFTER_PREFIX,
	NEVER_TYPES,
	OLD_DRAFTER_ROLE,
	OWN_LOCK_TYPES,
	PRIVATE_MODULES,
	PRIVATE_TYPES,
	REVOKE_ON_REMOVE,
	ROLE_AI_READER,
	ROLE_AI_REQUESTER,
	SEED_RULES,
)
from amv_core.amv_ai_approvals.ai_page import ensure_ai_page
from amv_core.amv_ai_approvals.area_page import ensure_areas, types_on_area_pages

SETTINGS = "AI Access Settings"


def clean_area(area):
	"""'  sales ' -> 'Sales'; '' if it holds anything but letters, digits, spaces and '&'."""
	area = re.sub(r"\s+", " ", (area or "").strip())
	if not area or not re.fullmatch(r"[A-Za-z0-9 &]{1,40}", area):
		return ""
	return area[0].upper() + area[1:]


def drafter_role(area):
	return DRAFTER_PREFIX + area


def is_ai_drafter_role(role):
	return role == OLD_DRAFTER_ROLE or (role or "").startswith(DRAFTER_PREFIX)


def rights_of(doctype):
	"""What an AI role gets on an entry type of the table."""
	return AI_NEW_ONLY_RIGHTS if doctype in OWN_LOCK_TYPES else AI_DRAFTER_RIGHTS


def refusal_reason(doctype):
	"""Why an entry type may not be given to the AI, or None if it may."""
	if not doctype or not frappe.db.exists("DocType", doctype):
		return "no such entry type."
	if doctype in NEVER_TYPES:
		return "rights, users, settings and code are never given to the AI."
	meta = frappe.get_meta(doctype)
	if meta.istable or meta.issingle:
		return "it is a table inside another entry or a single settings page."
	if not meta.is_submittable and doctype not in OWN_LOCK_TYPES:
		return "it has no Submit step, so an AI change would be live at once (such types need their own lock - a later release)."
	return None


def read_refusal(doctype):
	"""Why an area role may NOT read a list its entries point to, or None if it may (0.3.1)."""
	if not doctype or not frappe.db.exists("DocType", doctype):
		return "no such list."
	if doctype in NEVER_TYPES or doctype in PRIVATE_TYPES:
		return "rights, users, settings, code and personal data are never opened to the AI."
	meta = frappe.get_meta(doctype)
	if meta.istable or meta.issingle:
		return "a table inside another entry or a single settings page."
	if meta.module in PRIVATE_MODULES:
		return "HR / payroll data is personal."
	return None


def linked_types(doctype):
	"""Every list an entry type (and the tables inside it) points to, that its area role may read. Fields that can point to a
	Customer, Supplier ... (party_type + party) add the site's Party Types. Personal and settings types are left out."""
	meta = frappe.get_meta(doctype)
	metas = [meta] + [frappe.get_meta(df.options) for df in meta.get_table_fields() if df.options]
	found = set()
	for m in metas:
		found.update(df.options for df in m.get_link_fields() if df.options)
		if m.has_field("party_type") and frappe.db.exists("DocType", "Party Type"):
			found.update(frappe.get_all("Party Type", pluck="name"))
	return sorted(t for t in found if t != doctype and read_refusal(t) is None)


def _grant_read(doctype, role):
	"""A READ-only row for the role (ERPNext's add_permission makes a read row). An existing row of the role is left as it is."""
	if _ai_row(doctype, role):
		return False
	add_permission(doctype=doctype, role=role, permlevel=0)
	return True


def _ensure_role(role):
	if not frappe.db.exists("Role", role):
		frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": 1}).insert(ignore_permissions=True)
		return True
	return False


def _is_app_doctype(doctype):
	module = frappe.db.get_value("DocType", doctype, "module")
	return frappe.db.get_value("Module Def", module, "app_name") == "amv_core"


def _keep_standard_rows(doctype):
	"""amv_core's own doctypes: once they hold custom rows, a role added later to the doctype file would be ignored. Copy any
	standard row that has no custom twin, so a new role in the file still gets in (existing custom rows are not changed)."""
	if not frappe.db.exists("Custom DocPerm", {"parent": doctype}):
		return []
	have = {(r.role, r.permlevel, r.if_owner) for r in frappe.get_all(
		"Custom DocPerm", filters={"parent": doctype}, fields=["role", "permlevel", "if_owner"])}
	added = []
	for row in frappe.get_all("DocPerm", filters={"parent": doctype}, fields=["*"]):
		if (row.role, row.permlevel, row.if_owner) in have:
			continue
		doc = frappe.new_doc("Custom DocPerm")
		for k, v in row.items():
			if k not in ("name", "parent", "parenttype", "parentfield", "doctype", "creation", "modified", "owner",
			             "modified_by", "idx", "docstatus"):
				doc.set(k, v)
		doc.update({"parent": doctype, "parenttype": "DocType", "parentfield": "permissions"})
		doc.insert(ignore_permissions=True)
		added.append(f"{doctype}: kept standard right of {row.role}")
	return added


def _ai_row(doctype, role):
	return frappe.db.get_value(
		"Custom DocPerm", {"parent": doctype, "role": role, "permlevel": 0, "if_owner": 0},
		list(AI_DRAFTER_RIGHTS + AI_DRAFTER_NEVER), as_dict=True,
	)


def _set(doctype, role, right, value):
	update_permission_property(doctype=doctype, role=role, permlevel=0, ptype=right, value=value)


def _grant(doctype, role):
	changed = []
	# copies the standard rows first. 0.4.2: called only when the role has no row yet - for an existing row Frappe pops up
	# "Rule for this doctype, role, permlevel and if-owner combination already exists" on every save of the page
	if not _ai_row(doctype, role):
		add_permission(doctype=doctype, role=role, permlevel=0)
	row = _ai_row(doctype, role) or {}
	for right in rights_of(doctype):
		if not row.get(right):
			_set(doctype, role, right, 1)
			changed.append(f"{doctype}: {role} may {right}")
	return changed


def _enforce_lock_and_revoke(allowed_pairs):
	"""On EVERY AI drafter row of the site: submit / cancel / delete off; rows no longer in the table lose write/create/amend."""
	changed = []
	rows = frappe.get_all("Custom DocPerm", filters={"permlevel": 0, "if_owner": 0},
	                      fields=["parent", "role"] + list(AI_DRAFTER_NEVER + REVOKE_ON_REMOVE))
	for r in rows:
		if not is_ai_drafter_role(r.role):
			continue
		for right in AI_DRAFTER_NEVER:
			if r.get(right):
				_set(r.parent, r.role, right, 0)
				changed.append(f"{r.parent}: {r.role} - {right} switched OFF (never allowed)")
		listed = (r.parent, r.role) in allowed_pairs
		if not listed or r.parent in OWN_LOCK_TYPES:
			for right in REVOKE_ON_REMOVE:
				if r.get(right) and not (listed and right in rights_of(r.parent)):
					_set(r.parent, r.role, right, 0)
					changed.append(f"{r.parent}: {r.role} - {right} switched off ({'only new ones' if listed else 'not in the table'})")
	return changed


def apply_settings(settings):
	report = []
	for fixed_role in (ROLE_AI_READER, ROLE_AI_REQUESTER):
		if _ensure_role(fixed_role):
			report.append(f"role {fixed_role} made")
	allowed, touched = set(), set()
	for row in settings.rules:
		role = drafter_role(row.area)
		if _ensure_role(role):
			report.append(f"role {role} made")
		if refusal_reason(row.entry_type):
			report.append(f"{row.entry_type}: skipped - {refusal_reason(row.entry_type)}")
			continue
		report += _grant(row.entry_type, role)
		allowed.add((row.entry_type, role))
		touched.add(row.entry_type)
	# 0.3.1: each area role reads the lists its entry types point to (read only; the lock below still runs on every AI row)
	opened = {}
	for entry_type, role in sorted(allowed):
		for dt in linked_types(entry_type):
			if (dt, role) in allowed:
				continue
			if _grant_read(dt, role):
				opened.setdefault(role, []).append(dt)
			touched.add(dt)
	for role, types in opened.items():
		report.append(f"{role} may now READ (lists its entries point to): {', '.join(sorted(set(types)))}")
	for dt in touched:
		if _is_app_doctype(dt):
			report += _keep_standard_rows(dt)
	report += _enforce_lock_and_revoke(allowed)
	frappe.clear_cache()  # rights are cached per doctype and per user; applying is rare, so clear all
	approval_types = [
		row.entry_type
		for row in settings.rules
		if row.show_on_approvals and (row.entry_type, drafter_role(row.area)) in allowed and row.entry_type not in OWN_LOCK_TYPES
	]
	user = settings.ai_user or DEFAULT_AI_USER
	report += ensure_areas(user)  # 0.6.0: each area's own page first; what is approved there is not on AI Approvals
	report += ensure_ai_page(approval_types, user, types_on_area_pages())
	frappe.db.set_single_value(
		SETTINGS, {"last_applied": now_datetime(), "apply_report": "\n".join(report)[:5000]}, update_modified=False
	)
	return report


def seed_and_apply():
	"""after_migrate: fill the first rows once on a site that never had any, then apply the table."""
	settings = frappe.get_single(SETTINGS)
	if not settings.seeded and not settings.rules:
		settings.ai_user = settings.ai_user or DEFAULT_AI_USER
		for area, dt in SEED_RULES:
			if frappe.db.exists("DocType", dt):
				settings.append("rules", {"area": area, "entry_type": dt, "show_on_approvals": 1})
	settings.seeded = 1
	settings.flags.in_apply = True  # save without the page's own apply + message; applied right below
	settings.save(ignore_permissions=True)
	return apply_settings(settings)
