"""0.5.0 - the AI ASKS, the owner decides (owner 9 Dec 2026, Lantav 15 Apps Rule Book C3).

The AI user can only make an "AI Request": add or remove an entry type on the AI Access page, or give or remove a role on its own
user. The owner (System Manager) approves or rejects it on the Approvals page; on approval the app makes the change itself, with
the same functions the owner would use by hand. Fixed limits, whatever a request or an approval says:
- only the AI user named on the AI Access page - never another user;
- LIVE (every site that does not say it is the sandbox): only "AI Reader" and the "AI Drafter - <area>" roles;
- SANDBOX (site setting lantav_site_kind = sandbox): also the test roles in constants.py, always ending within 24 hours;
- never an admin role; entry types follow the AI Access page's own rules (Submit step, never rights / settings / code).
Every role the AI user holds is listed in "AI Role Grant" (AI roles now) - including roles ticked by hand, found on each check;
at its end time a role is removed by the scheduler. Every step is written to "AI Access Log" (Access history).
"""

import frappe
from frappe.utils import add_to_date, get_datetime, now_datetime

from amv_core.amv_ai_approvals.ai_access import SETTINGS, clean_area, drafter_role, refusal_reason
from amv_core.amv_ai_approvals.constants import (
	ACCESS_LOG,
	ADMIN_ROLES,
	DEFAULT_AI_USER,
	DRAFTER_PREFIX,
	KIND_ADD_TYPE,
	KIND_GIVE_ROLE,
	KIND_REMOVE_ROLE,
	KIND_REMOVE_TYPE,
	MAX_TEST_HOURS,
	REQUEST,
	ROLE_AI_READER,
	ROLE_AI_REQUESTER,
	ROLE_GRANT,
	SANDBOX_TEST_ROLES,
	SITE_KIND_KEY,
)

try:  # roles every user has by itself - never listed, never removed
	from frappe.permissions import AUTOMATIC_ROLES
except ImportError:  # pragma: no cover
	AUTOMATIC_ROLES = ("Administrator", "Guest", "All", "Desk User")
NOT_LISTED = set(AUTOMATIC_ROLES) | {ROLE_AI_REQUESTER}


# ---------- the fixed limits (pure: no database, so the tests can check every case) ----------

def site_kind(conf=None):
	"""'sandbox' only when the site says so; anything else is treated as 'live' (the safer side)."""
	conf = frappe.conf if conf is None else conf
	return "sandbox" if (conf.get(SITE_KIND_KEY) or "").strip().lower() == "sandbox" else "live"


def is_ai_role(role):
	return role == ROLE_AI_READER or (role or "").startswith(DRAFTER_PREFIX)


def role_refusal(role, until, site, now):
	"""Why the AI user may NOT be given this role until this time on this kind of site, or None if it may."""
	if not role:
		return "no role named."
	if role in ADMIN_ROLES or role in AUTOMATIC_ROLES or role == ROLE_AI_REQUESTER:
		return "admin and system roles are never given through a request."
	until = get_datetime(until) if until else None
	if until and until <= now:
		return "the end time has already passed."
	if is_ai_role(role):
		return None
	if role in SANDBOX_TEST_ROLES:
		if site != "sandbox":
			return "test roles are given only in the sandbox; live allows AI Reader and AI Drafter roles only."
		if not until:
			return f"a test role must have an end time (at most {MAX_TEST_HOURS} hours)."
		if until > add_to_date(now, hours=MAX_TEST_HOURS):
			return f"a test role may last at most {MAX_TEST_HOURS} hours."
		return None
	return "only AI Reader, AI Drafter roles" + (" and the sandbox test roles" if site == "sandbox" else "") + " may be asked for."


# ---------- helpers ----------

def ai_user():
	return frappe.db.get_single_value(SETTINGS, "ai_user") or DEFAULT_AI_USER


def user_roles(user):
	return set(frappe.get_all("Has Role", filters={"parent": user, "parenttype": "User"}, pluck="role"))


def log(action, role=None, entry_type=None, request=None, detail=""):
	by = "Administrator" if frappe.flags.amv_app_step else frappe.session.user  # the app's own checks are not the visitor's doing
	frappe.get_doc({
		"doctype": ACCESS_LOG, "logged_on": now_datetime(), "action": action, "by_user": by,
		"role": role, "entry_type": entry_type, "request": request, "detail": (detail or "")[:5000],
	}).insert(ignore_permissions=True)


def _active_grants(role=None):
	filters = {"status": "Active", "user": ai_user()}
	if role:
		filters["role"] = role
	return frappe.get_all(ROLE_GRANT, filters=filters, fields=["name", "role", "until"])


