// Copyright (c) 2026, AMV LIVING and contributors
// For license information, please see license.txt

frappe.ui.form.on("Partner Interest and Remuneration", {
	setup(frm) {
		const ledger = (root_type) => () => ({
			filters: { company: frm.doc.company, root_type: root_type, is_group: 0 },
		});
		frm.set_query("interest_expense_account", ledger("Expense"));
		frm.set_query("remuneration_expense_account", ledger("Expense"));
		frm.set_query("tds_account", ledger("Liability"));
	},
	calculate(frm) {
		frappe.call({
			method: "amv_core.amv_capital.doctype.partner_interest_and_remuneration.partner_interest_and_remuneration.calculate",
			type: "POST",
			args: { doc: frm.doc },
			freeze: true,
			callback(r) {
				if (!r.exc && r.message) {
					Object.assign(frm.doc, r.message);
					frm.refresh_fields();
				}
			},
		});
	},
});
