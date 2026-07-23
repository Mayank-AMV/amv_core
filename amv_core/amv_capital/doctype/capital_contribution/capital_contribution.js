// Copyright (c) 2026, AMV Sandbox and contributors
// For license information, please see license.txt

frappe.ui.form.on("Capital Contribution", {
    setup(frm) {
        frm.set_query("received_in", function () {
            return {
                filters: {
                    account_type: ["in", ["Bank", "Cash"]],
                    is_group: 0,
                    company: frm.doc.company,
                },
            };
        });
    },
});
