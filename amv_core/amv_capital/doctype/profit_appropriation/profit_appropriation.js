// Copyright (c) 2026, AMV Sandbox and contributors
// For license information, please see license.txt

frappe.ui.form.on("Profit Appropriation", {
        setup(frm) {
                frm.set_query("source_account", function () {
                        return {
                                query: "amv_core.amv_capital.api.profit_source_account_query",
                                filters: {
                                        company: frm.doc.company,
                                },
                        };
                });
        },

        calculate(frm) {
                frappe.call({
                        method: "amv_core.amv_capital.doctype.profit_appropriation.profit_appropriation.calculate",
                        args: {
                                doc: frm.doc,
                        },
                        freeze: true,
                        callback(r) {
                                if (r.exc) {
                                        return;
                                }

                                if (r.message) {
                                        Object.assign(frm.doc, r.message);

                                        frm.refresh_fields([
                                                "interest_allocation",
                                                "profit_sharing",
                                                "partner_appropriation",
                                        ]);
                                }
                        },
                });
        },

        company(frm) {
                frm.set_value("source_account", null);
                frm.set_value("available_balance", null);
        },

        source_account(frm) {
                if (!frm.doc.company || !frm.doc.source_account) {
                        frm.set_value("available_balance", null);
                        return;
                }

                frappe.call({
                        method: "amv_core.amv_capital.api.get_account_balance",
                        args: {
                                company: frm.doc.company,
                                account: frm.doc.source_account,
                        },
                        callback(r) {
                                frm.set_value(
                                        "available_balance",
                                        r.message?.balance ?? 0
                                );
                        },
                });
        },

        amount_to_appropriate(frm) {
                const available = flt(frm.doc.available_balance);
                const amount = flt(frm.doc.amount_to_appropriate);

                if (amount < 0) {
                        frappe.msgprint({
                                title: __("Invalid Amount"),
                                message: __("Amount to Appropriate cannot be negative."),
                                indicator: "red",
                        });

                        frm.set_value("amount_to_appropriate", 0);
                        return;
                }

                if (amount > available) {
                        frappe.msgprint({
                                title: __("Invalid Amount"),
                                message: __(
                                        "Amount to Appropriate cannot exceed the Available Balance."
                                ),
                                indicator: "red",
                        });

                        frm.set_value("amount_to_appropriate", available);
                }
        },
});
