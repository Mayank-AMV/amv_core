"""What waits for the owner in ERPNext's Selling (listed in hooks.py; how the page looks: amv_ai_approvals)."""

from amv_core.amv_selling.customer_rules import WAITING
from amv_core.amv_ai_approvals.areas import Area, Waiting

SELLING = Area(
	menu="Selling",
	module="Selling",
	page="Selling Approvals",
	above="Customer",
	waiting=(
		Waiting("Customers to approve", "Customer", ("lantav_approval", WAITING)),
		Waiting("Quotations to approve", "Quotation"),
		Waiting("Sales Orders to approve", "Sales Order"),
		Waiting("Sales Invoices to approve", "Sales Invoice"),  # credit notes are Sales Invoices, so they are here too
	),
)