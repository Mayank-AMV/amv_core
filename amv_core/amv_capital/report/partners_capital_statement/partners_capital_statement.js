// Copyright (c) 2026, AMV LIVING and contributors
// For license information, please see license.txt

frappe.query_reports["Partners Capital Statement"] = {
	filters: [
		{
			fieldname: "company",
			label: __("Company"),
			fieldtype: "Link",
			options: "Company",
			reqd: 1,
			default: frappe.defaults.get_user_default("Company"),
		},
		{
			fieldname: "from_date",
			label: __("From Date"),
			fieldtype: "Date",
			reqd: 1,
			default: frappe.defaults.get_user_default("year_start_date"),
		},
		{
			fieldname: "to_date",
			label: __("To Date"),
			fieldtype: "Date",
			reqd: 1,
			default: frappe.defaults.get_user_default("year_end_date"),
		},
	],
	tree: false,
	formatter(value, row, column, data, default_formatter) {
		if (!data || !data.line) return default_formatter(value, row, column, data);
		if (data.heading) return column.fieldname === "line" ? `<b>${value}</b>` : "";
		const amount = column.fieldtype === "Currency" ? flt(value) : null;
		let out = default_formatter(amount === null ? value : Math.abs(amount), row, column, data);
		if (amount !== null && amount < 0) out = `<span style="color: var(--red-600)">(${out})</span>`;
		// a partner's amount opens the General Ledger of that account for the period
		const account = data[`${column.fieldname}_account`];
		if (account && amount !== null && !data.key?.endsWith("_open")) {
			out = `<a href="#" onclick='frappe.query_reports["Partners Capital Statement"].open_ledger(${JSON.stringify(account)}); return false;'>${out}</a>`;
		}
		return data.bold ? `<b>${out}</b>` : out;
	},
	open_ledger(account) {
		const f = frappe.query_report.get_filter_values();
		frappe.set_route("query-report", "General Ledger", {
			company: f.company,
			from_date: f.from_date,
			to_date: f.to_date,
			account: [account],
		});
	},
};
