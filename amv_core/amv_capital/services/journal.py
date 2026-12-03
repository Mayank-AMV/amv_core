"""Linked Journal Entry (0.4.0): Capital Contribution and Drawings post through an ERPNext Journal Entry instead of writing ledger
lines themselves, so ERPNext's Bank Reconciliation Tool, the General Ledger's "against" column, accounting dimensions and every
standard report see the partners' money like any other bank movement. The document keeps the link (field journal_entry); a
submitted document protects its Journal Entry (ERPNext refuses to cancel a document another submitted one links to), and cancelling
the document cancels its Journal Entry."""

import re

import frappe
from frappe.utils import flt

UTR_PATTERN = re.compile(
	r"\b(?:NEFT|RTGS|IMPS|INFT|UPI|UTR|CHQ|CHEQUE)[\s:/#-]*([A-Z0-9][A-Z0-9/-]{5,30})\b", re.IGNORECASE
)


def voucher_type_for(account_type):
	"""Bank account -> Bank Entry (ERPNext then asks for Reference No. + Date and the entry appears in Bank Reconciliation);
	Cash account -> Cash Entry. Pure function (tests/test_journal.py)."""
	return "Bank Entry" if account_type == "Bank" else "Cash Entry"


def utr_from_remarks(remarks):
	"""The bank's transaction id typed into Remarks before 0.4.0 had a Reference No. field, e.g. "INFT ABC0012345" -> "ABC0012345".
	Returns None when nothing looks like one. Pure function (tests/test_journal.py)."""
	m = UTR_PATTERN.search(remarks or "")
	return m.group(1).upper() if m else None


def default_remark(doc, verb):
	ref = f", ref {doc.reference_no}" if doc.get("reference_no") else ""
	text = f"{doc.doctype} {doc.name}: {verb} {doc.partner}{ref}"
	return f"{text} - {doc.remarks}" if doc.get("remarks") else text


def create_linked_journal_entry(doc, rows, bank_account, remark, voucher_type=None):
	"""Make + submit the Journal Entry for doc and store its name on doc.journal_entry. rows = [{"account", "debit"|"credit"}].
	bank_account decides Bank Entry / Cash Entry; without one (wave 3: interest + remuneration) give voucher_type."""
	je = frappe.new_doc("Journal Entry")
	if voucher_type:
		je.voucher_type = voucher_type
	else:
		je.voucher_type = voucher_type_for(frappe.db.get_value("Account", bank_account, "account_type"))
	je.company = doc.company
	je.posting_date = doc.posting_date
	je.cheque_no = doc.get("reference_no") or None
	je.cheque_date = doc.get("reference_date") or (doc.posting_date if doc.get("reference_no") else None)
	je.user_remark = remark
	je.mode_of_payment = doc.get("mode_of_payment") or None  # 0.4.0: the form's Mode of Payment reaches the ledger entry
	je.title = f"{doc.doctype} {doc.name}"
	for row in rows:
		je.append(
			"accounts",
			{
				"account": row["account"],
				"debit_in_account_currency": flt(row.get("debit")),
				"credit_in_account_currency": flt(row.get("credit")),
				"user_remark": remark,
			},
		)
	je.flags.ignore_permissions = True  # made by the system on the owner's submit; the AI Drafter cannot submit it
	je.insert()
	je.submit()
	doc.db_set("journal_entry", je.name, update_modified=False)
	return je.name


def cancel_linked_journal_entry(name):
	if not name or not frappe.db.exists("Journal Entry", name):
		return
	je = frappe.get_doc("Journal Entry", name)
	if je.docstatus == 1:
		je.flags.ignore_permissions = True
		je.cancel()
