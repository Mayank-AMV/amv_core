// 0.6.0: a list opened from an approvals page shows only what waits. Frappe remembers a list's last filter, so later the plain list
// from the menu looked empty (28 Dec 2026). Here: opened without a filter in its address, the list drops the approvals filter and
// keeps any other; Back to the filtered list still works, because its address carries the filter.
(() => {
	const WAITING = {
		Customer: { lantav_approval: "Waiting for approval" },
		Quotation: { docstatus: "0", owner: null },
		"Sales Order": { docstatus: "0", owner: null },
		"Sales Invoice": { docstatus: "0", owner: null },
	};
	const is_mark = (marks, f) =>
		f[1] in marks && f[2] === "=" && (marks[f[1]] === null || String(f[3]) === marks[f[1]]);

	const keep_plain = (listview, marks) => {
		const before_refresh = listview.before_refresh.bind(listview);
		listview.before_refresh = () => {
			const asked = Object.keys(frappe.route_options || {}).length || window.location.search.length > 1;
			const filters = !asked && listview.filter_area ? listview.filter_area.get() : [];
			const ours = filters.filter((f) => is_mark(marks, f));
			if (!ours.length || ours.length < Object.keys(marks).length) return before_refresh();
			const others = filters.filter((f) => !ours.includes(f));
			return Promise.resolve(listview.filter_area.clear(false))
				.then(() => (others.length ? listview.filter_area.set(others) : null))
				.then(() => {
					listview.filters = others;
					return before_refresh();
				});
		};
	};

	for (const [doctype, marks] of Object.entries(WAITING)) {
		const settings = (frappe.listview_settings[doctype] = frappe.listview_settings[doctype] || {});
		if (settings.amv_keep_plain) continue;
		settings.amv_keep_plain = true;
		const onload = settings.onload;
		settings.onload = function (listview) {
			if (onload) onload.call(this, listview);
			keep_plain(listview, marks);
		};
	}
})();
