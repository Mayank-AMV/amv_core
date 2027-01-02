// The window Move: Current (change the numbers of what stands there), Items in this move (the parts that this sets free), New (make something else from them),
// Summary. view = stock.move_view; save(before, after, said) books it and gives a promise. Only the person types numbers; the window says what still has
// no place or is too many, and Move works when every free part has its place. The server checks it all again. The places for samples come with the button
// "+ Samples", or by themselves when something of it already is a sample.
window.amv_stock = window.amv_stock || {};
window.amv_stock.open_move = (view, name, under, save) => {
	const { esc, title, use, location, style } = window.amv_stock;
	const { things, every } = view, many = new Set(every.map(location)).size > 1;
	let places = view.places; // the ones shown
	const sample = (p) => / sample$/.test(use(p)), four = () => places.some(sample);
	const sum = (list, f) => list.reduce((n, x) => n + f(x), 0), number = (v) => Number(v) || 0;
	// two products under one name and colour: each also says the parts that the other does not have
	const same = (a, b) => a !== b && a.name === b.name && a.colour === b.colour, each = Object.values(things);
	each.map((x) => [x, each.filter((o) => same(x, o))]).filter(([, twins]) => twins.length).map(([x, twins]) => [x, x.parts.filter((p) => !twins.every((o) => o.parts.some((q) => q.id === p.id))).map((p) => [p.word, p.colour].filter(Boolean).join(" ")).join(", ")])
		.forEach(([x, apart]) => (x.colour = [x.colour, apart].filter(Boolean).join(" \u00b7 ")));
	const was = (key, p) => number((view.now.find((x) => x.key === key) || { at: {} }).at[p]);
	const here = view.now.map((x) => ({ key: x.key, at: Object.fromEntries(every.map((p) => [p, String(x.at[p] || 0)])) })), rows = [{ key: "", at: {} }];
	const will = (key, p) => sum([...here, ...rows].filter((r) => r.key === key), (r) => number(r.at[p]));
	const held = (list, id, f) => sum(list.filter((r) => r.key), (r) => sum(things[r.key].parts.filter((p) => p.id === id), (p) => p.qty) * sum(places, (p) => f(r, p)));
	const gone = (r, p) => Math.max(0, was(r.key, p) - number(r.at[p])), come = (r, p) => Math.max(0, number(r.at[p]) - was(r.key, p));
	const most = (key) => Math.min(...things[key].parts.map((q) => Math.floor(held(here, q.id, (r, p) => was(r.key, p)) / q.qty))); // if everything that stands here were used for it
	const ids = [...new Set(view.options.flatMap((k) => things[k].parts.map((p) => p.id)))];
	let items = []; // the parts that are free, and a part that is used without being free
	const count = () => (items = ids.map((id) => ({ id, total: held(here, id, gone), used: held([...here, ...rows], id, come) })).filter((i) => i.total || i.used));
	const left = (i) => i.total - i.used;
	const possible = (key) => Math.max(0, Math.min(...things[key].parts.map((p) => { const i = items.find((o) => o.id === p.id); return i ? Math.floor(left(i) / p.qty) : 0; })));
	// what can still be made: what stands in Now is changed there, so New offers only the rest
	const fresh = (r = {}) => view.options.filter((k) => k === r.key || (!here.some((o) => o.key === k) && possible(k) && !rows.some((o) => o.key === k)));
	// what the products set free are made of: a part outside them is new in a row of New, and stands out
	const usual = (id) => here.some((r) => things[r.key].set && things[r.key].parts.some((p) => p.id === id) && places.some((p) => gone(r, p)));
	const before = document.activeElement, root = document.createElement("div");
	let saving = false;

	const none = `<span class="as-m">&ndash;</span>`, show = (n) => n || none;
	// with samples a heading Saleable or Samples stands over the places, as in New arrivals, and each place says only its own word
	const spot = (p) => `${many ? `${esc(location(p))}<br>` : ""}${esc(four() ? use(p).replace(" sample", "") : use(p))}`;
	const runs = () => places.reduce((out, p) => (out.length && out[out.length - 1].s === sample(p) ? (out[out.length - 1].n += 1) : out.push({ s: sample(p), n: 1 }), out), []); // places of one kind side by side
	const kinds = (wide, last) => (four() ? `<tr class="mv-g"><th></th>${runs().map((r) => `<th style="--n:${wide * r.n}" colspan="${wide * r.n}">${r.s ? "Samples" : "Saleable"}</th>`).join("")}${last}</tr>` : "");
	const heads = (first) => `${kinds(1, "<th></th><th class=\"mv-x\"></th>")}<tr><th>${first}</th>${places.map((p) => `<th>${spot(p)}</th>`).join("")}<th>Total</th><th class="mv-x"></th></tr>`;
	const named = (p) => ` data-h="${esc(many ? p : use(p))}"`; // on a phone there are no headings
	const parts = (x, at) => (!x.set ? "" : x.parts.map((p) => `<tr class="mv-p${!usual(p.id) ? " mv-n" : ""}"><td><div><span>${p.qty > 1 ? `${p.qty} x ` : ""}${esc(p.word)}</span><span>${esc(p.colour)}</span><span>${esc(p.code)}</span></div></td>${places.map((t) => `<td>${show(p.qty * number(at[t]))}</td>`).join("")}<td>${show(p.qty * sum(places, (t) => number(at[t])))}</td><td></td></tr>`).join(""));
	const code = (x) => (x.set ? "" : `<small>${esc(x.parts[0].code)}</small>`);
	const word = (x) => `${x.name}${x.tag ? ` (${x.tag})` : ""}${x.colour ? ` \u00b7 ${x.colour}` : ""}`;
	const choose = (r, n) => {
		const free = fresh(r);
		const group = (label, list) => (list.length ? `<optgroup label="${label}">${list.map((k) => `<option value="${esc(k)}"${k === r.key ? " selected" : ""}>${esc(word(things[k]))}${k === r.key ? "" : ` (${possible(k)} available)`}</option>`).join("")}</optgroup>` : "");
		return `<select data-row="${n}" id="mv-${n}" aria-label="Product or part"${free.length ? "" : " disabled"}>${r.key ? "" : `<option value="">Select product or part</option>`}${group("Products", free.filter((k) => !things[k].part))}${group("Parts", free.filter((k) => things[k].part))}</select>`;
	};
	const new_row = (r, n) => `<tr class="mv-r"><td>${choose(r, n)}</td>${places.map((p, t) => `<td${named(p)}><input type="text" inputmode="numeric" maxlength="4" data-n="${n}" data-t="${t}" id="mv-${n}-${t}" value="${esc(r.at[p] ?? "")}" placeholder="0"${r.key ? "" : " disabled"} class="${number(r.at[p]) ? "mv-on" : ""}" aria-label="${esc(r.key ? things[r.key].name : "Pieces")}, ${esc(p)}"></td>`).join("")}<td><b>${show(sum(places, (p) => number(r.at[p])))}</b></td><td class="mv-x"><button data-out="${n}" aria-label="Remove row">&times;</button></td></tr>${r.key ? parts(things[r.key], r.at) : ""}`;

	const now_row = (x, n) => {
		const t = things[x.key], now = (p) => number(here[n].at[p]), other = (p) => now(p) !== was(x.key, p), high = sum(places, now) > most(x.key);
		const part = (q) => `<tr class="mv-p"><td><div><span>${q.qty > 1 ? `${q.qty} x ` : ""}${esc(q.word)}</span><span>${esc(q.colour)}</span><span>${esc(q.code)}</span></div></td>${places.map((p) => `<td>${show(q.qty * was(x.key, p))}</td><td>${other(p) ? q.qty * now(p) : ""}</td>`).join("")}<td>${q.qty * sum(places, (p) => was(x.key, p))}</td></tr>`;
		return `<tr class="mv-r"><td>${view.asked.includes(x.key) ? `<b>${title(t)}</b>` : title(t)}${code(t)}</td>${places.map((p, i) => `<td${named(p)}>${show(was(x.key, p))}</td><td><input type="text" inputmode="numeric" maxlength="4" data-k="${n}" data-t="${i}" id="mv-k-${n}-${i}" value="${esc(here[n].at[p])}" placeholder="0" class="${!other(p) ? "" : high ? "mv-bad" : "mv-on"}" aria-label="${esc(t.name)}, ${esc(p)}, change to"></td>`).join("")}<td><b>${sum(places, (p) => was(x.key, p))}</b></td></tr>${t.set ? t.parts.map(part).join("") : ""}`;
	};
	const two = (a, b, last = "") => `${kinds(2, last ? "<th></th>" : "")}<tr><th rowspan="2"></th>${places.map((p) => `<th colspan="2">${spot(p)}</th>`).join("")}${last}</tr><tr>${places.map(() => `<th>${a}</th><th>${b}</th>`).join("")}</tr>`;

	// the Summary with samples: what leaves or returns to sale, in sentences. First whole products, then what is taken apart or assembled, then its parts
	const story = (keys) => {
		const at = (p) => esc(many ? p : use(p)), out = [], [free, need, stay] = [{}, {}, {}], alone = keys.length === 1;
		const pairs = (gone, come) => {
			const found = [];
			for (const b of Object.keys(come)) for (const a of Object.keys(gone)) {
				const n = Math.min(gone[a], come[b]);
				if (n) found.push([a, b, n]);
				gone[a] -= n;
				come[b] -= n;
			}
			return found;
		};
		const tell = (n, what, a, b) => out.push(`${n} ${what ? `&times; ${esc(what)}` : n === 1 ? "piece" : "pieces"} ${((s) => (sample(a) === sample(b) ? `move${s}` : sample(b) ? `leave${s} Saleable inventory` : `return${s} to Saleable inventory`))(n === 1 ? "s" : "")}: ${at(a)} to ${at(b)}`);
		const add = (to, id, p, n) => n && ((to[id] = to[id] || {})[p] = (to[id][p] || 0) + n);
		keys.forEach((k) => {
			const [gone, come] = [1, -1].map((s) => Object.fromEntries(places.map((p) => [p, Math.max(0, s * (was(k, p) - will(k, p)))])));
			if (things[k].set) {
				pairs(gone, come).forEach(([a, b, n]) => tell(n, alone ? "" : things[k].name, a, b));
				[[gone, "taken apart"], [come, "assembled"]].forEach(([side, verb]) => ((n) => n && out.push(`${n} &times; ${esc(things[k].name)} ${verb}`))(sum(places, (p) => side[p])));
			}
			things[k].parts.forEach((q) => places.forEach((p) => (add(free, q.id, p, q.qty * gone[p]), add(need, q.id, p, q.qty * come[p]))));
		});
		Object.keys(need).forEach((id) => {
			const [gone, come] = [free[id] || {}, need[id]];
			Object.keys(come).forEach((p) => {
				const n = Math.min(gone[p] || 0, come[p]), part = Math.min(n, keys.includes(id) ? Math.max(0, will(id, p) - was(id, p)) : 0); // it lies there already; part = and stands alone now
				if (n) [gone[p], come[p]] = [gone[p] - n, come[p] - n];
				if (part) (stay[p] = stay[p] || []).push(`${part} &times; ${esc(things[id].name)}`);
			});
			pairs(gone, come).forEach(([a, b, n]) => tell(n, alone ? "" : things[id].name, a, b));
		});
		Object.keys(stay).forEach((p) => out.push(`Kept in ${at(p)} as parts: ${stay[p].join(" &middot; ")}`));
		return out.map((x) => `<div>${x}</div>`).join("");
	};
	// a sample of something without an MRP cannot return to sale: nobody could quote it
	const unpriced = (keys) => view.unpriced.find((id) => sum(keys, (k) => sum(things[k].parts.filter((q) => q.id === id), (q) => q.qty) * sum(places.filter((p) => !sample(p)), (p) => will(k, p) - was(k, p))) > 0);

	const draw = () => {
		count();
		const open = items.filter((i) => left(i)), lacks = sum(open, (i) => Math.max(left(i), 0)), over = open.find((i) => left(i) < 0);
		const keys = [...new Set([...here, ...rows].map((r) => r.key))].filter((k) => k && places.some((p) => was(k, p) !== will(k, p)));
		const short = here.find((r) => sum(places, (p) => number(r.at[p])) > most(r.key)), more = over && here.find((r) => things[r.key].parts.some((q) => q.id === over.id) && sum(places, (p) => number(r.at[p]) - was(r.key, p)) > 0);
		const used = rows.some((r) => r.key); // New is in use: then all sections stand there; a simple move needs only Now
		const no_mrp = !open.length && !short && unpriced(keys), stop = short || open.length || no_mrp;
		const changed = keys.length, total = sum(items, (i) => i.total);
		const said = short ? `${esc(things[short.key].name)}: maximum ${most(short.key)} in total` : !changed ? "No changes made" : over ? `${esc(things[more ? more.key : over.id].name)}: ${more ? Math.ceil(-left(over) / things[more.key].parts.find((q) => q.id === over.id).qty) : -left(over)} more than available` : lacks ? `${lacks} ${lacks === 1 ? "part" : "parts"} unassigned` : no_mrp ? `${esc(things[no_mrp].name)}: MRP missing in AMV Products` : `All parts assigned: ${total} of ${total}`;
		const focus = root.contains(document.activeElement) ? document.activeElement : null, caret = focus && focus.type === "text" ? focus.selectionStart : null, id = focus && focus.id;
		const middle = root.querySelector(".mv-mid"), stood = middle ? middle.scrollTop : 0;
		root.innerHTML = `${style}${look}<div class="mv-box as${four() ? " mv-four" : ""}" role="dialog" aria-modal="true" aria-label="Move: ${esc(name)}">
			<div class="mv-top"><div><b>Move &middot; ${esc(name)}</b><small>${esc(under)}</small></div><button data-close aria-label="Close">&times;</button></div>
			<div class="mv-mid">
			<section class="mv-2"><h3>Current${every.length > places.length ? `<button class="as-b" data-samples id="mv-samples">+ Samples</button>` : ""}</h3><table class="mv-sum"><thead>${two("Current", "Change to", `<th rowspan="2">Total</th>`)}</thead><tbody>${view.now.map(now_row).join("")}</tbody></table></section>
			${open.length || used ? `<section class="mv-1"><h3>Items in this move</h3><table><thead><tr><th></th><th class="l">Code</th><th>Available</th><th class="mv-w">Unassigned</th><th class="mv-x"></th></tr></thead><tbody>${items.map((i) => `<tr><td>${title(things[i.id])}</td><td class="l as-m">${esc(things[i.id].parts[0].code)}</td><td><b>${i.total}</b></td><td class="${left(i) ? "mv-open" : "mv-good"}">${left(i) > 0 ? left(i) : left(i) ? `${-left(i)} over` : "0"}</td><td></td></tr>`).join("")}</tbody></table></section>` : ""}
			${used || fresh().length ? `<section class="mv-3"><h3>New</h3><table><thead>${heads("Product or part")}</thead><tbody>${rows.map(new_row).join("")}</tbody></table>${rows.every((r) => r.key) && fresh().length ? `<button class="mv-add" data-add id="mv-add"><span class="as-m">+</span> Add row</button>` : ""}</section>` : ""}
			${four() ? (changed && !stop ? `<section class="mv-4"><h3>Summary</h3>${story(keys)}</section>` : "") : used ? `<section class="mv-4"><h3>Summary</h3><table class="mv-sum"><thead>${two("Current", "New")}</thead><tbody>${keys.map((k) => `<tr><td>${title(things[k])}</td>${places.map((p) => `<td class="as-m">${show(was(k, p))}</td><td class="${was(k, p) === will(k, p) ? "as-m" : "mv-chg"}">${was(k, p) === will(k, p) ? show(will(k, p)) : will(k, p)}</td>`).join("")}</tr>`).join("")}</tbody></table></section>` : ""}
			</div>
			<div class="mv-foot"><span role="status" class="${stop ? "mv-open" : changed ? "mv-good" : "as-m"}">${said}</span><button class="as-b" data-close>Cancel</button><button class="as-b main" data-save id="mv-save"${stop || !changed || saving ? " disabled" : ""}>Move</button></div>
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
		save(side(was), side(will), more).then(close, () => {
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
		if ("samples" in b.dataset) places = every;
		else if ("add" in b.dataset) rows.push({ key: "", at: {} });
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
		.mv .mv-open { color: #8a5300; color: color-mix(in srgb, #b06a10 70%, var(--ink)); font-weight: 600; }
		.mv th.mv-w { white-space: nowrap; }
		.mv .mv-good { color: #37744f; color: color-mix(in srgb, #3c8a5c 75%, var(--ink)); }
		.mv .mv-sum th[colspan] { text-align: center; padding-bottom: 2px; }
		.mv .mv-sum th, .mv .mv-sum td { padding-right: 8px; }
		.mv .mv-sum tr:last-child > th:first-child { text-align: right; padding-left: 12px; }
		.mv .mv-sum th[colspan], .mv .mv-sum tr + tr > th:nth-child(odd), .mv .mv-sum td:nth-child(even) { border-left: 1px solid var(--line); }
		.mv .mv-chg { font-weight: 600; background: color-mix(in srgb, #5d9a75 18%, transparent); }
		.mv h3 .as-b { margin-left: auto; font-weight: 500; }
		.mv .mv-g th { color: var(--ink); font-weight: 500; font-size: 12.5px; text-align: center; padding-bottom: 3px; }
		.mv .mv-4 div { padding: 2px 0; }
		@media (min-width: 640.1px) {
			.mv .mv-four .mv-sum th:not(:first-child), .mv .mv-four .mv-sum td:not(:first-child) { padding-left: 2px; padding-right: 5px; }
			.mv .mv-four .mv-sum .mv-g th[colspan] { width: calc(var(--n) * 58px); }
			.mv .mv-four .mv-sum .mv-g th:last-child:not([colspan]) { width: 42px; }
			.mv .mv-four .mv-sum thead th:first-child { border-left: 0; }
			.mv .mv-four .mv-sum th { font-size: 11.5px; white-space: nowrap; }
			.mv .mv-four .mv-sum .mv-g th { font-size: 12.5px; }
			.mv .mv-four .mv-sum input[type=text] { width: 48px; padding: 5px 8px; }
			.mv .mv-four .mv-3 :is(th, td):not(:first-child):not(.mv-x):not([colspan]) { width: 57px; padding-left: 3px; padding-right: 3px; }
			.mv .mv-four .mv-3 :is(th, td):nth-last-child(2) { width: 34px; }
			.mv .mv-four .mv-3 input[type=text] { width: 56px; }
		}
		.mv .mv-four input[type=text] { box-sizing: border-box; }
		.mv .mv-four .mv-p td { vertical-align: baseline; padding-bottom: 5px; }
		.mv .mv-four .mv-p td > div { display: block; }
		.mv .mv-four .mv-p td > div > span:nth-child(2) { margin-left: 4px; }
		.mv .mv-four .mv-p td > div > span:last-child { display: block; font-size: 11.5px; }
		@media (max-width: 640px) {
			.mv .mv-four :is(.mv-2, .mv-3) :is(table, tbody) { display: block; }
			.mv .mv-four :is(.mv-2, .mv-3) :is(thead, .mv-p td:not(:first-child)) { display: none; }
			.mv .mv-four :is(.mv-2, .mv-3) tr { display: grid; align-items: center; }
			.mv .mv-four :is(.mv-2, .mv-3) .mv-r td:not(:first-child) { width: auto; border: 0; padding: 4px 0; }
			.mv .mv-four .mv-2 .mv-r { grid-template-columns: 1fr 60px; }
			.mv .mv-four .mv-2 .mv-r > :is(:first-child, :last-child) { grid-column: 1 / -1; }
			.mv .mv-four .mv-2 .mv-r > td[data-h] { text-align: left; }
			.mv .mv-four .mv-2 .mv-r > td[data-h]::before { content: attr(data-h); display: inline-block; width: 128px; color: var(--soft); }
			.mv .mv-four .mv-2 .mv-r > td:last-child { text-align: left; }
			.mv .mv-four .mv-2 .mv-r > td:last-child::before { content: "Total"; display: inline-block; width: 128px; color: var(--soft); }
			.mv .mv-four .mv-3 .mv-r { grid-template-columns: repeat(4, 1fr) 20px; gap: 0 8px; }
			.mv .mv-four .mv-3 .mv-r > td:first-child { grid-column: 1 / 5; }
			.mv .mv-four .mv-3 .mv-r > td.mv-x { grid-area: 1 / 5; }
			.mv .mv-four .mv-3 .mv-r > td[data-h] { grid-row: 2; text-align: left; }
			.mv .mv-four .mv-3 .mv-r > td[data-h]::before { content: attr(data-h); display: block; font-size: 11px; color: var(--soft); white-space: nowrap; overflow: hidden; }
			.mv .mv-four .mv-3 .mv-r > td:not([data-h]):not(:first-child):not(.mv-x) { display: none; }
			.mv .mv-four .mv-r input[type=text] { width: 100%; }
			.mv .mv-four .mv-p td > div > span:not(:last-child) { display: inline; }
		}
		@media (max-width: 640px) {
			.mv { padding: 0; }
			.mv .mv-box { border-radius: 0; height: 100%; }
			.mv section, .mv .mv-top, .mv .mv-foot { padding-left: 12px; padding-right: 12px; }
			.mv th:not(:first-child), .mv td:not(:first-child) { width: 58px; padding-left: 6px; }
			.mv .mv-1 .l { width: 104px; white-space: normal; overflow-wrap: anywhere; }
			.mv .mv-p td > div { display: block; }
			.mv .mv-p td > div > span { display: block; }
			.mv input[type=text] { width: 44px; }
			.mv .mv-sum th:not(:first-child), .mv .mv-sum td:not(:first-child) { width: 46px; padding-left: 4px; padding-right: 4px; }
			.mv .mv-sum input[type=text] { width: 38px; padding: 5px 6px; }
		}
	</style>`;
	document.body.appendChild(root);
	window.addEventListener("popstate", close);
	draw();
	root.querySelector(".mv-2 input").focus({ preventScroll: true });
};
