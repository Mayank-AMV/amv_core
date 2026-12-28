"""WHAT waits for the owner WHERE. One entry per area of ERPNext; the page and the menu line follow from it.

To add an area: a new Area below, its types on the AI Access page, and a rule file for each type without a Submit step.
"""

from typing import NamedTuple


class Waiting(NamedTuple):
	"""One block of a page: what the owner calls it, the record type, and - only for a type without a Submit step - what marks it as
	waiting (field, value). A type with a Submit step waits as a draft the AI made."""

	label: str
	doctype: str
	mark: tuple = ()


class Area(NamedTuple):
	menu: str  # ERPNext's own menu (Sidebar) that gets the line
	module: str  # the page's module: it decides which menu stays open with the page
	page: str  # the page's name - one per site, so it carries the area
	above: str  # the menu's record type the line stands above
	waiting: tuple


SELLING = Area(
	menu="Selling",
	module="Selling",
	page="Selling Approvals",
	above="Customer",
	waiting=(
		Waiting("Customers to approve", "Customer", ("lantav_approval", "Waiting for approval")),
		Waiting("Quotations to approve", "Quotation"),
		Waiting("Sales Orders to approve", "Sales Order"),
		Waiting("Sales Invoices to approve", "Sales Invoice"),  # credit notes are Sales Invoices, so they are here too
	),
)

AREAS = (SELLING,)
