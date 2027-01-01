// AMV Products - the one place where the PIM meets ERPNext. Every decision is made on the server (products.py); this only shows and asks.

frappe.pages["product-desk"].on_page_load = function (wrapper) {
	wrapper.product_desk = new ProductDesk(wrapper);
};

frappe.pages["product-desk"].on_page_show = function (wrapper) {
	wrapper.product_desk && wrapper.product_desk.load();
};

const LEVELS = ["Brand", "Division", "Category", "Type"]; // above the product
const VIEWS = {
	approvals: { title: "Approvals", method: "overview" },
	products: { title: "Products", method: "browse_view" },
	prices: { title: "Price list", method: "prices_view" }, // the same names as the folders of the feed (owner 29 Dec 2026)
	hsn: { title: "HSN codes", method: "hsn_view" },
	configuration: { title: "Product configuration", method: "configuration_view" },
	sources: { title: "Source data", method: "sources_view" },
	missing: { title: "To be confirmed", method: "missing_view" },
};
// the groups of the Approvals page, as rules.decision puts them; an error has no button to approve
const GROUPS = [
	{ key: "clean", title: "Clean", card: "Clean", all: "Approve all {0} clean", colour: "", note: "Nothing is missing.",
		ask: "Approve all {0} clean products? They become items in ERPNext." },
	{ key: "confirm", title: "To be confirmed", card: "To be confirmed", all: "Approve all {0} to be confirmed", colour: "orange",
		note: "Something is not known yet, such as a code or a price. They may go on a quotation with this mark; an order or invoice waits for the code and price.",
		ask: "Approve all {0} products to be confirmed? They become items in ERPNext and keep their mark." },
	{ key: "change", title: "New price or HSN", card: "New price or HSN", all: "Approve all {0} changes", colour: "blue", note: "Items already in ERPNext: the new figure counts once you approve it.",
		ask: "Bring all {0} new prices and HSN codes into ERPNext?" },
	{ key: "error", title: "Error", card: "Error, cannot be approved", colour: "red", note: "A figure cannot be right. It is corrected in the product folder and sent again." },
];

class ProductDesk {
	constructor(wrapper) {
		this.page = frappe.ui.make_app_page({ parent: wrapper, title: __("Approvals"), single_column: true });
		this.page.set_secondary_action(__("Refresh"), () => this.load(), "refresh-cw");
		this.group = "";
		this.hsn = { hsn: "", status: "" };
		this.price_group = "";
		this.conf = { item_group: "", kind: "", status: "" };
		this.src = { item_group: "", what: "" };
		this.miss = { item_group: "", what: "" };
		this.path = [];
		// the views share this page: a click in the left menu changes only the end of the address
		frappe.router.on("change", () => {
			if (frappe.get_route()[0] === "product-desk" && this.route_view() !== this.view) this.load();
		});
		this.$body = $('<div class="product-desk"></div>').appendTo(this.page.main);
		$(`<style>
			.product-desk { padding: 15px; }
			.product-desk .pd-cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 12px; }
			.product-desk .pd-card { border: 1px solid var(--border-color); border-radius: 8px; padding: 12px; }
			.product-desk .pd-card b { display: block; font-size: 24px; font-weight: 500; }
			.product-desk .pd-part { border: 1px solid var(--border-color); border-radius: 8px; padding: 15px; margin-top: 15px; }
			.product-desk .pd-head { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; justify-content: space-between; margin-bottom: 8px; }
			.product-desk .pd-head h4 { margin: 0; }
			.product-desk .pd-tools { display: flex; flex-wrap: wrap; gap: 8px; }
			.product-desk .pd-scroll { overflow-x: auto; }
			.product-desk table { width: 100%; min-width: 640px; }
			.product-desk th { color: var(--text-muted); font-weight: 400; }
			.product-desk th, .product-desk td { padding: 8px 16px 8px 0; border-top: 1px solid var(--border-color); vertical-align: top; }
			.product-desk thead th { border-top: 0; }
			.product-desk .pd-num { text-align: right; white-space: nowrap; }
			.product-desk .pd-sub { color: var(--text-muted); font-size: 12px; display: block; }
			.product-desk .pd-list { list-style: none; margin: 0; padding: 0; }
			.product-desk summary { cursor: pointer; }
			.product-desk .pd-pic { width: 56px; height: 56px; object-fit: contain; float: left; margin: 0 10px 0 0; border-radius: 4px; background: var(--subtle-fg); }
			.product-desk .pd-nopic { display: inline-block; width: 56px; height: 56px; float: left; margin: 0 10px 0 0; border-radius: 4px; border: 1px dashed var(--border-color); color: var(--text-muted); font-size: 10px; line-height: 13px; padding: 14px 4px 0; text-align: center; }
		</style>`).appendTo(this.$body);
		this.$content = $("<div></div>").appendTo(this.$body);
		this.bind();
	}

