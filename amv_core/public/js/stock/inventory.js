// The page Inventory: what we can sell, under our own names. data = stock.inventory (without cost when the person may not see it); on = the buttons.
window.amv_stock = window.amv_stock || {};
window.amv_stock.draw_inventory = (root, data, on, state = {}) => {
	const { esc, inr, day, title, pieces, place_options, spread, use, location, location_pick, style } = window.amv_stock;
	Object.assign(state, { place: "", location: "", pick: {}, open: {}, history: {}, move: {}, todo: false, ...state });
	const LISTS = [["brand", "All brands"], ["division", "All divisions"], ["category", "All categories"], ["type", "All types"]];
	const money = !!data.money;
	const at = (x) => Object.entries(x.places).filter(([p]) => (!state.place || use(p) === state.place) && (!state.location || location(p) === state.location)).sort((a, b) => data.places.indexOf(a[0]) - data.places.indexOf(b[0]));
	const sum = (list, f) => list.reduce((n, x) => n + f(x), 0);
	const available = (x) => sum(at(x).filter(([p]) => data.for_sale.includes(p)), ([, v]) => v.qty);
	const held = (x) => sum(at(x), ([, v]) => v.qty);
	const fits = (x, upto = LISTS.length) => at(x).length && LISTS.slice(0, upto).every(([k]) => !state.pick[k] || x[k] === state.pick[k]);
	const find = (key) => data.lines.find((x) => x.key === key);

	const moving = (x, p, v) => {
		const k = `${x.key}|${p}`, m = state.move[k], targets = [...data.places.filter((t) => t !== p), ...(x.part ? [p.slice(0, p.length - use(p).length) + "New arrivals"] : [])];
		if (!m) return `<button class="as-b" data-do="open-move" data-k="${esc(k)}">Move</button>${x.set ? ` <button class="as-b" data-do="open-undo" data-k="${esc(k)}">Undo product</button>` : ""}`;
		const count = v.qty > 1 ? `<input type="number" min="1" max="${v.qty}" value="${m.n}" data-count="${esc(k)}" aria-label="Pieces"> ` : "";
		return m.what === "move"
			? `${count}<select data-target="${esc(k)}" aria-label="Move to">${place_options(targets, m.to, "Move to")}</select> <button class="as-b main" data-do="move" data-k="${esc(k)}"${m.to ? "" : " disabled"}>Move</button> <button class="as-b" data-do="close" data-k="${esc(k)}">Cancel</button>`
			: `<span class="as-m">Parts go back to New arrivals</span> ${count}<button class="as-b main" data-do="undo" data-k="${esc(k)}">Undo product</button> <button class="as-b" data-do="close" data-k="${esc(k)}">Cancel</button>`;
	};
	const rate = (p) => (p.cost ? ` ${Math.round((p.gst / p.cost) * 100)}%` : "");
	const details = (x) => {
		const places = at(x).map(([p, v]) => `<tr><td>${spread([[p, v.qty]])}${data.for_sale.includes(p) ? "" : "<small>Not for sale</small>"}</td><td>${v.qty}</td>${money ? `<td>${inr(v.cost)}</td><td>${inr(v.gst)}</td><td>${inr(v.cost + v.gst)}</td>` : ""}${data.may_act ? `<td>${moving(x, p, v)}</td>` : ""}</tr>`).join("");
		const cost = (p) => (money ? `<td>${inr(p.cost)}</td><td>${inr(p.gst)}</td><td>${inr(p.cost + p.gst)}</td>` : "");
		const parts = x.parts.map((p) => `<tr><td>${esc(p.name)}<small>${esc(p.code)}</small></td><td>${p.qty}</td><td>${p.mrp ? inr(p.mrp) : ""}</td>${cost(p)}</tr>`).join("");
		const total = x.parts.length > 1 ? `<tr class="as-t"><td>Total for one</td><td></td><td>${x.mrp ? inr(x.mrp) : ""}</td>${cost({ cost: sum(x.parts, (p) => p.cost), gst: sum(x.parts, (p) => p.gst) })}</tr>` : "";
		const history = money && state.history[x.key]
			? `<table><thead><tr><th>Bill</th><th class="l">Item</th><th>In stock since</th><th>Pieces</th><th>Cost each</th><th>Cost</th><th>GST</th><th>With GST</th></tr></thead><tbody>${x.history
				.map((h) => `<tr><td><a href="/desk/purchase-invoice/${encodeURIComponent(h.entry)}">${esc(h.bill)}</a><small>${day(h.date)}</small></td><td class="l">${esc((x.parts.find((p) => p.code === h.item) || {}).name)}<small>${esc(h.item)}</small></td><td>${day(h.since)}</td><td>${h.qty}</td><td>${inr(h.cost / h.qty)}</td><td>${inr(h.cost)}</td><td>${inr(h.gst)}</td><td>${inr(h.cost + h.gst)}</td></tr>`).join("")}</tbody></table>`
			: "";
		const m = money ? `<th>Cost</th><th>GST</th><th>With GST</th>` : "";
		return `<tr class="as-d"><td colspan="4"><div class="as-x"><table><thead><tr><th>In</th><th>Pieces</th>${m}${data.may_act ? "<th></th>" : ""}</tr></thead><tbody>${places}</tbody></table></div><br>
			<div class="as-x"><table><thead><tr><th>${x.set ? "Parts of one" : "Code"}</th><th>Qty</th><th>MRP</th>${money ? `<th>Average cost</th><th>GST${x.parts.length === 1 ? rate(x.parts[0]) : ""}</th><th>With GST</th>` : ""}</tr></thead><tbody>${parts}${total}</tbody></table></div>
			${money && x.history.length ? `<br><div class="as-act"><button class="as-b" data-do="history" data-k="${esc(x.key)}" aria-expanded="${!!state.history[x.key]}">Purchase history</button></div><div class="as-x">${history}</div>` : ""}</td></tr>`;
	};
	const row = (x) => {
		const split = at(x), many = Object.keys(x.places).length > 1 && !state.place, n = available(x);
		const where = spread(split.map(([p, v]) => [p, v.qty]), many || split.some(([, v]) => v.qty > 1));
		return `<tr><td><button class="as-o" data-open="${esc(x.key)}" aria-expanded="${!!state.open[x.key]}">${title(x)}</button></td><td class="l">${where}</td><td class="${n ? "as-av" : "as-m"}">${n || "Not for sale"}</td><td>${x.mrp ? inr(x.mrp) : `<span class="as-m">To be confirmed</span>`}</td></tr>${state.open[x.key] ? details(x) : ""}`;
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
			return `<select data-pick="${k}" aria-label="${all}"><option value="">${all}</option>${found.map((v) => `<option value="${esc(v)}"${v === state.pick[k] ? " selected" : ""}>${esc(v)} (${sum(data.lines.filter((x) => fits(x, n) && x[k] === v), held)})</option>`).join("")}</select>`;
		}).join("");
		let group = null;
		const body = lines.map((x) => (x.type === group ? "" : `<tr class="as-g"><td colspan="4">${esc((group = x.type))}</td></tr>`) + row(x)).join("");
		const cost = sum(lines, (x) => sum(at(x), ([, v]) => v.cost || 0)), gst = sum(lines, (x) => sum(at(x), ([, v]) => v.gst || 0));
		root.innerHTML = `${style}<div class="as">
			<div class="as-top">${location_pick(data.locations, state.location)}${["", ...new Set(data.places.map(use))].map((p) => `<button class="as-pill" data-at="${esc(p)}" aria-pressed="${p === state.place}">${esc(p || "All")}</button>`).join("")}</div>
			<div class="as-top">${lists}</div>${todo()}
			${lines.length ? `<div class="as-x"><table><thead><tr><th>Product</th><th class="l">In</th><th>Available</th><th>MRP</th></tr></thead><tbody>${body}</tbody></table></div>` : `<p class="as-none">Nothing here.</p>`}
			<div class="as-foot"><div><span>Products</span>${lines.length}</div><div><span>Pieces</span>${sum(lines, held)}</div>${money ? `<div><span>Stock value excl. GST</span><b>${inr(cost)}</b></div><div><span>GST</span>${inr(gst)}</div><div><span>With GST</span>${inr(cost + gst)}</div>` : ""}</div>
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
		else if (d.open) state.open[d.open] = !state.open[d.open];
		else if (d.do === "todo") state.todo = !state.todo;
		else if (d.do === "history") state.history[d.k] = !state.history[d.k];
		else if (d.do === "open-move" || d.do === "open-undo") {
			const [x, p] = parts_of(d.k);
			state.move[d.k] = { what: d.do.slice(5), n: x.places[p].qty, to: "" };
		} else if (d.do === "close") delete state.move[d.k];
		else if (d.do === "arrivals") return on.arrivals();
		else if (d.do === "off") return on.take_off(data.wrong[d.n]);
		else if (d.do === "move" || d.do === "undo") {
			const [x, p] = parts_of(d.k), m = state.move[d.k];
			delete state.move[d.k];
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
