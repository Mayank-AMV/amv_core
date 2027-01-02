// The page New arrivals: each line gets a place, or Split = how many complete, how many as parts, and where. data = stock.arrivals; on = what the buttons do.
window.amv_stock = window.amv_stock || {};
window.amv_stock.draw_arrivals = (root, data, on, state = {}) => {
	const { esc, title, section, new_type, brand, pieces, options, place_options, use, location, location_pick, piece_codes, inr, style } = window.amv_stock;
	Object.assign(state, { bill: "", location: "", open: {}, place: {}, split: {}, said: {}, ...state });
	const id = (r) => `${r.at}|${r.key}`;
	const shown = () => data.rows.filter((r) => (!state.bill || r.bills.includes(state.bill)) && (!state.location || location(r.at) === state.location));
	const find = (key) => data.rows.find((r) => id(r) === key);

	// the rows of the table Split: every product that can be made complete, then every part; a fixed product is only itself
	const fixed = (r, p) => r.makes.some((m) => m.key === p.id);
	const made_row = (r) => r.makes.map((m) => ({ key: m.key, made: m.made, needs: m.needs, proposed: m.pieces, make: m }));
	const part_row = (r) => r.parts.filter((p) => !fixed(r, p)).map((p) => ({ key: `part ${p.id}`, made: { modular: 0, sections: [[p.id]] }, needs: { [p.id]: 1 }, proposed: p.left, part: p }));
	const rows_of = (r) => [...made_row(r), ...part_row(r)];
	const sum = (list) => list.reduce((a, b) => a + b, 0);
	const typed = (r, key) => (state.split[id(r)] || {})[key] || {};
	const count = (r, row) => sum(Object.values(typed(r, row.key)).map((n) => Number(n) || 0));
	const left = (r) => Object.fromEntries(r.parts.map((p) => [p.id, p.have - sum(rows_of(r).map((row) => count(r, row) * (row.needs[p.id] || 0)))]));
	const splitting = (r) => state.place[id(r)] === "Split";

	const what = (r, row) => `${row.part ? "Part" : r.fits.length ? "Accessory" : r.modular ? "Complete section" : "Complete product"}: ${row.part ? row.part.name : r.modular ? row.make.section : row.make.name}`;
	// what is sent: one line per product or part and place
	const lines = (r) => {
		const at = state.place[id(r)];
		return rows_of(r).flatMap((row) => (splitting(r) ? Object.entries(typed(r, row.key)) : [[at, row.proposed]]).filter(([, n]) => Number(n) > 0).map(([to, n]) => ({ made: row.made, from: r.at, to, pieces: Number(n), what: what(r, row) })));
	};
	const problem = (r) => {
		if (!state.place[id(r)]) return "Choose a place first";
		if (!splitting(r)) return "";
		const less = r.parts.filter((p) => left(r)[p.id] < 0);
		if (less.length) return `Not enough: ${less.map((p) => `${p.name}${p.colour ? `, ${p.colour}` : ""} (${-left(r)[p.id]} too many)`).join("; ")}`;
		return lines(r).length ? "" : "Type how many go where";
	};

	const part_name = (r, m, i) => {
		const part = r.parts.find((p) => p.id === i), others = m.choices[i], text = (p) => `${p.name}${p.colour ? ` \u00b7 ${p.colour}` : ""}`;
		if (!others) return esc(text(part));
		return `<select data-swap="${esc(id(r))}" data-main="${esc(m.made.sections[0][0])}" data-from="${esc(i)}" aria-label="Part">${others.map((o) => `<option value="${esc(o.id)}"${o.id === i ? " selected" : ""}>${esc(text(o))}</option>`).join("")}</select>`;
	};
	const make_name = (r, m) => (r.modular ? section(m, m.section) : title(m));
	const needs = (r, m) => (Object.keys(m.needs).length > 1 ? `<small>${Object.entries(m.needs).map(([i, q]) => `${q} &times; ${part_name(r, m, i)}`).join("<br>")}</small>` : "");
	const check = (m) => (m.check.length ? `<small class="as-note">Please check: by the product records these parts do not belong here: ${m.check.map(esc).join(", ")}</small>` : "");
	const missing = (p) => (p.missing ? ` &middot; missing: ${p.missing.map(esc).join(", ")}` : "");

	// under the name: what it is made of, or which products and single parts are in this line
	const status = (r) => {
		const spare = r.parts.filter((p) => p.left && !fixed(r, p)), one = !r.modular && r.makes.length === 1 && !spare.length;
		if (one) return Object.keys(r.makes[0].needs).length > 1 ? `<small class="as-under"><b>Complete</b> &middot; ${sum(Object.values(r.makes[0].needs))} of ${sum(Object.values(r.makes[0].needs))} parts</small>` : r.fits.length ? `<small class="as-under"><b>Accessory</b> &middot; Fits: ${esc(r.fits.slice(0, 4).join(", "))}${r.fits.length > 4 ? ` and ${r.fits.length - 4} more` : ""}</small>` : "";
		if (!r.makes.length && r.parts.length === 1) return `<small class="as-under"><b>Part</b>${r.modular ? ` &middot; ${title(r.parts[0])}` : ""}${missing(r.parts[0])}</small>`;
		const made = r.makes.map((m, n) => `${r.modular && new_type(r.makes, n) ? `<small class="as-under as-type">${new_type(r.makes, n)}</small>` : ""}${m.pieces ? `<small class="as-under">${Object.keys(m.needs).length > 1 ? "<b>Complete</b> " : ""}${m.pieces} &times; ${make_name(r, m)}</small>` : ""}`).join("");
		return made + spare.map((p) => `<small class="as-under"><b>Part</b> ${p.left} &times; ${title(p)}${missing(p)}</small>`).join("");
	};

	const table = (r) => {
		const k = id(r), rest = left(r), fits = (row) => count(r, row) + Math.max(Math.min(...Object.entries(row.needs).map(([i, q]) => Math.floor(Math.max(rest[i], 0) / q))), 0);
		const cells = (row) => data.places.map((p) => `<td><input type="number" min="0" id="${esc(`${k}|${row.key}|${p}`)}" data-split="${esc(k)}" data-row="${esc(row.key)}" data-at="${esc(p)}" value="${esc(typed(r, row.key)[p] || "")}" placeholder="0" aria-label="${esc(use(p))}"></td>`).join("");
		const line = (row, name, more) => `<tr><td>${name}${more}</td>${cells(row)}<td>${count(r, row)}<small>up to ${fits(row)}</small></td></tr>`;
		const made = made_row(r).map((row) => line(row, `<b>${Object.keys(row.needs).length > 1 ? "Complete: " : ""}</b>${make_name(r, row.make)}`, needs(r, row.make) + check(row.make))).join("");
		const single = part_row(r).map((row) => line(row, `<b>Part:</b> ${title(row.part)}`, `<small>${row.part.have} here</small>`)).join("");
		const open = r.parts.filter((p) => rest[p.id] > 0).map((p) => `${rest[p.id]} &times; ${esc(p.name)}${p.colour ? ` (${esc(p.colour)})` : ""}`);
		return `<div class="as-x"><table><thead><tr><th>How many, and where</th>${data.places.map((p) => `<th>${location(p) ? `${esc(location(p))}<br>` : ""}${esc(use(p))}</th>`).join("")}<th>Pieces</th></tr></thead><tbody>${made}${single}</tbody></table></div><p class="as-m">Left to place: ${open.length ? open.join(", ") : "nothing"}</p>`;
	};
	// every code at its level: the product or section, its parts, and inside a code its own parts or pieces; the cost only where the server sent it
	const codes = (r) => {
		const money = r.parts.some((p) => "cost" in p), cost = (v) => (money ? `<td>${v == null ? "" : inr(v)}</td>` : ""), part = (i) => r.parts.find((p) => p.id === i);
		const row = (p, n) => `<tr><td>${title(p)}<small>${esc(p.code)}</small>${piece_codes(p)}</td><td class="l">${p.bills.map(esc).join("<br>")}</td><td>${n}</td>${cost(p.cost * n)}</tr>${p.holds.map((h) => `<tr class="as-i"><td>${title(h)}<small>${esc(h.code)}</small></td><td></td><td>${h.qty * n}</td>${cost(h.cost == null ? null : h.cost * n)}</tr>`).join("")}`;
		const made = r.makes.filter((m) => m.pieces).map((m) => {
			const list = Object.entries(m.needs).map(([i, q]) => [part(i), q * m.pieces]);
			const head = list.length > 1 ? `<tr class="as-h"><td>${make_name(r, m)}</td><td></td><td>${m.pieces}</td>${cost(sum(list.map(([p, n]) => p.cost * n)))}</tr>` : "";
			return head + list.map(([p, n]) => row(p, n)).join("");
		}).join("");
		const single = r.parts.filter((p) => p.left).map((p) => row(p, p.left)).join("");
		const total = money ? `<tr class="as-t"><td>Total</td><td></td><td>${sum(r.parts.map((p) => p.have))}</td>${cost(sum(r.parts.map((p) => p.cost * p.have)))}</tr>` : "";
		return `<table><thead><tr><th>${r.parts.length > 1 ? "Parts" : "Code"}</th><th class="l">Bill</th><th>Pieces</th>${money ? "<th>Cost</th>" : ""}</tr></thead><tbody>${made}${single}${r.parts.length > 1 ? total : ""}</tbody></table>`;
	};
	const swaps = (r) => (splitting(r) ? "" : r.makes.filter((m) => m.check.length || Object.keys(m.choices).length).map((m) => `<div>${make_name(r, m)}${needs(r, m)}${check(m)}</div>`).join("<br>"));

	const row = (r) => {
		const k = id(r), details = (state.open[k] ? swaps(r) + codes(r) : "") + (splitting(r) ? table(r) : "");
		const act = data.may_act ? `<td><select id="${esc(k)}|place" data-place="${esc(k)}" aria-label="Place for ${esc(r.name)}">${place_options([...data.places, "Split"], state.place[k], "Place in")}</select></td><td><button class="as-b main" data-do="place" data-key="${esc(k)}">Place</button></td>` : "<td></td><td></td>";
		const said = `<tr class="as-d"><td colspan="6"><p class="as-note" aria-live="polite">${esc(state.said[k] || "")}</p></td></tr>`;
		return `<tr>${brand(r)}<td class="as-name"><button class="as-o" data-open="${esc(k)}" aria-expanded="${!!state.open[k]}">${title(r)}</button>${r.modular ? `<small class="as-under">Modular range</small>` : ""}${status(r)}</td><td class="l">${r.bills.map(esc).join("<br>")}</td><td>${r.pieces}</td>${act}</tr>${state.said[k] ? said : ""}${details ? `<tr class="as-d"><td colspan="6">${details}</td></tr>` : ""}`;
	};

	const draw = () => {
		const held = document.activeElement && root.contains(document.activeElement) ? document.activeElement.id : "";
		const bills = [...new Set(data.rows.flatMap((r) => r.bills))].sort();
		if (state.bill && !bills.includes(state.bill)) state.bill = "";
		const rows = shown(), all = data.may_act && rows.filter((r) => r.whole).length > 1 ? `<select data-all aria-label="Place all complete goods in">${place_options(data.places, "", "Place all complete in")}</select>` : "";
		root.innerHTML = `${style}<div class="as">
			<div class="as-top">${location_pick(data.locations, state.location)}<select data-bill aria-label="Bill"><option value="">All bills</option>${options(bills, state.bill)}</select>${all}${data.waiting ? `<button class="as-b" data-do="waiting">${data.waiting} waiting for approval</button>` : ""}</div>
			${rows.length ? `<div class="as-x"><table><thead><tr><th>Brand</th><th class="l">Product</th><th class="l">Bill</th><th>Pieces</th><th>Place in</th><th></th></tr></thead><tbody>${rows.map(row).join("")}</tbody></table></div><p class="as-m">${pieces(sum(rows.map((r) => r.pieces)))}</p>` : `<p class="as-none">Everything has its place.</p>`}
		</div>`;
		const again = held && document.getElementById(held);
		if (again) again.focus();
	};

	root.onclick = (e) => {
		const open = e.target.closest("[data-open]"), act = e.target.closest("[data-do]");
		if (open) {
			state.open[open.dataset.open] = !state.open[open.dataset.open];
			return draw();
		}
		if (!act) return;
		if (act.dataset.do === "waiting") return on.waiting();
		const r = find(act.dataset.key), said = problem(r);
		state.said[id(r)] = said;
		if (said) return draw();
		on.place(lines(r));
	};
	root.onchange = (e) => {
		const d = e.target.dataset;
		if ("bill" in d) state.bill = e.target.value;
		else if ("location" in d) state.location = e.target.value;
		else if (d.place) {
			state.place[d.place] = e.target.value;
			delete state.said[d.place];
		} else if (d.split) {
			const rows = (state.split[d.split] = state.split[d.split] || {});
			(rows[d.row] = rows[d.row] || {})[d.at] = e.target.value;
			state.said[d.split] = problem(find(d.split));
			if (!state.said[d.split].startsWith("Not enough")) delete state.said[d.split];
		} else if (d.swap) {
			const prefer = (state.prefer = state.prefer || {});
			prefer[d.main] = [...(prefer[d.main] || []).filter((x) => x !== d.from), e.target.value];
			delete state.split[d.swap];
			return on.reload(prefer);
		} else if ("all" in d && e.target.value) {
			const whole = shown().filter((r) => r.whole);
			whole.forEach((r) => (state.place[id(r)] = e.target.value));
			draw();
			return on.place_all(whole.flatMap(lines), e.target.value);
		} else return;
		draw();
	};
	draw();
};