	call(method, args, freeze_message) {
		return frappe
			.call({ method: `amv_core.amv_products.products.${method}`, args, type: Object.values(VIEWS).some((v) => v.method === method) ? "GET" : "POST",
				freeze: !!freeze_message, freeze_message })
			.then((r) => r.message);
	}

	route_view() {
		const name = frappe.get_route()[1];
		return name && VIEWS[name] ? name : "approvals";
	}

	load() {
		const view = (this.view = this.route_view());
		const args = { approvals: { item_group: this.group }, products: { path: JSON.stringify(this.path) }, hsn: this.hsn, prices: { item_group: this.price_group },
			configuration: this.conf, sources: this.src, missing: this.miss }[view];
		this.page.set_title(__(VIEWS[view].title));
		return this.call(VIEWS[view].method, args).then((data) => {
			if (!data || view !== this.view) return; // another view was opened meanwhile
			this.data = data;
			const draw = { products: "draw_products", hsn: "draw_hsn", prices: "draw_prices", configuration: "draw_configuration", sources: "draw_sources", missing: "draw_missing" }[view];
			if (draw) return this.$content.html(this[draw]());
			// the last product of a type was approved: that type is gone from the list, so show all types again
			if (this.group && !data.groups.some((g) => g.item_group === this.group)) {
				this.group = "";
				return this.load();
			}
			this.draw();
		});
	}

	// ---- drawing: every value goes through esc() ----

	esc(value) {
		return frappe.utils.escape_html(value === null || value === undefined ? "" : String(value));
	}

	money(value) {
		return value ? "₹" + Number(value).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : __("to be confirmed");
	}

	when(value) {
		return value ? this.esc(frappe.datetime.str_to_user(value)) : "";
	}

	// the ERPNext item once it is made, before that the product that waits
	link(row) {
		return row.item ? `/desk/item/${encodeURIComponent(row.item)}` : `/desk/amv-product/${encodeURIComponent(row.name)}`;
	}

	// owner 22 Dec 2026: one row per code - the product's picture, its name as on the item, e.g. "Alpha Small bench (Light Brown)", the code under it,
	// and price, MRP, HSN, GST and the approval on the same row. Rows come sorted by product, so a product's codes stand together.
	name_cell(row) {
		const code = row.item_code === row.lantav_id ? __("{0}, code to be confirmed", [row.lantav_id]) : row.item_code;
		return `${this.picture(row.image)}<a href="${this.link(row)}">${this.esc(row.item_name)}</a><span class="pd-sub">${this.esc(code)}</span>`;
	}

	// owner 22 Dec 2026 "only product get pictures": the product's picture from the PIM, on the product's row only
	picture(src) {
		return src ? `<img class="pd-pic" src="${this.esc(src)}" alt="" loading="lazy">` : `<span class="pd-nopic">${__("picture to follow")}</span>`;
	}

	hsn_cell(row) {
		if (!row.gst_hsn_code) return `<span class="indicator-pill red no-indicator-dot">${__("HSN missing")}</span>`;
		return `${this.esc(row.gst_hsn_code)}<span class="pd-sub">${this.esc(row.lantav_hsn_status)}</span>`;
	}

	// the HSN's GST rate in ERPNext, and whether price before GST + that GST gives the MRP
	gst_cell(row) {
		const g = row.gst;
		if (!g) return "-";
		const held = g.implied === null || g.implied === undefined ? "" : __("MRP = price + {0} %", [this.esc(g.implied)]);
		if (!g.rate) return `<span class="indicator-pill orange no-indicator-dot">${__("No rate on the HSN")}</span><span class="pd-sub">${held}</span>`;
		const sub = g.fits === true ? `<span class="pd-sub text-success">${__("MRP fits")}</span>`
			: g.fits === false ? `<span class="pd-sub text-danger">${held}</span>` : `<span class="pd-sub">${held}</span>`;
		return `${this.esc(g.rate)}${sub}`;
	}

	more(shown, total) {
		return total > shown ? `<p class="text-muted">${__("The first {0} of {1} are shown.", [shown, total])}</p>` : "";
	}

	table(heads, rows) {
		return `<div class="pd-scroll"><table><thead><tr>${heads
			.map((h) => `<th class="${h.num ? "pd-num" : ""}">${h.html || this.esc(h.label)}</th>`)
			.join("")}</tr></thead><tbody>${rows.join("")}</tbody></table></div>`;
	}

	draw() {
		const d = this.data;
		const card = (label, value) => `<div class="pd-card"><span class="text-muted">${label}</span><b>${this.esc(value)}</b></div>`;
		this.$content.html(`
			<div class="pd-cards">
				${GROUPS.map((g) => card(__(g.card), d.counts[g.key])).join("")}${card(__("Switched on"), d.counts.approved)}
			</div>
			${this.draw_run()}${this.draw_types()}${GROUPS.map((g) => this.draw_group(g)).join("")}${this.draw_one()}${this.draw_open()}`);
	}

