"""AMV Products - the history (AMV Product Log) and the feed runs (PIM Feed Run). Written by the app only; never deleted.

Open lines (a correction, a flagged change, a refused line) wait on the Products page until they are closed there.
"""

import frappe
from frappe.utils import now_datetime

LOG = "AMV Product Log"
RUN = "PIM Feed Run"
CORRECTION, FLAG, REFUSED = "Correction", "Flagged change", "Refused line"
FACTS_MARK = "HSN and price: "  # a refused line of the price half; a good line of the PIM half does not close it
OPEN_KINDS = (CORRECTION, FLAG, REFUSED)
COUNTERS = ("made", "changed", "unchanged", "refused", "flagged")


def note(kind, detail, item=None, lantav_id=None):
	"""One history line. A flag or refusal already written with the same words is not written again (open or closed)."""
	detail = str(detail)[:1000]
	if kind in (FLAG, REFUSED):
		if frappe.db.exists(LOG, {"kind": kind, "lantav_id": lantav_id or "", "detail": detail, "status": "Open"}):
			return None
		if kind == FLAG and frappe.db.exists(LOG, {"kind": kind, "lantav_id": lantav_id or "", "detail": detail}):
			return None
	doc = frappe.get_doc({
		"doctype": LOG, "logged_on": now_datetime(), "kind": kind, "status": "Open" if kind in OPEN_KINDS else "Done",
		"item": item, "lantav_id": lantav_id or "", "by_user": frappe.session.user, "detail": detail,
	})
	return doc.insert(ignore_permissions=True).name


def close(name, answer):
	doc = frappe.get_doc(LOG, name)
	doc.update({"status": "Done", "closed_on": now_datetime(), "closed_by": frappe.session.user, "answer": answer})
	doc.save(ignore_permissions=True)


def close_refusals(lantav_id, facts=False):
	mark = ("like" if facts else "not like", FACTS_MARK + "%")
	for name in frappe.get_all(LOG, filters={"kind": REFUSED, "status": "Open", "lantav_id": lantav_id, "detail": mark}, pluck="name"):
		close(name, "Came through later")


def start(expected):
	now = now_datetime()
	return frappe.get_doc({"doctype": RUN, "started_on": now, "last_line_on": now, "expected": expected}).insert(
		ignore_permissions=True).name


def count(run, *counters):
	table = frappe.qb.DocType(RUN)
	query = frappe.qb.update(table).set(table.last_line_on, now_datetime()).where(table.name == run)
	for counter in counters:
		if counter not in COUNTERS:
			raise ValueError(counter)
		query = query.set(table[counter], table[counter] + 1)
	query.run()


def finish(run):
	frappe.db.set_value(RUN, run, "finished_on", now_datetime())
