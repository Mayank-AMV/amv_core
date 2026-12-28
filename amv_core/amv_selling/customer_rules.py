"""The approval of customers: the rule itself, without a database.

A customer has no Submit step, so a new one would be usable at once. Therefore one made by the AI waits, switched off."""

WAITING, APPROVED, REJECTED = "Waiting for approval", "Approved", "Rejected"
STATUSES = (WAITING, APPROVED, REJECTED)


def customer_state(is_new, by_ai, before):
	"""(status, must be switched off, refusal) for a customer being saved in the normal way - not by Approve or Reject.

	before = the saved status ("" for a customer from before this rule, which counts as approved)."""
	if is_new:
		return (WAITING, True, None) if by_ai else (APPROVED, False, None)
	before = before or APPROVED
	if by_ai and before != WAITING:
		return before, before == REJECTED, "the AI may not change a customer that is already decided."
	return before, before != APPROVED, None


def quotation_refusal(status):
	"""Why a customer with this status may not be quoted, or None. (ERPNext refuses a switched-off customer
	too - seen on a new Quotation, 28 Dec 2026; this rule also names the reason and does not depend on the switch.)"""
	if status == WAITING:
		return "is waiting for approval. Approve the customer first (Selling > Approvals)."
	if status == REJECTED:
		return "was rejected."
	return None
