"""A purchase bill as the page shows it (public/js/buying/bill_page.js draws exactly this). No database, no Frappe - so it can be tested anywhere."""

from decimal import Decimal

from amv_core.amv_buying.bill_rules import GST, WAITING, dec, inr, paisa, percent_off
from amv_core.amv_products.rules import pieces_in

NO_PDF = "PDF missing: no approval"


def named_now(rows, names):
	"""The lines under the name each item has today; a booked bill keeps the name of its day in its own rows. names = {item code: name}."""
	return [{**r, "item_name": names.get(r["item_code"]) or r["item_name"]} for r in rows]


def line_view(row, colour="", parts=()):
	"""item = our own name, its colour below it; bill_name = what the supplier calls it on this bill, seen in Buying only (owner 2 Jan 2027). parts = the codes inside a
	complete code: shown without a cost, the cost is divided in Stock only."""
	tax = sum(dec(row.get(f"lantav_bill_{t}")) for t in GST)
	qty = dec(row["qty"])
	return {
		"item": row["item_name"].removesuffix(f" ({colour})"), "colour": colour or "", "bill_name": row.get("lantav_bill_words") or "", "code": row["item_code"], "hsn": row.get("lantav_bill_hsn") or "", "order": row.get("lantav_order_no") or "",
		"packets": int(row.get("lantav_packets") or 0), "packet_codes": pieces_in(row.get("lantav_packet_codes")), "parts": list(parts),
		"role": row.get("lantav_role") or "", "belongs": row.get("lantav_belongs") or "",
		"mrp": float(row.get("lantav_mrp") or 0), "cpl": float(row.get("lantav_cpl") or 0),
		"kind": row.get("lantav_discount_kind") or "", "dealer_price": float(row.get("lantav_dealer_price") or 0),
		"dealer": float(row.get("lantav_dealer_percent") or 0), "extra": float(row.get("lantav_extra_percent") or 0),
		"overall": float(row.get("lantav_off_cpl") or 0),
		"qty": float(qty), "cost": float(row["lantav_bill_cost"]), "each": float(paisa(dec(row["lantav_bill_cost"]) / qty)) if qty else 0,
		"gst": float(tax), "gst_rate": sum(float(row.get(f"{t}_rate") or 0) for t in GST), "total": float(row["lantav_bill_total"]),
	}


def advance(total, free, older):
	"""(paid from the advance, still to pay, advance left): the oldest bill is paid first. older = the bills that still wait before this one."""
	before = max(dec(free) - dec(older), dec(0))
	paid = min(dec(total), before)
	return float(paid), float(dec(total) - paid), float(before - paid)


def due(to_pay, schedule):
	"""[[date, amount]]: what is left to pay over ERPNext's own payment schedule; the last part takes the paise that are over."""
	parts = [(str(s.get("due_date") or ""), dec(s.get("invoice_portion"))) for s in schedule or [] if dec(s.get("invoice_portion"))]
	left, out = dec(to_pay), []
	if left <= 0:
		return []
	for n, (on, portion) in enumerate(parts):
		amount = left if n == len(parts) - 1 else paisa(dec(to_pay) * portion / 100)
		out.append([on, float(amount)])
		left -= amount
	return out or [["", float(left)]]


def day(value):
	return "-".join(reversed(str(value or "").split("-")))


def accounts(bill, rows, advance_accounts=()):
	"""The names of the accounts this bill is booked to, as they stand in the chart of accounts."""
	name = lambda account: str(account or "").rsplit(" - ", 1)[0]  # without the company's letters
	taxes = {str(t.get("gst_tax_type") or "").upper(): name(t.get("account_head")) for t in bill.get("taxes") or []}
	return {
		"Stock": " / ".join(sorted({name(r.get("expense_account")) for r in rows if r.get("expense_account")})) or "Value",
		"Advance": (" / ".join(sorted({name(a) for a in advance_accounts if a})) or "Advance"),
		"Payable": name(bill.get("credit_to")) or "Payable",
		"Supplier": f"\n({bill.get('supplier_name') or bill.get('supplier') or ''})",  # second line: those two accounts hold every supplier, the amounts are this one's
		**{t.upper(): taxes.get(t.upper()) or t.upper() for t in GST},
	}


def effects(cost, taxes, total, paid, before, dues, hsn_changes, book, new_pieces=()):
	"""What the approval does, by kind: [[group, [[what, now, after]]]]. book = the account names of accounts()."""
	payment = [[book["Advance"] + book["Supplier"], inr(before), inr(dec(before) - dec(paid))]] if before or paid else []
	payment += [[book["Payable"] + (f" · due {day(d)}" if d else "") + book["Supplier"], "–", inr(amount)] for d, amount in dues]
	gst = [*([book[tax], "–", inr(amount)] for tax, amount in taxes), ["Total ITC", "–", inr(sum(dec(amount) for _tax, amount in taxes))]]
	groups = [
		["Stock", [[book["Stock"], "–", f"+ {inr(cost)}"]]],  # no quantity: the bill counts its own way, not as we count products
		["GST", gst], ["Total", [["Stock + GST", "–", inr(total)]]],
		["Payment", payment],
		["Product", [[f"HSN · {item}", now or "None", new] for item, now, new in hsn_changes] + [[f"Piece codes · {item}", len(now) or "None", len(new)] for item, now, new in new_pieces]],
	]
	return [g for g in groups if g[1]]