	button(action, label, item) {
		return `<button class="btn btn-default btn-${item ? "xs" : "sm"}" data-action="${action}" data-item="${this.esc(item || "")}">${label}</button>`;
	}

	options(first, values, chosen) {
		return [`<option value="">${first}</option>`]
			.concat(values.map((v) => `<option value="${this.esc(v)}" ${v === chosen ? "selected" : ""}>${this.esc(v)}</option>`)).join("");
	}

	// brand > division > category > type: one table per step; then the products with their variants, colours and codes
	draw_products() {
		const { path, entries } = this.data;
		const crumbs = [`<a href="#" class="pd-path" data-depth="0">${__("All brands")}</a>`].concat(path.map((name, i) =>
			i === path.length - 1 ? `<b>${this.esc(name)}</b>` : `<a href="#" class="pd-path" data-depth="${i + 1}">${this.esc(name)}</a>`));
		const head = `<p class="pd-crumbs">${crumbs.join(" &rsaquo; ")}</p>`;
		if (!entries.length) return `${head}<p class="text-muted">${__("No products have come from the PIM yet.")}</p>`;
		if (path.length < LEVELS.length) {
			const rows = entries.map((e) => `<tr><td><a href="#" class="pd-open" data-name="${this.esc(e.name)}">${this.esc(e.name) || __("Not named")}</a></td>
				<td class="pd-num">${this.esc(e.products)}</td><td class="pd-num">${this.esc(e.lines)}</td>
				<td class="pd-num">${this.esc(e.on)}</td><td class="pd-num">${this.esc(e.waiting)}</td></tr>`);
			return `${head}<div class="pd-part">${this.table([{ label: __(LEVELS[path.length]) }, { label: __("Products"), num: 1 },
				{ label: __("Codes"), num: 1 }, { label: __("Switched on"), num: 1 }, { label: __("Waiting"), num: 1 }], rows)}</div>`;
		}
		const colour = { On: "green", Waiting: "orange", Off: "gray" };
		return head + entries.map((e) => `<div class="pd-part"><div class="pd-head"><h4>${this.esc(e.name) || __("Not named")}</h4>
			<span class="text-muted">${this.esc([e.range, e.kind].filter(Boolean).join(" \u00b7 "))}</span></div>${this.table([{ label: __("Variant") }, { label: __("Colour") }, { label: __("Code") },
				{ label: __("Price"), num: 1 }, { label: __("MRP"), num: 1 }, { label: __("HSN") }, { label: __("Status") }],
			e.rows.map((r) => `<tr><td>${this.picture(r.image)}${this.esc(r.lantav_variant)}</td><td>${this.esc(r.lantav_colour)}</td>
				<td><a href="${this.link(r)}">${this.esc(r.item_code)}</a>
				${r.item_code === r.lantav_id ? `<span class="pd-sub">${__("our own number, code to be confirmed")}</span>` : ""}</td>
				<td class="pd-num">${this.money(r.basic)}</td><td class="pd-num">${r.mrp ? this.money(r.mrp) : "-"}</td><td>${this.hsn_cell(r)}</td>
				<td><span class="indicator-pill ${colour[r.state]} no-indicator-dot">${__(r.state)}</span></td></tr>`))}</div>`).join("");
	}

	draw_hsn() {
		const d = this.data;
		const statuses = ["Confirmed", "Set by hand", "Provisional", "Estimated"];
		const codes = d.codes.map((c) => `<tr><td>${c.hsn ? `<a href="#" class="pd-hsn" data-hsn="${this.esc(c.hsn)}">${this.esc(c.hsn)}</a>`
				: `<a href="#" class="pd-hsn" data-hsn="none">${__("HSN missing")}</a>`}</td>
			<td>${this.esc(c.types.join(", "))}</td><td class="pd-num">${this.esc(c.items)}</td>
			${statuses.map((s) => `<td class="pd-num">${this.esc(c[s])}</td>`).join("")}</tr>`);
		const rows = d.items.map((r) => `<tr><td>${this.name_cell(r)}</td><td>${this.hsn_cell(r)}</td>
			<td>${this.esc(r.lantav_source_note)}</td>
			<td class="pd-num">${r.lantav_hsn_status === "Confirmed" ? "" : this.button("sethsn", __("Set HSN"), r.name)}
			${this.button("hsn", __("Check with the bill"), r.name)}</td></tr>`);
		const empty = `<p class="text-muted">${__("No product to show.")}</p>`;
		return `<div class="pd-part" style="margin-top:0"><div class="pd-head"><h4>${__("HSN in use")}</h4>
			${d.missing.length ? `<div class="pd-tools">${this.button("typehsn", __("Set one HSN for a type"))}</div>` : ""}</div>${codes.length
				? this.table([{ label: __("HSN") }, { label: __("Used for") }, { label: __("Products"), num: 1 },
					...statuses.map((s) => ({ label: __(s), num: 1 }))], codes) : empty}</div>
			<div class="pd-part"><div class="pd-head"><h4>${this.hsn.hsn === "none" ? __("Products without HSN") : this.hsn.hsn ? __("Products with HSN {0}", [this.esc(this.hsn.hsn)]) : __("All products")}</h4>
			<div class="pd-tools">${this.hsn.hsn ? `<button class="btn btn-default btn-sm pd-hsn" data-hsn="">${__("Show every HSN")}</button>` : ""}
			<select class="form-control input-sm pd-status" style="width:auto" aria-label="${__("HSN status")}">
			${this.options(__("Every status"), statuses, this.hsn.status)}</select></div></div>
			${rows.length ? this.table([{ label: __("Product") }, { label: __("HSN") }, { label: __("Taken from") }, { label: "" }], rows)
				+ this.more(rows.length, d.total) : empty}</div>`;
	}

