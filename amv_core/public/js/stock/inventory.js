// The page Inventory: what we can sell, under our own names. data = stock.inventory (without cost when the person may not see it); on = the buttons.
window.amv_stock = window.amv_stock || {};
window.amv_stock.draw_inventory = (root, data, on, state = {}) => {
	const { esc, inr, day, title, section, new_type, brand, pieces, place_options, spread, use, location, location_pick, style } = window.amv_stock;
	Object.assign(state, { place: "", location: "", pick: {}, open: {}, ranges: {}, history: {}, move: {}, todo: false, ...state });
	const LISTS = [["brand", "All brands"], ["division", "All divisions"], ["category", "All categories"], ["type", "All types"], ["brand_range", "All ranges"]];
	const money = !!data.money;
	const at = (x) => Object.entries(x.places).filter(([p]) => (!state.place || use(p) === state.place) && (!state.location || location(p) === state.location)).sort((a, b) => data.places.indexOf(a[0]) - data.places.indexOf(b[0]));
	const sum = (list, f) => list.reduce((n, x) => n + f(x), 0);
	const available = (x) => sum(at(x).filter(([p]) => data.for_sale.includes(p)), ([, v]) => v.qty);
	const held = (x) => sum(at(x), ([, v]) => v.qty);
	const fits = (x, upto = LISTS.length) => at(x).length && LISTS.slice(0, upto).every(([k]) => !state.pick[k] || x[k] === state.pick[k]);
	const find = (key) => data.lines.find((x) => x.key === key);

	const moving = (x, p, v) => {
		const k = `${x.key}|${p}`, m = state.move[k], targets = [...data.places.filter((t) => t !== p), ...(x.part ? [p.slice(0, p.length - use(p).length) + "New arrivals"] : [])];
		const button = (what, text) => ` <button class="as-b" data-do="open-${what}" data-k="${esc(k)}">${text}</button>`;
		if (!m) return button("move", "Move") + (v.add.length ? button("add", "Add accessory") : "") + (x.extras.length ? button("remove", "Remove accessory") : "") + (x.undo ? button("undo", x.range ? "Undo section" : "Undo product") : "");
		const cancel = ` <button class="as-b" data-do="close" data-k="${esc(k)}">Cancel</button>`;
		if (m.what === "add" || m.what === "remove") {
			const list = m.what === "add" ? v.add : x.extras, most = m.what === "add" ? Math.min(v.qty, (list.find((a) => a.id === m.to) || { qty: 1 }).qty) : v.qty;
			return `${most > 1 ? `<input type="number" min="1" max="${most}" value="${Math.min(m.n, most)}" data-count="${esc(k)}" aria-label="Pieces"> ` : ""}<select data-target="${esc(k)}" aria-label="Accessory">${list.map((a) => `<option value="${esc(a.id)}"${a.id === m.to ? " selected" : ""}>${esc(a.name)}</option>`).join("")}</select> <button class="as-b main" data-do="${m.what}" data-k="${esc(k)}">${m.what === "add" ? "Add" : "Remove"}</button>${cancel}`;
		}
		const count = v.qty > 1 ? `<input type="number" min="1" max="${v.qty}" value="${m.n}" data-count="${esc(k)}" aria-label="Pieces"> ` : "";
		return m.what === "move"
			? `${count}<select data-target="${esc(k)}" aria-label="Move to">${place_options(targets, m.to, "Move to")}</select> <button class="as-b main" data-do="move" data-k="${esc(k)}"${m.to ? "" : " disabled"}>Move</button>${cancel}`
			: `<span class="as-m">Parts go back to New arrivals</span> ${count}<button class="as-b main" data-do="undo" data-k="${esc(k)}">${x.range ? "Undo section" : "Undo product"}</button>${cancel}`;
	};
	const rate = (p) => (p.cost ? ` ${Math.round((p.gst / p.cost) * 100)}%` : "");
	const details = (x) => {
		const places = at(x).map(([p, v]) => `<tr><td>${spread([[p, v.qty]])}${data.for_sale.includes(p) ? "" : "<small>Not for sale</small>"}</td><td>${v.qty}</td>${money ? `<td>${inr(v.cost)}</td><td>${inr(v.gst)}</td><td>${inr(v.cost + v.gst)}</td>` : ""}${data.may_act ? `<td>${moving(x, p, v)}</td>` : ""}</tr>`).join("");
		const cost = (p) => (money ? `<td>${inr(p.cost)}</td><td>${inr(p.gst)}</td><td>${inr(p.cost + p.gst)}</td>` : "");
		const parts = x.parts.map((p) => `<tr><td>${esc(p.name)}<small>${esc(p.code)}${p.accessory ? " &middot; Accessory" : ""}</small></td><td>${p.qty}</td><td>${p.mrp ? inr(p.mrp) : ""}</td>${cost(p)}</tr>`).join("");
		const total = x.parts.length > 1 ? `<tr class="as-t"><td>Total for one</td><td></td><td>${x.mrp ? inr(x.mrp) : ""}</td>${cost({ cost: sum(x.parts, (p) => p.cost), gst: sum(x.parts, (p) => p.gst) })}</tr>` : "";
		const history = money && state.history[x.key]
			? `<table><thead><tr><th>Bill</th><th class="l">Item</th><th>In stock since</th><th>Pieces</th><th>Cost each</th><th>Cost</th><th>GST</th><th>With GST</th></tr></thead><tbody>${x.history
				.map((h) => `<tr><td><a href="/desk/purchase-invoice/${encodeURIComponent(h.entry)}">${esc(h.bill)}</a><small>${day(h.date)}</small></td><td class="l">${esc((x.parts.find((p) => p.code === h.item) || {}).name)}<small>${esc(h.item)}</small></td><td>${day(h.since)}</td><td>${h.qty}</td><td>${inr(h.cost / h.qty)}</td><td>${inr(h.cost)}</td><td>${inr(h.gst)}</td><td>${inr(h.cost + h.gst)}</td></tr>`).join("")}</tbody></table>`
			: "";
		const m = money ? `<th>Cost</th><th>GST</th><th>With GST</th>` : "";
		return `<tr class="as-d"><td colspan="5"><div class="as-x"><table><thead><tr><th>In</th><th>Pieces</th>${m}${data.may_act ? "<th></th>" : ""}</tr></thead><tbody>${places}</tbody></table></div><br>
			<div class="as-x"><table><thead><tr><th>${x.set ? "Parts of one" : "Code"}</th><th>Qty</th><th>MRP</th>${money ? `<th>Average cost</th><th>GST${x.parts.length === 1 ? rate(x.parts[0]) : ""}</th><th>With GST</th>` : ""}</tr></thead><tbody>${parts}${total}</tbody></table></div>
			${money && x.history.length ? `<br><div class="as-act"><button class="as-b" data-do="history" data-k="${esc(x.key)}" aria-expanded="${!!state.history[x.key]}">Purchase history</button></div><div class="as-x">${history}</div>` : ""}</td></tr>`;
	};
	const row = (x) => {
		const split = at(x), many = Object.keys(x.places).length > 1 && !state.place, n = available(x);
		const where = spread(split.map(([p, v]) => [p, v.qty]), many || split.some(([, v]) => v.qty > 1));
		const fits = x.fits.length ? `<small class="as-under">Accessory &middot; Fits: ${esc(x.fits.slice(0, 4).join(", "))}${x.fits.length > 4 ? ` and ${x.fits.length - 4} more` : ""}</small>` : "";
		return `<tr>${x.range ? "<td>" : `${brand(x)}<td class="as-name">`}<button class="as-o" data-open="${esc(x.key)}" aria-expanded="${!!state.open[x.key]}">${x.range ? section(x, x.section) : title(x)}</button>${fits}</td><td class="l">${where}</td><td class="${n ? "as-av" : "as-m"}">${n || "Not for sale"}</td><td>${x.mrp ? inr(x.mrp) : `<span class="as-m">To be confirmed</span>`}</td></tr>${state.open[x.key] ? details(x) : ""}`;
	};

	// a modular range is one line; inside stand its sections, each with its parts. How they stand together is decided on the quotation
	const range = (name, list) => {
		const held_in = {}, n = sum(list, available), colours = [...new Set(list.map((x) => x.colour).filter(Boolean))], key = `${list[0].type}|${name}`;
		list.forEach((x) => at(x).forEach(([p, v]) => (held_in[p] = (held_in[p] || 0) + v.qty)));
		const inside = `<tr class="as-d"><td colspan="5"><div class="as-x"><table><thead><tr><th>Section</th><th class="l">In</th><th>Available</th><th>MRP</th></tr></thead><tbody>${list.map((x, n) => (new_type(list, n) && `<tr class="as-g"><td colspan="4">${new_type(list, n)}</td></tr>`) + row(x)).join("")}</tbody></table></div></td></tr>`;
		return `<tr>${brand(list[0])}<td class="as-name"><button class="as-o" data-range="${esc(key)}" aria-expanded="${!!state.ranges[key]}">${title({ name, colour: colours.length > 2 ? `${colours.length} colours` : colours.join(" / ") })}</button><small class="as-under">Modular range</small></td><td class="l">${spread(Object.entries(held_in), true)}</td><td class="${n ? "as-av" : "as-m"}">${n ? `${n} ${n === 1 ? "section" : "sections"}` : "Not for sale"}</td><td><span class="as-m">By section</span></td></tr>${state.ranges[key] ? inside : ""}`;
	};

	const todo = () => {
		const count = (kind) => sum(data.open.filter((o) => o.kind === kind), (o) => o.pieces);
		const words = [["make", "to make"], ["ready", "to place"], ["wait", "awaiting parts"], ["assign", "to be assigned"]].filter(([k]) => count(k)).map(([k, w]) => `${count(k)} ${w}`);
		if (data.wrong.length) words.push(`${data.wrong.length} to check`);
		if (data.elsewhere.length) words.push("goods in other warehouses");
		if (!words.length) return "";
		const cost = (o) => (money ? `<small>Cost ${inr(o.cost)} + GST ${inr(o.gst)} = ${inr(o.cost + o.gst)}</small>` : "");
		const inside = state.todo
			? `<table><tbody>${data.open.filter((o) => o.kind === "wait" || o.kind === "assign").map((o) => `<tr><td>${title(o)}${cost(o)}</td><td>${o.kind === "wait" ? `Missing: ${o.missing.map(esc).join(", ")}` : `${pieces(o.pieces)} to be assigned`}</td></tr>`).join("")}
				${data.wrong.map((w, n) => `<tr><td>${title(w)}<small>${pieces(w.pieces)} in ${esc(w.place)}: the parts are no longer all there by ERPNext's count</small></td><td>${data.may_act ? `<button class="as-b" data-do="off" data-n="${n}">Take off the list</button>` : ""}</td></tr>`).join("")}
				${data.elsewhere.length ? `<tr><td>Goods in ${data.elsewhere.map(esc).join(", ")}<small>Move them in ERPNext to one of our places to see them here</small></td><td></td></tr>` : ""}</tbody></table><div class="as-act"><button class="as-b" data-do="arrivals">New arrivals</button></div>`
			: "";
		return `<button class="as-o as-note" data-do="todo" aria-expanded="${state.todo}">To do: ${words.join(" &middot; ")}</button>${inside}`;
	};

	const draw = () => {
		const lines = data.lines.filter((x) => fits(x));
		const lists = LISTS.map(([k, all], n) => {
			const found = [...new Set(data.lines.filter((x) => fits(x, n)).map((x) => x[k]).filter(Boolean))].sort();
			if (!found.length) return "";
			return `<select data-pick="${k}" aria-label="${all}"><option value="">${all}</option>${found.map((v) => `<option value="${esc(v)}"${v === state.pick[k] ? " selected" : ""}>${esc(v)} (${sum(data.lines.filter((x) => fits(x, n) && x[k] === v), held)})</option>`).join("")}</select>`;
		}).join("");
		let group = null;
		const rows = []; // one for each product, and one for each modular range
		lines.forEach((x) => {
			const same = x.range && rows.find((r) => r.range === x.range && r.type === x.type);
			if (same) same.list.push(x);
			else rows.push({ type: x.type, range: x.range, list: [x] });
		});
		const body = rows.map((r) => (r.type === group ? "" : `<tr class="as-g"><td colspan="5">${esc((group = r.type))}</td></tr>`) + (r.range ? range(r.range, r.list) : row(r.list[0]))).join("");
		const cost = sum(lines, (x) => sum(at(x), ([, v]) => v.cost || 0)), gst = sum(lines, (x) => sum(at(x), ([, v]) => v.gst || 0));
		root.innerHTML = `${style}<div class="as">
			<div class="as-top">${location_pick(data.locations, state.location)}${["", ...new Set(data.places.map(use))].map((p) => `<button class="as-pill" data-at="${esc(p)}" aria-pressed="${p === state.place}">${esc(p || "All")}</button>`).join("")}</div>
			<div class="as-top">${lists}</div>${todo()}
			${lines.length ? `<div class="as-x"><table><thead><tr><th>Brand</th><th class="l">Product</th><th class="l">In</th><th>Available</th><th>MRP</th></tr></thead><tbody>${body}</tbody></table></div>` : `<p class="as-none">Nothing here.</p>`}
			<div class="as-foot"><div><span>Products</span>${rows.length}</div><div><span>Pieces</span>${sum(lines, held)}</div>${money ? `<div><span>Stock value excl. GST</span><b>${inr(cost)}</b></div><div><span>GST</span>${inr(gst)}</div><div><span>With GST</span>${inr(cost + gst)}</div>` : ""}</div>
		</div>`;
	};

	const parts_of = (k) => {
		const cut = k.lastIndexOf("|");
		return [find(k.slice(0, cut)), k.slice(cut + 1)];
	};
	root.onclick = (e) => {
		const b = e.target.closest("button");
		if (!b || b.disabled) return;
		const d = b.dataset;
		if ("at" in d) state.place = d.at;
		else if (d.range) state.ranges[d.range] = !state.ranges[d.range];
		else if (d.open) state.open[d.open] = !state.open[d.open];
		else if (d.do === "todo") state.todo = !state.todo;
		else if (d.do === "history") state.history[d.k] = !state.history[d.k];
		else if ((d.do || "").startsWith("open-")) {
			const [x, p] = parts_of(d.k);
			const what = d.do.slice(5), first = { add: x.places[p].add, remove: x.extras }[what];
			state.move[d.k] = { what, n: first ? 1 : x.places[p].qty, to: first ? first[0].id : "" };
		} else if (d.do === "close") delete state.move[d.k];
		else if (d.do === "arrivals") return on.arrivals();
		else if (d.do === "off") return on.take_off(data.wrong[d.n]);
		else if (["move", "undo", "add", "remove"].includes(d.do)) {
			const [x, p] = parts_of(d.k), m = state.move[d.k];
			delete state.move[d.k];
			if (d.do === "add" || d.do === "remove") return on[d.do](x, Number(m.n), p, m.to);
			return d.do === "move" ? on.move(x, Number(m.n), p, m.to) : on.undo(x, Number(m.n), p);
		} else return;
		draw();
	};
	root.onchange = (e) => {
		const d = e.target.dataset;
		if ("location" in d) state.location = e.target.value;
		else if (d.pick) {
			state.pick[d.pick] = e.target.value;
			LISTS.slice(LISTS.findIndex(([k]) => k === d.pick) + 1).forEach(([k]) => delete state.pick[k]);
		} else if (d.target) state.move[d.target].to = e.target.value;
		else if (d.count) state.move[d.count].n = e.target.value;
		else return;
		draw();
	};
	draw();
};
