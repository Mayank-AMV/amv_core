// The page Inventory: what we can sell, under our own names. data = stock.inventory (without cost when the person may not see it); on = the buttons.
window.amv_stock = window.amv_stock || {};
window.amv_stock.draw_inventory = (root, data, on, state = {}) => {
	const { esc, inr, title, new_type, pieces, use, location, location_pick, piece_codes, coded, freeze, style } = window.amv_stock;
	Object.assign(state, { place: "", location: "", pick: {}, open: {}, ranges: {}, shut: {}, todo: false, search: "", ...state });
	const LISTS = [["brand", "All brands"], ["division", "All divisions"], ["category", "All categories"], ["type", "All types"], ["brand_range", "All ranges"]];
	const money = !!data.money, NEW = "New arrivals";
	// what is not assigned yet belongs to us too: it is counted on top and has its own block; its place is given in New arrivals, so it has no Move
	if (data.unassigned) data.lines.push(...data.unassigned.splice(0).map((x) => ({ ...x, key: `new|${x.key}` })));
	const may_move = () => data.may_act && !scope.includes(NEW);
	// Warehouse and Display = for sale: Saleable inventory, seen by the buttons. Display samples and R&D samples are no goods for sale: each has its own block, always below
	const SALE = [...new Set(data.for_sale.map(use))], SAMPLES = [...new Set(data.places.map(use))].filter((u) => !SALE.includes(u));
	const in_view = () => (state.place ? [state.place] : SALE);
	let scope = [], cols = [], deep = 0; // the uses and the columns of the list that is being drawn, and how many headings stand over the line
	const at = (x) => Object.entries(x.places).filter(([p]) => scope.includes(use(p)) && (!state.location || location(p) === state.location)).sort((a, b) => data.places.indexOf(a[0]) - data.places.indexOf(b[0]));
	const sum = (list, f) => list.reduce((n, x) => n + f(x), 0);
	const held = (x, u) => sum(at(x).filter(([p]) => !u || use(p) === u), ([, v]) => v.qty);
	// the search: every word typed must stand somewhere in the name, colour, groups or codes of the line; a short number means that number itself (2 = 2 seater, not a 2 inside a code); what is found is always shown open
	const words_of = (x) => (x.words = x.words || [x.name, x.full, x.section, x.tag, x.colour, x.range, x.brand, x.division, x.category, x.type, x.brand_range, ...x.parts.flatMap((p) => [p.name, p.code, ...p.holds.map((h) => h.code), ...(p.pieces || []).map((c) => c.code)])].filter(Boolean).join(" ").toLowerCase());
	const found = (x) => state.search.toLowerCase().split(/\s+/).every((word) => (/^\d{1,3}$/.test(word) ? (words_of(x).match(/\d+/g) || []).includes(word) : words_of(x).includes(word)));
	const shut = (k, at_start = false) => !state.search.trim() && (k in state.shut ? state.shut[k] : at_start);
	const fits = (x, upto = LISTS.length) => at(x).length && found(x) && LISTS.slice(0, upto).every(([k]) => !state.pick[k] || x[k] === state.pick[k]);
	const find = (key) => data.lines.find((x) => x.key === key);

	// every item stands under the name it was placed as: a complete product, a section, or a part kept as a part; the parts stand after the products of their group
	const lone = (x) => x.part || (!x.set && x.missing.length);
	const none = `<span class="as-m">&ndash;</span>`, small = (text) => (text ? `<small>${text}</small>` : "");
	// the plain view says the name and the colour; what a part still needs stands in its details; a remark stands here only when something is wrong
	const lacks = (x) => (x.missing.length ? `<small class="as-lacks">Missing: ${x.missing.map(esc).join(", ")}</small>` : "");
	const remark = (x) => (lone(x) ? "" : lacks(x)) + (x.check ? `<small class="as-lacks">Please check the parts</small>` : "");
	// a column: its heading, and what it says for a line (x), several lines together (r), a group such as a category (g), and in the details, all in small: a part (p) and a code inside a part (h)
	const count = (n, main) => (!n ? none : main ? `<b class="as-av">${n}</b>` : small(n)); // the sum is dark, what it is made of is small; a place seen alone is the sum itself
	const number = (head, n, main = () => true) => ({ head, x: (x) => count(n(x), main()), r: (list) => count(sum(list, n), main()), g: (list) => count(sum(list, n), main()), p: (p, x) => count(n(x) * p.qty), h: (h, p, x) => count(n(x) * p.qty * h.qty) });
	// the average cost of one is said with GST, as we quote with GST; cost + GST = total are for all the pieces of the line
	const worth = (x, f) => sum(at(x), ([, v]) => f(v));
	const amount = (head, f, show) => ({ head, x: (x) => show(worth(x, f)), r: (list) => show(sum(list, (x) => worth(x, f))), g: (list) => show(sum(list, (x) => worth(x, f))), p: (p, x) => light(f(p) * held(x)), h: (h, p, x) => (h.cost == null || h.gst == null ? "" : light(f(h) * p.qty * held(x))) });
	const dark = (n) => `<b class="as-av">${inr(n)}</b>`, light = (n) => small(inr(n)); // the total stands out, cost and GST are small
	const AVERAGE = money ? [{ head: "Avg. cost<br>with GST", label: "Avg. cost with GST", key: "avg", x: (x) => dark(worth(x, (v) => v.cost + v.gst) / held(x)), p: (p) => light((p.cost + p.gst) / p.qty), h: (h) => (h.cost == null || h.gst == null ? "" : light((h.cost + h.gst) / h.qty)) }] : [];
	const COST = money ? [{ ...amount("Cost", (v) => v.cost, light), key: "c", label: "Cost" }, { ...amount("GST", (v) => v.gst, light), key: "c", label: "GST" }, { ...amount("Total", (v) => v.cost + v.gst, dark), key: "t", label: "Total with GST" }].map((c) => ({ ...c, over: "Amount" })) : [];
	const for_sale = () => [
		...AVERAGE,
		...SALE.map((u) => ({ ...number(esc(u), (x) => held(x, u), () => !!state.place), use: u, over: "Qty", key: state.place ? "q" : "w" })),
		{ ...number("Total", (x) => held(x)), use: "All", over: "Qty", key: "q" }, // the columns of one "over" stand under one heading
		...COST,
	];
	// a display sample shows a product made to order; an R&D sample is a product of its own, with its cost
	const samples = (u) => (u === "Display sample" ? [{ head: "For product", left: 1, key: "for", x: (x) => esc(x.category) }, { ...number("Qty", (x) => held(x)), edge: 1, key: "q" }] : [...AVERAGE, { ...number("Qty", (x) => held(x)), edge: 1, key: "q" }, ...COST]);
	// + and - open only groups and modular ranges; a product, a section or a part has the button Details, and when it is open the button Move
	const key_of = (x) => `${scope.join()}|${x.key}`;
	const buttons = (key, name, open, move) => `<button class="as-b" data-open="${esc(key)}" aria-expanded="${open}" aria-label="Details of ${esc(name)}">${open ? "Close" : "Details"}</button>${open && may_move() ? `<button class="as-b main as-move" ${move}>Move</button>` : ""}`;
	const DETAILS = { head: "", button: 1, x: (x) => buttons(key_of(x), x.range ? x.full : x.name, !!state.open[key_of(x)], `data-move="${esc(x.key)}"`) };
	const kind = (c) => ((words) => (words ? ` class="${words}"` : ""))([c.left && "l", c.edge && "as-e", c.button && "as-btn", c.key && `as-k${c.key}`].filter(Boolean).join(" ")); // as-e = a line stands before this column; as-k.. = which column it is, for the phone
	const said = (c) => (c.button ? "" : ` data-h="${c.label || c.head}"`); // on a phone there are no headings: the number says itself what it is
	const cells = (what, ...args) => cols.map((c) => `<td${kind(c)}${said(c)}>${c[what] ? c[what](...args) : ""}</td>`).join("");
	const together = (list) => cols.slice(0, -1).map((c) => `<td${kind(c)}${said(c)}>${c.r ? c.r(list) : ""}</td>`).join(""); // several lines in one; the last column is for its buttons
	const wide = (level, html, more = " as-in") => `<tr class="as-w as-l${level}${more}" style="--d:${deep + level}"><td colspan="${cols.length + 1}">${html}</td></tr>`;

	// the details: one line for each part, with its colour, its code and GST rate (as paid on its bills), how many stand where, and its cost
	const part_line = (level, name, colour, code, more, inside) => `<tr class="as-l${level} as-p" style="--d:${deep + level}"><td><div><span>${esc(name)} <span class="as-m">${esc(colour)}</span></span>${code}</div>${more}</td>${inside}</tr>`;
	const held_codes = (p, x, level) => p.holds.map((h) => part_line(level, h.name, h.colour, coded(h.code, h), "", cells("h", h, p, x))).join("");
	const details = (x, level) => {
		const first = x.parts[0];
		const parts = x.set ? x.parts.map((p) => part_line(level, p.word, p.colour, coded(p.code, p), piece_codes(p), cells("p", p, x)) + held_codes(p, x, level + 1)).join("")
			: wide(level, `${coded(first.code, first)}${piece_codes(first)}${lacks(x)}`) + held_codes(first, x, level);
		return parts;
	};
	const row = (x, level = 0) => {
		const name = title({ name: x.range ? x.full : x.name, tag: x.tag });
		const open = state.open[key_of(x)];
		return `<tr class="as-item as-l${level}${open ? " as-open" : ""}" style="--d:${deep + level}"><td>${name}${small(esc(x.colour))}${remark(x)}</td>${cells("x", x)}</tr>${open ? details(x, level + 1) : ""}`;
	};
	const ranges_now = {}; // {key: [its name, its sections]}, filled while drawing
	// a modular range is one line; inside stand its sections, each with its parts. How they stand together is decided on the quotation
	const range = (name, list) => {
		const key = `${scope.join()}|${list[0].type}|${name}`, open = !!state.ranges[key], types = new Set(list.map((x) => x.section_type)).size > 1;
		ranges_now[key] = [name, list];
		const inside = list.map((x, n) => (types && new_type(list, n) ? wide(1, `<span class="as-m">${new_type(list, n)}</span>`, "") : "") + row(x, 1)).join("");
		return `<tr class="as-l0" style="--d:${deep}"><td><button class="as-o" data-range="${esc(key)}" aria-expanded="${open}">${esc(name)}</button></td>${together(list)}<td class="as-btn">${open && may_move() ? `<button class="as-b main as-move" data-move-range="${esc(key)}" aria-label="Move all of ${esc(name)}">Move</button>` : ""}</td></tr>${open ? inside : ""}`;
	};
	// one list: brand > division > category > product type > range, or the product when it comes in several sizes or versions > a line for each product and each modular range; every level opens and closes, and says its pieces.
	// A level that only repeats the word above it, and a range with one line, has no heading
	const LEVELS = [(x) => x.brand, (x) => x.division, (x) => x.category, (x) => x.type, (x) => x.brand_range || x.product];
	const table = (uses, columns, name) => {
		[scope, cols] = [uses, [...columns, DETAILS].map((c, i, all) => ({ ...c, edge: c.edge || (c.over && c.over !== (all[i - 1] || {}).over) }))];
		const lines = data.lines.filter((x) => fits(x));
		if (!lines.length) return "";
		const products = (list) => {
			const rows = [];
			[...list.filter((x) => !lone(x)), ...list.filter(lone)].forEach((x) => {
				const same = x.range && rows.find((r) => r.range === x.range && r.type === x.type);
				if (same) same.list.push(x);
				else rows.push({ range: x.range, type: x.type, list: [x] });
			});
			return rows.map((r) => (r.range ? range(r.range, r.list) : row(r.list[0]))).join("");
		};
		const level = (list, n, key, above = [], depth = 0) => {
			if (n === LEVELS.length) {
				deep = depth;
				return products(list);
			}
			const groups = new Map();
			list.forEach((x) => (groups.get(LEVELS[n](x) || "") || groups.set(LEVELS[n](x) || "", []).get(LEVELS[n](x) || "")).push(x));
			return [...groups].map(([word, inside]) => {
				const k = `${key}|${word}`, single = n === LEVELS.length - 1 && new Set(inside.map((x) => x.range || x.key)).size < 2, plain = !word || above.includes(word) || single;
				const next = () => level(inside, n + 1, k, [...above, word], plain ? depth : depth + 1);
				if (plain) return next();
				const closed = shut(k, groups.size > 1); // the page starts closed; a group that stands alone in its level is open, as there is nothing to choose
				return `<tr class="as-c as-c${n}" style="--d:${depth}"><td><button class="as-o" data-block="${esc(k)}" aria-expanded="${!closed}">${esc(word)}</button></td>${cells("g", inside)}</tr>${closed ? "" : next()}`;
			}).join("");
		};
		// columns that belong together stand under one heading (Warehouse, Display and Total = Qty; Cost, GST and Total = Amount)
		const over = cols.filter((c) => c.over), rows = over.length ? ` rowspan="2"` : "";
		const head = (c, span = "") => `<th${span}${kind(c)}>${c.head}</th>`;
		const heads = `<tr><th${rows}>${name}</th>${cols.map((c) => (!c.over ? head(c, rows) : c.edge ? `<th class="as-over as-e" colspan="${over.filter((o) => o.over === c.over).length}">${c.over}</th>` : "")).join("")}</tr>${over.length ? `<tr class="as-two">${over.map((c) => head(c)).join("")}</tr>` : ""}`;
		const body = level(lines, 0, SAMPLES.includes(uses[0]) ? uses[0] : "sale");
		return `<div class="as-x"><table class="as-v"><thead>${heads}</thead><tbody>${body}</tbody></table></div>`;
	};

	const todo = () => {
		const words = [];
		if (data.wrong.length) words.push(`${data.wrong.length} to check`);
		if (data.elsewhere.length) words.push("goods in other warehouses");
		if (!words.length) return "";
		const inside = state.todo
			? `<table><tbody>${data.wrong.map((w, n) => `<tr><td>${title(w)}<small>${pieces(w.pieces)} in ${esc(w.place)}: the parts are no longer all there by ERPNext's count</small></td><td>${data.may_act ? `<button class="as-b" data-do="off" data-n="${n}">Take off the list</button>` : ""}</td></tr>`).join("")}
				${data.elsewhere.length ? `<tr><td>Goods in ${data.elsewhere.map(esc).join(", ")}<small>Move them in ERPNext to one of our places to see them here</small></td><td></td></tr>` : ""}</tbody></table>`
			: "";
		return `<button class="as-o as-note" data-do="todo" aria-expanded="${state.todo}">To do: ${words.join(" &middot; ")}</button>${inside}`;
	};

	const frames = () => [...root.querySelectorAll(".as-x:has(> .as-v)")];
	const draw = () => {
		const stood = frames().map((f) => [f.scrollLeft, f.scrollTop]);
		const focus = document.activeElement && root.contains(document.activeElement) ? document.activeElement.id : "";
		const uses = in_view(), total = (list, lines, what) => ((scope = list), sum(lines, (x) => sum(at(x), ([, v]) => v[what] || 0)));
		const whole = [NEW, ...uses, ...SAMPLES];
		scope = whole;
		const lists = LISTS.map(([k, all], n) => {
			const found = [...new Set(data.lines.filter((x) => fits(x, n)).map((x) => x[k]).filter(Boolean))].sort();
			if (!found.length) return "";
			return `<select data-pick="${k}" aria-label="${all}"><option value="">${all}</option>${found.map((v) => `<option value="${esc(v)}"${v === state.pick[k] ? " selected" : ""}>${esc(v)} (${sum(data.lines.filter((x) => fits(x, n) && x[k] === v), (x) => held(x))})</option>`).join("")}</select>`;
		}).join("");
		const chosen = data.lines.filter((x) => found(x) && LISTS.every(([k]) => !state.pick[k] || x[k] === state.pick[k]));
		const own = (uses, what) => sum(data.lines, (x) => sum(Object.entries(x.places).filter(([p]) => uses.includes(use(p))), ([, v]) => v[what] || 0));
		const narrowed = state.search.trim() || state.location || LISTS.some(([k]) => state.pick[k]); // the top says what each kind of stock costs; a block says it only for a part of it
		// a block: its heading opens and closes it and always says how many pieces, and under it what they cost: all for what is searched for and chosen; then its buttons and its list
		const block = (name, uses, more, list) => {
			const [n, cost, gst] = ["qty", "cost", "gst"].map((what) => total(uses, chosen, what));
			const value = money && n && narrowed ? `<div class="as-worth">Cost ${inr(cost)} &middot; GST ${inr(gst)} &middot; Total <b>${inr(cost + gst)}</b></div>` : "";
			return `<div class="as-top as-head"><h2><button class="as-o" data-block="${esc(name)}" aria-expanded="${!shut(name)}">${esc(name)} <span class="as-m">${n ? pieces(n) : "None"}</span></button></h2>${more}</div>${value}${shut(name) ? "" : list}`;
		};
		const pills = ["", ...SALE].map((p) => `<button class="as-pill" data-at="${esc(p)}" aria-pressed="${p === state.place}">${esc(p || "All")}</button>`).join("");
		const open_block = own([NEW], "qty") ? block("Unassigned", [NEW], `<button class="as-b" data-do="arrivals">New arrivals</button>`, table([NEW], [...AVERAGE, { ...number("Qty", (x) => held(x)), edge: 1, key: "q" }, ...COST], "Product")) : "";
		const blocks = open_block + block("Saleable inventory", uses, shut("Saleable inventory") ? "" : `<div class="as-pills">${pills}</div>`, table(uses, for_sale().filter((c) => !c.use || !state.place || c.use === state.place), "Product"))
			+ SAMPLES.map((u) => block(`${u}s`, [u], u === "Display sample" ? `<span class="as-m">On-order products</span>` : "", table([u], samples(u), "Product"))).join("");
		const [cost, gst] = ["cost", "gst"].map((what) => sum(data.lines, (x) => sum(Object.values(x.places), (v) => v[what] || 0))); // the top: always the whole stock, whatever is searched for or chosen
		const split = (name, uses, inside) => {
			const [c, g] = ["cost", "gst"].map((what) => own(uses, what)), say = (v) => (c ? inr(v) : "&ndash;");
			return `<div class="as-split${inside ? " as-in2" : ""}"><div><span>${esc(name)}</span><span>${say(c)}</span></div><div>${say(g)}</div><div>${say(c + g)}</div></div>`;
		};
		const kinds = () => split("Unassigned", [NEW]) + split("Saleable inventory", SALE) + SALE.map((u) => split(u, [u], true)).join("") + SAMPLES.map((u) => split(`${u}s`, [u])).join("");
		root.innerHTML = `${style}<div class="as">
			${money ? `<div class="as-own"><div class="as-sums"><div><span>Stock value</span>${inr(cost)}</div><div><span>GST</span>${inr(gst)}</div><div><span>Total with GST</span>${inr(cost + gst)}</div></div><div class="as-kinds">${kinds()}</div></div>` : ""}
			<input type="search" id="as-search" value="${esc(state.search)}" placeholder="Search product, colour or code" aria-label="Search">
			<div class="as-top as-picks">${location_pick(data.locations, state.location)}${lists}</div>${todo()}
			${blocks}
		</div>`;
		freeze(root);
		frames().forEach((f, n) => stood[n] && ([f.scrollLeft, f.scrollTop] = stood[n]));
		const again = focus && document.getElementById(focus);
		if (again) again.focus();
	};

	// the window Move (move.js) for one product or part, or for all sections of a modular range
	const move = (list, name) => {
		const x = list[0], under = [...new Set([x.brand, x.category, x.type])].filter(Boolean).join(" \u00b7 ");
		on.view(list.map((l) => l.made)).then((view) => window.amv_stock.open_move(view, name, under, on.arrange));
	};
	root.onclick = (e) => {
		const b = e.target.closest("button");
		if (!b || b.disabled) return;
		const d = b.dataset;
		if (d.move) return move([find(d.move)], find(d.move).range ? find(d.move).full : find(d.move).name);
		if (d.moveRange) return move(ranges_now[d.moveRange][1], ranges_now[d.moveRange][0]);
		if ("at" in d) state.place = d.at;
		else if (d.range) state.ranges[d.range] = !state.ranges[d.range];
		else if (d.open) state.open[d.open] = b.getAttribute("aria-expanded") !== "true";
		else if (d.block) state.shut[d.block] = b.getAttribute("aria-expanded") === "true";
		else if (d.do === "todo") state.todo = !state.todo;
		else if (d.do === "arrivals") return on.arrivals();
		else if (d.do === "off") return on.take_off(data.wrong[d.n]);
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
		const d = e.target.dataset;
		if ("location" in d) state.location = e.target.value;
		else if (d.pick) {
			state.pick[d.pick] = e.target.value;
			LISTS.slice(LISTS.findIndex(([k]) => k === d.pick) + 1).forEach(([k]) => delete state.pick[k]);
		} else return;
		draw();
	};
	draw();
	if (root.as_width) root.as_width.disconnect();
	root.as_width = new ResizeObserver(() => requestAnimationFrame(() => freeze(root)));
	root.as_width.observe(root);
};
