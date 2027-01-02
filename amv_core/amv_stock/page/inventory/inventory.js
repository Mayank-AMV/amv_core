// Inventory: what we can sell. Drawn by public/js/stock/inventory.js; every figure comes from the server (amv_stock/stock.py).
{% include "amv_core/public/js/stock/look.js" %}
{% include "amv_core/public/js/stock/move.js" %}
{% include "amv_core/public/js/stock/inventory.js" %}

frappe.pages["inventory"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Inventory"), single_column: true });
	const root = $("<div></div>").appendTo(page.main).get(0), state = {};
	const call = (method, args, type) => frappe.call({ method: `amv_core.amv_stock.stock.${method}`, type, args, freeze: type === "POST" }).then((r) => r.message);
	const load = () => call("inventory", {}, "GET").then((data) => window.amv_stock.draw_inventory(root, data, on, state));
	const save = (method, args, rows) =>
		call(method, args, "POST").then((done) => {
			frappe.show_alert({ message: rows ? window.amv_stock.done_text(rows, done.name) : __("Done: {0}", [done.name]), indicator: "green" });
			return load();
		});

	const on = {
		view: (made) => call("move_view", { made: JSON.stringify(made) }, "GET"),
		arrange: (before, after, rows) => save("arrange", { before: JSON.stringify(before), after: JSON.stringify(after) }, rows),
		take_off: (w) => save("take_off", { made: JSON.stringify(w.made), pieces: w.pieces, source: w.place }),
		arrivals: () => frappe.set_route("new-arrivals"),
	};
	page.set_secondary_action(__("Refresh"), load, "refresh-cw");
	wrapper.amv_load = load;
};

frappe.pages["inventory"].on_page_show = (wrapper) => wrapper.amv_load && wrapper.amv_load();