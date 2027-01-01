"""A purchase bill as the page shows it (public/js/buying/bill_page.js draws exactly this). No database, no Frappe - so it can be tested anywhere."""

from amv_core.amv_buying.bill_rules import GST, WAITING, dec, inr, paisa, percent_off

NO_PDF = "The original bill (PDF) is missing. Without it there is no approval."


def line_view(row):
	tax = sum(dec(row.get(f"lantav_bill_{t}")) for t in GST)
	qty = dec(row["qty"])
	return {
		"item": row["item_name"], "code": row["item_code"], "hsn": row.get("lantav_bill_hsn") or "", "order": row.get("lantav_order_no") or "",
		"packets": int(row.get("lantav_packets") or 0), "packet_codes": (row.get("lantav_packet_codes") or "").split(),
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


def view(bill, rows, free=0, older=0, hsn_changes=()):
	"""bill and rows: the fields of the record. free = what is left of the advances; hsn_changes = [(item, HSN now, HSN on the bill)]."""
	lines = [line_view(r) for r in rows]
	draft = not bill.get("docstatus")
	total = bill["lantav_bill_total"]
	if draft:
		paid, to_pay, left = advance(total, free, older)
	else:
		paid, to_pay, left = float(bill.get("total_advance") or 0), float(bill.get("outstanding_amount") or 0), float(free or 0)
	with_cpl = [x for x in lines if x["cpl"]]
	pieces = sum(x["qty"] for x in lines)
	rates = sorted({x["gst_rate"] for x in lines})
	waiting = draft and bill.get("lantav_approval") == WAITING
	return {
		"bill_no": bill.get("bill_no") or "", "bill_date": str(bill.get("bill_date") or ""), "supplier": bill.get("supplier_name") or bill.get("supplier") or "",
		"orders": list(dict.fromkeys(x["order"] for x in lines if x["order"])), "pdf": bill.get("lantav_bill_pdf") or "", "irn": bill.get("lantav_irn") or "",
		"received_on": str(bill.get("lantav_received_on") or bill.get("bill_date") or ""), "draft": draft, "waiting": waiting,
		"approval": bill.get("lantav_approval") or "", "sent_back": bill.get("lantav_sent_back") or "", "lines": lines,
		"foot": {
			"packets": sum(x["packets"] for x in lines), "pieces": pieces,
			"off_cpl": float(percent_off(sum(dec(x["cost"]) for x in with_cpl), sum(dec(x["cpl"]) * dec(x["qty"]) for x in with_cpl))) if with_cpl else None,
			"paid": paid, "to_pay": to_pay, "advance_left": left,
			"cost": float(bill["lantav_bill_cost"]), "total": float(total),
			"taxes": [[t.upper(), float(bill[f"lantav_bill_{t}"])] for t in GST if bill.get(f"lantav_bill_{t}")],
			"gst_rate": rates[0] if len(rates) == 1 else None,
		},
		# the first ones are true of every saved draft: bill.py refuses to save one that fails them
		"checks": ["every line adds up", "total matches the bill", "GST is " + " and ".join(f"{r:g}%" for r in rates), "all codes known", "no price above the CPL"],
		"look": [*filter(None, (bill.get("lantav_gst_note") or "").split("\n")), *(f"HSN of {item}: ours is {now or 'empty'}, the bill says {new}" for item, now, new in hsn_changes)],
		"stop": [] if bill.get("lantav_bill_pdf") else [NO_PDF],
		"changes": [
			["Bill", "Draft by the AI", "Booked"],
			["New arrivals", "", f"{pieces:g} {'piece' if pieces == 1 else 'pieces'} to place"],
			["GST to claim", "", inr(sum(x["gst"] for x in lines))],
			["Advance", "", f"{inr(paid)} used"],
			*([f"HSN of {item}", now or "none", f"{new}, as on the bill"] for item, now, new in hsn_changes),
		] if waiting else [],
	}
