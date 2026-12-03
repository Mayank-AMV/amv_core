"""0.4.0: Capital Contribution numbers 1, 2, 3 ... -> CC-<year>-00001 (owner 3 Dec 2026: "Rename to CC-2026-#####").
Pure planning function, tested in tests/test_journal.py; the database work is in patches/v0_4_0/rename_capital_contributions.py."""

import re

_SUFFIX = re.compile(r"^(.*)-(\d+)$")


def plan_new_names(rows, prefix="CC"):
	"""rows: [{"name": int-like, "posting_date": date|str, "amended_from": int-like|None}] in any order.
	Returns ([(old, new), ...] in number order, {series_key: last_number}). A first entry gets the next number of the year of its
	posting date; an amended copy gets its original's new name + "-1" (a copy of a copy "-2" ...), like ERPNext's own amendments,
	and uses no number. An amended copy whose original is missing is numbered like a first entry."""
	rows = sorted(rows, key=lambda r: int(r["name"]))
	new_of, counters, plan = {}, {}, []
	for r in rows:
		old = str(int(r["name"]))
		parent = str(int(r["amended_from"])) if r.get("amended_from") not in (None, "", 0) else None
		if parent and parent in new_of:
			base, n = new_of[parent], 0
			m = _SUFFIX.match(base)
			if m and m.group(1).count("-") >= 2:  # CC-2026-00007-1 -> base CC-2026-00007, n 1
				base, n = m.group(1), int(m.group(2))
			new = f"{base}-{n + 1}"
		else:
			year = str(r["posting_date"])[:4]
			key = f"{prefix}-{year}-"
			counters[key] = counters.get(key, 0) + 1
			new = f"{key}{counters[key]:05d}"
		new_of[old] = new
		plan.append((old, new))
	return plan, counters
