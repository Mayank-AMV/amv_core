// 0.6.0: Approve / Reject on a customer that waits (made by the AI). The server checks everything again.
frappe.ui.form.on("Customer", {
	refresh(frm) {
		const status = frm.doc.lantav_approval;
		if (frm.is_new() || !["Waiting for approval", "Rejected"].includes(status)) return;
		frm.set_intro(
			status === "Rejected"
				? __("This customer was rejected and is switched off.")
				: __("This customer waits for your approval. Until then it is switched off and cannot be quoted or billed."),
			status === "Rejected" ? "red" : "orange"
		);
		if (!frappe.user.has_role("System Manager")) return;
		const decide = (approve) =>
			frappe
				.call({
					method: "amv_core.amv_core.setup.selling.decide_customers",
					args: { names: [frm.doc.name], approve },
					freeze: true,
				})
				.then(() => frm.reload_doc());
		frm.add_custom_button(__("Approve"), () => decide(1)).addClass("btn-primary");
		if (status !== "Rejected") frm.add_custom_button(__("Reject"), () => decide(0));
	},
});
