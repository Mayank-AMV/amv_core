// The page New arrivals: what came and has no place yet, in the same list as Inventory. Place opens the window (move.js): how many where, complete or as parts.
// data = stock.arrivals (without cost when the person may not see it); on = what the buttons do.
window.amv_stock = window.amv_stock || {};
window.amv_stock.draw_arrivals = (root, data, on, state = {}) => {
	const { esc, inr, title, new_type, pieces, options, place_options, location, location_pick, piece_codes, coded, freeze, style } = window.amv_stock;
	Object.assign(state, { bill: "", location: "", pick: {}, open: {}, shut: {}, search: "", ...state });
	const LISTS = [["brand", "All brands"], ["division", "All divisions"], ["category", "All categories"]];
	const id = (r) => `${r.at}|${r.key}`, sum = (list, f) => list.reduce((n, x) => n + f(x), 0), find = (key) => data.rows.find((r) => id(r) === key);
	const money = data.rows.some((r) => r.parts.some((p) => "cost" in p));
	const worth = (r, what) => sum(r.parts, (p) => p[what] * p.have);
	// what the name itself has in brackets at its end stands small, as in Inventory: "Auraline mirror (Accessory, bought separately)"
	const apart = (name, tag) => ((own) => (own ? { name: own[1], tag: own[2].toLowerCase().includes(tag.toLowerCase()) ? own[2][0].toUpperCase() + own[2].slice(1) : `${tag}, ${own[2]}` } : { name, tag }))(name.match(/^(.+) \(([^()]+)\)$/));
	const name_of = (r, m) => (r.modular ? { name: m.full, tag: m.unit, colour: m.colour } : m);

	// the same search as in Inventory: every word stands somewhere in the line; a short number means that number itself
	const words_of = (r) => (r.words = r.words || [r.name, r.colour, r.brand, r.division, r.category, r.brand_range, ...r.bills, ...r.makes.flatMap((m) => [m.name, m.full, m.colour, m.unit]), ...r.parts.flatMap((p) => [p.name, p.colour, p.code, ...p.holds.map((h) => h.code), ...(p.pieces || []).map((c) => c.code)])].filter(Boolean).join(" ").toLowerCase());
	const found = (r) => state.search.toLowerCase().split(/\s+/).every((word) => (/^\d{1,3}$/.test(word) ? (words_of(r).match(/\d+/g) || []).includes(word) : words_of(r).includes(word)));
	const fits = (r, upto = LISTS.length) => found(r) && (!state.bill || r.bills.includes(state.bill)) && (!state.location || location(r.at) === state.location) && LISTS.slice(0, upto).every(([k]) => !state.pick[k] || r[k] === state.pick[k]);

	const small = (text) => (text ? `<small>${text}</small>` : ""), dark = (n) => `<b class="as-av">${inr(n)}</b>`, light = (n) => small(inr(n));
	// a column: its heading, for a line (r) or several (g), and for a part of it (p: the part, n pieces)
	const both = (f, show) => ({ r: (r) => show(f(r)), g: (list) => show(sum(list, f)) });
	const cols = [
		{ head: "Qty", key: "q", edge: 1, ...both((r) => r.pieces, (n) => `<b class="as-av">${n}</b>`), p: (_p, n) => small(n) },
		...(money ? [
			{ head: "Cost", key: "c", edge: 1, ...both((r) => worth(r, "cost"), light), p: (p, n) => (p.cost == null ? "" : light(p.cost * n)) },
			{ head: "GST", key: "c", ...both((r) => worth(r, "gst"), light), p: (p, n) => (p.gst == null ? "" : light(p.gst * n)) },
			{ head: "Total", label: "Total with GST", key: "t", ...both((r) => worth(r, "cost") + worth(r, "gst"), dark), p: (p, n) => (p.cost == null || p.gst == null ? "" : light((p.cost + p.gst) * n)) },
		] : []),
	];
	const kind = (c) => ` class="${c.edge ? "as-e " : ""}as-k${c.key}"`;
	const cells = (what, ...args) => cols.map((c) => `<td${kind(c)} data-h="${c.label || c.head}">${c[what](...args)}</td>`).join("");
	const wide = (depth, html) => `<tr class="as-w as-in" style="--d:${depth}"><td colspan="${cols.length + 2}">${html}</td></tr>`;

	// the details: every part with its colour, code and GST rate, under the product or section it becomes
	const part_line = (p, n, depth, name) => `<tr class="as-p" style="--d:${depth}"><td><div><span>${esc(name || p.name)} <span class="as-m">${esc(p.colour)}</span></span>${coded(p.code, p)}</div>${piece_codes(p)}${p.left ? lacks(p) : ""}</td>${cells("p", p, n)}<td></td></tr>`
		+ p.holds.map((h) => `<tr class="as-p" style="--d:${depth + 1}"><td><div><span>${esc(h.name)} <span class="as-m">${esc(h.colour)}</span></span>${coded(h.code, h)}</div></td>${cells("p", { ...h, cost: h.cost == null ? null : h.cost / h.qty, gst: h.gst == null ? null : h.gst / h.qty }, h.qty * n)}<td></td></tr>`).join("");
	const details = (r, depth) => {
		const made = r.makes.filter((m) => m.pieces), single = r.parts.filter((p) => p.left), many = made.length + single.length > 1;
		if (r.parts.length === 1 && !r.parts[0].holds.length) return wide(depth, coded(r.parts[0].code, r.parts[0]) + piece_codes(r.parts[0]) + lacks(r.parts[0])); // one code: its name stands in the line already
		return made.map((m) => (many ? wide(depth, `<b>${m.pieces} &times; ${title(name_of(r, m))}</b>`) : "") + Object.entries(m.needs).map(([i, q]) => part_line(r.parts.find((p) => p.id === i), q * m.pieces, depth + (many ? 1 : 0))).join("")).join("")
			+ (single.length && made.length ? wide(depth, "<b>Parts</b>") : "") + single.map((p) => part_line(p, p.left, depth + (made.length ? 1 : 0))).join("");
	};
	// a line that holds several products, sections or parts says them in short; a product alone says only its name and colour
	const lacks = (p) => (p.missing ? `<small class="as-lacks">Missing: ${p.missing.map(esc).join(", ")}</small>` : "");
	const inside = (r, open) => {
		const single = r.parts.filter((p) => p.left), made = r.makes.filter((m) => m.pieces);
		const check = [...new Set(r.makes.flatMap((m) => m.check))], note = check.length ? `<small class="as-lacks">Please check, these parts do not belong here by the product records: ${check.map(esc).join(", ")}</small>` : "";
		if (open) return note; // the details say it
		if (made.length + single.length < 2 && !r.modular) return single.map(lacks).join("") + note;
		return made.map((m, n) => `${r.modular && new_type(made, n) ? `<small class="as-type">${new_type(made, n)}</small>` : ""}<small>${m.pieces} &times; ${title(name_of(r, m))}</small>`).join("") + single.map((p) => `<small>${p.left} &times; ${title({ ...apart(p.name, "Part"), colour: p.colour })}</small>${lacks(p)}`).join("") + note;
	};
	const row = (r, depth) => {
		const k = id(r), open = !!state.open[k];
		const act = `<button class="as-b" data-open="${esc(k)}" aria-expanded="${open}" aria-label="Details of ${esc(r.name)}">${open ? "Close" : "Details"}</button>${data.may_act ? `<button class="as-b main as-move" data-place="${esc(k)}" aria-label="Place ${esc(r.name)}">Place</button>` : ""}`;
		return `<tr class="as-item${open ? " as-open" : ""}" style="--d:${depth}"><td>${title(r.fits.length ? apart(r.name, "Accessory") : { name: r.name })}${small(esc(r.colour))}${inside(r, open)}<small class="as-bill">Bill ${r.bills.map(esc).join(", ")}</small></td>${cells("r", r)}<td class="as-btn as-side">${act}</td></tr>${open ? details(r, depth + 1) : ""}`;
	};
	// brand > division > category, all open at first: this page is a list of what is still to do
	const level = (list, n, key, above = []) => {
		if (n === LISTS.length) return list.map((r) => row(r, above.length)).join("");
		const groups = new Map();
		list.forEach((r) => groups.set(r[LISTS[n][0]] || "", [...(groups.get(r[LISTS[n][0]] || "") || []), r]));
		return [...groups].sort(([a], [b]) => a.localeCompare(b)).map(([word, mine]) => {
			const k = `${key}|${word}`, closed = !state.search.trim() && state.shut[k];
			if (!word || above.includes(word)) return level(mine, n + 1, k, above);
			return `<tr class="as-c as-c${n}" style="--d:${above.length}"><td><button class="as-o" data-block="${esc(k)}" aria-expanded="${!closed}">${esc(word)}</button></td>${cells("g", mine)}<td></td></tr>${closed ? "" : level(mine, n + 1, k, [...above, word])}`;
		}).join("");
	};

	const draw = () => {
		const focus = document.activeElement && root.contains(document.activeElement) ? document.activeElement.id : "";
		const bills = [...new Set(data.rows.flatMap((r) => r.bills))].sort();
		if (state.bill && !bills.includes(state.bill)) state.bill = "";
		LISTS.forEach(([k]) => state.pick[k] && !data.rows.some((r) => r[k] === state.pick[k]) && delete state.pick[k]); // everything of it has its place now
		const lists = LISTS.map(([k, all], n) => {
			const here = data.rows.filter((r) => fits(r, n)), values = [...new Set(here.map((r) => r[k]).filter(Boolean))].sort();
			return values.length ? `<select data-pick="${k}" aria-label="${all}"><option value="">${all}</option>${values.map((v) => `<option value="${esc(v)}"${v === state.pick[k] ? " selected" : ""}>${esc(v)} (${sum(here.filter((r) => r[k] === v), (r) => r.pieces)})</option>`).join("")}</select>` : "";
		}).join("");
		const rows = data.rows.filter((r) => fits(r)), [cost, gst] = ["cost", "gst"].map((what) => (money ? sum(rows, (r) => worth(r, what)) : 0));
		const all = data.may_act && rows.filter((r) => r.whole).length > 1 ? `<select data-all aria-label="Place all complete in">${place_options(data.for_sale, "", "Place all complete in")}</select>` : "";
		const waiting = data.waiting ? `<button class="as-b" data-do="waiting">${data.waiting} waiting for approval</button>` : "";
		const head = `<thead><tr><th>Product</th>${cols.map((c) => `<th${kind(c)}>${c.head}</th>`).join("")}<th></th></tr></thead>`;
		root.innerHTML = `${style}<div class="as">
			${data.rows.length ? `<input type="search" id="as-search" value="${esc(state.search)}" placeholder="Search product, colour, code or bill" aria-label="Search">
			<div class="as-top as-picks">${location_pick(data.locations, state.location)}<select data-bill aria-label="Bill"><option value="">All bills</option>${options(bills, state.bill)}</select>${lists}</div>` : ""}
			${data.rows.length || waiting ? `<div class="as-top as-head"><h2>To place <span class="as-m">${rows.length ? pieces(sum(rows, (r) => r.pieces)) : "None"}</span></h2>${waiting}${all}</div>` : ""}
			${money && rows.length ? `<div class="as-worth as-flush">Cost ${inr(cost)} &middot; GST ${inr(gst)} &middot; Total <b>${inr(cost + gst)}</b></div>` : ""}
			${rows.length ? `<div class="as-x"><table class="as-v as-new">${head}<tbody>${level(rows, 0, "")}</tbody></table></div>` : `<p class="as-none">${data.rows.length ? "Nothing found." : "Everything has its place."}</p>`}
		</div>`;
		freeze(root);
		const again = focus && document.getElementById(focus);
		if (again) again.focus();
	};

	const place = (r) => on.view(r).then((view) => window.amv_stock.open_move(view, [r.name, r.colour].filter(Boolean).join(" \u00b7 "), [r.brand, r.category, `Bill ${r.bills.join(", ")}`].filter(Boolean).join(" \u00b7 "), (rows) => on.place(rows.map((x) => ({ ...x, from: r.at })))));
	root.onclick = (e) => {
		const b = e.target.closest("button"), d = b && b.dataset;
		if (!b || b.disabled) return;
		if (d.place) return place(find(d.place));
		if (d.do === "waiting") return on.waiting();
		if (d.open) state.open[d.open] = !state.open[d.open];
		else if (d.block) state.shut[d.block] = b.getAttribute("aria-expanded") === "true";
		else return;
		draw();
	};
	root.oninput = (e) => {
		if (e.target.id !== "as-search") return;
		const at_letter = e.target.selectionStart;
		state.search = e.target.value;
		draw();
		document.getElementById("as-search").setSelectionRange(at_letter, at_letter);
	};
	root.onchange = (e) => {
		const d = e.target.dataset, to = e.target.value;
		if ("bill" in d) state.bill = to;
		else if ("location" in d) state.location = to;
		else if (d.pick) {
			state.pick[d.pick] = to;
			LISTS.slice(LISTS.findIndex(([k]) => k === d.pick) + 1).forEach(([k]) => delete state.pick[k]);
		} else if ("all" in d && to) {
			e.target.value = ""; // the question comes now; nothing is chosen for good
			const line = (r, made, n, what) => ({ made, from: r.at, to, pieces: n, what });
			return on.place_all(data.rows.filter((r) => fits(r) && r.whole).flatMap((r) => r.makes.filter((m) => m.pieces).map((m) => line(r, m.made, m.pieces, name_of(r, m).name))), to);
		} else return;
		draw();
	};
	draw();
	if (root.as_width) root.as_width.disconnect();
	root.as_width = new ResizeObserver(() => requestAnimationFrame(() => freeze(root)));
	root.as_width.observe(root);
};
