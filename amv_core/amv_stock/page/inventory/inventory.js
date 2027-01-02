// Inventory: what we can sell. Drawn by public/js/stock/inventory.js; every figure comes from the server (amv_stock/stock.py).
{% include "amv_core/public/js/stock/look.js" %}
{% include "amv_core/public/js/stock/inventory.js" %}

frappe.pages["inventory"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Inventory"), single_column: true });
	const root = $("<div></div>").appendTo(page.main).get(0), state = {};
	const call = (method, args, type) => frappe.call({ method: `amv_core.amv_stock.stock.${method}`, type, args, freeze: type === "POST" }).then((r) => r.message);
	const load = () => call("inventory", {}, "GET").then((data) => window.amv_stock.draw_inventory(root, data, on, state));
	const save = (method, args) =>
		call(method, args, "POST").then((done) => {
			frappe.show_alert({ message: args.rows ? window.amv_stock.done_text(JSON.parse(args.rows), done.name) : __("Done: {0}", [done.name]), indicator: "green" });
			return load();
		});
	const change = (method, x, pieces, source, more = {}) => save(method, { made: JSON.stringify(x.made), pieces, source, ...more });
	const on = {
		move: (rows) => save("move", { rows: JSON.stringify(rows) }),
		parts: (x, source, ids, target) => call("parts_of", { made: JSON.stringify(x.made), source, ids: JSON.stringify(ids || null), ...(target ? { target } : {}) }, "GET"),
		make: (x, pieces, source, ids, target) => change("make", x, pieces, source, { ids: JSON.stringify(ids), target }),
		change: (x, pieces, source, ids) => change("change", x, pieces, source, { ids: JSON.stringify(ids) }),
		take_off: (w) => change("take_off", w, w.pieces, w.place),
		arrivals: () => frappe.set_route("new-arrivals"),
	};
	page.set_secondary_action(__("Refresh"), load, "refresh-cw");
	wrapper.amv_load = load;
};

frappe.pages["inventory"].on_page_show = (wrapper) => wrapper.amv_load && wrapper.amv_load();