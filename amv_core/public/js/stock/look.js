// The look and the small helpers shared by New arrivals, Inventory and the form of a stock change. Draws only; every rule is on the server (amv_stock).
window.amv_stock = window.amv_stock || {};
Object.assign(window.amv_stock, {
	esc: (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]),
	inr: (v) => Number(v || 0).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 }),
	day: (v) => String(v || "").split("-").reverse().join("-"),
	title: (x) => `${amv_stock.esc(x.name)}${x.colour ? `<span class="as-m"> &middot; ${amv_stock.esc(x.colour)}</span>` : ""}`,
	// a section under its range: "Dresser 1, 45W x 58D, 258H · Add-on · Magnolia doors"; over the first one of a product type stands that type
	section: (s, name) => amv_stock.title({ name, colour: [s.unit, s.colour].filter(Boolean).join(" \u00b7 ") }),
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
	// where and how many: "Warehouse 4 · Display 2", one line for each location
	spread(entries, count) {
		const { esc, use, location } = window.amv_stock;
		return [...new Set(entries.map(([p]) => location(p)))].map((n) => `${n ? `<span class="as-m">${esc(n)}</span> ` : ""}${entries.filter(([p]) => location(p) === n).map(([p, q]) => (count ? `${esc(use(p))} ${q}` : esc(use(p)))).join(" &middot; ")}`).join("<br>");
	},
	// one location: its name; several: a choice
	location_pick: (names, chosen) => (names.length > 1 ? `<select data-location aria-label="Location">${window.amv_stock.options(names, chosen, "All locations")}</select>` : names.length ? `<span class="as-where">${window.amv_stock.esc(names[0])}</span>` : ""),
	style: `<style>
		.as { font-size: 14px; line-height: 1.45; font-variant-numeric: tabular-nums; color: var(--text-color, #1c1c1c); padding: 15px; }
		.as h2 { font-size: 16px; font-weight: 600; margin: 34px 0 10px; display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }
		.as h2 select { margin-left: auto; font-weight: 400; }
		.as h2:first-child { margin-top: 0; }
		.as-m, .as small { color: var(--text-muted, #6f6f6f); font-weight: 400; }
		.as small { display: block; font-size: 12px; }
		.as-x { overflow-x: auto; }
		.as table { width: 100%; border-collapse: collapse; }
		.as th { font-size: 12px; font-weight: 400; color: var(--text-muted, #6f6f6f); text-align: right; vertical-align: bottom; padding: 0 0 8px 12px; }
		.as td { text-align: right; vertical-align: top; padding: 11px 0 11px 12px; border-top: 1px solid var(--border-color, #e7e5e1); white-space: nowrap; }
		.as th:first-child, .as td:first-child { text-align: left; padding-left: 0; white-space: normal; }
		.as th.l, .as td.l { text-align: left; }
		.as select, .as input[type=number] { border: 1px solid var(--border-color, #e7e5e1); border-radius: 6px; background: var(--control-bg, #fff); color: inherit; font: inherit; font-size: 13px; padding: 4px 8px; max-width: 100%; }
		.as input[type=number] { width: 58px; text-align: right; }
		.as button { font: inherit; color: inherit; cursor: pointer; background: none; border: 0; padding: 0; text-align: left; }
		.as .as-b { border: 1px solid var(--border-color, #e7e5e1); border-radius: 6px; padding: 4px 12px; font-size: 13px; background: var(--control-bg, #fff); text-align: center; }
		.as .as-b.main { background: var(--text-color, #1c1c1c); border-color: var(--text-color, #1c1c1c); color: var(--bg-color, #fff); }
		.as button:disabled { opacity: .35; cursor: default; }
		.as button:focus-visible, .as select:focus-visible, .as input:focus-visible { outline: 2px solid currentColor; outline-offset: 2px; }
		.as td.as-brand { white-space: normal; width: 17%; }
		.as td.as-name { white-space: normal; text-align: left; }
		.as .as-under { padding-left: 18px; }
		.as .as-o { display: block; width: 100%; padding-left: 18px; text-indent: -18px; }
		.as .as-o::before { content: "+"; display: inline-block; width: 18px; text-indent: 0; color: var(--text-muted, #6f6f6f); }
		.as .as-o[aria-expanded=true]::before { content: "\\2013"; }
		.as tr.as-d > td { border-top: 0; padding: 0 0 22px 18px; white-space: normal; text-align: left; }
		.as .as-d table { font-size: 13px; }
		.as .as-d td { padding-top: 8px; padding-bottom: 8px; }
		.as .as-act { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin: 4px 0 14px; }
		.as .as-note { color: #8a5300; font-size: 13px; margin: 0 0 10px; }
		.as small b { font-weight: 600; color: var(--text-color, #1c1c1c); }
		.as small select { font-size: 12px; padding: 1px 4px; }
		.as .as-type { font-weight: 600; margin-top: 4px; }
		.as .as-change { display: grid; grid-template-columns: max-content minmax(0, 1fr); gap: 8px 16px; align-items: center; margin: 4px 0 12px; font-size: 13px; }
		.as .as-change > span::first-letter { text-transform: uppercase; }
		.as .as-none { color: var(--text-muted, #6f6f6f); margin: 24px 0; }
		.as .as-where { font-weight: 600; margin-right: 6px; }
		.as .as-top { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 20px; align-items: center; }
		.as .as-pill { border: 1px solid var(--border-color, #e7e5e1); border-radius: 99px; padding: 5px 15px; color: var(--text-muted, #6f6f6f); }
		.as .as-pill[aria-pressed=true] { background: var(--text-color, #1c1c1c); border-color: var(--text-color, #1c1c1c); color: var(--bg-color, #fff); }
		.as tr.as-g td { border: 0; font-size: 12px; color: var(--text-muted, #6f6f6f); padding: 24px 0 6px; }
		.as tr.as-t td, .as tr.as-h td { font-weight: 600; }
		.as tr.as-i td { border-top: 0; padding-top: 0; }
		.as tr.as-i td:first-child { padding-left: 22px; }
		.as .as-av { font-weight: 600; }
		.as .as-foot { display: flex; flex-wrap: wrap; gap: 10px 36px; margin-top: 30px; border-top: 1px solid var(--text-color, #1c1c1c); padding-top: 14px; }
		.as .as-foot span { display: block; font-size: 12px; color: var(--text-muted, #6f6f6f); }
		.as .as-foot b { font-weight: 600; font-size: 16px; }
	</style>`,
});