	price_cell(p) {
		const lines = [];
		if (p.since) lines.push(__("since {0}", [this.when(p.since)]));
		if (p.before) lines.push(__("before: {0}", [this.money(p.before)]));
		if (p.next) lines.push(__("from {0}: {1}", [this.when(p.next_from), this.money(p.next)]));
		return `<td class="pd-num">${p.rate ? this.money(p.rate) : "-"}${lines.map((l) => `<span class="pd-sub">${l}</span>`).join("")}</td>`;
	}

	draw_prices() {
		const d = this.data;
		const rows = d.items.map((r) => `<tr><td>${this.name_cell(r)}</td>${this.price_cell(r.basic)}${this.price_cell(r.mrp)}
			<td>${this.esc(r.lantav_price_status)}</td><td class="pd-num">${this.button("price", __("Add a price"), r.name)}</td></tr>`);
		return `<div class="pd-part" style="margin-top:0"><div class="pd-head"><h4>${__("Price before GST and MRP")}</h4><div class="pd-tools">
			<select class="form-control input-sm pd-price-group" style="width:auto" aria-label="${__("Type")}">
			${this.options(__("Every type"), d.types, this.price_group)}</select></div></div>${rows.length
			? this.table([{ label: __("Product") }, { label: __("Price before GST"), num: 1 }, { label: __("MRP with GST"), num: 1 },
				{ label: __("Price status") }, { label: "" }], rows) + this.more(rows.length, d.total)
			: `<p class="text-muted">${__("No product to show.")}</p>`}</div>`;
	}

	// what goes with what, as the quotation page uses it: only for looking
	draw_configuration() {
		const d = this.data;
		const colour = { On: "green", Waiting: "orange", Off: "gray" };
		const one = (id) => {
			const p = d.names[id];
			if (!p) return `${this.esc(id)} <span class="text-muted">${__("not in ERPNext yet")}</span>`;
			return `<a href="${this.link(p)}">${this.esc(p.title)}</a>${p.state === "On" ? "" : ` <span class="indicator-pill ${colour[p.state]} no-indicator-dot">${__(p.state)}</span>`}`;
		};
		const choice = (c) => {
			const label = `<span class="text-muted">${this.esc(__(c.what))}</span>`;
			if (c.ids.length === 1) return `<div>${label}: ${one(c.ids[0])}</div>`;
			const many = c.what === "Chosen with" ? __("{0} products", [c.ids.length]) : c.what === "Belongs to" ? __("any of {0} products", [c.ids.length]) : __("1 of {0}", [c.ids.length]);
			const first = c.ids.map((id) => d.names[id]).find(Boolean); // names what is chosen without a click
			return `<details><summary>${label}: ${many}${first ? `<span class="pd-sub">${__("such as {0}", [this.esc(first.title)])}</span>` : ""}</summary>
				<ul class="pd-list">${c.ids.map((id) => `<li>${one(id)}</li>`).join("")}</ul></details>`;
		};
		const lines = (r) => [r.quote_name && __("Printed as: {0}", [this.esc(r.quote_name).replace(/{(\w+)}/g, "[$1]")]), r.lantav_size && __("Size: {0} cm", [this.esc(r.lantav_size)]), this.esc(r.lantav_note)]
			.filter(Boolean).map((x) => `<span class="pd-sub">${x}</span>`).join("");
		const row = (x) => `<tr><td>${this.picture(x.row.image)}<a href="${this.link(x.row)}">${this.esc(x.row.item_name)}</a><span class="pd-sub">${this.esc(x.row.item_code)}</span></td>
			<td>${x.choices.map(choice).join("")}</td><td>${lines(x.row)}</td>
			<td>${x.reasons.length ? x.reasons.map((why) => `<span class="indicator-pill orange no-indicator-dot">${this.esc(__(why))}</span>`).join(" ")
				: `<span class="indicator-pill green no-indicator-dot">${__("Ready")}</span>`}</td></tr>`;
		const parts = Object.keys(d.counts).map((kind) => [kind, d.items.filter((x) => x.kind === kind)]).filter(([, rows]) => rows.length);
		const select = (key, first, values) => `<select class="form-control input-sm pd-conf" data-key="${key}" style="width:auto" aria-label="${first}">${this.options(first, values, this.conf[key])}</select>`;
		return `<div class="pd-head"><p class="text-muted" style="margin:0">${__("What goes together on a quotation. {0} need a look.", [d.look])}</p><div class="pd-tools">
			${select("kind", __("Every kind"), Object.keys(d.counts))}${select("item_group", __("Every type"), d.types)}${select("status", __("Every status"), d.statuses)}</div></div>
			${parts.map(([kind, rows]) => `<div class="pd-part"><div class="pd-head"><h4>${this.esc(__(kind))}</h4><span class="text-muted">${this.esc(d.counts[kind])}</span></div>
				${this.table([{ label: __("Product") }, { label: __("Goes together with") }, { label: __("Name, size and note") }, { label: __("Status") }], rows.map(row))}</div>`).join("")
				|| `<p class="text-muted">${__("No product to show.")}</p>`}${this.more(d.items.length, d.total)}`;
	}

