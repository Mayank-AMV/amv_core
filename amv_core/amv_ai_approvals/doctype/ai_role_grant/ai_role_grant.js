// Copyright (c) 2026, AMV LIVING and contributors
// For license information, please see license.txt
// 0.5.0: Remove now - only the owner (System Manager).

frappe.ui.form.on("AI Role Grant", {
	refresh(frm) {
		if (frm.doc.status !== "Active" || !frappe.user.has_role("System Manager")) return;
		frm.add_custom_button(__("Remove now"), () => {
			frappe.confirm(__("Remove {0} from the AI user now?", [frm.doc.role]), () =>
				frappe
					.call("amv_core.amv_ai_approvals.ai_requests.remove_now", { grant: frm.doc.name })
					.then(() => frm.reload_doc())
			);
		}).addClass("btn-danger");
	},
});
