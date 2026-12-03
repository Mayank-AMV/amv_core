import frappe
from frappe.utils import flt

SHARE_TOLERANCE = 0.01  # rounding room when shares like 33.34 + 33.33 + 33.33 are added


def validate_partner_share(doc):
	"""A share is 0-100 and the Active partners of one company never pass 100 % together.

	Exactly 100 % is required when profit is shared (Profit Appropriation); while partners are entered one by one the total
	may be below 100.
	"""
	share = flt(doc.profit_share_percentage)
	if share < 0 or share > 100:
		frappe.throw("Profit Share (%) must be between 0 and 100.")
	if doc.status != "Active":
		return
	others = frappe.get_all(
		"Partner",
		filters={"company": doc.company, "status": "Active", "name": ["!=", doc.name or ""]},
		pluck="profit_share_percentage",
	)
	total = flt(sum(flt(s) for s in others) + share, 4)
	if total > 100 + SHARE_TOLERANCE:
		frappe.throw(
			f"The Active partners of {doc.company} would hold {total} % together - the total may not pass 100 %."
		)


def check_shares_total_100(partners):
	"""Raise unless the given partners' shares add up to 100 % (used before profit is shared)."""
	total = flt(sum(flt(p.profit_share_percentage) for p in partners), 4)
	if abs(total - 100) > SHARE_TOLERANCE:
		frappe.throw(
			f"The Active partners' profit shares add up to {total} %, not 100 %. Correct the Partner records first."
		)
