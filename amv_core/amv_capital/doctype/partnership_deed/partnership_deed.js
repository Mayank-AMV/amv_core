// Copyright (c) 2026, AMV LIVING and contributors
// For license information, please see license.txt

frappe.ui.form.on("Partnership Deed", {
	setup(frm) {
		frm.set_query("partner", "partners", () => ({ filters: { company: frm.doc.company } }));
	},
});

frappe.ui.form.on("Partnership Deed Partner", {
	profit_share(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (row.loss_share === undefined || row.loss_share === null || row.loss_share === "") {
			frappe.model.set_value(cdt, cdn, "loss_share", row.profit_share);
		}
	},
});
