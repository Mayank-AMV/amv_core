frappe.query_reports["Partner Ledger"] = {
    filters: [
        {
            fieldname: "company",
            label: __("Company"),
            fieldtype: "Link",
            options: "Company",
            reqd: 1,
            default: frappe.defaults.get_user_default("Company"),
            on_change: function () {
                set_fiscal_year_start();
            },
        },
        {
            fieldname: "partner",
            label: __("Partner"),
            fieldtype: "Link",
            options: "Partner",
            reqd: 1,
        },
        {
            fieldname: "from_date",
            label: __("From Date"),
            fieldtype: "Date",
            reqd: 1,
        },
        {
            fieldname: "to_date",
            label: __("To Date"),
            fieldtype: "Date",
            reqd: 1,
            default: frappe.datetime.get_today(),
        },
    ],

    onload: function () {
        setTimeout(set_fiscal_year_start, 100);
    },
};

function set_fiscal_year_start() {
    const report = frappe.query_report;

    if (!report) {
        return;
    }

    const company = report.get_filter_value("company");

    if (!company) {
        return;
    }

    frappe.call({
        method: "erpnext.accounts.utils.get_fiscal_year",
        args: {
            date: frappe.datetime.get_today(),
            company: company,
        },
        callback: function (r) {
            if (r.message && r.message.length >= 2) {
                report.get_filter("from_date").set_value(r.message[1]);
            }
        },
    });
}
