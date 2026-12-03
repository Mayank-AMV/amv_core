frappe.ui.form.on("Drawings", {
    setup(frm) {
        frm.partner_accounts = [];
        frm.partner_account_selected = false;
        frm.payment_accounts = [];

        frm.set_query("partner_account", () => ({
            filters: [
                ["Account", "name", "in", frm.partner_accounts],
            ],
        }));

        frm.set_query("paid_from", () => ({
            filters: [
                ["Account", "name", "in", frm.payment_accounts],
            ],
        }));
    },

    onload(frm) {
        load_company_accounts(frm);
    },

    company(frm) {
        load_company_accounts(frm);
        refresh_partner_account_balance(frm);
        refresh_funds_available(frm);
    },

    posting_date(frm) {
        refresh_partner_account_balance(frm);
        refresh_funds_available(frm);
    },

    partner(frm) {
        if (!frm.partner_account_selected) {
            frm.set_value("partner_account", null);
        }

        frm.partner_account_selected = false;

        frm.set_value("partner_account_balance", 0);
        frm.set_value("partner_account_balance_after_drawing", 0);

        if (!frm.doc.partner) {
            load_company_accounts(frm);
            return;
        }

        frappe.call({
            method: "amv_core.amv_capital.api.get_partner_accounts",
            args: {
                partner: frm.doc.partner,
            },
            callback(r) {
                if (!r.message) {
                    frm.partner_accounts = [];
                    frm.refresh_field("partner_account");
                    return;
                }

                frm.partner_accounts = [
                    r.message.capital_account,
                    r.message.current_account,
                ].filter(Boolean);

                frm.refresh_field("partner_account");
            },
            error() {
                frm.partner_accounts = [];
                frm.refresh_field("partner_account");
            },
        });
    },

    partner_account(frm) {
        if (!frm.doc.partner_account) {
            frm.set_value("partner_account_balance", 0);
            frm.set_value("partner_account_balance_after_drawing", 0);
            return;
        }

        frappe.call({
            method: "amv_core.amv_capital.api.get_partner_by_account",
            args: {
                account: frm.doc.partner_account,
            },
            callback(r) {
                if (!r.message) {
                    return;
                }

                frm.partner_account_selected = true;
                frm.set_value("partner", r.message);

                refresh_partner_account_balance(frm);
            },
        });
    },

    paid_from(frm) {
        refresh_funds_available(frm);
    },

    amount(frm) {
        calculate_partner_account_balance_after_drawing(frm);
    },
});


// 0.3.0: partner and bank/cash lists only for the chosen company (before: every company's accounts)
function load_company_accounts(frm) {
    frappe.call({
        method: "amv_core.amv_capital.api.get_all_partner_accounts",
        args: { company: frm.doc.company || null },
        callback(r) {
            frm.partner_accounts = r.message || [];
            frm.refresh_field("partner_account");
        },
    });

    frappe.call({
        method: "amv_core.amv_capital.api.get_payment_accounts",
        args: { company: frm.doc.company || null },
        callback(r) {
            frm.payment_accounts = r.message || [];
            frm.refresh_field("paid_from");
        },
    });
}


function refresh_partner_account_balance(frm) {
    if (!frm.doc.company || !frm.doc.partner_account) {
        frm.set_value("partner_account_balance", 0);
        frm.set_value("partner_account_balance_after_drawing", 0);
        return;
    }

    frappe.call({
        method: "amv_core.amv_capital.api.get_account_balance",
        args: {
            company: frm.doc.company,
            account: frm.doc.partner_account,
            posting_date: frm.doc.posting_date,
        },
        callback(r) {
            frm.set_value(
                "partner_account_balance",
                r.message.balance || 0
            );

            calculate_partner_account_balance_after_drawing(frm);
        },
    });
}


function refresh_funds_available(frm) {
    if (!frm.doc.company || !frm.doc.paid_from) {
        frm.set_value("funds_available", 0);
        return;
    }

    frappe.call({
        method: "amv_core.amv_capital.api.get_account_balance",
        args: {
            company: frm.doc.company,
            account: frm.doc.paid_from,
            posting_date: frm.doc.posting_date,
        },
        callback(r) {
            frm.set_value(
                "funds_available",
                r.message.balance || 0
            );
        },
    });
}


function calculate_partner_account_balance_after_drawing(frm) {
    const partner_balance = flt(frm.doc.partner_account_balance);
    const amount = flt(frm.doc.amount);

    frm.set_value(
        "partner_account_balance_after_drawing",
        partner_balance - amount
    );
}
