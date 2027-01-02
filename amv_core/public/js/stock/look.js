// The look and the small helpers shared by New arrivals, Inventory and the form of a stock change. Draws only; every rule is on the server (amv_stock).
window.amv_stock = window.amv_stock || {};
Object.assign(window.amv_stock, {
	esc: (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]),
	// every amount is written with its rupee sign, everywhere
	inr: (v) => `${v < 0 ? "-" : ""}\u20b9${Math.abs(Number(v || 0)).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`,
	// the full name; what else it is, small in brackets (Main, Add-on, Part, Accessory); its colour
	title: (x) => `${amv_stock.esc(x.name)}${x.tag ? ` <span class="as-tag">(${amv_stock.esc(x.tag)})</span>` : ""}${x.colour ? `<span class="as-m"> &middot; ${amv_stock.esc(x.colour)}</span>` : ""}`,
	// a section by its full name: "Kreation X3 Dresser 1, 45W x 58D, 258H (Add-on) · Magnolia doors"; over the first one of a product type stands that type
	section: (s, name) => amv_stock.title({ name, tag: s.unit, colour: s.colour }),
	new_type: (list, n) => {
		if (!list.some((s) => s.section_type)) return "";
		const type = (s) => s.section_type || ((s.fits || []).length ? "Accessories" : "Parts");
		return !n || type(list[n - 1]) !== type(list[n]) ? amv_stock.esc(type(list[n])) : "";
	},
	// the brand, and under it the division with its category, then the range
	brand: (x) => `<td class="l as-brand">${amv_stock.esc(x.brand)}<small>${amv_stock.esc(x.division)}${x.category ? ` (${amv_stock.esc(x.category)})` : ""}</small>${x.brand_range ? `<small>${amv_stock.esc(x.brand_range)}</small>` : ""}</td>`,
	// what stands in a place, in one word; and what was done, for the message after saving
	kind_of: (x) => ((x.fits || []).length ? "Accessory" : x.part ? "Part" : x.range ? "Complete section" : "Complete product"),
	done_text: (rows, name) => (rows.length && rows.length < 7 ? rows.filter((r) => r.to).map((r) => `${r.to}: ${r.pieces} &times; ${amv_stock.esc(r.what)}`).join("<br>") : `${rows.length} lines`) + `<br><small>${amv_stock.esc(name)}</small>`,
	// the brand's codes of the pieces in the packages of one code: small lines under it, without a price
	piece_codes: (p) => (p.pieces || []).map((c, n) => `<small>Piece ${n + 1} of ${p.pieces.length} &middot; ${c.name ? `${amv_stock.esc(c.name)} &middot; ` : ""}${amv_stock.esc(c.code)}</small>`).join(""),
	// a code with the GST rate as it was paid on its bills
	coded: (code, p) => `<span class="as-m">${amv_stock.esc(code)}${p.cost && p.gst != null ? ` &middot; GST&nbsp;${+((p.gst / p.cost) * 100).toFixed(1)}&nbsp;%` : ""}</span>`,
	// the headings stay at the top while the list scrolls: below the title bar of ERPNext; a table wider than the window scrolls in its own frame, with the headings at its top
	freeze(root) {
		const bar = (root.closest(".page-container") || document.createElement("i")).querySelector(".page-head"), look = bar && getComputedStyle(bar);
		root.style.setProperty("--as-top", `${look && ["sticky", "fixed"].includes(look.position) ? bar.offsetHeight + (parseFloat(look.top) || 0) : 0}px`);
		root.querySelectorAll(".as-x:has(> .as-v)").forEach((f) => {
			f.classList.remove("as-free", "as-frame");
			f.classList.add(f.scrollWidth > f.clientWidth + 1 ? "as-frame" : "as-free");
		});
	},
	pieces: (n) => `${n} ${n === 1 ? "piece" : "pieces"}`,
	options: (list, chosen, first) =>
		(first ? `<option value="">${amv_stock.esc(first)}</option>` : "") +
		list.map((x) => `<option${x === chosen ? " selected" : ""}>${amv_stock.esc(x)}</option>`).join(""),
	// a place is "location · use", or its use alone while there is one location
	use: (p) => p.slice(p.lastIndexOf(" \u00b7 ") < 0 ? 0 : p.lastIndexOf(" \u00b7 ") + 3),
	location: (p) => p.slice(0, Math.max(p.lastIndexOf(" \u00b7 "), 0)),
	place_options(list, chosen, first) {
		const { esc, use, location } = window.amv_stock;
		const names = [...new Set(list.map(location))];
		const option = (p) => `<option value="${esc(p)}"${p === chosen ? " selected" : ""}>${esc(use(p))}</option>`;
		return (first ? `<option value="">${esc(first)}</option>` : "") + names.map((n) => {
			const inside = list.filter((p) => location(p) === n).map(option).join("");
			return n ? `<optgroup label="${esc(n)}">${inside}</optgroup>` : inside;
		}).join("");
	},
	// where and how many: "4 in Warehouse · 2 in Display" (never "Warehouse 4", which reads like the name of a place), one line for each location
	spread(entries, count) {
		const { esc, use, location } = window.amv_stock;
		return [...new Set(entries.map(([p]) => location(p)))].map((n) => `${n ? `<span class="as-m">${esc(n)}</span> ` : ""}${entries.filter(([p]) => location(p) === n).map(([p, q]) => (count ? `${q} in ${esc(use(p))}` : esc(use(p)))).join(" &middot; ")}`).join("<br>");
	},
	// one location: its name; several: a choice
	location_pick: (names, chosen) => (names.length > 1 ? `<select data-location aria-label="Location">${window.amv_stock.options(names, chosen, "All locations")}</select>` : names.length ? `<span class="as-where">${window.amv_stock.esc(names[0])}</span>` : ""),
	style: `<style>
		.as { --ink: var(--text-color, #1b1b1b); --bg: var(--bg-color, #fff); --soft: color-mix(in srgb, var(--ink) 62%, var(--bg)); --line: color-mix(in srgb, var(--ink) 10%, transparent); --tick: color-mix(in srgb, var(--ink) 28%, transparent); --tick-in: color-mix(in srgb, var(--ink) 13%, transparent); --tint: color-mix(in srgb, var(--ink) 3.5%, var(--bg));
			container: stock / inline-size; font-size: 13px; line-height: 1.45; font-variant-numeric: tabular-nums; color: var(--ink); padding: 8px 15px 24px; }
		.as h2 { font-size: 17px; font-weight: 600; letter-spacing: -.01em; margin: 32px 0 10px; display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }
		.as h2 select { margin-left: auto; font-weight: 400; letter-spacing: 0; }
		.as h2:first-child { margin-top: 0; }
		.as-m, .as small { color: var(--soft); font-weight: 400; }
		.as small { display: block; font-size: 11.5px; }
		.as .as-tag { color: var(--soft); font-weight: 400; font-size: 11.5px; white-space: nowrap; }
		.as .as-x { overflow-x: auto; }
		.as table { width: 100%; border-collapse: collapse; }
		.as th { font-size: 12px; font-weight: 400; color: var(--soft); text-align: right; vertical-align: bottom; padding: 0 0 8px 12px; }
		.as td { text-align: right; vertical-align: top; padding: 9px 0 9px 12px; border-top: 1px solid var(--line); white-space: nowrap; }
		.as th:first-child, .as td:first-child { text-align: left; padding-left: 0; white-space: normal; }
		.as th.l, .as td.l { text-align: left; }
		.as select, .as input[type=number], .as input[type=search] { border: 1px solid var(--line); border-radius: 9px; background-color: var(--control-bg, #fff); color: inherit; font: inherit; font-size: 12px; padding: 4px 9px; max-width: 100%; }
		.as select { appearance: none; padding-right: 26px; background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='10' height='6' fill='none' stroke='%23808080' stroke-width='1.6' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M1 1l4 4 4-4'/%3E%3C/svg%3E"); background-repeat: no-repeat; background-position: right 10px center; }
		.as input[type=number] { width: 56px; text-align: right; }
		.as button { font: inherit; color: inherit; cursor: pointer; background: none; border: 0; padding: 0; text-align: left; }
		.as .as-b { border: 1px solid var(--line); border-radius: 9px; padding: 5px 13px; font-size: 12px; font-weight: 500; background: var(--control-bg, #fff); text-align: center; }
		.as .as-b:hover { border-color: var(--soft); }
		.as .as-b.main { background: var(--ink); border-color: var(--ink); color: var(--bg); }
		.as button:disabled { opacity: .35; cursor: default; }
		.as button:focus-visible, .as select:focus-visible, .as input:focus-visible { outline: 2px solid currentColor; outline-offset: 2px; }
		.as td.as-brand { white-space: normal; width: 17%; }
		.as td.as-name { white-space: normal; text-align: left; }
		.as .as-under { padding-left: 22px; }
		.as .as-o { display: block; width: 100%; padding-left: 22px; text-indent: -22px; }
		.as .as-o::before { content: ""; display: inline-block; width: 6px; height: 6px; margin: 0 13px 2px 3px; border-right: 1.6px solid var(--soft); border-bottom: 1.6px solid var(--soft); transform: rotate(-45deg); transition: transform .15s; }
		.as .as-o[aria-expanded=true]::before { transform: rotate(45deg); }
		@media (prefers-reduced-motion: reduce) { .as .as-o::before { transition: none; } }
		.as tr.as-d > td { border-top: 0; padding: 0 0 22px 22px; white-space: normal; text-align: left; }
		.as .as-act { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin: 4px 0 14px; }
		.as .as-note { color: #8a5300; color: color-mix(in srgb, #b06a10 70%, var(--ink)); font-size: 12px; margin: 0 0 10px; }
		.as small b { font-weight: 600; color: var(--ink); }
		.as small select { font-size: 11.5px; padding: 1px 24px 1px 6px; }
		.as .as-type { font-weight: 600; margin-top: 4px; }
		.as .as-none { color: var(--soft); margin: 24px 0; }
		.as .as-where { font-weight: 600; margin-right: 8px; }
		.as .as-top { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 14px; align-items: center; }
		.as .as-picks { flex-wrap: nowrap; }
		.as .as-picks > * { flex: 0 1 auto; min-width: 0; text-overflow: ellipsis; }
		.as .as-picks > .as-where { flex: none; }
		.as .as-worth { font-size: 12.5px; color: var(--soft); margin: 0 0 10px 22px; }
		.as .as-worth b { color: var(--ink); font-weight: 600; }
		.as .as-top > select { height: 36px; border-radius: 10px; font-size: 12.5px; }
		.as .as-top > select { field-sizing: content; padding-left: 12px; }
		.as input[type=search] { display: block; width: 100%; height: 42px; border-radius: 11px; margin-bottom: 10px; font-size: 13.5px; padding-left: 36px; background: var(--control-bg, #fff) url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='15' height='15' fill='none' stroke='%23808080' stroke-width='1.6' stroke-linecap='round'%3E%3Ccircle cx='6.5' cy='6.5' r='5'/%3E%3Cpath d='M10.5 10.5L14 14'/%3E%3C/svg%3E") no-repeat 12px center; }
		/* the top of Inventory: the three big sums, and under them one line for each kind of stock */
		.as .as-own { border: 1px solid var(--line); border-radius: 14px; overflow: hidden; margin-bottom: 22px; }
		.as .as-sums, .as .as-split { display: grid; grid-template-columns: minmax(0, 1.3fr) minmax(0, .9fr) minmax(0, 1fr); }
		.as .as-sums { border-bottom: 1px solid var(--line); }
		.as .as-kinds { padding: 10px 0; }
		.as .as-split { font-weight: 500; }
		.as .as-split > div { padding: 5px 20px; text-align: right; white-space: nowrap; }
		.as .as-split > div:first-child { display: flex; justify-content: space-between; gap: 8px; }
		.as .as-split > div:last-child { font-weight: 600; }
		.as .as-split.as-in2 { font-size: 12px; font-weight: 400; color: var(--soft); }
		.as .as-split.as-in2 > div { padding-top: 2px; padding-bottom: 2px; }
		.as .as-split.as-in2 > div:first-child { padding-left: 34px; }
		.as .as-split.as-in2 > div:last-child { font-weight: 500; }
		.as .as-split.as-no { font-weight: 400; color: var(--soft); }
		/* short light lines: darker where a group of numbers begins, very light between the numbers of one group; never from top to bottom */
		.as :is(.as-sums, .as-split) > div, .as .as-v :is(.as-e, .as-kw, .as-kq, .as-kc, .as-kt) { position: relative; }
		.as .as-sums > div:nth-child(2)::before, .as .as-split > div + div::before, .as .as-v .as-e::before, .as .as-v td:is(.as-kw, .as-kq, .as-kc, .as-kt)::before { content: ""; position: absolute; left: 0; width: 1px; background: var(--tick); }
		.as .as-sums > div:nth-child(2)::before { top: calc(50% - 15px); height: 30px; }
		.as .as-split > div + div::before { top: calc(50% - 6px); height: 12px; }
		.as .as-split.as-in2 > div + div::before { background: var(--tick-in); }
		.as .as-v td:is(.as-kw, .as-kq, .as-kc, .as-kt)::before { top: 18px; height: 10px; background: var(--tick-in); }
		.as .as-v tr.as-c > td::before { top: 15px !important; }
		.as .as-v tr:is(.as-p, .as-in) > td::before { top: 13px !important; }
		.as .as-v td.as-e::before { margin-top: -2px; height: 14px; background: var(--tick); }
		.as .as-v th.as-e::before { bottom: 9px; height: 14px; }
		.as .as-v th.as-over.as-e::before { top: 10px; bottom: 0; height: auto; }
		.as .as-v .as-two > th.as-e::before { top: 0; bottom: 9px; height: auto; }
		.as .as-sums > div { padding: 15px 20px; font-size: 16px; font-weight: 600; letter-spacing: -.01em; }
		.as .as-sums span { display: block; font-size: 12px; font-weight: 400; letter-spacing: 0; color: var(--soft); margin-bottom: 3px; }
		.as .as-sums > div:last-child { background: var(--ink); color: var(--bg); font-size: 20px; line-height: 1.2; }
		.as .as-sums > div:last-child span { color: inherit; opacity: .75; line-height: 1.45; }
		.as .as-foot { display: flex; flex-wrap: wrap; gap: 10px 36px; margin-top: 30px; border-top: 1px solid var(--line); padding-top: 14px; }
		.as .as-foot span { display: block; font-size: 12px; color: var(--soft); }
		.as .as-foot b { font-weight: 600; font-size: 14px; }
		.as .as-head { margin: 26px 0 6px; }
		.as .as-head h2 { margin: 0 auto 0 0; }
		.as .as-head h2 .as-m { font-size: 12.5px; letter-spacing: 0; margin-left: 6px; }
		.as .as-pills { display: flex; background: var(--tint); border-radius: 10px; }
		.as .as-pill { border-radius: 10px; padding: 8px 16px; font-size: 12.5px; color: var(--soft); }
		.as .as-pill[aria-pressed=true] { background: var(--ink); color: var(--bg); font-weight: 500; }
		.as tr.as-g td { border: 0; font-size: 12px; color: var(--soft); padding: 24px 0 6px; }
		.as tr.as-t td, .as tr.as-h td { font-weight: 600; }
		.as tr.as-i td { border-top: 0; padding-top: 0; }
		.as tr.as-i td:first-child { padding-left: 22px; }
		.as .as-av { font-weight: 600; }
		.as .as-x + .as-x { margin-top: 34px; }
		.as small.as-lacks { color: #8a5300; color: color-mix(in srgb, #b06a10 70%, var(--ink)); }
		/* the list of Inventory: lines only between rows and round Qty; grey = the product that is open */
		.as .as-v { border-collapse: separate; border-spacing: 0; }
		.as .as-v > thead { position: sticky; top: var(--as-top, 0px); z-index: 2; }
		.as .as-v > thead > tr > th { background: var(--bg); padding: 8px 12px; white-space: nowrap; }
		.as .as-v > thead > tr:last-child > th, .as .as-v > thead > tr > th[rowspan] { border-bottom: 1px solid var(--line); }
		.as .as-v > thead > tr:first-child > th:first-child { width: 46%; }
		.as .as-v > thead > tr > th.l { min-width: 96px; }
		.as .as-v > thead > tr > th.as-over { text-align: center; padding-bottom: 0; color: var(--ink); font-weight: 500; }
		.as .as-v > thead > tr.as-two > th { padding-top: 4px; text-align: right; }
		.as .as-v > tbody > tr > td { vertical-align: baseline; padding: 13px 12px; }
		.as .as-v > tbody > tr:first-child > td { border-top: 0; }
		.as .as-v td.l { white-space: normal; max-width: 230px; }
		.as .as-v small { font-size: 12px; }
		.as .as-v > tbody > tr > td:first-child { padding-left: calc(6px + var(--d, 0) * 12px); font-size: 13.5px; font-weight: 500; }
		.as .as-v > tbody > tr > td:first-child:not(:has(> .as-o)) { padding-left: calc(28px + var(--d, 0) * 12px); }
		.as .as-v > tbody > tr:not(.as-c, .as-p, .as-w):hover > td { background: var(--tint); }
		.as .as-v > tbody > tr.as-c > td { padding-top: 10px; padding-bottom: 10px; }
		.as .as-v > tbody > tr.as-c0 > td:first-child { font-size: 16px; font-weight: 600; letter-spacing: -.01em; }
		.as .as-v > tbody > tr.as-c1 > td:first-child { font-size: 14px; font-weight: 600; }
		.as .as-v > tbody > tr.as-c2 > td:first-child { font-weight: 600; }
		.as .as-v > tbody > tr:is(.as-c3, .as-c4) > td:first-child { font-size: 13px; }
		.as .as-v > tbody > tr:is(.as-open, .as-p, .as-in) > td, .as .as-v > tbody > tr:is(.as-open, .as-p) > td:first-child:not([colspan]) { background: var(--tint); }
		.as .as-v > tbody > tr:is(.as-p, .as-in) > td { border-top-color: transparent; padding-top: 8px; padding-bottom: 8px; }
		.as .as-v > tbody > tr.as-open > td:first-child:not([colspan]) { background: linear-gradient(var(--ink), var(--ink)) left / 3px 100% no-repeat var(--tint); }
		.as .as-v { --bar: color-mix(in srgb, var(--ink) 22%, var(--bg)); }
		.as .as-v > tbody > tr.as-p > td:first-child:not([colspan]), .as .as-v > tbody > tr.as-in > td:first-child { background: linear-gradient(var(--bar), var(--bar)) left / 3px 100% no-repeat var(--tint); font-size: 13px; }
		.as .as-v > tbody > tr:is(.as-p, .as-w) > td:first-child { font-weight: 400; }
		.as .as-p td > div { display: grid; grid-template-columns: minmax(0, 1fr) max-content; gap: 10px; }
		.as .as-p td > div > :last-child { font-size: 12px; }
		.as .as-v .as-btn > .as-b { min-width: 70px; }
		.as .as-v .as-move { display: block; margin-left: auto; }
		.as .as-v .as-b + .as-move { margin-top: 6px; }
		.as .as-v .as-side { white-space: nowrap; }
		.as .as-v .as-side > .as-b + .as-move { display: inline-block; margin: 0 0 0 6px; }
		.as .as-worth.as-flush { margin-left: 0; }
		.as .as-v .as-bill { margin-top: 2px; }
		.as .as-w .as-x { margin-top: 10px; }
		.as .as-w > td > :is(.as-m, .as-b) { display: inline-block; position: sticky; left: 34px; }
		.as .as-free { overflow: visible; }
		.as .as-frame { overflow: auto; max-height: calc(100vh - var(--as-top, 0px) - 24px); }
		.as .as-frame > .as-v > thead { top: 0; }
		.as .as-frame > .as-v > thead > tr:first-child > th:first-child, .as .as-frame > .as-v > tbody > tr > td:first-child:not([colspan]) { position: sticky; left: 0; z-index: 1; background: var(--bg); border-right: 1px solid var(--line); }
		.as .as-frame > .as-v > tbody > tr.as-open > td:first-child:not([colspan]) { background: linear-gradient(var(--ink), var(--ink)) left / 3px 100% no-repeat var(--tint); }
		.as .as-frame > .as-v > tbody > tr.as-p > td:first-child:not([colspan]) { background: linear-gradient(var(--bar), var(--bar)) left / 3px 100% no-repeat var(--tint); }
		/* a narrower window: smaller, then the buttons under the total, then (a phone) no columns any more */
		@container stock (max-width: 1020px) {
			.as .as-v > thead > tr > th, .as .as-v > tbody > tr > td { padding-left: 7px; padding-right: 7px; }
			.as .as-v > thead > tr:first-child > th:first-child { width: 40%; min-width: 172px; }
			.as .as-v > tbody > tr > td:first-child { padding-left: calc(3px + var(--d, 0) * 8px); }
			.as .as-v > tbody > tr > td:first-child:not(:has(> .as-o)) { padding-left: calc(23px + var(--d, 0) * 8px); }
			.as .as-p td > div { display: block; }
			.as .as-p td > div > :last-child { display: block; font-size: 12px; }
			.as .as-v .as-tag { white-space: normal; }
		}
		@container stock (max-width: 900px) and (min-width: 640px) {
			.as .as-v > thead > tr > th, .as .as-v > tbody > tr > td { padding-left: 5px; padding-right: 5px; }
			.as .as-v > thead > tr > th { font-size: 11px; }
			.as .as-v small { font-size: 11px; }
			.as .as-v > tbody > tr:not(.as-w) > td:not(:first-child) { font-size: 12px; }
			.as .as-v > tbody > tr:not(.as-w) { position: relative; }
			.as .as-v > thead > tr > th.as-btn, .as .as-v > tbody > tr > td.as-btn { padding-left: 0; padding-right: 0; width: 0; }
			.as .as-v .as-btn > .as-b { position: absolute; right: 5px; top: 36px; margin: 0; min-width: 54px; padding: 4px 8px; font-size: 11.5px; }
			.as .as-v .as-btn > .as-b + .as-move { right: 66px; margin: 0; }
			.as .as-v > tbody > tr:has(> .as-btn > .as-b) > td { height: 44px; }
		}
		@container stock (max-width: 770px) and (min-width: 640px) {
			.as .as-v > thead > tr > th:not(:first-child), .as .as-v > tbody > tr:not(.as-w) > td:not(:first-child) { padding-left: 5px; padding-right: 4px; font-size: 11px; }
			.as .as-v > thead > tr > th:not(:first-child) { font-size: 10.5px; }
			.as .as-v > thead > tr:first-child > th:first-child { min-width: 150px; }
			.as .as-v > thead > tr > th.as-kavg, .as .as-v > tbody > tr:not(.as-w) > td.as-kavg { padding-right: 9px; }
			.as .as-v :is(.as-av, td:not(:first-child) small) { font-size: 11px; letter-spacing: -.01em; }
		}
		/* a phone: no columns. A group is one line (name, pieces, total); a product says each number with its word; its parts are lines again */
		@container stock (max-width: 639.9px) {
			.as .as-v, .as .as-v > tbody { display: block; }
			.as .as-v > thead { display: none; }
			.as .as-v > tbody > tr { display: flex; align-items: baseline; gap: 4px 8px; border-top: 1px solid var(--line); padding: 11px 0; }
			.as .as-v > tbody > tr:first-child { border-top: 0; }
			.as .as-v > tbody > tr > td { display: none; border: 0; padding: 0; min-width: 0; }
			.as .as-v tr:not(.as-item) > td::before { display: none !important; }
			.as .as-v tr.as-item > td[data-h]::before { position: static !important; width: auto !important; height: auto !important; margin: 0 !important; background: none !important; }
			.as .as-v > tbody > tr:is(.as-c, .as-p, .as-item) > td { padding-top: 0; padding-bottom: 0; }
			.as .as-v > tbody > tr > td.as-kq { display: block; min-width: 24px; }
			.as .as-v > tbody > tr > td.as-kt { display: block; min-width: 84px; }
			.as .as-v > tbody > tr:not(.as-item, .as-p) > td.as-kq::after { content: " pcs"; color: var(--soft); font-size: 11.5px; }
			.as .as-v > tbody > tr > td:first-child, .as .as-v > tbody > tr.as-w > td:first-child { display: block; flex: 1; }
			.as .as-v > tbody > tr:not(.as-item) > td:first-child { padding: 0 0 0 calc(var(--d, 0) * 6px); }
			.as .as-v > tbody > tr:not(.as-item):has(> td.as-btn > .as-b) { flex-wrap: wrap; }
			.as .as-v > tbody > tr:not(.as-item):has(> td.as-btn > .as-b) > td:first-child { flex-basis: 40%; }
			.as .as-v > tbody > tr:not(.as-item) > td.as-btn:has(> .as-b) { display: block; flex-basis: 100%; }
			.as .as-v > tbody > tr.as-item { display: grid; grid-template-columns: 1fr 1fr auto; gap: 10px 12px; padding: 14px 0; }
			.as .as-v > tbody > tr.as-item > td { display: block; order: 2; text-align: left; }
			.as .as-v > tbody > tr.as-item > td:first-child { order: 0; grid-column: 1 / 3; padding: 0; font-size: 14px; }
			.as .as-v > tbody > tr.as-item > td.as-btn { order: 1; text-align: right; }
			.as .as-v > tbody > tr.as-item > td[data-h]::before { content: attr(data-h); display: block; font-size: 11.5px; font-weight: 400; color: var(--soft); }
			.as .as-v > tbody > tr.as-item > td.as-kq { order: 3; grid-column: 3; text-align: right; }
			.as .as-v > tbody > tr.as-item > td.as-kavg { order: 4; grid-column: 1 / 3; }
			.as .as-v > tbody > tr.as-item > td.as-kt { order: 5; grid-column: 3; text-align: right; }
			.as .as-new > tbody > tr.as-item:not(.as-open) > td.as-kq { grid-column: 1 / 3; text-align: left; }
			.as .as-v .as-side > .as-b + .as-move { display: block; margin: 6px 0 0 auto; }
			.as .as-v > tbody > tr.as-item > td.as-kfor { grid-column: 1 / 3; }
			.as .as-v > tbody > tr.as-item:not(.as-open) > td.as-kc { display: none; }
			.as .as-v > tbody > tr.as-open > td.as-kc { order: 4; }
			.as .as-v > tbody > tr.as-open > td.as-kavg { order: 6; }
			.as .as-v > tbody > tr:is(.as-open, .as-p, .as-in) { background: var(--tint); box-shadow: inset 3px 0 0 var(--bar); padding-left: 12px; padding-right: 10px; border-top-color: transparent; }
			.as .as-v > tbody > tr.as-open { box-shadow: inset 3px 0 0 var(--ink); }
			.as .as-v > tbody > tr:is(.as-open, .as-p, .as-in) > td, .as .as-v > tbody > tr:is(.as-open, .as-p, .as-in) > td:first-child:not([colspan]), .as .as-v > tbody > tr.as-in > td:first-child { background: none; }
			.as .as-v > tbody > tr:is(.as-p, .as-in) > td:first-child:not(:has(> .as-o)) { padding: 0; }
			.as .as-v .as-b { padding: 8px 14px; }
			.as .as-w > td > :is(.as-m, .as-b) { position: static; }
			.as .as-pills { width: 100%; }
			.as .as-pill { flex: 1; text-align: center; }
		}
		@container stock (max-width: 560px) {
			.as .as-sums { grid-template-columns: 1fr 1fr; }
			.as .as-sums > div { padding: 12px 14px; }
			.as .as-sums > div:last-child { grid-column: 1 / -1; }
			/* a phone: the name and its total; cost and GST stand in the three big sums */
			.as .as-split { grid-template-columns: 1fr auto; }
			.as .as-split > div { padding-left: 14px; padding-right: 14px; }
			.as .as-split.as-in2 > div:first-child { padding-left: 28px; }
			.as .as-split > div:nth-child(2), .as .as-split > div:first-child > span + span, .as .as-split > div::before { display: none; }
			.as .as-picks { overflow-x: auto; scrollbar-width: none; }
			.as .as-picks > * { flex: none; }
			.as .as-pill { padding: 8px 12px; }
		}
	</style>`,
});