	// what the brand wrote on top, the name of its paper under it: only for looking
	draw_sources() {
		const d = this.data;
		const papers = [["list", "Price list", "In a price list", "Not in price list"], ["catalogue", "Catalogue", "In a catalogue", "Not in catalogue"], ["brief", "Brief", "With a brief", "No brief"]];
		const card = (label, n) => `<div class="pd-card"><span class="text-muted">${__(label)}</span><b>${this.esc(n)}</b></div>`;
		const cell = ({ row, not_in }, [key, , , no]) => row[`${key}_name`]
			? `<td>${this.esc(row[`${key}_words`])}<span class="pd-sub">${this.esc(row[`${key}_name`])}</span></td>`
			: `<td class="text-muted">${not_in.includes(no) ? __(no) : "-"}</td>`;
		const rows = d.items.map((x) => `<tr><td>${this.name_cell(x.row)}</td>${papers.map((p) => cell(x, p)).join("")}</tr>`);
		const select = (key, first, values) => `<select class="form-control input-sm pd-src" data-key="${key}" style="width:auto" aria-label="${first}">${this.options(first, values, this.src[key])}</select>`;
		return `<div class="pd-cards">${papers.map(([key, , label]) => card(label, d.counts[key])).join("")}${d.none ? card("No source data", d.none) : ""}</div>
			<div class="pd-part"><div class="pd-head"><h4>${__("{0} products", [d.total])}</h4><div class="pd-tools">
			${select("what", __("Every paper"), d.filters)}${select("item_group", __("Every type"), d.types)}</div></div>
			${rows.length ? this.table([{ label: __("Product") }, ...papers.map(([, label]) => ({ label: __(label) }))], rows) + this.more(rows.length, d.total)
				: `<p class="text-muted">${__("No product to show.")}</p>`}</div>`;
	}

	draw_types() {
		const d = this.data;
		if (!d.groups.length) return "";
		const total = (g) => GROUPS.reduce((n, x) => n + g[x.key], 0);
		return `<div class="pd-head" style="margin:15px 0 0"><span class="text-muted">${__("Waiting for you")}</span><div class="pd-tools">
			<select class="form-control input-sm pd-group" style="width:auto" aria-label="${__("Type")}"><option value="">${__("Every type")}</option>
			${d.groups.map((g) => `<option value="${this.esc(g.item_group)}" ${g.item_group === this.group ? "selected" : ""}>${this.esc(g.item_group)} (${total(g)})</option>`).join("")}</select></div></div>`;
	}

	// what we still have to ask or know, one line each: only on our own pages, never on the customer's paper
	remarks(row) {
		return (row.remarks || []).map((x) => `<div style="min-width:180px">${this.esc(x)}</div>`).join("");
	}

