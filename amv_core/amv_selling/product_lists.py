"""The lists of "Add a product" on the quotation page: brand > division > product type > range > product. No database, no Frappe - so it can be tested anywhere.

A row is a dict with one value per level. Any level may be chosen first; what only one value fits is filled by itself.
Not every product has a range."""

LEVELS = ("brand", "division", "category", "range", "product")


def _fits(row, chosen):
	return all(row[k] == v for k, v in chosen.items() if v)


def _values(rows, level, chosen):
	return sorted({r[level] for r in rows if r[level] and _fits(r, chosen)}, key=str.casefold)


def narrow(rows, chosen, last=None):
	"""chosen = {level: value}, last = the level changed last: it stays, and an older choice that no longer fits goes.
	-> {"at": {level: value}, "lists": {level: [values that fit the levels before it]}, "rows": the rows of the one product, or []}"""
	at = dict.fromkeys(LEVELS, "")
	for level in sorted(LEVELS, key=lambda k: k != last):  # the last one first, the others in their order
		value = chosen.get(level) or ""
		if value and any(_fits(r, {**at, level: value}) for r in rows):
			at[level] = value
	filled = True
	while filled:
		filled = False
		for level in LEVELS:
			fit = [] if at[level] or any(not r[level] and _fits(r, at) for r in rows) else _values(rows, level, at)
			if len(fit) == 1:
				at[level], filled = fit[0], True
	lists = {level: _values(rows, level, {k: at[k] for k in LEVELS[:n]}) for n, level in enumerate(LEVELS)}
	done = at["product"] and all(at[k] or not _values(rows, k, at) for k in LEVELS)
	return {"at": at, "lists": lists, "rows": [r for r in rows if _fits(r, at)] if done else []}
