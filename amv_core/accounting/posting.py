from erpnext.accounts.general_ledger import make_gl_entries

from amv_core.accounting.builder import build_gl_dict


def _build_gl_map(doc, entries):
    return [build_gl_dict(doc, entry) for entry in entries]


def post_entries(doc, entries):
    gl_map = _build_gl_map(doc, entries)
    make_gl_entries(gl_map)


def cancel_entries(doc, entries):
    gl_map = _build_gl_map(doc, entries)
    make_gl_entries(gl_map, cancel=True)
