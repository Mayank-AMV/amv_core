"""What a supplier's bill has to satisfy, and what its prices mean. No database, no Frappe - so it can be tested anywhere.

Owner's rules (Lantav 4 Procurement Rule Book C3, 1 Jan 2027):
- the cost without GST is the bill's; the app works out the GST itself, line by line, half a paisa up;
- a line's CGST or SGST that differs by one paisa is set to the bill's figure and noted; more than that stops the draft;
- cost, GST and total equal the printed bill, or there is no draft;
- bill price each = CPL: the printed discount is the overall one; below the CPL: the price is the dealer price and the printed discount is extra;
  above the CPL, or no CPL: stop. What the bill does not give stays "Not given", never 0."""

from decimal import ROUND_HALF_UP, Decimal

WAITING, SENT_BACK, APPROVED = "Waiting for approval", "Sent back", "Approved"
STATUSES = (WAITING, SENT_BACK, APPROVED)
ROLES = ("Product", "Part of", "Part of section", "Accessory of", "Spare part of", "You decide")
IN_STEPS, OVERALL, NOT_GIVEN = "Dealer and extra", "As on the invoice", "Not given"
DISCOUNT_KINDS = (IN_STEPS, OVERALL, NOT_GIVEN)
GST = ("cgst", "sgst", "igst")
ONE_PAISA = Decimal("0.01")


class BillError(ValueError):
	"""Why the bill cannot be taken in, in plain words."""


def dec(value):
	return Decimal(str(value or 0))


def paisa(value):
	"""Two decimals, half a paisa up - as Godrej prints its bills (all 83 lines of the first 13 bills)."""
	return dec(value).quantize(ONE_PAISA, ROUND_HALF_UP)


def inr(value):
	"""1467829.89 -> ₹14,67,829.89: every amount is said with its rupee sign"""
	whole, _dot, part = f"{abs(paisa(value)):.2f}".partition(".")
	head, tail = whole[:-3], whole[-3:]
	groups = []
	while head:
		groups.insert(0, head[-2:])
		head = head[:-2]
	return ("-" if paisa(value) < 0 else "") + "₹" + ",".join([*groups, tail]) + "." + part


def gst_of(cost, rate, printed):
	"""(the GST to use = the bill's, by how much the app's own figure was adjusted). Stops when they differ by more than one paisa."""
	own, printed = paisa(dec(cost) * dec(rate) / 100), paisa(printed)
	if abs(printed - own) > ONE_PAISA:
		raise BillError(f"GST at {dec(rate).normalize():f}% on {inr(cost)} is {inr(own)}, the bill says {inr(printed)}")
	return printed, printed - own


def pay_problems(pay, open_amount, choices, earliest, today):
	"""Pay now: pay = mode, account, amount, number, date, open (what the page showed as open). choices = modes [[name, type]] and accounts [[name, label, type]].
	Days as 2026-11-28."""
	out = []
	amount, mode = dec(pay.get("amount")), dict(choices["modes"]).get(pay.get("mode"))
	account = {name: kind for name, _label, kind in choices["accounts"]}.get(pay.get("account"))
	if paisa(pay.get("open")) != paisa(open_amount):
		out.append(f"the open amount is {inr(open_amount)} now: reload and look again")
	if amount <= 0 or paisa(amount) != amount:
		out.append("the amount to pay now is missing")
	elif amount > paisa(open_amount):
		out.append(f"{inr(amount)} is more than the open {inr(open_amount)}")
	if mode is None:
		out.append("the mode of payment is missing")
	if account is None:
		out.append("the cash or bank account is missing")
	elif mode in ("Cash", "Bank") and mode != account:
		out.append(f"{pay['mode']} does not go with this account")
	if account == "Bank" and not str(pay.get("number") or "").strip():
		out.append("the payment or cheque number is missing")
	day = str(pay.get("date") or "")
	if not day:
		out.append("the date of the payment is missing")
	elif day > str(today):
		out.append("the date of the payment is in the future")
	elif day < str(earliest):
		out.append("money paid before the bill was booked in is an advance: enter it as a payment to the supplier")
	return out


def line_problems(line):
	"""line: qty, price, percent (the printed discount), cost, cgst, sgst, igst, total - all as printed."""
	out = []
	if dec(line["qty"]) <= 0:
		return ["the quantity is missing"]
	cost = paisa(dec(line["price"]) * dec(line["qty"]) * (100 - dec(line["percent"])) / 100)
	if cost != paisa(line["cost"]):
		out.append(f"price x quantity less discount is {inr(cost)}, the bill says {inr(line['cost'])}")
	total = dec(line["cost"]) + sum(dec(line.get(t)) for t in GST)
	if paisa(total) != paisa(line["total"]):
		out.append(f"cost and GST make {inr(total)}, the bill says {inr(line['total'])}")
	return out


def bill_problems(lines, printed):
	"""The lines against the printed foot of the bill: cost, cgst, sgst, igst, total."""
	out = []
	for key, word in (("cost", "cost"), ("cgst", "CGST"), ("sgst", "SGST"), ("igst", "IGST"), ("total", "total")):
		added = sum(paisa(x.get(key)) for x in lines)
		if added != paisa(printed.get(key)):
			out.append(f"the lines make a {word} of {inr(added)}, the bill says {inr(printed.get(key))}")
	return out


def percent_off(price, full):
	return (100 - dec(price) * 100 / dec(full)).quantize(Decimal("0.0001"), ROUND_HALF_UP)


def discounts(line, cpl, listed):
	"""The three discounts of a line. listed = the product comes from a price list, so it must have a CPL."""
	none = {"kind": NOT_GIVEN, "dealer_price": 0, "dealer": 0, "extra": 0, "overall": 0}
	if not dec(cpl):
		if listed:
			raise BillError("no CPL in the price list on the date of the bill")
		return none
	price, each = dec(line["price"]), dec(line["cost"]) / dec(line["qty"])
	if price > dec(cpl):
		raise BillError(f"the bill's price {inr(price)} is above the CPL {inr(cpl)}")
	overall = percent_off(each, cpl)
	if price == dec(cpl):
		return {**none, "kind": OVERALL, "overall": overall}
	return {"kind": IN_STEPS, "dealer_price": price, "dealer": percent_off(price, cpl), "extra": dec(line["percent"]), "overall": overall}


def status_after(by_ai, before):
	"""The approval of a bill on every save: a draft of the AI waits (also again, after it was sent back); nobody approves by saving."""
	return WAITING if by_ai else before or ""


def same_number(one, other):
	"""Two bill numbers as typed by hand: spaces and small or capital letters make no difference."""
	one, other = ("".join(str(n or "").split()).casefold() for n in (one, other))
	return one == other


def same_year(one, other):
	"""Two dates ('2026-11-28') in one Indian financial year: a supplier's bill number comes only once in it."""
	def year(d):
		d = str(d)
		return int(d[:4]) - (d[5:7] < "04")
	return year(one) == year(other)
