// The page Inventory: what we can sell, under our own names. data = stock.inventory (without cost when the person may not see it); on = the buttons.
window.amv_stock = window.amv_stock || {};
window.amv_stock.draw_inventory = (root, data, on, state = {}) => {
	const { esc, inr, day, title, section, new_type, brand, pieces, place_options, spread, use, location, location_pick, kind_of, piece_codes, style } = window.amv_stock;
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
		const k = `${x.key}|${p}`, m = state.move[k];
		const button = (what, text) => ` <button class="as-b" data-do="open-${what}" data-k="${esc(k)}">${text}</button>`;
		if (!m) return button("move", "Move") + (x.part && x.missing.length ? button("make", "Make complete") : x.change ? button("change", "Change") : "");
		const cancel = ` <button class="as-b" data-do="close" data-k="${esc(k)}">Cancel</button>`;
		const count = v.qty > 1 ? `<input type="number" min="1" max="${v.qty}" value="${esc(m.n)}" data-count="${esc(k)}" aria-label="Pieces"> ` : "";
		if (m.what === "make") return `${count}<button class="as-b main" data-do="make" data-k="${esc(k)}"${m.now && !m.now.missing.length && !m.now.same ? "" : " disabled"}>Make complete</button>${cancel}`;
		if (m.what === "change") return `${count}<button class="as-b main" data-do="change" data-k="${esc(k)}"${m.now && !m.now.same ? "" : " disabled"}>Save</button>${cancel}`;
		return (m.to === "Split" ? "" : count) + move_to(k, v.qty > 1 || loose_parts(x).length > 1);
	};
	// Move to one place, or Split = how many to each place; the same for one product, one section and a whole modular range
	const ranges_now = {}; // {key: its sections}, filled while drawing
	const sources = (k) => (ranges_now[k] ? ranges_now[k].flatMap((x) => at(x).map(([p, v]) => [x, p, v.qty])) : [parts_of(k)].map(([x, p]) => [x, p, x.places[p].qty]));
	const typed = (m, n) => Object.entries((m.split || {})[n] || {}).map(([to, q]) => [to, Number(q) || 0]).filter(([, q]) => q);
	// Split of one product shows its parts too: a part sent elsewhere takes that many pieces apart, its other parts stay as single parts
	const loose_parts = (x) => (x.set ? x.parts.filter((p) => !p.accessory) : []);
	const split_parts = (k) => (ranges_now[k] ? [] : loose_parts(parts_of(k)[0]));
	const sent = (k, n) => sum(typed(state.move[k], n), ([, q]) => q);
	const apart = (k) => Math.max(0, ...split_parts(k).map((p) => Math.ceil(sent(k, p.id) / p.qty)));
	const stays = (k, n) => sources(k)[n][2] - sent(k, n) - apart(k);
	const moves = (k) => {
		const m = state.move[k];
		const whole = sources(k).flatMap(([x, p, qty], n) => (m.to === "Split" ? typed(m, n) : [[m.to, ranges_now[k] ? qty : Number(m.n)]]).filter(([to]) => to !== p).map(([to, q]) => ({ made: x.made, pieces: q, from: p, to, what: `${kind_of(x)}: ${x.range ? x.section : x.name}` })));
		if (m.to !== "Split" || !apart(k)) return whole;
		const [x, p] = parts_of(k);
		return [...whole, { made: x.made, pieces: apart(k), from: p, to: "" }, ...split_parts(k).flatMap((i) => typed(m, i.id).map(([to, q]) => ({ made: { modular: 0, sections: [[i.id]] }, pieces: q, from: p, to, what: `Part: ${i.name}` })))];
	};
	const ready = (k) => state.move[k].to && moves(k).length && (state.move[k].to !== "Split" || sources(k).every((_s, n) => stays(k, n) >= 0 && typed(state.move[k], n).every(([, q]) => q > 0)) && split_parts(k).every((i) => typed(state.move[k], i.id).every(([, q]) => q > 0)));
	const move_to = (k, many) => {
		const here = new Set(sources(k).map(([, p]) => p)), places = data.places.filter((t) => here.size > 1 || !here.has(t));
		return `<select id="${esc(`${k}|to`)}" data-target="${esc(k)}" aria-label="Move to">${place_options([...places, ...(many ? ["Split"] : [])], state.move[k].to, "Move to")}</select> <button class="as-b main" data-do="move" data-k="${esc(k)}"${ready(k) ? "" : " disabled"}>Move</button> <button class="as-b" data-do="close" data-k="${esc(k)}">Cancel</button>`;
	};
	const split_table = (k) => {
		const m = state.move[k];
		if (!m || m.what !== "move" || m.to !== "Split") return "";
		const cells = (n, from, stay) => data.places.map((t) => `<td>${t === from ? (stay < 0 ? `<span class="as-note">${-stay} too many</span>` : `${stay}<small>${stay === 1 ? "stays" : "stay"}</small>`) : `<input type="number" min="0" id="${esc(`${k}|${n}|${t}`)}" data-split="${esc(k)}" data-n="${n}" data-to="${esc(t)}" value="${esc(((m.split || {})[n] || {})[t] || "")}" placeholder="0" aria-label="${esc(use(t))}">`}</td>`).join("");
		const line = ([x, p, qty], n) => `<tr><td>${x.set ? "<b>Complete:</b> " : x.part ? "<b>Part:</b> " : ""}${x.range ? section(x, x.section) : title(x)}<small>${qty} in ${esc(use(p))}</small></td>${cells(n, p, stays(k, n))}</tr>`;
		const part = (i) => `<tr><td><b>Part:</b> ${esc(i.name)}</td>${cells(i.id, parts_of(k)[1], Math.max(apart(k) * i.qty - sent(k, i.id), 0))}</tr>`;
		return `<div class="as-x"><table><thead><tr><th>How many, and where</th>${data.places.map((t) => `<th>${location(t) ? `${esc(location(t))}<br>` : ""}${esc(use(t))}</th>`).join("")}</tr></thead><tbody>${sources(k).map(line).join("")}${split_parts(k).length > 1 ? split_parts(k).map(part).join("") : ""}</tbody></table></div>`;
	};
	// the window Change: one choice for each part; only what fits and lies in the same place is offered
	const changing = (x, p) => {
		const k = `${x.key}|${p}`, m = state.move[k];
		if (!m || !["change", "make"].includes(m.what) || !m.now) return "";
			const make = m.what === "make", lies = (o) => (o.at || []).map(([t, n]) => `${n} in ${use(t)}`).join(", ");
		const text = (o, chosen) => `${o.name}${o.colour ? ` \u00b7 ${o.colour}` : ""}${o.at ? ` (${lies(o)})` : o.id === chosen ? "" : ` (${o.here} here)`}`;
		const pick = (s, n, none) => `<span>${esc(s.label)}${s.required === 0 && !s.check ? `<small>Optional</small>` : ""}</span><span><select data-slot="${n}" data-k="${esc(k)}" aria-label="${esc(s.label)}">${none ? `<option value="">${none}</option>` : ""}${s.options.map((o) => `<option value="${esc(o.id)}"${o.id === s.chosen ? " selected" : ""}>${esc(text(o, s.chosen))}</option>`).join("")}</select></span>`;
		const main = m.now.main.options.length > 1 ? pick(m.now.main, "main", "") : `<span>${esc(m.now.main.label)}</span><span>${esc(text(m.now.main.options[0], m.now.main.chosen))}</span>`;
		const said = make && m.now.missing.length ? `Not here: ${m.now.missing.map(esc).join(", ")}` : m.now.missing.length ? `Missing: ${m.now.missing.map(esc).join(", ")}. The parts stay single parts.` : m.now.same ? "" : `Becomes: ${title(m.now)}`;
		return `<tr class="as-d"><td colspan="9"><div class="as-change">${main}${m.now.slots.map((s, n) => pick(s, n, s.required && !s.options.length ? "None here" : "None")).join("")}${make ? `<span>Place the complete product in</span><span><select data-stand="${esc(k)}" aria-label="Place the complete product in">${place_options(data.places.filter((t) => location(t) === location(p)), m.to)}</select></span>` : ""}</div><p class="as-m" aria-live="polite">${said}</p></td></tr>`;
	};
	const rate = (p) => (p.cost ? ` ${Math.round((p.gst / p.cost) * 100)}%` : "");
	// the parts of a complete product that lie alone: shown with it, place by place; counted in the group Parts and accessories
	const alone = (x) => (x.set ? x.parts.filter((p) => !p.accessory).map((p) => find(p.id)).filter(Boolean) : []);
	const details = (x) => {
		const here = [x, ...alone(x)].flatMap((l) => at(l).map(([p, v]) => [l, p, v]));
		const places = here.map(([x, p, v], n) => `<tr><td>${spread([[p, v.qty]])}${data.for_sale.includes(p) ? "" : "<small>Not for sale</small>"}</td><td class="l"><b>${kind_of(x)}</b>${n && x.part ? `<small>${title(x)}</small>` : ""}</td><td>${v.qty}</td>${money ? `<td>${inr(v.cost)}</td><td>${inr(v.gst)}</td><td>${inr(v.cost + v.gst)}</td>` : ""}${data.may_act ? `<td>${moving(x, p, v)}</td>` : ""}</tr>${changing(x, p)}${split_table(`${x.key}|${p}`) && `<tr class="as-d"><td colspan="9">${split_table(`${x.key}|${p}`)}</td></tr>`}`).join("");
		const cost = (p) => (money ? `<td>${inr(p.cost)}</td><td>${inr(p.gst)}</td><td>${inr(p.cost + p.gst)}</td>` : "");
		const parts = x.parts.map((p) => `<tr><td>${esc(p.name)}<small>${esc(p.code)}${p.accessory ? " &middot; Accessory" : ""}</small>${piece_codes(p)}</td><td>${p.qty}</td><td>${p.mrp ? inr(p.mrp) : ""}</td>${cost(p)}</tr>${p.holds.map((h) => `<tr class="as-i"><td>${title(h)}<small>${esc(h.code)}</small></td><td>${h.qty * p.qty}</td><td></td>${h.cost == null ? (money ? "<td></td><td></td><td></td>" : "") : cost({ cost: h.cost * p.qty, gst: (h.gst || 0) * p.qty })}</tr>`).join("")}`).join("");
		const total = x.parts.length > 1 ? `<tr class="as-t"><td>Total for one</td><td></td><td>${x.mrp ? inr(x.mrp) : ""}</td>${cost({ cost: sum(x.parts, (p) => p.cost), gst: sum(x.parts, (p) => p.gst) })}</tr>` : "";
		const history = money && state.history[x.key]
			? `<table><thead><tr><th>Bill</th><th class="l">Item</th><th>In stock since</th><th>Pieces</th><th>Cost each</th><th>Cost</th><th>GST</th><th>With GST</th></tr></thead><tbody>${x.history
				.map((h) => `<tr><td><a href="/desk/purchase-invoice/${encodeURIComponent(h.entry)}">${esc(h.bill)}</a><small>${day(h.date)}</small></td><td class="l">${esc((x.parts.find((p) => p.code === h.item) || {}).name)}<small>${esc(h.item)}</small></td><td>${day(h.since)}</td><td>${h.qty}</td><td>${inr(h.cost / h.qty)}</td><td>${inr(h.cost)}</td><td>${inr(h.gst)}</td><td>${inr(h.cost + h.gst)}</td></tr>`).join("")}</tbody></table>`
			: "";
		const m = money ? `<th>Cost</th><th>GST</th><th>With GST</th>` : "";
		return `<tr class="as-d"><td colspan="5"><div class="as-x"><table><thead><tr><th>In</th><th class="l">What is there</th><th>Pieces</th>${m}${data.may_act ? "<th></th>" : ""}</tr></thead><tbody>${places}</tbody></table></div><br>
			<div class="as-x"><table><thead><tr><th>${x.set ? "Parts of one" : "Code"}</th><th>Qty</th><th>MRP</th>${money ? `<th>Average cost</th><th>GST${x.parts.length === 1 ? rate(x.parts[0]) : ""}</th><th>With GST</th>` : ""}</tr></thead><tbody>${parts}${total}</tbody></table></div>
			${money && x.history.length ? `<br><div class="as-act"><button class="as-b" data-do="history" data-k="${esc(x.key)}" aria-expanded="${!!state.history[x.key]}">Purchase history</button></div><div class="as-x">${history}</div>` : ""}</td></tr>`;
	};
	const row = (x) => {
		const split = at(x), many = Object.keys(x.places).length > 1 && !state.place, n = available(x);
		const where = spread(split.map(([p, v]) => [p, v.qty]), many || split.some(([, v]) => v.qty > 1));
		const fits = x.fits.length ? `<small class="as-under"><b>Accessory</b> &middot; Fits: ${esc(x.fits.slice(0, 4).join(", "))}${x.fits.length > 4 ? ` and ${x.fits.length - 4} more` : ""}</small>` : "";
		// said plainly: a complete product, or only a part; and which of its parts also lie alone
		const lacks = x.missing.length ? ` &middot; missing: ${x.missing.map(esc).join(", ")}` : "", check = x.check ? " &middot; please check the parts" : "";
		const made = x.part && !x.fits.length ? `<small class="as-under"><b>Part</b>${lacks}</small>` : x.of > 1 || lacks ? `<small class="as-under"><b>${x.range ? "Complete section" : "Complete"}</b> &middot; ${x.of - x.missing.length} of ${x.of} parts${check}${lacks}</small>` : "";
		const parts = alone(x).map((l) => `${esc(l.name)}: ${spread(Object.entries(l.places).map(([p, v]) => [p, v.qty]), true)}`);
		const also = parts.length ? `<small class="as-under"><b>Parts</b> &middot; ${parts.join("; ")}</small>` : "";
		return `<tr>${x.range ? "<td>" : `${brand(x)}<td class="as-name">`}<button class="as-o" data-open="${esc(x.key)}" aria-expanded="${!!state.open[x.key]}">${x.range ? section(x, x.section) : title(x)}</button>${made}${also}${fits}</td><td class="l">${where}</td><td class="${n ? "as-av" : "as-m"}">${n || "Not for sale"}</td><td>${x.mrp ? inr(x.mrp) : `<span class="as-m">To be confirmed</span>`}</td></tr>${state.open[x.key] ? details(x) : ""}`;
	};

	// a modular range is one line; inside stand its sections, each with its parts. How they stand together is decided on the quotation
	const range = (name, list) => {
		const held_in = {}, n = sum(list, available), colours = [...new Set(list.map((x) => x.colour).filter(Boolean))], key = `${list[0].type}|${name}`;
		list.forEach((x) => at(x).forEach(([p, v]) => (held_in[p] = (held_in[p] || 0) + v.qty)));
		ranges_now[key] = list;
		const act = !data.may_act ? "" : `<div class="as-act">${state.move[key] ? move_to(key, true) : `<button class="as-b" data-do="open-move" data-k="${esc(key)}">Move sections</button>`}</div>${split_table(key)}`;
		const inside = `<tr class="as-d"><td colspan="5">${act}<div class="as-x"><table><thead><tr><th>Section</th><th class="l">In</th><th>Available</th><th>MRP</th></tr></thead><tbody>${list.map((x, n) => (new_type(list, n) && `<tr class="as-g"><td colspan="4">${new_type(list, n)}</td></tr>`) + row(x)).join("")}</tbody></table></div></td></tr>`;
		return `<tr>${brand(list[0])}<td class="as-name"><button class="as-o" data-range="${esc(key)}" aria-expanded="${!!state.ranges[key]}">${title({ name, colour: colours.length > 2 ? `${colours.length} colours` : colours.join(" / ") })}</button><small class="as-under">Modular range</small></td><td class="l">${spread(Object.entries(held_in), true)}</td><td class="${n ? "as-av" : "as-m"}">${n ? `${n} ${n === 1 ? "section" : "sections"}` : "Not for sale"}</td><td><span class="as-m">By section</span></td></tr>${state.ranges[key] ? inside : ""}`;
	};

	const todo = () => {
		const words = data.open.pieces ? [`${pieces(data.open.pieces)} in New arrivals`] : [];
		if (data.wrong.length) words.push(`${data.wrong.length} to check`);
		if (data.elsewhere.length) words.push("goods in other warehouses");
		if (!words.length) return "";
		const cost = (o) => (money ? `<small>Cost ${inr(o.cost)} + GST ${inr(o.gst)} = ${inr(o.cost + o.gst)}</small>` : "");
		const lack = data.open.missing ? `<small>${data.open.missing} ${data.open.missing === 1 ? "product misses" : "products miss"} a part</small>` : "";
		const inside = state.todo
			? `<table><tbody>${data.open.pieces ? `<tr><td>${pieces(data.open.pieces)} in New arrivals${lack}${cost(data.open)}</td><td><button class="as-b" data-do="arrivals">New arrivals</button></td></tr>` : ""}
				${data.wrong.map((w, n) => `<tr><td>${title(w)}<small>${pieces(w.pieces)} in ${esc(w.place)}: the parts are no longer all there by ERPNext's count</small></td><td>${data.may_act ? `<button class="as-b" data-do="off" data-n="${n}">Take off the list</button>` : ""}</td></tr>`).join("")}
				${data.elsewhere.length ? `<tr><td>Goods in ${data.elsewhere.map(esc).join(", ")}<small>Move them in ERPNext to one of our places to see them here</small></td><td></td></tr>` : ""}</tbody></table>`
			: "";
		return `<button class="as-o as-note" data-do="todo" aria-expanded="${state.todo}">To do: ${words.join(" &middot; ")}</button>${inside}`;
	};

	const draw = () => {
		const focus = document.activeElement && root.contains(document.activeElement) ? document.activeElement.id : "";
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
			else rows.push({ type: x.part ? "Parts and accessories" : x.type, range: x.range, list: [x] });
		});
		const body = rows.map((r) => (r.type === group ? "" : `<tr class="as-g"><td colspan="5">${esc((group = r.type))}</td></tr>`) + (r.range ? range(r.range, r.list) : row(r.list[0]))).join("");
		const cost = sum(lines, (x) => sum(at(x), ([, v]) => v.cost || 0)), gst = sum(lines, (x) => sum(at(x), ([, v]) => v.gst || 0));
		root.innerHTML = `${style}<div class="as">
			<div class="as-top">${location_pick(data.locations, state.location)}${["", ...new Set(data.places.map(use))].map((p) => `<button class="as-pill" data-at="${esc(p)}" aria-pressed="${p === state.place}">${esc(p || "All")}</button>`).join("")}</div>
			<div class="as-top">${lists}</div>${todo()}
			${lines.length ? `<div class="as-x"><table><thead><tr><th>Brand</th><th class="l">Product</th><th class="l">In</th><th>Available</th><th>MRP</th></tr></thead><tbody>${body}</tbody></table></div>` : `<p class="as-none">Nothing here.</p>`}
			<div class="as-foot"><div><span>Products</span>${rows.filter((r) => !r.list[0].part).length}</div><div><span>Pieces</span>${sum(lines, held)}</div>${money ? `<div><span>Stock value excl. GST</span><b>${inr(cost)}</b></div><div><span>GST</span>${inr(gst)}</div><div><span>With GST</span>${inr(cost + gst)}</div>` : ""}</div>
		</div>`;
		const again = focus && document.getElementById(focus);
		if (again) again.focus();
	};

	const parts_of = (k) => {
		const cut = k.lastIndexOf("|");
		return [find(k.slice(0, cut)), k.slice(cut + 1)];
	};
	const ask = (k, ids) => {
		const [x, p] = parts_of(k);
		const make = state.move[k].what === "make";
		on.parts(x, p, ids, make ? p : null).then((now) => {
			if (!state.move[k]) return; // closed meanwhile
			state.move[k].now = now;
			const open = make && !state.move[k].touched && now.slots.find((s) => s.required && !s.chosen && s.options.length);
			const near = (f) => open.options.find((o) => o.at.some(([t]) => f(t)));
			if (open) return ask(k, [...now.ids, (near((t) => t === p) || near((t) => data.places.includes(t)) || open.options[0]).id]); // proposed: what lies beside it, then what has its place
			draw();
		});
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
			const what = d.do.slice(5);
			state.move[d.k] = { what, n: what === "move" ? sources(d.k)[0][2] : 1, to: what === "make" ? parts_of(d.k)[1] : "" };
			if (what !== "move") ask(d.k);
		} else if (d.do === "close") delete state.move[d.k];
		else if (d.do === "arrivals") return on.arrivals();
		else if (d.do === "off") return on.take_off(data.wrong[d.n]);
		else if (["move", "change", "make"].includes(d.do)) {
			const m = state.move[d.k], rows = d.do === "move" ? moves(d.k) : [];
			delete state.move[d.k];
			if (d.do === "move") return on.move(rows);
			const [x, p] = parts_of(d.k);
			if (d.do === "make") return on.make(x, Number(m.n), p, m.now.ids, m.to);
			return on.change(x, Number(m.n), p, m.now.ids);
		} else return;
		draw();
	};
	root.onchange = (e) => {
		const d = e.target.dataset;
		if ("location" in d) state.location = e.target.value;
		else if (d.pick) {
			state.pick[d.pick] = e.target.value;
			LISTS.slice(LISTS.findIndex(([k]) => k === d.pick) + 1).forEach(([k]) => delete state.pick[k]);
		} else if (d.stand) state.move[d.stand].to = e.target.value;
		else if (d.target) state.move[d.target].to = e.target.value;
		else if (d.count) state.move[d.count].n = e.target.value;
		else if (d.split) {
			const all = (state.move[d.split].split = state.move[d.split].split || {});
			(all[d.n] = all[d.n] || {})[d.to] = e.target.value;
		} else if (d.slot) {
			const { main, slots } = state.move[d.k].now, chosen = (state.move[d.k].touched = true) && slots.map((s, n) => (String(n) === d.slot ? e.target.value : s.chosen));
			return ask(d.k, [d.slot === "main" ? e.target.value : main.chosen, ...chosen.filter(Boolean)]);
		}
		else return;
		draw();
	};
	draw();
};
