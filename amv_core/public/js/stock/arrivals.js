// The page New arrivals: make a product, complete goods, to be assigned, awaiting parts. data = stock.arrivals; on = what the buttons do.
window.amv_stock = window.amv_stock || {};
window.amv_stock.draw_arrivals = (root, data, on, state = {}) => {
	const { esc, title, section, new_type, brand, pieces, options, place_options, location, location_pick, style } = window.amv_stock;
	Object.assign(state, { bill: "", location: "", open: {}, place: {}, split: {}, off: {}, ...state });
	const id = (r) => `${r.at}|${r.kind}|${r.key}|${r.bills.join()}`;
	const of_bill = (r) => (!state.bill || r.bills.includes(state.bill)) && (!state.location || location(r.at) === state.location);
	const shown = (kind) => data.rows.filter((r) => r.kind === kind && of_bill(r));
	const find = (key) => data.rows.find((r) => id(r) === key);

	const split_of = (r) => state.split[id(r)] || {};
	const placed = (r) => data.places.reduce((n, p) => n + (Number(split_of(r)[p]) || 0), 0);
	const where = (r) => {
		const k = id(r), at = state.place[k] || "";
		if (at !== "Split") return at ? [[at, r.pieces]] : [];
		return placed(r) === r.pieces ? data.places.filter((p) => Number(split_of(r)[p]) > 0).map((p) => [p, Number(split_of(r)[p])]) : [];
	};
	const ticked = (r) => r.made.sections.map((ids, n) => [ids, n]).filter(([, n]) => !(state.off[id(r)] || {})[n]).map(([ids]) => ids);
	const ready = (r) => where(r).length > 0 && ticked(r).length > 0;

	// what is sent: one line per product and location
	const lines = (r, as_parts) => {
		const products = as_parts
			? r.parts.map((p) => ({ made: { modular: 0, sections: [[p.id]] }, each: p.qty }))
			: r.made.modular // of a modular range its sections are kept
				? ticked(r).map((ids) => ({ made: { modular: ids.length > 1 ? 1 : 0, sections: [ids] }, each: 1 }))
				: [{ made: { ...r.made, sections: ticked(r) }, each: 1 }];
		return products.flatMap(({ made, each }) => where(r).map(([to, n]) => ({ made, from: r.at, to, pieces: n * each })));
	};

	const place_box = (r) => {
		const k = id(r), list = r.pieces > 1 ? [...data.places, "Split"] : data.places;
		const boxes = state.place[k] === "Split"
			? `<div><span class="as-split">${data.places.map((p) => `<label for="${esc(k + p)}">${esc(p)}</label><input id="${esc(k + p)}" type="number" min="0" max="${r.pieces}" data-split="${esc(k)}" data-at="${esc(p)}" value="${esc(split_of(r)[p] || "")}">`).join("")}</span><small data-count="${esc(k)}">${placed(r)} of ${r.pieces}</small></div>`
			: "";
		return `<select data-place="${esc(k)}" aria-label="Place for ${esc(r.name)}">${place_options(list, state.place[k], "Place in")}</select>${boxes}`;
	};
	const button = (r, text, what) => `<button class="as-b main" data-do="${what}" data-key="${esc(id(r))}"${ready(r) && data.may_act ? "" : " disabled"}>${text}</button>`;
	const bills = (r) => r.bills.map(esc).join("<br>");

	const part_name = (r, p) => {
		const others = (r.choices || {})[p.id];
		if (!others) return esc(p.name);
		return `<select data-swap="${esc(id(r))}" data-from="${esc(p.id)}" aria-label="Part">${others.map((o) => `<option value="${esc(o.id)}"${o.id === p.id ? " selected" : ""}>${esc(o.name)}</option>`).join("")}</select>`;
	};
	const details = (r) => {
		const k = id(r), set = r.parts.length > 1 || r.made.modular;
		const check = (r.check || []).length ? `<p class="as-note">Please check: by the product records these parts do not belong to a section here: ${r.check.map(esc).join(", ")}.</p>` : "";
		const sections = r.made.modular
			? `<div class="as-sections">${r.sections.some((s) => s.section_type) ? "" : "<small>Sections</small>"}${r.sections.map((s, n) => `${new_type(r.sections, n) && `<small>${new_type(r.sections, n)}</small>`}<label><input type="checkbox" data-tick="${esc(k)}" data-n="${n}"${(state.off[k] || {})[n] ? "" : " checked"}> ${section(s, s.name)}</label>`).join("")}</div>`
			: "";
		const added = (r.added || []).map((a) => `<button class="as-b" data-do="drop" data-key="${esc(k)}" data-part="${esc(a.id)}" data-main="${esc(a.main)}">Without ${esc(a.name)}</button>`).join("");
		const keep = set ? `<div class="as-act">${added}<button class="as-b" data-do="parts" data-key="${esc(k)}"${ready(r) && data.may_act ? "" : " disabled"}>Keep as parts</button></div>` : "";
		return `<tr class="as-d"><td colspan="6">${check}${sections}<table><thead><tr><th>${set ? "Parts" : "Code"}</th><th class="l">Bill</th><th>Qty</th></tr></thead><tbody>${r.parts
			.map((p) => `<tr><td>${part_name(r, p)}<small>${esc(p.code)}</small></td><td class="l">${p.bills.map(esc).join("<br>")}</td><td>${p.qty}</td></tr>`).join("")}</tbody></table>${keep}</td></tr>`;
	};
	const table = (rows, text, what) => `<div class="as-x"><table><thead><tr><th>Brand</th><th class="l">Product</th><th class="l">Bill</th><th>Pieces</th><th>Place in</th><th></th></tr></thead><tbody>${rows
		.map((r) => `<tr>${brand(r)}<td class="as-name"><button class="as-o" data-open="${esc(id(r))}" aria-expanded="${!!state.open[id(r)]}">${title(r)}</button>${r.made.modular ? `<small class="as-under">Modular range</small>` : ""}</td><td class="l">${bills(r)}</td><td>${r.made.modular ? `${ticked(r).length} ${ticked(r).length === 1 ? "section" : "sections"}` : r.pieces}</td><td>${place_box(r)}</td><td>${button(r, text, what)}</td></tr>${state.open[id(r)] ? details(r) : ""}`)
		.join("")}</tbody></table></div>`;
	const head = (text, rows, more = "") => `<h2>${text} <span class="as-m">${rows.length}</span>${more}</h2>`;

	const draw = () => {
		const make = shown("make"), complete = shown("ready"), assign = shown("assign"), wait = shown("wait");
		const all_bills = [...new Set(data.rows.flatMap((r) => r.bills))].sort();
		if (state.bill && !all_bills.includes(state.bill)) state.bill = "";
		root.innerHTML = `${style}<div class="as">
			<div class="as-top">${location_pick(data.locations, state.location)}<select data-bill aria-label="Bill"><option value="">All bills</option>${options(all_bills, state.bill)}</select>${data.waiting ? `<button class="as-b" data-do="waiting">${data.waiting} waiting for approval</button>` : ""}</div>
			${data.rows.length ? "" : `<p class="as-none">Everything has its place.</p>`}
			${make.length ? head("Make a product", make) + table(make, "Make", "place") : ""}
			${complete.length ? head("Complete", complete, `<select data-all aria-label="Place all in">${place_options(data.places, "", "Place all in")}</select>`) + table(complete, "Place", "place") : ""}
			${assign.length ? head("To be assigned", assign) + `<div class="as-x"><table><tbody>${assign.map((r) => `<tr><td>${title(r)}<small>${esc(r.parts[0].code)} &middot; ${pieces(r.pieces)} &middot; ${bills(r)}</small></td><td><div class="as-act as-for">${(r.choices || []).map((c) => `<button class="as-b" data-do="give" data-key="${esc(id(r))}" data-to="${esc(c.id)}">For ${esc(c.name)}</button>`).join(" ")}</div></td><td>${place_box(r)}</td><td>${button(r, r.accessory ? "Keep as accessory" : "Keep as part", "place")}</td></tr>`).join("")}</tbody></table></div>` : ""}
			${wait.length ? head("Awaiting parts", wait) + `<div class="as-x"><table><tbody>${wait.map((r) => `<tr><td>${title(r)}<small>${r.parts.map((p) => `${esc(p.code)}${r.pieces > 1 ? ` x ${r.pieces}` : ""}`).join(" &middot; ")} &middot; ${bills(r)}</small></td><td>Missing: ${r.missing.map(esc).join(", ")}</td></tr>`).join("")}</tbody></table></div>` : ""}
		</div>`;
	};

	const prefer = () => state.prefer || (state.prefer = {});
	root.onclick = (e) => {
		const open = e.target.closest("[data-open]"), act = e.target.closest("[data-do]");
		if (open) {
			state.open[open.dataset.open] = !state.open[open.dataset.open];
			return draw();
		}
		if (!act || act.disabled) return;
		if (act.dataset.do === "waiting") return on.waiting();
		const r = find(act.dataset.key), main = r.made.sections[0][0];
		if (act.dataset.do === "place") on.place(lines(r));
		if (act.dataset.do === "parts") on.place(lines(r, true));
		if (act.dataset.do === "give") {
			prefer()[act.dataset.to] = [...(prefer()[act.dataset.to] || []), main];
			on.reload(prefer());
		}
		if (act.dataset.do === "drop") {
			prefer()[act.dataset.main] = (prefer()[act.dataset.main] || []).filter((x) => x !== act.dataset.part);
			on.reload(prefer());
		}
	};
	root.onchange = (e) => {
		const d = e.target.dataset;
		if ("bill" in d) state.bill = e.target.value;
		else if ("location" in d) state.location = e.target.value;
		else if (d.place) state.place[d.place] = e.target.value;
		else if (d.split) (state.split[d.split] = state.split[d.split] || {})[d.at] = e.target.value;
		else if (d.tick) (state.off[d.tick] = state.off[d.tick] || {})[d.n] = !e.target.checked;
		else if ("all" in d && e.target.value) shown("ready").forEach((r) => (state.place[id(r)] = e.target.value));
		else if (d.swap) {
			const main = find(d.swap).made.sections[0][0];
			prefer()[main] = [...(prefer()[main] || []).filter((x) => x !== d.from), e.target.value];
			return on.reload(prefer());
		} else return;
		draw();
		if ("all" in d) on.place_all(shown("ready").flatMap((r) => lines(r)), e.target.value);
	};
	draw();
};
