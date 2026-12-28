// 0.6.0: a list opened from an approvals page shows only what waits. Frappe remembers a list's last filter, so later the plain list
// from the menu looked empty (28 Dec 2026). Here: opened without a filter in its address, the list drops the approvals filter and
// keeps any other; Back to the filtered list still works, because its address carries the filter.
// amv_keep_plain(record type, marks): marks = the fields of the approvals filter; null = any value. Which types: each module's own script.
window.amv_keep_plain = (doctype, marks) => {
	const settings = (frappe.listview_settings[doctype] = frappe.listview_settings[doctype] || {});
	if (settings.amv_keep_plain) return;
	settings.amv_keep_plain = true;
	const is_mark = (f) => f[1] in marks && f[2] === "=" && (marks[f[1]] === null || String(f[3]) === marks[f[1]]);

	const onload = settings.onload;
	settings.onload = function (listview) {
		if (onload) onload.call(this, listview);
		const before_refresh = listview.before_refresh.bind(listview);
		listview.before_refresh = () => {
			const asked = Object.keys(frappe.route_options || {}).length || window.location.search.length > 1;
			const filters = !asked && listview.filter_area ? listview.filter_area.get() : [];
			const ours = filters.filter(is_mark);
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
};
