"""0.4.0 (after the doctype files are synced): every SUBMITTED Capital Contribution / Drawings that still carries its own ledger
lines gets a linked Journal Entry, so Bank Reconciliation sees it too. For each one: its own ledger lines are reversed by ERPNext
(make_reverse_gl_entries - both the old lines and the reversal are marked cancelled, so balances and reports do not change), then
the same lines are posted through a Journal Entry with the same date. Reference No.: the one on the document, else the bank id
found in Remarks (e.g. "INFT FJP0114027"), else "<doctype> <name>" (it can be corrected on the Journal Entry before reconciling).
Also fills the naming series field of renamed Capital Contributions. Safe to run twice."""

import frappe
from erpnext.accounts.general_ledger import make_reverse_gl_entries

from amv_core.amv_capital.services import capital_contribution as cc_service
from amv_core.amv_capital.services import drawings as drawings_service
from amv_core.amv_capital.services.journal import create_linked_journal_entry, default_remark, utr_from_remarks

TYPES = {
	"Capital Contribution": (cc_service.get_account_entries, "received_in", "capital from"),
	"Drawings": (drawings_service.get_account_entries, "paid_from", "drawing by"),
}


def execute():
	done = []
	for dt, (entries, bank_field, verb) in TYPES.items():
		names = frappe.get_all(dt, filters={"docstatus": 1, "journal_entry": ["is", "not set"]}, pluck="name", order_by="creation")
		for name in names:
			if not frappe.db.exists("GL Entry", {"voucher_type": dt, "voucher_no": name, "is_cancelled": 0}):
				continue
			doc = frappe.get_doc(dt, name)
			ref = (doc.get("reference_no") or "").strip() or utr_from_remarks(doc.remarks) or f"{dt} {name}"
			doc.db_set({"reference_no": ref, "reference_date": doc.get("reference_date") or doc.posting_date}, update_modified=False)
			doc.reload()
			make_reverse_gl_entries(voucher_type=dt, voucher_no=name)
			je = create_linked_journal_entry(doc, entries(doc), doc.get(bank_field), default_remark(doc, verb))
			done.append(f"{dt} {name} -> {je} (ref {ref})")
	frappe.db.sql(
		"update `tabCapital Contribution` set naming_series = 'CC-.YYYY.-.#####' where ifnull(naming_series, '') = ''"
	)
	print("amv_core 0.4.0: linked Journal Entries made: " + ("; ".join(done) if done else "none needed"))
