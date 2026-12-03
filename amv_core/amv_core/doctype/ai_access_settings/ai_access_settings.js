// Copyright (c) 2026, AMV Sandbox and contributors
// For license information, please see license.txt

frappe.ui.form.on("AI Access Settings", {
	setup(frm) {
		// only entry types with a Submit step, never child tables or single pages
		frm.set_query("entry_type", "rules", () => ({
			filters: { is_submittable: 1, istable: 0, issingle: 0 },
		}));
	},
});
