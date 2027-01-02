// New arrivals. Drawn by public/js/stock/arrivals.js; every decision is made on the server (amv_stock/stock.py).
{% include "amv_core/public/js/stock/look.js" %}
{% include "amv_core/public/js/stock/arrivals.js" %}

frappe.pages["new-arrivals"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("New arrivals"), single_column: true });
	const root = $("<div></div>").appendTo(page.main).get(0), state = {};
	const call = (method, args, type) => frappe.call({ method: `amv_core.amv_stock.stock.${method}`, type, args, freeze: type === "POST" }).then((r) => r.message);
	const load = () =>
		call("arrivals", { prefer: JSON.stringify(state.prefer || {}) }, "GET").then((data) => window.amv_stock.draw_arrivals(root, data, on, state));
	const place = (rows) =>
		call("place", { rows: JSON.stringify(rows) }, "POST").then((done) => {
			state.place = {};
			state.split = {};
			state.prefer = {};
			state.said = {};
			frappe.show_alert({ message: window.amv_stock.done_text(rows, done.name), indicator: "green" });
			return load();
		});
	const on = {
		place,
		place_all: (rows, to) =>
			frappe.confirm(__("Place {0} products in {1}?", [rows.length, to]), () => place(rows), () => {
				state.place = {};
				load();
			}),
		reload: load,
		waiting: () => frappe.set_route("List", "AMV Stock Change", { status: "Waiting for approval" }),
	};
	page.set_secondary_action(__("Refresh"), load, "refresh-cw");
	wrapper.amv_load = load;
};

frappe.pages["new-arrivals"].on_page_show = (wrapper) => wrapper.amv_load && wrapper.amv_load();