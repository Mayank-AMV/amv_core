"""What waits for the owner in ERPNext's Stock, and our two pages in its menu (listed in hooks.py; how they look: amv_ai_approvals)."""

from amv_core.amv_ai_approvals.areas import Area, Waiting
from amv_core.amv_stock.stock_rules import WAITING

STOCK = Area(
	menu="Stock",
	module="Stock",
	page="Stock Approvals",
	above="Item",
	waiting=(
		Waiting("Stock changes to approve", "AMV Stock Change", ("status", WAITING)),  # a change that was sent back does not wait here
	),
	line="Stock Approvals",
	pages=(("New arrivals", "new-arrivals", "package-open"), ("Inventory", "inventory", "warehouse")),
)