	// one group of rules.decision: ticked by default, approved together; an error only says what is wrong
	draw_group(g) {
		const { rows, total } = this.data.lists[g.key], error = g.key === "error", asked = rows.some((r) => (r.remarks || []).length);
		if (!rows.length && g.key !== "clean") return "";
		const heads = [...(error ? [] : [{ html: `<input type="checkbox" class="pd-all" checked aria-label="${__("Tick all")}">` }]), { label: __("Product") },
			{ label: __("Price"), num: 1 }, { label: __("MRP"), num: 1 }, { label: __("HSN") }, { label: __("GST") },
			...(g.key === "clean" ? [] : [{ label: error ? __("What is wrong") : g.key === "change" ? __("New") : __("Not known yet") }]), ...(asked ? [{ label: __("Remarks") }] : []), ...(error ? [{ label: "" }] : [])];
		const lines = rows.map((r) => `<tr>${error ? "" : `<td><input type="checkbox" class="pd-tick" checked data-item="${this.esc(r.name)}" aria-label="${this.esc(r.item_name)}"></td>`}
			<td>${this.name_cell(r)}</td><td class="pd-num">${this.money(r.basic)}</td><td class="pd-num">${r.mrp ? this.money(r.mrp) : "-"}</td>
			<td>${this.hsn_cell(r)}</td><td>${this.gst_cell(r)}</td>
			${g.key === "clean" ? "" : `<td>${r.change_waiting ? `<div>${this.esc(r.change_waiting)}</div>` : ""}${r.reasons.map((x) => `<span class="indicator-pill ${error ? "red" : "orange"} no-indicator-dot">${this.esc(__(x))}</span>`).join(" ")}
				<span class="pd-sub">${this.esc(r.lantav_source_note)}</span></td>`}
			${asked ? `<td>${this.remarks(r)}</td>` : ""}
			${error ? `<td class="pd-num">${r.gst_hsn_code ? this.button("correction", __("Suggest a correction"), r.name) : this.button("sethsn", __("Set HSN"), r.name)}</td>` : ""}</tr>`);
		return `<div class="pd-part" data-group="${g.key}"><div class="pd-head"><h4>${__(g.title)}</h4>${rows.length && !error ? `<div class="pd-tools">
			<button class="btn btn-default btn-sm pd-approve">${__("Approve ticked")}</button>
			<button class="btn btn-primary btn-sm pd-approve-all">${__(g.all, [total])}</button></div>` : ""}</div>
			${rows.length ? `<p class="text-muted">${__(g.note)}</p>${this.table(heads, lines)}${this.more(rows.length, total)}` : `<p class="text-muted">${__("No clean product is waiting.")}</p>`}</div>`;
	}

	// what is still to be asked or added, also on products that are items already
	draw_missing() {
		const d = this.data, colour = { On: "green", Waiting: "orange" };
		const card = ([what, n]) => `<div class="pd-card"><span class="text-muted">${this.esc(__(what))}</span><b>${this.esc(n)}</b></div>`;
		const rows = d.items.map(({ row: r, missing }) => `<tr><td>${this.name_cell(r)}</td><td>${this.esc(r.lantav_size)}</td>
			<td>${missing.map((m) => `<span class="indicator-pill orange no-indicator-dot">${this.esc(__(m))}</span>`).join(" ")}</td>
			<td>${this.remarks(r)}<span class="pd-sub">${this.esc(r.lantav_note)}</span></td>
			<td><span class="indicator-pill ${colour[r.state]} no-indicator-dot">${__(r.state)}</span></td></tr>`);
		return `<div class="pd-cards">${Object.entries(d.counts).filter(([, n]) => n).map(card).join("")}</div>
			<div class="pd-part"><div class="pd-head"><h4>${__("{0} products", [d.total])}</h4><div class="pd-tools">
			<select class="form-control input-sm pd-miss" data-key="what" style="width:auto" aria-label="${__("What is missing")}">${this.options(__("Everything missing"), Object.keys(d.counts), this.miss.what)}</select>
			<select class="form-control input-sm pd-miss" data-key="item_group" style="width:auto" aria-label="${__("Type")}">${this.options(__("Every type"), d.types, this.miss.item_group)}</select>
			${rows.length ? `<button class="btn btn-default btn-sm pd-sheet">${__("Download as Excel")}</button>` : ""}</div></div>
			<p class="text-muted">${__("The answer goes into the product folder and is sent again; then the mark goes.")}</p>
			${rows.length ? this.table([{ label: __("Product") }, { label: __("Size (cm)") }, { label: __("To be confirmed") }, { label: __("Remarks") }, { label: __("Status") }], rows) + this.more(rows.length, d.total)
				: `<p class="text-muted">${__("Nothing is missing.")}</p>`}</div>`;
	}
	draw_one() {
		return `<div class="pd-part"><div class="pd-head"><h4>${__("Work on one product")}</h4></div><div class="pd-tools">
			${this.button("correction", __("Suggest a correction"))}${this.button("off", __("Switch off"))}${this.button("again", __("Put back to waiting"))}
			</div></div>`;
	}

