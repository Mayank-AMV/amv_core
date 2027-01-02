// The window Move: Now (change the numbers of what stands there), Items in this move (the parts that this sets free), New (make something else from them),
// Summary. view = stock.move_view; save(before, after, said) books it and gives a promise. Only the person types numbers; the window says what still has
// no place or is too many, and Move works when every free part has its place. The server checks it all again.
// The same window places goods from New arrivals: view.free = the parts that came, view.start = [[what they become, how many]]; what gets no place stays there.
window.amv_stock = window.amv_stock || {};
window.amv_stock.open_move = (view, name, under, save) => {
	const { esc, title, use, location, style } = window.amv_stock;
	const { things, places } = view, many = new Set(places.map(location)).size > 1, placing = !!view.free;
	const sum = (list, f) => list.reduce((n, x) => n + f(x), 0), number = (v) => Number(v) || 0;
	// two products under one name and colour: each also says the parts that the other does not have
	const same = (a, b) => a !== b && a.name === b.name && a.colour === b.colour, each = Object.values(things);
	each.map((x) => [x, each.filter((o) => same(x, o))]).filter(([, twins]) => twins.length).map(([x, twins]) => [x, x.parts.filter((p) => !twins.every((o) => o.parts.some((q) => q.id === p.id))).map((p) => [p.word, p.colour].filter(Boolean).join(" ")).join(", ")])
		.forEach(([x, apart]) => (x.colour = [x.colour, apart].filter(Boolean).join(" \u00b7 ")));
	const was = (key, p) => number((view.now.find((x) => x.key === key) || { at: {} }).at[p]);
	const here = view.now.map((x) => ({ key: x.key, at: Object.fromEntries(places.map((p) => [p, String(x.at[p] || 0)])) })), rows = placing ? view.start.map(([key, plan]) => ({ key, plan, at: {} })) : [{ key: "", at: {} }];
	const will = (key, p) => sum([...here, ...rows].filter((r) => r.key === key), (r) => number(r.at[p]));
	const held = (list, id, f) => sum(list.filter((r) => r.key), (r) => sum(things[r.key].parts.filter((p) => p.id === id), (p) => p.qty) * sum(places, (p) => f(r, p)));
	const gone = (r, p) => Math.max(0, was(r.key, p) - number(r.at[p])), come = (r, p) => Math.max(0, number(r.at[p]) - was(r.key, p));
	const most = (key) => Math.min(...things[key].parts.map((q) => Math.floor(held(here, q.id, (r, p) => was(r.key, p)) / q.qty))); // if everything that stands here were used for it
	const ids = [...new Set(view.options.flatMap((k) => things[k].parts.map((p) => p.id)))];
	let items = []; // the parts that are free, and a part that is used without being free
	const count = () => (items = ids.map((id) => ({ id, total: held(here, id, gone) + (placing ? view.free[id] || 0 : 0), used: held([...here, ...rows], id, come) })).filter((i) => i.total || i.used));
	const left = (i) => i.total - i.used;
	const possible = (key) => Math.max(0, Math.min(...things[key].parts.map((p) => { const i = items.find((o) => o.id === p.id); return i ? Math.floor(left(i) / p.qty) : 0; })));
	// what can still be made: what stands in Now is changed there, so New offers only the rest
	const fresh = (r = {}) => view.options.filter((k) => k === r.key || (!here.some((o) => o.key === k) && possible(k) && !rows.some((o) => o.key === k)));
	// what the products set free are made of: a part outside them is new in a row of New, and stands out
	const usual = (id) => here.some((r) => things[r.key].set && things[r.key].parts.some((p) => p.id === id) && places.some((p) => gone(r, p)));
	const before = document.activeElement, root = document.createElement("div");
	const verb = placing ? "Place" : "Move";
	let saving = false;

	const none = `<span class="as-m">&ndash;</span>`, show = (n) => n || none;
	const heads = (first, last = "<th>Total</th><th class=\"mv-x\"></th>") => `<tr><th>${first}</th>${placing ? "<th>Up to</th>" : ""}${places.map((p, t) => `<th>${many ? `${esc(location(p))}<br>` : ""}${esc(use(p))}${placing ? `<button class="mv-all" data-all="${t}" id="mv-all-${t}" aria-label="All in ${esc(p)}">All</button>` : ""}</th>`).join("")}${last}</tr>`;
	const up_to = (html) => (placing ? `<td>${html}</td>` : ""); // placing: how many of it are possible, beside its name
	const parts = (x, at) => (!x.set ? "" : x.parts.map((p) => `<tr class="mv-p${!placing && !usual(p.id) ? " mv-n" : ""}"><td><div><span>${p.qty > 1 ? `${p.qty} x ` : ""}${esc(p.word)}</span><span>${esc(p.colour)}</span><span>${esc(p.code)}</span></div></td>${up_to("")}${places.map((t) => `<td>${show(p.qty * number(at[t]))}</td>`).join("")}<td>${show(p.qty * sum(places, (t) => number(at[t])))}</td><td></td></tr>`).join(""));
	const code = (x) => (x.set ? "" : `<small>${esc(x.parts[0].code)}</small>`);
	const word = (x) => `${x.name}${x.tag ? ` (${x.tag})` : ""}${x.colour ? ` \u00b7 ${x.colour}` : ""}`;
	const choose = (r, n) => {
		const free = fresh(r);
		const group = (label, list) => (list.length ? `<optgroup label="${label}">${list.map((k) => `<option value="${esc(k)}"${k === r.key ? " selected" : ""}>${esc(word(things[k]))}${k === r.key ? "" : ` (${possible(k)} possible)`}</option>`).join("")}</optgroup>` : "");
		if (r.plan) return `${title(things[r.key])}${code(things[r.key])}`;
		return `<select data-row="${n}" id="mv-${n}" aria-label="Product or part"${free.length ? "" : " disabled"}>${r.key ? "" : `<option value="">Choose product or part</option>`}${group("Products", free.filter((k) => !things[k].part))}${group("Parts", free.filter((k) => things[k].part))}</select>`;
	};
	const new_row = (r, n) => `<tr><td>${choose(r, n)}</td>${up_to(r.key ? sum(places, (p) => number(r.at[p])) + possible(r.key) : "")}${places.map((p, t) => `<td><input type="text" inputmode="numeric" maxlength="4" data-n="${n}" data-t="${t}" id="mv-${n}-${t}" value="${esc(r.at[p] ?? "")}" placeholder="0"${r.key ? "" : " disabled"} class="${number(r.at[p]) ? "mv-on" : ""}" aria-label="${esc(r.key ? things[r.key].name : "Pieces")}, ${esc(p)}"></td>`).join("")}<td><b>${show(sum(places, (p) => number(r.at[p])))}</b></td><td class="mv-x"><button data-out="${n}" aria-label="Take this row out">&times;</button></td></tr>${r.key ? parts(things[r.key], r.at) : ""}`;

	const now_row = (x, n) => {
		const t = things[x.key], now = (p) => number(here[n].at[p]), other = (p) => now(p) !== was(x.key, p), high = sum(places, now) > most(x.key);
		const part = (q) => `<tr class="mv-p"><td><div><span>${q.qty > 1 ? `${q.qty} x ` : ""}${esc(q.word)}</span><span>${esc(q.colour)}</span><span>${esc(q.code)}</span></div></td>${places.map((p) => `<td>${show(q.qty * was(x.key, p))}</td><td>${other(p) ? q.qty * now(p) : ""}</td>`).join("")}<td>${q.qty * sum(places, (p) => was(x.key, p))}</td></tr>`;
		return `<tr><td>${view.asked.includes(x.key) ? `<b>${title(t)}</b>` : title(t)}${code(t)}</td>${places.map((p, i) => `<td>${show(was(x.key, p))}</td><td><input type="text" inputmode="numeric" maxlength="4" data-k="${n}" data-t="${i}" id="mv-k-${n}-${i}" value="${esc(here[n].at[p])}" placeholder="0" class="${!other(p) ? "" : high ? "mv-bad" : "mv-on"}" aria-label="${esc(t.name)}, ${esc(p)}, change to"></td>`).join("")}<td><b>${sum(places, (p) => was(x.key, p))}</b></td></tr>${t.set ? t.parts.map(part).join("") : ""}`;
	};
	const two = (a, b, last = "") => `<tr><th rowspan="2"></th>${places.map((p) => `<th colspan="2">${many ? `${esc(location(p))}<br>` : ""}${esc(use(p))}</th>`).join("")}${last}</tr><tr>${places.map(() => `<th>${a}</th><th>${b}</th>`).join("")}</tr>`;

	const draw = () => {
		count();
		const open = items.filter((i) => left(i)), lacks = sum(open, (i) => Math.max(left(i), 0)), over = open.find((i) => left(i) < 0);
		const keys = [...new Set([...here, ...rows].map((r) => r.key))].filter((k) => k && places.some((p) => was(k, p) !== will(k, p)));
		const short = here.find((r) => sum(places, (p) => number(r.at[p])) > most(r.key)), more = over && here.find((r) => things[r.key].parts.some((q) => q.id === over.id) && sum(places, (p) => number(r.at[p]) - was(r.key, p)) > 0);
		const used = rows.some((r) => r.key); // New is in use: then all sections stand there; a simple move needs only Now
		const changed = keys.length, total = sum(items, (i) => i.total);
		const word_for = (n) => (each.some((t) => t.set) ? (n === 1 ? "part" : "parts") : n === 1 ? "piece" : "pieces");
		const placed = over ? `${esc(things[over.id].name)}: ${-left(over)} too many` : !changed ? "Nothing placed yet" : lacks ? `${lacks} ${word_for(lacks)} ${lacks === 1 ? "stays" : "stay"} in New arrivals` : "Everything has its place";
		const said = placing ? placed : short ? `${esc(things[short.key].name)}: only ${most(short.key)} in total` : !changed ? "Nothing changed yet" : over ? `${esc(things[more ? more.key : over.id].name)}: ${more ? Math.ceil(-left(over) / things[more.key].parts.find((q) => q.id === over.id).qty) : -left(over)} too many` : lacks ? `${lacks} ${lacks === 1 ? "part" : "parts"} still to assign` : `All parts assigned: ${total} of ${total}`;
		const focus = root.contains(document.activeElement) ? document.activeElement : null, caret = focus && focus.type === "text" ? focus.selectionStart : null, id = focus && focus.id;
		const middle = root.querySelector(".mv-mid"), stood = middle ? middle.scrollTop : 0;
		root.innerHTML = `${style}${look}<div class="mv-box as" role="dialog" aria-modal="true" aria-label="${verb}: ${esc(name)}">
			<div class="mv-top"><div><b>${verb} &middot; ${esc(name)}</b><small>${esc(under)}</small></div><button data-close aria-label="Close">&times;</button></div>
			<div class="mv-mid">
			${placing ? "" : `<section class="mv-2"><h3>Now</h3><table class="mv-sum"><thead>${two("Now", "Change to", `<th rowspan="2">Total</th>`)}</thead><tbody>${view.now.map(now_row).join("")}</tbody></table></section>`}
			${!placing && (open.length || used) ? `<section class="mv-1"><h3>Items in this move</h3><table><thead><tr><th></th><th class="l">Code</th><th>Free</th><th class="mv-w">Still to assign</th><th class="mv-x"></th></tr></thead><tbody>${items.map((i) => `<tr><td>${title(things[i.id])}</td><td class="l as-m">${esc(things[i.id].parts[0].code)}</td><td><b>${i.total}</b></td><td class="${left(i) ? "mv-open" : "mv-good"}">${left(i) > 0 ? left(i) : left(i) ? `${-left(i)} too many` : "&#10003;"}</td><td></td></tr>`).join("")}</tbody></table></section>` : ""}
			${used || fresh().length ? `<section class="mv-3"><h3>${placing ? "Place in" : "New"}</h3><table><thead>${heads("Product or part")}</thead><tbody>${rows.map(new_row).join("")}</tbody></table>${rows.every((r) => r.key) && fresh().length ? `<button class="mv-add" data-add id="mv-add"><span class="as-m">+</span> Add row</button>` : ""}</section>` : ""}
			${placing && each.some((t) => t.set) ? `<section class="mv-1"><h3>Parts that came</h3><table><thead><tr><th></th><th class="l">Code</th><th>Came</th><th class="mv-w">Still to place</th><th class="mv-x"></th></tr></thead><tbody>${items.map((i) => `<tr><td>${title(things[i.id])}</td><td class="l as-m">${esc(things[i.id].parts[0].code)}</td><td><b>${i.total}</b></td><td class="${left(i) < 0 ? "mv-open" : left(i) ? "" : "mv-good"}">${left(i) > 0 ? left(i) : left(i) ? `${-left(i)} too many` : "&#10003;"}</td><td></td></tr>`).join("")}</tbody></table></section>` : ""}
			${used && !placing ? `<section class="mv-4"><h3>Summary</h3><table class="mv-sum"><thead>${two("Now", "New")}</thead><tbody>${keys.map((k) => `<tr><td>${title(things[k])}</td>${places.map((p) => `<td class="as-m">${show(was(k, p))}</td><td class="${was(k, p) === will(k, p) ? "as-m" : "mv-chg"}">${was(k, p) === will(k, p) ? show(will(k, p)) : will(k, p)}</td>`).join("")}</tr>`).join("")}</tbody></table></section>` : ""}
			</div>
			<div class="mv-foot"><span role="status" class="${short || (placing ? over : open.length) ? "mv-open" : changed && !open.length ? "mv-good" : "as-m"}">${said}</span><button class="as-b" data-close>Cancel</button><button class="as-b main" data-save id="mv-save"${short || (placing ? over : open.length) || !changed || saving ? " disabled" : ""}>${verb}</button></div>
		</div>`;
		root.querySelector(".mv-mid").scrollTop = stood;
		const again = id && document.getElementById(id);
		if (again) {
			again.focus({ preventScroll: true });
			if (caret !== null) again.setSelectionRange(caret, caret);
		}
	};
	const close = () => {
		root.remove();
		window.removeEventListener("popstate", close);
		if (before && before.isConnected) before.focus({ preventScroll: true });
	};
	const go = () => {
		const keys = [...new Set([...here, ...rows].map((r) => r.key))].filter((k) => k && places.some((p) => was(k, p) !== will(k, p)));
		const side = (f) => keys.map((k) => ({ made: things[k].made, at: Object.fromEntries(places.map((p) => [p, f(k, p)]).filter(([, n]) => n)) })).filter((r) => Object.keys(r.at).length);
		const more = keys.flatMap((k) => places.map((p) => ({ to: p, pieces: will(k, p) - was(k, p), what: word(things[k]) }))).filter((r) => r.pieces > 0);
		saving = true;
		draw();
		(placing ? save(keys.flatMap((k) => places.map((p) => ({ made: things[k].made, to: p, pieces: will(k, p), what: word(things[k]) }))).filter((r) => r.pieces)) : save(side(was), side(will), more)).then(close, () => {
			saving = false; // the message says why; nothing typed is lost
			if (root.isConnected) draw();
		});
	};

	root.className = "mv";
	root.onclick = (e) => {
		if (e.target.dataset.k && e.target.dataset.t) e.target.select();
		const b = e.target.closest("button");
		if (!b || b.disabled) return;
		if ("close" in b.dataset) return close();
		if ("save" in b.dataset) return go();
		if (b.dataset.all) {
			const p = places[b.dataset.all]; // all that came, without what is typed for the other places
			rows.filter((r) => r.plan).forEach((r) => (r.at[p] = String(Math.max(0, r.plan - sum(places.filter((o) => o !== p), (o) => number(r.at[o]))) || "")));
		} else if ("add" in b.dataset) rows.push({ key: "", at: {} });
		else if (b.dataset.out) {
			rows.splice(Number(b.dataset.out), 1);
			if (!rows.length) rows.push({ key: "", at: {} });
		}
		draw();
		if ("add" in b.dataset) document.getElementById(`mv-${rows.length - 1}`).focus();
	};
	root.oninput = (e) => {
		const d = e.target.dataset;
		if (!d.t) return;
		const typed = e.target.value.replace(/\D/g, ""), caret = e.target.selectionStart - (e.target.value.length - typed.length);
		e.target.value = (d.k ? here[d.k] : rows[d.n]).at[places[d.t]] = typed;
		e.target.setSelectionRange(caret, caret);
		draw();
	};
	root.onchange = (e) => {
		if (!e.target.dataset.row) return;
		rows[e.target.dataset.row].key = e.target.value;
		draw();
	};
	root.addEventListener("focusin", (e) => e.target.type === "text" && (e.target.dataset.k || e.target.value === "0") && e.target.select()); // the number is typed over
	root.onkeydown = (e) => {
		if (e.key === "Escape") {
			e.stopPropagation();
			return close();
		}
		if (e.key !== "Tab") return;
		const all = [...root.querySelectorAll("button:not(:disabled), select, input:not(:disabled)")], end = e.shiftKey ? all[0] : all[all.length - 1];
		if (document.activeElement !== end) return;
		e.preventDefault();
		(e.shiftKey ? all[all.length - 1] : all[0]).focus();
	};
	const look = `<style>
		.mv { position: fixed; inset: 0; z-index: 1035; background: rgba(20, 20, 20, .38); backdrop-filter: blur(3px); display: flex; align-items: flex-start; justify-content: center; padding: 48px 20px 20px; }
		.mv .mv-box { --c: #6f6a60; background: var(--bg); border-radius: 18px; width: min(880px, 100%); max-height: 100%; display: flex; flex-direction: column; padding: 0; overflow: hidden; box-shadow: 0 24px 70px rgba(0, 0, 0, .28); }
		.mv .mv-top, .mv .mv-foot { display: flex; align-items: center; gap: 10px; padding: 16px 26px; flex: none; }
		.mv .mv-top { padding: 20px 26px 14px; }
		.mv .mv-top > div { flex: 1; }
		.mv .mv-top b { font-size: 18px; letter-spacing: -.01em; }
		.mv .mv-top small { font-size: 12.5px; margin-top: 2px; }
		.mv .mv-top button { width: 34px; height: 34px; border-radius: 50%; font-size: 18px; line-height: 1; text-align: center; background: var(--tint); }
		.mv .mv-foot { border-top: 1px solid var(--line); }
		.mv .mv-foot span { flex: 1; }
		.mv .mv-foot .as-b { padding: 8px 20px; font-size: 13px; border-radius: 10px; }
		.mv .mv-mid { overflow: auto; flex: 1 1 auto; min-height: 0; }
		.mv section { border-top: 1px solid var(--line); padding: 16px 26px 18px; }
		.mv .mv-1 { --c: #b9b4ab; }
		.mv .mv-2 { --c: #c2a25a; }
		.mv .mv-3 { --c: #5b84b1; }
		.mv .mv-4 { --c: #5d9a75; }
		.mv h3 { font-size: 13.5px; font-weight: 600; margin: 0 0 6px; color: var(--ink); display: flex; align-items: center; gap: 8px; }
		.mv h3::before { content: ""; width: 8px; height: 8px; border-radius: 50%; background: var(--c); }
		.mv b { font-weight: 600; }
		.mv th:not(:first-child), .mv td:not(:first-child) { width: 84px; }
		.mv .mv-1 .l { width: 150px; }
		.mv td { padding-top: 8px; padding-bottom: 8px; vertical-align: middle; }
		.mv th { padding-bottom: 5px; }
		.mv th.mv-x, .mv td.mv-x, .mv tr > :last-child:empty:not(:first-child) { width: 22px; }
		.mv .mv-sum tr > :last-child { width: 60px; }
		.mv td.mv-x button { padding: 0 4px; color: var(--soft); }
		.mv .mv-p td { border-top: 0; padding-top: 0; padding-bottom: 4px; font-size: 12px; color: var(--soft); }
		.mv .mv-p td > div { display: grid; grid-template-columns: minmax(0, 4fr) minmax(0, 3fr) 122px; gap: 10px; padding-left: 14px; }
		.mv .mv-p.mv-n td { color: #345f8e; color: color-mix(in srgb, #3f76b0 72%, var(--ink)); font-weight: 600; }
		.mv select { width: 100%; height: 34px; }
		.mv input[type=text] { width: 62px; text-align: right; border: 1px solid color-mix(in srgb, var(--ink) 18%, transparent); border-radius: 9px; background: var(--control-bg, #fff); color: var(--soft); font: inherit; font-size: 13px; padding: 6px 10px; }
		.mv input.mv-on { border-color: #5b84b1; color: color-mix(in srgb, #3f76b0 72%, var(--ink)); font-weight: 600; }
		.mv input.mv-bad { border-color: #b06a10; color: #8a5300; color: color-mix(in srgb, #b06a10 70%, var(--ink)); font-weight: 600; }
		.mv .mv-add { padding: 7px 0 3px; }
		.mv .mv-all { display: inline-block; margin-left: 6px; padding: 1px 8px; border: 1px solid var(--line); border-radius: 7px; font-size: 11.5px; color: var(--ink); }
		.mv .mv-3 th { white-space: nowrap; }
		.mv .mv-open { color: #8a5300; color: color-mix(in srgb, #b06a10 70%, var(--ink)); font-weight: 600; }
		.mv th.mv-w { white-space: nowrap; }
		.mv .mv-good { color: #37744f; color: color-mix(in srgb, #3c8a5c 75%, var(--ink)); }
		.mv .mv-sum th[colspan] { text-align: center; padding-bottom: 2px; }
		.mv .mv-sum th, .mv .mv-sum td { padding-right: 8px; }
		.mv .mv-sum tr:last-child > th:first-child { text-align: right; padding-left: 12px; }
		.mv .mv-sum th[colspan], .mv .mv-sum tr + tr > th:nth-child(odd), .mv .mv-sum td:nth-child(even) { border-left: 1px solid var(--line); }
		.mv .mv-chg { font-weight: 600; background: color-mix(in srgb, #5d9a75 18%, transparent); }
		@media (max-width: 640px) {
			.mv { padding: 0; }
			.mv .mv-box { border-radius: 0; height: 100%; }
			.mv section, .mv .mv-top, .mv .mv-foot { padding-left: 12px; padding-right: 12px; }
			.mv th:not(:first-child), .mv td:not(:first-child) { width: 58px; padding-left: 6px; }
			.mv .mv-1 .l { width: 104px; white-space: normal; overflow-wrap: anywhere; }
			.mv .mv-p td > div { display: block; }
			.mv .mv-p td > div > span { display: block; }
			.mv input[type=text] { width: 44px; }
			.mv .mv-3 th { white-space: normal; }
			.mv .mv-all { display: block; margin: 2px 0 0 auto; }
			.mv .mv-sum th:not(:first-child), .mv .mv-sum td:not(:first-child) { width: 46px; padding-left: 4px; padding-right: 4px; }
			.mv .mv-sum input[type=text] { width: 38px; padding: 5px 6px; }
		}
	</style>`;
	document.body.appendChild(root);
	window.addEventListener("popstate", close);
	draw();
	root.querySelector(".mv-2 input, .mv-3 input").focus({ preventScroll: true });
};
