"""The words in which a module says WHAT waits for the owner. The modules' own lists are named in hooks.py, never here.

A module with an ERPNext area:  <module>/approvals.py holds an Area; hooks.py names it in amv_approval_areas.
A module with a page of its own: <module>/approvals.py holds a function that gives a Block; hooks.py names it in amv_approval_blocks.
A record type without a Submit step also needs a rule file in its module (as amv_selling/customer.py) and its types on the AI Access page.
"""

from typing import NamedTuple


class Waiting(NamedTuple):
	"""One block of an area's page: what the owner calls it, the record type, and - only for a type without a Submit step - what marks
	it as waiting (field, value). A type with a Submit step waits as a draft the AI made."""

	label: str
	doctype: str
	mark: tuple = ()


class Area(NamedTuple):
	menu: str  # ERPNext's own menu (Sidebar) that gets the line
	module: str  # the page's module: it decides which menu stays open with the page
	page: str  # the page's name - one per site, so it carries the area
	above: str  # the menu's record type the line stands above
	waiting: tuple
	line: str = "Approvals"  # the word in the menu
	pages: tuple = ()  # the module's own pages right under the line: (word, page, icon)


class Block(NamedTuple):
	"""One count on the page AI Approvals that opens a module's own page."""

	heading: str
	label: str
	icon: str
	card: str
	doctype: str
	filters: list
	url: str


def all_areas():
	import frappe

	return [frappe.get_attr(path) for path in frappe.get_hooks("amv_approval_areas")]


def all_blocks():
	import frappe

	return [block for path in frappe.get_hooks("amv_approval_blocks") if (block := frappe.get_attr(path)())]