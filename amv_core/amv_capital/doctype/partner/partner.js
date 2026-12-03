// Copyright (c) 2026, AMV LIVING and contributors
// For license information, please see license.txt

frappe.ui.form.on("Partner", {
	refresh(frm) {
		if (frm.is_new() || !frm.doc.capital_account || !frm.doc.current_account) return;
		frm.add_custom_button(__("Capital / Current Transfer"), () => {
			const d = new frappe.ui.Dialog({
				title: __("Move money between {0}'s accounts", [frm.doc.partner_name]),
				fields: [
					{
						fieldname: "direction",
						fieldtype: "Select",
						label: __("Direction"),
						options: ["Current to Capital", "Capital to Current"],
						default: "Current to Capital",
						reqd: 1,
					},
					{ fieldname: "amount", fieldtype: "Currency", label: __("Amount"), reqd: 1 },
					{
						fieldname: "posting_date",
						fieldtype: "Date",
						label: __("Posting Date"),
						default: frappe.datetime.get_today(),
						reqd: 1,
					},
					{ fieldname: "remark", fieldtype: "Small Text", label: __("Remark") },
				],
				primary_action_label: __("Make Draft Journal Entry"),
				primary_action(values) {
					frappe.call({
						method: "amv_core.amv_capital.services.partner_transfer.make_capital_transfer",
						type: "POST",
						args: Object.assign({ partner: frm.doc.name }, values),
						freeze: true,
						callback(r) {
							d.hide();
							if (r.message) frappe.set_route("Form", "Journal Entry", r.message);
						},
					});
				},
			});
			d.show();
		});
	},
});
