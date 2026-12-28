// Copyright (c) 2026, AMV LIVING and contributors
// For license information, please see license.txt
// 0.5.0: Approve / Reject - only the owner (System Manager); the app checks the limits again on the server.

const AMV_REQ = "amv_core.amv_ai_approvals.ai_requests.";

frappe.ui.form.on("AI Request", {
	setup(frm) {
		frm.set_query("entry_type", () => ({ filters: { is_submittable: 1, istable: 0, issingle: 0 } }));
	},
	refresh(frm) {
		if (frm.is_new() || frm.doc.status !== "Waiting" || !frappe.user.has_role("System Manager")) return;
		frm.add_custom_button(__("Reject"), () => {
			frappe.prompt(
				{ fieldname: "note", fieldtype: "Small Text", label: __("Why (optional)") },
				(v) => frappe.call(AMV_REQ + "reject", { name: frm.doc.name, note: v.note }).then(() => frm.reload_doc()),
				__("Reject {0}", [frm.doc.name]),
				__("Reject")
			);
		});
		frm.add_custom_button(__("Approve"), () => {
			frappe.confirm(__("Approve {0}: {1}? The app makes the change at once.", [frm.doc.name, frm.doc.kind]), () =>
				frappe.call(AMV_REQ + "approve", { name: frm.doc.name }).then((r) => {
					frappe.msgprint({ title: __("Approved"), message: (r.message || "").replace(/\n/g, "<br>") });
					frm.reload_doc();
				})
			);
		}).addClass("btn-primary");
	},
});
