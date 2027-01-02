// Inventory: what we can sell. Drawn by public/js/stock/inventory.js; every figure comes from the server (amv_stock/stock.py).
{% include "amv_core/public/js/stock/look.js" %}
{% include "amv_core/public/js/stock/inventory.js" %}

frappe.pages["inventory"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Inventory"), single_column: true });
	const root = $("<div></div>").appendTo(page.main).get(0), state = {};
	const call = (method, args, type) => frappe.call({ method: `amv_core.amv_stock.stock.${method}`, type, args, freeze: type === "POST" }).then((r) => r.message);
	const load = () => call("inventory", {}, "GET").then((data) => window.amv_stock.draw_inventory(root, data, on, state));
	const change = (method, x, pieces, source, more = {}) =>
		call(method, { made: JSON.stringify(x.made), pieces, source, ...more }, "POST").then((done) => {
			frappe.show_alert({ message: __("Done: {0}", [done.name]), indicator: "green" });
			return load();
		});
	const on = {
		move: (x, pieces, source, target) => change("move", x, pieces, source, { target }),
		parts: (x, source, ids) => call("parts_of", { made: JSON.stringify(x.made), source, ids: JSON.stringify(ids || null) }, "GET"),
		change: (x, pieces, source, ids) => change("change", x, pieces, source, { ids: JSON.stringify(ids) }),
		take_off: (w) => change("take_off", w, w.pieces, w.place),
		arrivals: () => frappe.set_route("new-arrivals"),
	};
	page.set_secondary_action(__("Refresh"), load, "refresh-cw");
	wrapper.amv_load = load;
};

frappe.pages["inventory"].on_page_show = (wrapper) => wrapper.amv_load && wrapper.amv_load();