from frappe.model.document import Document


class AMVProductPiece(Document):
	"""One piece of a combination; only the PIM feed writes it (feed.py)."""
