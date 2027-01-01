"""How the app is built, checked on every run (no database): which module may use which, and that everything named in hooks.py exists.

AMV Core connects the app to Frappe. A module holds its own rules, screens, approvals and tests. To let one module use another, write
it here first: the arrows go one way, so a change in one module cannot break one that does not stand to its right."""

import ast
import importlib
import unittest
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
MAY_USE = {
	"amv_core": {"amv_ai_approvals", "amv_buying", "amv_capital", "amv_products", "amv_selling", "amv_stock"},
	"amv_ai_approvals": set(),
	"accounting": set(),
	"amv_buying": {"amv_ai_approvals", "amv_products"},
	"amv_capital": {"accounting"},
	"amv_products": {"amv_ai_approvals"},
	"amv_selling": {"amv_ai_approvals", "amv_products"},
	"amv_stock": {"amv_ai_approvals", "amv_buying", "amv_products", "amv_selling"},
}


def files_of(folder):
	return [p for p in (APP / folder).rglob("*.py") if "tests" not in p.parts]


def used_by(path):
	"""The folders of this app a file imports from."""
	for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
		names = [node.module or ""] if isinstance(node, ast.ImportFrom) else [a.name for a in node.names] if isinstance(node, ast.Import) else []
		for name in names:
			if name.startswith("amv_core."):
				yield name.split(".")[1]


def hooks():
	values = {}
	exec(compile((APP / "hooks.py").read_text(encoding="utf-8"), "hooks.py", "exec"), values)
	return values


def flat(value):
	if isinstance(value, dict):
		value = list(value.values())
	return [x for v in value for x in flat(v)] if isinstance(value, list) else [value]


class TestStructure(unittest.TestCase):
	def test_modules_use_only_what_they_may(self):
		for folder, allowed in MAY_USE.items():
			for path in files_of(folder):
				wrong = set(used_by(path)) - allowed - {folder}
				self.assertFalse(wrong, f"{path.relative_to(APP)} uses {wrong}")

	def test_every_module_has_its_folder_and_stands_in_the_table(self):
		for name in (APP / "modules.txt").read_text(encoding="utf-8").split("\n"):
			if name.strip():
				folder = name.strip().lower().replace(" ", "_")
				self.assertTrue((APP / folder / "__init__.py").exists(), folder)
				self.assertIn(folder, MAY_USE)

	def test_everything_in_hooks_exists(self):
		h = hooks()
		calls = flat([h[k] for k in ("doc_events", "scheduler_events", "before_request", "after_migrate", "jinja", "amv_approval_areas",
		                             "amv_approval_blocks")])
		for path in calls:
			module, name = path.rsplit(".", 1)
			tree = ast.parse((APP.parent / Path(*module.split("."))).with_suffix(".py").read_text(encoding="utf-8"))
			names = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
			names |= {t.id for n in tree.body if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)}
			self.assertIn(name, names, path)
		for path in flat(h["extend_doctype_class"]):
			module, name = path.rsplit(".", 1)
			tree = ast.parse((APP.parent / Path(*module.split("."))).with_suffix(".py").read_text(encoding="utf-8"))
			self.assertIn(name, {n.name for n in tree.body if isinstance(n, ast.ClassDef)}, path)
		for path in flat([h["doctype_js"], h["doctype_list_js"]]):
			self.assertTrue((APP / path).exists(), path)

	def test_form_scripts_stand_on_their_own(self):
		"""Frappe joins the scripts of all apps into one. If the one before ends without ";" and ours starts with a bracket, the browser reads
		both as one command and the whole form stays empty (sandbox, 28 Dec 2026)."""
		h = hooks()
		for path in flat([h["doctype_js"], h["doctype_list_js"]]):
			lines = (APP / path).read_text(encoding="utf-8").split("\n")
			first = next(x.strip() for x in lines if x.strip() and not x.strip().startswith("//"))
			self.assertNotIn(first[0], "([`+-/*", path)
			self.assertTrue(lines and "\n".join(lines).rstrip().endswith(";"), path)

	def test_areas_do_not_share_names(self):
		areas = [getattr(importlib.import_module(m), n) for m, n in (p.rsplit(".", 1) for p in hooks()["amv_approval_areas"])]
		waiting = [w for a in areas for w in a.waiting]
		for names in ([a.page for a in areas], [w.label for w in waiting], [w.doctype for w in waiting]):
			self.assertEqual(len(names), len(set(names)), names)  # a page and a count card are found by name; a type is approved in one place