	draw_open() {
		const d = this.data;
		const rows = d.open.map((n) => `<tr><td>${this.esc(__(n.kind))}<span class="pd-sub">${this.when(n.logged_on)}</span></td>
			<td>${n.item || n.known ? `<a href="${this.link({ item: n.item, name: n.lantav_id })}">${this.esc(n.item || n.lantav_id)}</a>` : this.esc(n.lantav_id)}</td>
			<td>${this.esc(n.detail)}</td>
			<td class="pd-num"><button class="btn btn-default btn-xs pd-close" data-note="${this.esc(n.name)}">${__("Close")}</button></td></tr>`);
		return `<div class="pd-part"><div class="pd-head"><h4>${__("Corrections, flagged changes and refused lines")}</h4></div>${rows.length
			? this.table([{ label: __("What") }, { label: __("Product") }, { label: __("Details") }, { label: "" }], rows) + this.more(rows.length, d.open_total)
			: `<p class="text-muted">${__("Nothing is open.")}</p>`}</div>`;
	}

	draw_run() {
		const r = this.data.run;
		const good = r && (r.state === "Finished" || r.state === "Running") && !r.refused;
		return `<div class="pd-part"><div class="pd-head"><h4>${__("PIM connection")}</h4></div>${r
			? `<p><span class="indicator-pill ${good ? "green" : "orange"} no-indicator-dot">${this.esc(r.state)}</span>
				${__("Last line came {0}", [this.when(r.last_line_on)])}</p>
				<p>${__("New {0}, changed {1}, unchanged {2}, refused {3}, with a flag {4}", [r.made, r.changed, r.unchanged, r.refused, r.flagged])}</p>`
			: `<p class="text-muted">${__("No products have come from the PIM yet.")}</p>`}</div>`;
	}

	// ---- actions ----

	bind() {
		const on = (event, selector, fn) => this.$content.on(event, selector, (e) => fn($(e.currentTarget)));
		on("change", ".pd-group", ($e) => { this.group = $e.val(); this.load(); });
		on("change", ".pd-all", ($e) => $e.closest(".pd-part").find(".pd-tick").prop("checked", $e.prop("checked")));
		on("click", ".pd-approve", ($e) => this.approve_ticked($e));
		on("click", ".pd-approve-all", ($e) => this.approve_all($e));
		on("change", ".pd-miss", ($e) => { this.miss[$e.attr("data-key")] = $e.val(); this.load(); });
		on("click", ".pd-sheet", () => this.download_sheet());
		on("change", ".pd-conf", ($e) => { this.conf[$e.attr("data-key")] = $e.val(); this.load(); });
		on("change", ".pd-src", ($e) => { this.src[$e.attr("data-key")] = $e.val(); this.load(); });
		on("click", ".pd-close", ($e) => this.close_note($e.attr("data-note")));
		on("click", "[data-action]", ($e) => this.one_product($e.attr("data-action"), $e.attr("data-item")));
		on("change", ".pd-price-group", ($e) => { this.price_group = $e.val(); this.load(); });
		on("change", ".pd-status", ($e) => { this.hsn.status = $e.val(); this.load(); });
		this.$content.on("click", ".pd-open, .pd-path", (e) => {
			e.preventDefault();
			const $e = $(e.currentTarget);
			this.path = $e.hasClass("pd-open") ? [...this.path, $e.attr("data-name")] : this.path.slice(0, Number($e.attr("data-depth")));
			this.load();
		});
		this.$content.on("click", ".pd-hsn", (e) => {
			e.preventDefault();
			this.hsn.hsn = $(e.currentTarget).attr("data-hsn");
			this.load();
		});
	}

	approve_ticked($e) {
		const $part = $e.closest(".pd-part"), items = $part.find(".pd-tick:checked").map((_i, e) => $(e).attr("data-item")).get();
		if (!items.length) return frappe.show_alert({ message: __("Tick at least one product"), indicator: "orange" });
		frappe.confirm(__("Approve {0} ticked products?", [items.length]), () => this.approve_many(items, $part.attr("data-group")));
	}

	// every product of the group, also those the page has no room for; with a type chosen, only that type
	async approve_all($e) {
		const group = GROUPS.find((g) => g.key === $e.closest(".pd-part").attr("data-group"));
		const all = await this.call("names_to_approve", { group: group.key, item_group: this.group }, __("Counting"));
		if (!all || !all.names.length) return this.load();
		const types = all.types.map((t) => `<li>${this.esc(t.item_group)}: ${this.esc(t.items)}</li>`).join("");
		frappe.confirm(`${__(group.ask, [all.names.length])}<ul style="margin-top:10px">${types}</ul>`, () => this.approve_many(all.names, group.key));
	}

