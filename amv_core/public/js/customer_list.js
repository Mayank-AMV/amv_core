// 0.6.0: approve several ticked customers at once (Actions > Approve). Added to ERPNext's own list settings, which stay as they are.
(() => {
	const settings = (frappe.listview_settings["Customer"] = frappe.listview_settings["Customer"] || {});
	const onload = settings.onload;
	settings.onload = function (listview) {
		if (onload) onload.call(this, listview);
		if (!frappe.user.has_role("System Manager")) return;
		listview.page.add_action_item(__("Approve"), () => {
			frappe
				.call({
					method: "amv_core.amv_core.setup.selling.decide_customers",
					args: { names: listview.get_checked_items(true), approve: 1 },
					freeze: true,
				})
				.then((r) => {
					const count = (r.message || []).length;
					frappe.show_alert({
						message: count ? __("{0} approved", [count]) : __("None of the ticked customers was waiting"),
						indicator: count ? "green" : "orange",
					});
					listview.clear_checked_items();
					listview.refresh();
				});
		});
	};
})();
