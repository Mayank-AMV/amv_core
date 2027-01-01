"""What waits for the owner in ERPNext's Buying (listed in hooks.py; how the page looks: amv_ai_approvals)."""

from amv_core.amv_ai_approvals.areas import Area, Waiting
from amv_core.amv_buying.bill_rules import WAITING

BUYING = Area(
	menu="Buying",
	module="Buying",
	page="Buying Approvals",
	above="Supplier",
	waiting=(
		Waiting("Purchase bills to approve", "Purchase Invoice", ("lantav_approval", WAITING)),  # a bill that was sent back does not wait here
	),
)
