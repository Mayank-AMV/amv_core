// The page New arrivals: here it is decided for the first time what each piece becomes and where it goes. First a product with every code that came for it
// (came, left), below it the rows: what it becomes, and how many where. Only the person types numbers; what gets no place stays here, so a part can wait
// for the one that is missing. data = stock.arrivals (without cost when the person may not see it); on = what the buttons do. The server checks it all again.
window.amv_stock = window.amv_stock || {};
window.amv_stock.draw_arrivals = (root, data, on, state = {}) => {
	const { esc, inr, title, pieces, options, use, location, location_pick, piece_codes, freeze, style } = window.amv_stock;
	Object.assign(state, { bill: "", location: "", pick: {}, shut: {}, packs: {}, search: "", typed: {}, ...state });
	const LISTS = [["brand", "All brands"], ["division", "All divisions"], ["category", "All categories"]];
	const USES = [...new Set(data.places.map(use))], SALE = [...new Set(data.for_sale.map(use))]; // for sale first, then the samples
	const sum = (list, f) => list.reduce((n, x) => n + f(x), 0), number = (v) => Number(v) || 0;
	const id = (r) => `${r.at}|${r.key}`, came = (r) => sum(r.parts, (p) => p.have), find = (key) => data.rows.find((r) => id(r) === key);
	const money = data.rows.some((r) => r.parts.some((p) => "cost" in p)), dash = `<span class="as-m">&ndash;</span>`;
	// nothing complete can be made yet, and a part is missing: it waits below the others
	const waits = (r) => !r.makes.some((m) => m.pieces) && r.parts.some((p) => p.missing);
	const alone = (r) => r.view.options.length === 1 && !waits(r); // one code that is only itself: one line, with the boxes in it
	// a range with dressers and wardrobes stands under both in the filter, each with its own pieces
	const has = (r, k, v) => (k === "category" && r.categories[v]) || (r[k] === v ? came(r) : 0);
	const words_in = (r, k) => (k === "category" && Object.keys(r.categories).length ? Object.keys(r.categories) : [r[k]]);

	// the rows of a product, kept while the person works: the complete products that are possible stand there from the start, empty
	data.rows.forEach((r) => {
		const made = r.view.start.filter(([k]) => !r.view.things[k].part), known = state.typed[id(r)];
		const ready = (waits(r) ? [] : made.length ? made : r.view.start).map(([key]) => ({ key, ready: 1, at: {} }));
		state.typed[id(r)] = known && known.every((x) => !x.key || r.view.things[x.key]) ? known : ready;
	});
	const rows_of = (r) => state.typed[id(r)], all_of = (x) => sum(USES, (u) => number(x.at[u]));
	const left = (r, i) => (r.view.free[i] || 0) - sum(rows_of(r).filter((x) => x.key), (x) => sum(r.view.things[x.key].parts.filter((p) => p.id === i), (p) => p.qty) * all_of(x));
	const possible = (r, key) => Math.max(0, Math.min(...r.view.things[key].parts.map((p) => Math.floor(left(r, p.id) / p.qty))));
	const fresh = (r, x = {}) => r.view.options.filter((k) => k === x.key || (possible(r, k) && !rows_of(r).some((o) => o.key === k)));
	const too_many = (r, x) => x.key && r.view.things[x.key].parts.some((p) => left(r, p.id) < 0);

	// the same search as in Inventory: every word stands somewhere in the line; a short number means that number itself
	const words_of = (r) => (r.words = r.words || [r.name, r.colour, r.brand, r.division, r.category, r.brand_range, ...r.bills, ...r.makes.flatMap((m) => [m.name, m.full, m.colour, m.unit]), ...r.parts.flatMap((p) => [p.name, p.colour, p.code, ...p.holds.map((h) => h.code), ...(p.pieces || []).map((c) => c.code)])].filter(Boolean).join(" ").toLowerCase());
	const found = (r) => state.search.toLowerCase().split(/\s+/).every((word) => (/^\d{1,3}$/.test(word) ? (words_of(r).match(/\d+/g) || []).includes(word) : words_of(r).includes(word)));
	const fits = (r, upto = LISTS.length) => found(r) && (!state.bill || r.bills.includes(state.bill)) && (!state.location || location(r.at) === state.location) && LISTS.slice(0, upto).every(([k]) => !state.pick[k] || has(r, k, state.pick[k]));

	const say_left = (n) => (n > 0 ? n : n ? `<span class="na-bad">${n}</span>` : `<span class="na-ok">0</span>`);
	const boxes = (r, x, n) => USES.map((u, t) => `<td class="na-b${!t || u === USES[SALE.length] ? " na-e" : ""}" data-h="${esc(t < SALE.length ? u : u.replace("Display sample", "Sample").replace(" sample", ""))}"><input type="text" inputmode="numeric" maxlength="4" id="na-${data.rows.indexOf(r)}-${n}-${t}" data-r="${esc(id(r))}" data-n="${n}" data-u="${esc(u)}" value="${esc(x.at[u] ?? "")}" placeholder="0"${x.key && data.may_act ? "" : " disabled"} class="${!number(x.at[u]) ? "" : too_many(r, x) ? "na-over" : "na-on"}" aria-label="${esc(x.key ? r.view.things[x.key].name : "Pieces")}, ${esc(u)}"></td>`).join("");
	const remarks = (p) => (p.missing && p.left ? `<small class="as-lacks">Missing: ${p.missing.map(esc).join(", ")}</small>` : "");
	// the codes inside one code: they are not counted, so they stand here only when asked for
	const inside = (r, p) => {
		const key = `${id(r)}|${p.id}`, n = (p.pieces || []).length || p.holds.length, open = state.packs[key];
		if (!n) return "";
		return ` <button class="na-in" data-packs="${esc(key)}" aria-expanded="${!!open}">${n} ${(p.pieces || []).length ? "packages" : "components"}</button>${open ? piece_codes(p) + p.holds.map((h) => `<small>${h.qty > 1 ? `${h.qty} &times; ` : ""}${esc(h.name)} &middot; ${esc(h.code)}</small>`).join("") : ""}`;
	};
	const code = (r, p) => `<span class="na-code">${esc(p.code)}</span>${inside(r, p)}`;
	const what = (r, x, n) => {
		const word = (k) => ((t) => `${t.name}${t.tag ? ` (${t.tag})` : ""}${t.colour ? ` \u00b7 ${t.colour}` : ""}`)(r.view.things[k]);
		if (x.ready) return title(r.view.things[x.key]);
		const free = fresh(r, x), group = (label, list) => (list.length ? `<optgroup label="${label}">${list.map((k) => `<option value="${esc(k)}"${k === x.key ? " selected" : ""}>${esc(word(k))}${k === x.key ? "" : ` (${possible(r, k)} available)`}</option>`).join("")}</optgroup>` : "");
		return `<div class="na-pick"><select data-row="${n}" data-r="${esc(id(r))}" id="na-${data.rows.indexOf(r)}-${n}" aria-label="Product or part">${x.key ? "" : `<option value="">Select product or part</option>`}${group("Products", free.filter((k) => !r.view.things[k].part))}${group("Parts", free.filter((k) => r.view.things[k].part))}</select><button data-out="${n}" data-r="${esc(id(r))}" aria-label="Remove row">&times;</button></div>`;
	};
	const product = (r) => {
		const name = `<b title="Bill ${r.bills.map(esc).join(", ")}">${esc(r.name)}</b>${r.fits.length ? ` <span class="as-tag">(Accessory)</span>` : ""} <span class="as-m">${esc(r.colour)}</span>`;
		const check = [...new Set(r.makes.flatMap((m) => m.check))], note = check.length ? `<small class="as-lacks">To verify, not matched in product records: ${check.map(esc).join(", ")}</small>` : "";
		const mine = rows_of(r), lefts = sum(r.parts, (p) => left(r, p.id)), over = r.parts.find((p) => left(r, p.id) < 0);
		const numbers = (a, b) => `<td class="na-n" data-h="Arrived">${a}</td><td class="na-n" data-h="Unassigned">${say_left(b)}</td>`;
		if (alone(r) && mine.length) return `<tr class="na-h na-r na-one"><td>${name}<small>${code(r, r.parts[0])}</small>${remarks(r.parts[0])}${note}</td>${numbers(came(r), lefts)}${boxes(r, mine[0], 0)}</tr>`;
		const empty = `<td class="na-none" colspan="${USES.length}"></td>`;
		return `<tr class="na-h"><td>${name}${note}</td>${numbers(came(r), over ? left(r, over.id) : lefts)}${empty}</tr>`
			+ r.parts.map((p) => `<tr class="na-p"><td><span>${esc(p.name)} <span class="as-m">${esc(p.colour)}</span></span> ${code(r, p)}${remarks(p)}</td>${numbers(p.have, left(r, p.id))}${empty}</tr>`).join("")
			+ mine.map((x, n) => `<tr class="na-r"><td colspan="3">${what(r, x, n)}</td>${boxes(r, x, n)}</tr>`).join("")
			+ (data.may_act && mine.every((x) => x.key) && fresh(r).length ? `<tr class="na-a"><td colspan="${USES.length + 3}"><button data-add="${esc(id(r))}" id="na-add-${data.rows.indexOf(r)}"><span class="as-m">+</span> Add row</button></td></tr>` : "");
	};
	// brand > division > category, all open at first: this page is a list of what is still to do
	const level = (list, n, key, above = []) => {
		if (n === LISTS.length) return list.map(product).join("");
		const groups = new Map();
		list.forEach((r) => groups.set(r[LISTS[n][0]] || "", [...(groups.get(r[LISTS[n][0]] || "") || []), r]));
		return [...groups].sort(([a], [b]) => a.localeCompare(b)).map(([word, mine]) => {
			const k = `${key}|${word}`, closed = !state.search.trim() && state.shut[k];
			if (!word || above.includes(word)) return level(mine, n + 1, k, above);
			return `<tr class="na-c na-c${n}"><td style="--d:${above.length}"><button class="as-o" data-block="${esc(k)}" aria-expanded="${!closed}">${esc(word)}</button></td><td class="na-n" data-h="Arrived">${sum(mine, came)}</td><td class="na-n" data-h="Unassigned">${say_left(sum(mine, (r) => sum(r.parts, (p) => left(r, p.id))))}</td><td class="na-none" colspan="${USES.length}"></td></tr>${closed ? "" : level(mine, n + 1, k, [...above, word])}`;
		}).join("");
	};
	const heads = () => `<thead><tr><th rowspan="2">Product / Part</th><th rowspan="2">Arrived</th><th rowspan="2">Unassigned</th><th class="na-o na-e" style="--n:${SALE.length}" colspan="${SALE.length}">Saleable</th>${USES.length > SALE.length ? `<th class="na-o na-e" style="--n:${USES.length - SALE.length}" colspan="${USES.length - SALE.length}">Samples</th>` : ""}</tr><tr>${USES.map((u, t) => `<th class="na-b${!t || t === SALE.length ? " na-e" : ""}">${esc(t < SALE.length ? u : u.replace(" sample", ""))}</th>`).join("")}</tr></thead>`;
	const table = (list, key) => `<table class="na">${heads()}<tbody>${level(list, 0, key)}</tbody></table>`;

	// everything that is typed, also in lines that the search hides: that is what Place will do
	const typed = () => data.rows.flatMap((r) => rows_of(r).filter((x) => x.key).flatMap((x) => USES.filter((u) => number(x.at[u])).map((u) => ({ made: r.view.things[x.key].made, from: r.at, to: r.view.places.find((p) => use(p) === u), pieces: number(x.at[u]), what: r.view.things[x.key].name, use: u }))));
	const foot = () => {
		const rows = typed(), over = data.rows.flatMap((r) => r.parts.map((p) => [p, left(r, p.id)])).find(([, n]) => n < 0), rest = sum(data.rows, (r) => sum(r.parts, (p) => Math.max(0, left(r, p.id))));
		const said = over ? `${esc(over[0].name)}: exceeds arrived quantity by ${-over[1]}` : rows.length ? `${USES.filter((u) => rows.some((x) => x.use === u)).map((u) => `${esc(u)} <b>${sum(rows.filter((x) => x.use === u), (x) => x.pieces)}</b>`).join(" &middot; ")}${rest ? ` &middot; ${rest} unassigned` : ""}` : "No items assigned";
		return `<div class="na-foot"><span role="status" class="${over ? "na-bad" : ""}">${said}</span><button class="as-b main" data-do="place" id="na-place"${!rows.length || over || state.saving ? " disabled" : ""}>Assign</button></div>`;
	};

	const draw = () => {
		const was = document.activeElement && root.contains(document.activeElement) ? document.activeElement : null, focus = was && was.id, caret = was && /^(text|search)$/.test(was.type) ? was.selectionStart : null;
		const bills = [...new Set(data.rows.flatMap((r) => r.bills))].sort();
		if (state.bill && !bills.includes(state.bill)) state.bill = "";
		LISTS.forEach(([k]) => state.pick[k] && !data.rows.some((r) => has(r, k, state.pick[k])) && delete state.pick[k]); // everything of it has its place now
		const lists = LISTS.map(([k, all], n) => {
			const here = data.rows.filter((r) => fits(r, n)), values = [...new Set(here.flatMap((r) => words_in(r, k)).filter(Boolean))].sort();
			return values.length ? `<select data-pick="${k}" aria-label="${all}"><option value="">${all}</option>${values.map((v) => `<option value="${esc(v)}"${v === state.pick[k] ? " selected" : ""}>${esc(v)} (${sum(here, (r) => has(r, k, v))})</option>`).join("")}</select>` : "";
		}).join("");
		const shown = data.rows.filter((r) => fits(r)), now = shown.filter((r) => !waits(r)), later = shown.filter(waits);
		const [cost, gst] = ["cost", "gst"].map((w) => (money ? sum(data.rows, (r) => sum(r.parts, (p) => p[w] * p.have)) : 0));
		const waiting = data.waiting ? `<button class="as-b" data-do="waiting">${data.waiting} waiting for approval</button>` : "";
		const rest = data.may_act && now.some((r) => rows_of(r).some((x) => x.ready && possible(r, x.key))) ? SALE.map((u) => `<button class="as-b" data-rest="${esc(u)}">Assign all to ${esc(u)}</button>`).join("") : "";
		const block = (name, list, more, key) => `<div class="as-top as-head"><h2>${name} <span class="as-m">${list.length ? pieces(sum(list, came)) : "None"}</span></h2>${more}</div>${list.length ? table(list, key) : ""}`;
		root.innerHTML = `${style}${look}<div class="as">
			${data.rows.length && money ? `<div class="as-own"><div class="as-sums"><div><span>Unassigned value</span>${inr(cost)}</div><div><span>GST</span>${inr(gst)}</div><div><span>Total with GST</span>${inr(cost + gst)}</div></div></div>` : ""}
			${data.rows.length ? `<input type="search" id="as-search" value="${esc(state.search)}" placeholder="Search product, colour, code or bill" aria-label="Search">
			<div class="as-top as-picks">${location_pick(data.locations, state.location)}<select data-bill aria-label="Bill"><option value="">All bills</option>${options(bills, state.bill)}</select>${lists}</div>` : ""}
			${!data.rows.length ? `${waiting}<p class="as-none">All items are assigned.</p>` : !shown.length ? `<p class="as-none">No results.</p>` : (now.length || waiting ? block("Ready to assign", now, waiting + rest, "") : "") + (later.length ? block("Awaiting parts", later, "", "later") : "")}
			${data.rows.length && data.may_act ? foot() : ""}
		</div>`;
		freeze(root);
		const again = focus && document.getElementById(focus);
		if (again) {
			again.focus({ preventScroll: true });
			if (caret !== null) again.setSelectionRange(caret, caret);
		}
	};

	root.onclick = (e) => {
		const b = e.target.closest("button"), d = b && b.dataset;
		if (!b || b.disabled) return;
		if (d.do === "waiting") return on.waiting();
		if (d.do === "place") {
			state.saving = true;
			draw();
			const kept = state.typed;
			state.typed = {};
			return on.place(typed_of(kept)).then(() => (state.saving = false), () => {
				Object.assign(state, { typed: kept, saving: false }); // the message says why; nothing typed is lost
				draw();
			});
		}
		if (d.rest) data.rows.filter((r) => fits(r) && !waits(r)).forEach((r) => rows_of(r).filter((x) => x.ready).forEach((x) => possible(r, x.key) && (x.at[d.rest] = String(number(x.at[d.rest]) + possible(r, x.key)))));
		else if (d.add) rows_of(find(d.add)).push({ key: find(d.add).view.options.length === 1 ? find(d.add).view.options[0] : "", at: {} }); // only one thing it can be: chosen at once
		else if (d.out) rows_of(find(d.r)).splice(Number(d.out), 1);
		else if (d.packs) state.packs[d.packs] = !state.packs[d.packs];
		else if (d.block) state.shut[d.block] = b.getAttribute("aria-expanded") === "true";
		else return;
		draw();
		if (d.add) document.getElementById(`na-${data.rows.indexOf(find(d.add))}-${rows_of(find(d.add)).length - 1}`).focus();
	};
	const typed_of = (kept) => {
		const empty = state.typed;
		state.typed = kept;
		const rows = typed();
		state.typed = empty;
		return rows;
	};
	root.oninput = (e) => {
		const d = e.target.dataset;
		if (e.target.id === "as-search") state.search = e.target.value;
		else if (d.u) {
			const clean = e.target.value.replace(/\D/g, ""), caret = e.target.selectionStart - (e.target.value.length - clean.length);
			e.target.value = rows_of(find(d.r))[d.n].at[d.u] = clean;
			e.target.setSelectionRange(caret, caret);
		} else return;
		draw();
	};
	root.onchange = (e) => {
		const d = e.target.dataset, to = e.target.value;
		if ("bill" in d) state.bill = to;
		else if ("location" in d) state.location = to;
		else if (d.pick) {
			state.pick[d.pick] = to;
			LISTS.slice(LISTS.findIndex(([k]) => k === d.pick) + 1).forEach(([k]) => delete state.pick[k]);
		} else if (d.row) rows_of(find(d.r))[d.row].key = to;
		else return;
		draw();
	};
	const look = `<style>
		.as .na { border-collapse: separate; border-spacing: 0; table-layout: fixed; }
		.as .na thead { position: sticky; top: var(--as-top, 0px); z-index: 2; }
		.as .na th { background: var(--bg); padding: 8px 6px; }
		.as .na th[rowspan], .as .na thead tr:last-child th { border-bottom: 1px solid var(--line); }
		.as .na thead tr:first-child th.na-o { width: calc(var(--n) * 78px); }
		.as .na thead tr:first-child th:first-child { width: auto; }
		.as .na thead tr:first-child th[rowspan]:not(:first-child) { width: 76px; }
		.as .na thead tr:first-child th[rowspan]:nth-child(3) { width: 88px; }
		.as .na th.na-o { text-align: center; color: var(--ink); font-weight: 500; padding-bottom: 0; }
		.as .na .na-e { position: relative; }
		.as .na th.na-e::before, .as .na .na-r .na-e::before { content: ""; position: absolute; left: 0; width: 1px; background: var(--tick); }
		.as .na th.na-o::before { top: 10px; bottom: 0; }
		.as .na tr + tr > th.na-e::before { top: 0; bottom: 9px; }
		.as .na .na-r .na-e::before { top: calc(50% - 7px); height: 14px; }
		.as .na td { border-top: 0; padding: 3px 6px; vertical-align: baseline; white-space: normal; }
		.as .na td:first-child { padding-left: 23px; }
		.as .na .na-c td { border-top: 1px solid var(--line); padding-top: 10px; padding-bottom: 10px; color: var(--soft); }
		.as .na tbody tr:first-child td { border-top: 0; }
		.as .na .na-c td:first-child { padding-left: calc(2px + var(--d, 0) * 10px); font-weight: 600; font-size: 13.5px; color: var(--ink); }
		.as .na .na-c0 td:first-child { font-size: 16px; letter-spacing: -.01em; }
		.as .na .na-h td { border-top: 1px solid var(--line); padding-top: 13px; font-weight: 600; }
		.as .na .na-h td:first-child { font-size: 14px; font-weight: 400; }
		.as .na .na-h b { font-weight: 600; }
		.as .na .na-p td { font-size: 12.5px; color: var(--soft); }
		.as .na .na-p td:first-child { padding-left: 37px; color: color-mix(in srgb, var(--ink) 82%, var(--bg)); }
		.as .na .na-code { color: var(--soft); font-size: 12px; margin-left: 4px; }
		.as .na small .na-code { margin-left: 0; }
		.as .na .na-in { font-size: 12px; color: var(--soft); text-decoration: underline; text-underline-offset: 3px; margin-left: 6px; }
		.as .na .na-r:not(.na-one) td { background: var(--tint); border-top: 3px solid var(--bg); padding-top: 5px; padding-bottom: 5px; vertical-align: middle; font-weight: 500; }
		.as .na .na-r:not(.na-one) td:first-child { padding-left: 37px; border-radius: 9px 0 0 9px; }
		.as .na .na-r:not(.na-one) td:last-child { border-radius: 0 9px 9px 0; }
		.as .na .na-p + .na-r td { border-top-width: 9px; }
		.as .na .na-one td { padding-bottom: 10px; }
		.as .na .na-one .na-b { vertical-align: top; padding-top: 8px; }
		.as .na .na-one .na-e::before { top: 16px; }
		.as .na .na-a td { padding: 8px 6px 2px 37px; font-size: 12.5px; }
		.as .na :is(.na-r:not(.na-one), .na-a, .na-p) + :is(.na-h, .na-c) td { border-top-width: 1px; }
		.as .na tr:has(+ :is(.na-h, .na-c)):not(.na-c) td { padding-bottom: 14px; }
		.as .na .na-r:not(.na-one):has(+ :is(.na-h, .na-c)) td { border-bottom: 12px solid var(--bg); padding-bottom: 5px; }
		.as .na input { box-sizing: border-box; width: 62px; text-align: right; border: 1px solid color-mix(in srgb, var(--ink) 16%, transparent); border-radius: 9px; background: var(--control-bg, #fff); color: var(--ink); font: inherit; font-size: 13px; padding: 5px 10px; }
		.as .na input::placeholder { color: var(--soft); opacity: .55; }
		.as .na input.na-on { border-color: var(--ink); font-weight: 600; }
		.as .na input.na-over { border-color: #b06a10; }
		.as .na .na-ok { color: #37744f; color: color-mix(in srgb, #3c8a5c 75%, var(--ink)); }
		.as .na-bad, .as .na input.na-over { color: #8a5300; color: color-mix(in srgb, #b06a10 70%, var(--ink)); font-weight: 600; }
		.as .na-pick { display: flex; gap: 6px; align-items: center; }
		.as .na-pick select { flex: 1; min-width: 0; height: 30px; }
		.as .na-pick button { color: var(--soft); font-size: 16px; line-height: 1; padding: 4px; }
		.as .na-foot { position: sticky; bottom: 0; z-index: 3; display: flex; align-items: center; gap: 12px; background: var(--bg); border-top: 1px solid var(--line); margin-top: 22px; padding: 13px 0; }
		.as .na-foot span { flex: 1; color: var(--soft); }
		.as .na-foot span b { color: var(--ink); font-weight: 600; }
		.as .na-foot .as-b { padding: 8px 22px; font-size: 13px; border-radius: 10px; }
		@container stock (max-width: 900px) {
			.as .na thead tr:first-child th.na-o { width: calc(var(--n) * 68px); }
			.as .na thead tr:first-child th[rowspan]:not(:first-child) { width: 50px; }
			.as .na thead tr:first-child th[rowspan]:nth-child(3) { width: 78px; }
			.as .na th, .as .na td { padding-left: 4px; padding-right: 4px; }
			.as .na th { font-size: 11.5px; }
			.as .na input { width: 56px; }
			.as .na .na-p .na-code { display: inline-block; }
		}
		@container stock (max-width: 639.9px) {
			.as .na, .as .na tbody { display: block; }
			.as .na thead, .as .na .na-none { display: none; }
			.as .na tr { display: grid; grid-template-columns: 1fr 1fr 1fr 1fr; align-items: baseline; }
			.as .na tr > td:first-child { grid-column: 1 / -1; }
			.as .na tr:is(.na-c, .na-h, .na-p) { grid-template-columns: 1fr 54px 72px; }
			.as .na tr:is(.na-c, .na-h, .na-p) > td:first-child { grid-column: 1; }
			.as .na .na-h .na-n::before { content: attr(data-h); display: block; font-size: 11px; font-weight: 400; color: var(--soft); }
			.as .na tr.na-one { grid-template-columns: 1fr 1fr 31px 31px 1fr 1fr; }
			.as .na tr.na-one > td:first-child { grid-column: 1 / 5; }
			.as .na tr.na-one > .na-n { border-top: 1px solid var(--line); }
			.as .na tr.na-one > .na-b { grid-row: 2; border-top: 0; padding-top: 4px; }
			.as .na tr.na-one > .na-b:nth-of-type(5) { grid-column: 2 / 4; }
			.as .na tr.na-one > .na-b:nth-of-type(6) { grid-column: 4 / 6; }
			.as .na .na-b::before { position: static !important; display: block; content: attr(data-h) !important; width: auto !important; height: auto !important; background: none !important; font-size: 11px; font-weight: 400; color: var(--soft); }
			.as .na .na-b { text-align: left; }
			.as .na .na-b input { width: 100%; }
			.as .na td:first-child { padding-left: 2px !important; }
			.as .na .na-r:not(.na-one) td { border-radius: 0 !important; padding-left: 8px !important; }
			.as .na .na-r:not(.na-one) td + td { border-top: 0; }
			.as .as-head:has([data-rest]) { gap: 8px; }
			.as .as-head:has([data-rest]) h2 { flex-basis: 100%; }
		}
	</style>`;
	draw();
	if (root.as_width) root.as_width.disconnect();
	root.as_width = new ResizeObserver(() => requestAnimationFrame(() => freeze(root)));
	root.as_width.observe(root);
};