def _end_grant(name, how):
	frappe.db.set_value(ROLE_GRANT, name, {"status": "Ended", "ended_on": now_datetime(), "ended_how": how})


def _take_role(role, how, request=None):
	"""Remove the role from the AI user (if held) and end its grants."""
	user = ai_user()
	if role in user_roles(user):
		doc = frappe.get_doc("User", user)
		doc.flags.ignore_permissions = True
		doc.remove_roles(role)
	for g in _active_grants(role):
		_end_grant(g.name, how)
	log("Role removed", role=role, request=request, detail=how)


def _give_role(role, until, source, request=None):
	user = ai_user()
	if role not in user_roles(user):
		doc = frappe.get_doc("User", user)
		doc.flags.ignore_permissions = True
		doc.add_roles(role)
	grants = _active_grants(role)
	if grants:  # already held: the new end time replaces the old one
		frappe.db.set_value(ROLE_GRANT, grants[0].name, {"until": until, "source": source, "request": request})
	else:
		frappe.get_doc({"doctype": ROLE_GRANT, "role": role, "user": user, "status": "Active", "until": until,
		                "source": source, "request": request}).insert(ignore_permissions=True)
	log("Role given", role=role, request=request, detail=f"{source}; until {until or 'done'}")


# ---------- checks when a request is made ----------

def check_request(doc):
	"""Fills the fixed fields and refuses anything outside the limits. Called by AI Request.validate."""
	if doc.is_new():
		# whatever the maker sent: a new request is always Waiting, undecided, by the current user, on this site
		doc.status, doc.decided_by, doc.decided_on, doc.result = "Waiting", None, None, None
		doc.requested_by, doc.requested_on = frappe.session.user, now_datetime()
		doc.site_kind = site_kind()
	elif doc.flags.in_decision:
		return  # the decision itself: checked in approve() before any change (after it, "already on the page" would be true)
	else:
		before = doc.get_doc_before_save()
		if before and before.status != "Waiting":
			frappe.throw("This request is already decided and cannot be changed - make a new request.")
		if before and doc.status != before.status:
			frappe.throw("The status changes only through Approve or Reject.")
	if not (doc.reason or "").strip():
		frappe.throw("Say why - the reason is required.")
	reason = request_refusal(doc)
	if reason:
		frappe.throw(f"{doc.kind}: {reason}", title="Not allowed")


def request_refusal(doc, now=None):
	now = now or now_datetime()
	if doc.kind == KIND_ADD_TYPE:
		doc.area = clean_area(doc.area)
		if not doc.area:
			return "Area may hold only letters, digits, spaces and '&'."
		why = refusal_reason(doc.entry_type)
		if why:
			return f"{doc.entry_type or 'no entry type'} cannot be given to the AI - {why}"
		if any(r.entry_type == doc.entry_type for r in frappe.get_single(SETTINGS).rules):
			return f"{doc.entry_type} is already on the AI Access page."
		doc.role, doc.until = None, None
		return None
	if doc.kind == KIND_REMOVE_TYPE:
		if not any(r.entry_type == doc.entry_type for r in frappe.get_single(SETTINGS).rules):
			return f"{doc.entry_type or 'no entry type'} is not on the AI Access page."
		doc.role, doc.until, doc.area = None, None, None
		return None
	if doc.kind == KIND_GIVE_ROLE:
		if not doc.role or not frappe.db.exists("Role", doc.role):
			return "no such role."
		doc.entry_type, doc.area = None, None
		return role_refusal(doc.role, doc.until, site_kind(), now)
	if doc.kind == KIND_REMOVE_ROLE:
		if doc.role in NOT_LISTED or doc.role in ADMIN_ROLES:
			return "this role is not handled by requests."
		if doc.role not in user_roles(ai_user()):
			return f"the AI user does not hold {doc.role or 'that role'}."
		doc.entry_type, doc.area, doc.until = None, None, None
		return None
	return "unknown kind."


# ---------- the owner's buttons ----------

def _decide(name, status, result):
	doc = frappe.get_doc(REQUEST, name)
	doc.status, doc.decided_by, doc.decided_on, doc.result = status, frappe.session.user, now_datetime(), result[:5000]
	doc.flags.in_decision = True
	doc.save(ignore_permissions=True)
	return doc