	// 50 in one call; if one call fails, what was approved before it stays and is shown
	async approve_many(items, group) {
		const done = [], refused = [], title = __("Approving");
		try {
			for (let i = 0; i < items.length; i += 50) {
				if (items.length > 50) frappe.show_progress(title, i, items.length, __("{0} of {1}. Keep this page open.", [i, items.length]));
				const r = await this.call("approve", { items: JSON.stringify(items.slice(i, i + 50)), group }, items.length > 50 ? "" : title);
				if (!r) break;
				done.push(...r.approved);
				refused.push(...r.refused);
			}
		} finally {
			if (items.length > 50) frappe.hide_progress();
			this.after_approve(done, refused);
		}
	}

	download_sheet() {
		window.open(`/api/method/amv_core.amv_products.products.missing_sheet?${new URLSearchParams(this.miss)}`);
	}
	after_approve(done, refused) {
		if (done.length) frappe.show_alert({ message: __("{0} approved, now in ERPNext", [done.length]), indicator: "green" });
		if (refused.length) {
			frappe.msgprint({ title: __("Not approved"), indicator: "orange",
				message: refused.map((r) => `${this.esc(r.item)}: ${this.esc(r.why)}`).join("<br>") });
		}
		this.load();
	}

	close_note(name) {
		frappe.prompt({ fieldname: "answer", fieldtype: "Small Text", label: __("What was decided or done"), reqd: 1 },
			(v) => this.call("close_note", { name, answer: v.answer }).then((r) => r && this.load()), __("Close this line"), __("Close"));
	}

	one_product(action, item) {
		const reason = (label) => ({ fieldname: "reason", fieldtype: "Data", label, reqd: 1 });
		const hsn = (label) => ({ fieldname: "hsn", fieldtype: "Data", label, reqd: 1 });
		const forms = {
			sethsn: { title: __("Set HSN"), button: __("Set HSN"), method: "set_hsn", fields: [hsn(__("HSN")), reason(__("Where it comes from"))] },
			typehsn: { title: __("Set one HSN for a type"), button: __("Set HSN"), method: "set_hsn", no_item: 1, fields: [
				{ fieldname: "item_group", fieldtype: "Select", label: __("Type"), reqd: 1,
					options: (this.data.missing || []).map((m) => ({ value: m.item_group, label: `${m.item_group} (${__("{0} without HSN", [m.items])})` })),
					description: __("Only its products without an HSN get this one.") }, hsn(__("HSN")), reason(__("Where it comes from"))] },
			hsn: { title: __("Check HSN with the bill"), button: __("Compare"), method: "confirm_hsn",
				fields: [hsn(__("HSN on the bill")), reason(__("Bill number"))] },
			price: { title: __("Add a price"), button: __("Add price"), method: "add_price",
				fields: [{ fieldname: "kind", fieldtype: "Select", label: __("Which price"), reqd: 1, default: "basic",
					options: [{ value: "basic", label: __("Price before GST") }, { value: "mrp", label: __("MRP with GST") }] },
				{ fieldname: "rate", fieldtype: "Currency", label: __("Amount"), reqd: 1 },
				{ fieldname: "valid_from", fieldtype: "Date", label: __("Valid from"), reqd: 1, default: frappe.datetime.get_today() },
				reason(__("Where it comes from"))] },
			correction: { title: __("Suggest a correction"), button: __("Send"), method: "suggest_correction",
				fields: [{ fieldname: "text", fieldtype: "Small Text", label: __("What should change"), reqd: 1,
					description: __("For name, size, colour, code or description. It is corrected in the product folder and comes back through the PIM.") }] },
			off: { title: __("Switch off"), button: __("Switch off"), method: "switch_off", fields: [reason(__("Reason"))] },
			again: { title: __("Put back to waiting"), button: __("Put back"), method: "wait_again", fields: [reason(__("Reason"))] },
		};
		const form = forms[action];
		const dialog = new frappe.ui.Dialog({
			title: form.title,
			fields: (form.no_item ? [] : [{ fieldname: "item", fieldtype: "Link", options: "AMV Product", label: __("Product"), reqd: 1, only_select: 1,
				default: item || "", read_only: item ? 1 : 0,
				get_query: () => ({ query: "amv_core.amv_products.products.search_items" }) }]).concat(form.fields),
			primary_action_label: form.button,
			primary_action: (values) => this.send(dialog, form.method, values),
		});
		dialog.show();
	}

	send(dialog, method, values) {
		this.call(method, values, __("Saving")).then((r) => {
			if (!r) return;
			if (r.result === "different") {
				return frappe.confirm(__("Different: ours is {0}, the bill says {1}. Use the bill's HSN?", [this.esc(r.ours), this.esc(r.bill)]),
					() => this.send(dialog, method, { ...values, replace: 1 }));
			}
			dialog.hide();
			frappe.show_alert({ message: r.result === "confirmed" ? __("HSN confirmed") : r.result === "set" ? __("HSN set on {0} products", [r.items]) : __("Saved"), indicator: "green" });
			this.load();
		});
	}
}