def view(bill, rows, free=0, older=0, hsn_changes=(), notes=(), advance_accounts=(), paid_by=(), colours=None, new_pieces=(), parts=None):
	"""bill and rows: the fields of the record. free = what is left of the advances; hsn_changes = [(item, HSN now, HSN on the bill)]; notes = more to look at;
	advance_accounts = where the advances stand; paid_by = the payments after the approval: [{"name", "account", "amount"}]; colours = {item code: its colour};
	new_pieces = [(item, its piece codes now, those on the bill)]; parts = {item code: [{"code", "name", "qty"}] inside it}."""
	lines = [line_view(r, (colours or {}).get(r["item_code"]) or "", (parts or {}).get(r["item_code"]) or ()) for r in rows]
	draft = not bill.get("docstatus")
	total = bill["lantav_bill_total"]
	from_advance = bool(bill.get("allocate_advances_automatically", 1))
	if draft and from_advance:
		paid, to_pay, left = advance(total, free, older)
	elif draft:  # a person set how much of the advance is used (0 = none of it)
		paid = float(bill.get("total_advance") or 0)
		to_pay, left = float(dec(total) - dec(paid)), float(max(dec(free) - dec(older) - dec(paid), dec(0)))
	else:
		paid, to_pay, left = float(bill.get("total_advance") or 0), float(bill.get("outstanding_amount") or 0), float(free or 0)
	with_cpl = [x for x in lines if x["cpl"]]
	pieces = sum(x["qty"] for x in lines)
	rates = sorted({x["gst_rate"] for x in lines})
	waiting = draft and bill.get("lantav_approval") == WAITING
	taxes = [[t.upper(), float(bill[f"lantav_bill_{t}"])] for t in GST if bill.get(f"lantav_bill_{t}")]
	dues = due(to_pay, bill.get("payment_schedule"))
	list_price = sum((dec(x["cpl"]) * dec(x["qty"]) for x in with_cpl), Decimal(0)) if len(with_cpl) == len(lines) else 0  # CPL - discount = cost only holds for the whole bill
	book = accounts(bill, rows, advance_accounts)
	return {
		"bill_no": bill.get("bill_no") or "", "bill_date": str(bill.get("bill_date") or ""), "supplier": bill.get("supplier_name") or bill.get("supplier") or "",
		"orders": list(dict.fromkeys(x["order"] for x in lines if x["order"])), "pdf": bill.get("lantav_bill_pdf") or "", "irn": bill.get("lantav_irn") or "",
		"received_on": str(bill.get("lantav_received_on") or bill.get("bill_date") or ""), "draft": draft, "waiting": waiting,
		"approval": bill.get("lantav_approval") or "", "sent_back": bill.get("lantav_sent_back") or "", "lines": lines,
		"foot": {
			"packages": sum(x["packets"] for x in lines), "pieces": pieces, "weight": float(sum(dec(r.get("lantav_weight")) for r in rows)),
			"list_price": float(list_price) if list_price else None, "off_amount": float(list_price - dec(bill["lantav_bill_cost"])) if list_price else None,
			"off_cpl": float(percent_off(sum(dec(x["cost"]) for x in lines), list_price)) if list_price else None,
			"paid": paid, "to_pay": to_pay, "advance_left": left, "advance_now": float(dec(paid) + dec(left)), "advance_account": book["Advance"], "payable_account": book["Payable"],
			"payments": sorted({a["reference_name"] for a in bill.get("advances") or [] if a.get("reference_name") and float(a.get("allocated_amount") or 0)}), "paid_by": [{**p, "account": str(p["account"] or "").rsplit(" - ", 1)[0]} for p in paid_by],
			"terms": bill.get("payment_terms_template") or "", "due": dues,
			"cost": float(bill["lantav_bill_cost"]), "total": float(total),
			"taxes": taxes,
			"gst_rate": rates[0] if len(rates) == 1 else None,
		},
		# the first ones are true of every saved draft: bill.py refuses to save one that fails them
		"checks": ["lines", "total", "GST " + " / ".join(f"{r:g}%" for r in rates), "codes", "prices"],
		"look": [*filter(None, (bill.get("lantav_gst_note") or "").split("\n")), *notes],
		"stop": [] if bill.get("lantav_bill_pdf") else [NO_PDF],
		"changes": effects(bill["lantav_bill_cost"], taxes, total, paid, paid + left, dues, hsn_changes, book, new_pieces) if waiting else [],
	}
