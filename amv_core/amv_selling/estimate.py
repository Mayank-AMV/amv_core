"""The estimate: one paper with all options of a customer, given before one is chosen (print_format/lantav_estimate). It shows prices without a
discount, because the discount belongs to the quotation of the chosen option (Lantav 11 CRM Rule Book F5). An option made from a curation sheet
carries the name of the curation, so the customer finds it again; our own field Design is never printed."""

import frappe
from frappe.utils import cint, flt, rounded

from amv_core.amv_selling.options import options_of
from amv_core.amv_selling.quotation_print import QUOTATION
from amv_core.amv_selling.quotation_rows import amv_quotation_products, amv_quotation_totals


def figures_of(quotation, products):
	"""What this option costs without a discount."""
	whole = [p.whole for p in products]
	other = amv_quotation_totals(quotation).gst - sum(x.charged for x in whole)  # freight in the tax table; paise come from rounding the GST
	net, gst = sum(x.before for x in whole), sum(x.before_gst for x in whole)
	total = flt(net + gst + (other if abs(other) >= 0.5 else 0), 2)
	pay = rounded(total) if quotation.rounded_total else total
	rates = {x.percent for x in whole if x.priced}
	return {
		"net": net, "gst": gst, "other": other if abs(other) >= 0.5 else 0, "total": total, "pay": pay, "round": flt(pay - total, 2),
		"percent": rates.pop() if len(rates) == 1 else None, "unpriced": sum(x.unpriced for x in whole),
	}


def amv_estimate_options(doc):
	"""Every option of this customer in its newest version, for the print layout. A quotation without options stands alone, number 0."""
	names = [r.name for r in options_of(doc.get("lantav_options")) if r.docstatus < 2]
	may_see = set(frappe.get_list(QUOTATION, filters={"name": ["in", names]}, pluck="name", limit_page_length=0)) if names else set()
	names = [n for n in names if n in may_see] or [doc.name]
	out = []
	for name in names:
		quotation = doc if name == doc.name else frappe.get_doc(QUOTATION, name)
		products = amv_quotation_products(quotation)
		out.append(frappe._dict(name=name, curation=quotation.get("lantav_curation") or "", number=cint(quotation.get("lantav_option_no")) if len(names) > 1 else 0, products=products, **figures_of(quotation, products)))
	return out