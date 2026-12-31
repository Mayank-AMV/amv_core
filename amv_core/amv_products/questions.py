"""What is still to be confirmed on a product, as short questions: the remarks on our own pages and the paper for the brand. Pure Python: no database, no Frappe.

What is open comes from missing.py; a question of a product's own stands in the feed's note, with its question mark. Nothing about a single product is written here."""

import re

from amv_core.amv_products.configuration import BLOCKED
from amv_core.amv_products.missing import CODE, CODE_CHECK, COLOUR, HSN, OTHER, PICTURE, PRICE, SIZE, what_is_missing

PLAIN = {CODE: "What is the code?", CODE_CHECK: "Is this code right?", PRICE: "What is the price?", HSN: "What is the HSN code?",
         SIZE: "What is the size (W x D x H)?", PICTURE: "Please send a picture."}
SEND_PICTURE = PLAIN[PICTURE]
NOT_FINAL = "The price is not final"


def _parts(row):
	return [p for p in re.split(r";\s*", row.get("lantav_note") or "") if p]


def _colour_name(row, listed):
	"""Our name of the colour, when it says more than the brand's own words: "fabric" or "glass top" is a material, "Leaf design" a pattern."""
	name = row.get("lantav_colour") or ""
	plain = lambda x: re.sub(r"\W", "", x).lower()
	return name if name[:1].isupper() and not name.endswith(" design") and plain(name) != plain(listed) else ""


def _colours(row):
	"""One question per colour that is open: 'colour to be confirmed (price list: "Tr Pe")', 'leg colour to be confirmed', 'colour to be confirmed, likely an oak'."""
	for part in _parts(row):
		found = re.match(r"(.*?)\bcolour( and \w+)? to be confirmed(.*)", part, re.I)
		if not found:
			continue
		which, more = found[1].strip().lower(), found[2] or ""
		listed, likely = re.search(r'price list[^"]*"([^"]+)"', found[3]), re.match(r", likely ([^:,]+)", found[3])
		says = f'Your price list says "{listed[1]}". ' if listed else ""
		if which:
			yield f"What is the {which} colour?"
		elif more:
			yield f"{says}Which colour{more} is this?"
		elif likely:
			yield f"What is the colour? We think {likely[1].strip()}."
		elif listed and "+" in listed[1] and not re.search(r"[+&]", row.get("lantav_colour") or ""):
			yield f"{says}Which colours are these?"
		elif name := _colour_name(row, listed[1] if listed else ""):
			yield f"{says}Is the colour {name}?"
		else:
			yield f"{says}Which colour is this?" if says else "What is the colour?"


def _own(row):
	"""The questions the note itself asks; another open point of the note as it stands there."""
	for part in _parts(row):
		if asked := re.findall(r"[^\s:?][^:?]*\?", part):
			yield from asked
		elif said := re.match(r"(.+): confirm with ", part, re.I):
			yield f"{said[1][:1].upper()}{said[1][1:]}. Is this right?"
		elif BLOCKED not in part and "to be confirmed" in part and not re.match(r"code|.*(colour|size)", part, re.I):
			yield part[:1].upper() + part[1:]


def _code_check(row):
	"""'confirm with the brand before ordering that the code is the complete sofa' says more than "Is this code right?"."""
	said = re.search(r"confirm with .+? before ordering that ([^;]+)", row.get("lantav_note") or "", re.I)
	return f"Please confirm that {said[1].strip()}." if said else PLAIN[CODE_CHECK]


def questions(row):
	"""[short question] for the brand about one product; [] = nothing is open."""
	out = []
	for what in what_is_missing(row):
		if what == COLOUR:
			out += _colours(row)
		elif what == OTHER:
			out += _own(row)
		elif what == CODE_CHECK:
			out.append(_code_check(row))
		elif what == PRICE and row.get("basic_rate"):
			out.append("Is this price right?")
		else:
			out.append(PLAIN[what])
	return list(dict.fromkeys(out))


def is_not_final(row):
	"""The brand has to confirm the product itself first: it may stand on a quotation, but its list price is not given to a customer."""
	return BLOCKED in (row.get("lantav_note") or "")


def remarks(row):
	"""The same for our own pages, with what only we need to know."""
	return [*([NOT_FINAL] if is_not_final(row) and row.get("basic_rate") else []), *questions(row)]