@frappe.whitelist()
def approve(name):
	frappe.only_for("System Manager")
	doc = frappe.get_doc(REQUEST, name)
	if doc.status != "Waiting":
		frappe.throw(f"{name} is already {doc.status}.")
	why = request_refusal(doc)  # checked again now: the site, the clock or the page may have changed since it was asked
	if why:
		frappe.throw(f"Cannot approve - {why} Reject it instead.", title="Not allowed")
	if doc.kind in (KIND_ADD_TYPE, KIND_REMOVE_TYPE):
		settings = frappe.get_single(SETTINGS)
		if doc.kind == KIND_ADD_TYPE:
			settings.append("rules", {"area": doc.area, "entry_type": doc.entry_type,
			                          "show_on_approvals": doc.show_on_approvals})
		else:
			settings.rules = [r for r in settings.rules if r.entry_type != doc.entry_type]
		settings.flags.in_apply = True  # no pop-up of the page itself; applied right below
		settings.save(ignore_permissions=True)
		from amv_core.amv_ai_approvals.ai_access import apply_settings
		result = "\n".join(apply_settings(settings)) or "Nothing to change."
		log(f"Entry type {'added' if doc.kind == KIND_ADD_TYPE else 'removed'}", entry_type=doc.entry_type,
		    request=name, detail=(f"area {doc.area} ({drafter_role(doc.area)}); " if doc.area else "") + doc.reason)
	elif doc.kind == KIND_GIVE_ROLE:
		_give_role(doc.role, doc.until, f"request {name}", request=name)
		result = f"{doc.role} given to {ai_user()} until {doc.until or 'done'}."
	else:
		_take_role(doc.role, f"request {name}", request=name)
		result = f"{doc.role} removed from {ai_user()}."
	_decide(name, "Approved", result)
	log("Request approved", role=doc.role, entry_type=doc.entry_type, request=name, detail=doc.reason)
	return result


@frappe.whitelist()
def reject(name, note=None):
	frappe.only_for("System Manager")
	doc = frappe.get_doc(REQUEST, name)
	if doc.status != "Waiting":
		frappe.throw(f"{name} is already {doc.status}.")
	result = "Rejected" + (f": {note}" if note else ".")
	_decide(name, "Rejected", result)
	log("Request rejected", role=doc.role, entry_type=doc.entry_type, request=name, detail=note or "")
	return result


@frappe.whitelist()
def remove_now(grant):
	frappe.only_for("System Manager")
	g = frappe.get_doc(ROLE_GRANT, grant)
	if g.status != "Active":
		frappe.throw(f"{g.role} is already ended.")
	_take_role(g.role, "Remove now (owner)")
	return f"{g.role} removed from {g.user}."


# ---------- the scheduler: end times + the list kept true ----------

CHECKED_KEY = "amv_core:ai_roles_checked"


def check_roles_on_request():
	"""0.5.0 run 2 (hooks.py before_request): the same check at most once a minute while anyone uses the site - the SANDBOX runs
	with the scheduler OFF (15 Apps C2), so the timer alone never removed a test role there (found 9 Dec 2026, run 1). An ended
	role is so removed before the AI's next call is handled, with or without the scheduler. Never stops a request."""
	try:
		if frappe.cache.get_value(CHECKED_KEY):
			return
		frappe.cache.set_value(CHECKED_KEY, 1, expires_in_sec=60)
		check_roles()
	except Exception:
		frappe.db.rollback()
		frappe.log_error(title="amv_core: AI roles check on request failed")


def check_roles():
	"""Every few minutes (hooks.py) and on requests (above): remove roles whose end time has passed; list roles ticked or
	unticked by hand."""
	if not frappe.db.exists("DocType", ROLE_GRANT):
		return
	before = frappe.flags.amv_app_step
	frappe.flags.amv_app_step = True
	try:
		_check_roles()
	finally:
		frappe.flags.amv_app_step = before


def _check_roles():
	user = ai_user()
	if not frappe.db.exists("User", user):
		return
	now = now_datetime()
	for g in _active_grants():
		if g.until and get_datetime(g.until) <= now:
			_take_role(g.role, "end time reached - removed by the app")
	held = user_roles(user) - NOT_LISTED
	listed = {g.role: g.name for g in _active_grants()}
	for role in sorted(held - set(listed)):
		frappe.get_doc({"doctype": ROLE_GRANT, "role": role, "user": user, "status": "Active", "until": None,
		                "source": "ticked by hand (found by the app)"}).insert(ignore_permissions=True)
		log("Role found", role=role, detail="ticked by hand on the user - now listed")
	for role, name in listed.items():
		if role not in held:
			_end_grant(name, "unticked by hand (found by the app)")
			log("Role gone", role=role, detail="unticked by hand on the user")
	frappe.db.commit()
