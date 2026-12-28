"""What a printed page needs, put into the page itself. The program that makes the PDF fetches public pictures and styles from the site's own
address; behind a login gate it gets the login page instead, and the PDF has holes (sandbox, 28 Dec 2026). Private files Frappe puts in itself."""

import base64
import io
from pathlib import Path

import frappe
from frappe.utils.caching import redis_cache

FONTS = {"LantavPrint": "normal text", "LantavPrintStrong": "strong text"}  # cut out of Inter, see print_fonts/README.md


def shrink(content, size):
	"""A picture's bytes -> (bytes, type), at most size x size. See-through stays see-through."""
	from PIL import Image

	picture = Image.open(io.BytesIO(content))
	clear = picture.mode in ("RGBA", "LA", "PA") or "transparency" in picture.info
	picture = picture.convert("RGBA" if clear else "RGB")
	picture.thumbnail((size, size))
	out = io.BytesIO()
	picture.save(out, **({"format": "PNG", "optimize": True} if clear else {"format": "JPEG", "quality": 88}))
	return out.getvalue(), "png" if clear else "jpeg"


@redis_cache(ttl=7 * 24 * 60 * 60)
def _in_page(name, content_hash, size):
	"""content_hash is only here so that a changed file is read again."""
	content, kind = shrink(Path(frappe.get_doc("File", name).get_full_path()).read_bytes(), size)
	return f"data:image/{kind};base64,{base64.b64encode(content).decode()}"


def amv_picture(url, size=320):
	"""For print layouts: a public picture of this site as a small copy in the page; anything else, and one that cannot be read, as it is."""
	if not (url or "").startswith("/files/"):
		return url or ""
	file = frappe.db.get_value("File", {"file_url": url, "is_private": 0}, ["name", "content_hash"], as_dict=True)
	if not file:
		return url
	try:
		return _in_page(file.name, file.content_hash, size)
	except Exception:
		frappe.log_error(title="Print: a picture could not be put into the page")
		return url


def amv_print_font():
	"""For print layouts: the two fonts as styles. Each is a family of its own, because PDF makers mix up two weights of one family."""
	folder = Path(__file__).parent / "print_fonts"
	# two spaces before url: for PDFs Frappe adds " !important" after every ": url(...)" (expand_relative_urls), which breaks a font line
	face = '@font-face {{ font-family: "{0}"; src:  url(data:font/truetype;base64,{1}) format("truetype"); }}'
	return "\n".join(face.format(n, base64.b64encode((folder / f"{n}.ttf").read_bytes()).decode()) for n in FONTS)
