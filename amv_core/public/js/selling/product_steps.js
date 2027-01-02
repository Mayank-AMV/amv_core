// 0.6.0: the steps to add a product on the quotation page (quotation_page.js): brand > division > product type > range > product > its size, colour,
// parts, sections and accessories, or straight by name or code. Shows only what fits (amv_selling/choose.py); the server checks every choice.
// the first ; is needed: Frappe joins the scripts of all apps, and the one before may end without it
;(() => {
	frappe.provide("amv_core.selling");
	const API = "amv_core.amv_selling.choose.";
	const esc = (v) => frappe.utils.escape_html(String(v ?? ""));
	const money = (v) => (v ? `₹${Number(v).toLocaleString("en-IN", { maximumFractionDigits: 2 })}` : __("price to be confirmed"));
	const ask = (method, args) => frappe.call({ method: API + method, args }).then((r) => r.message);
	const field = (label, input) => `<div class="form-group"><label class="control-label">${label}</label>${input}</div>`;
	const kind_of = (r) => (r.modular ? __("Choose its sections") : r.variant || r.name);
	const press = (el, act) => {
		el.addEventListener("click", act);
		el.addEventListener("keydown", (e) => e.key === "Enter" && (e.preventDefault(), e.stopPropagation(), act()));
	};

	const LEVELS = ["brand", "division", "category", "range", "product"];

	class ProductSteps {
		// add(rows) puts the rows on the quotation; it fails when that is not possible, and the choice then stays
		constructor(root, add) {
			this.root = root;
			this.hand_over = add;
			this.at = {}; // what is chosen: {brand, division, category, range, product}
			this.root.innerHTML = `
				<style>
					.amv-cp .form-group { margin-bottom: 12px; }
					.amv-cp label { display: block; }
					.amv-cp .found > div { padding: 7px 10px; cursor: pointer; border-radius: 6px; }
					.amv-cp .found > div:hover, .amv-cp .found > div:focus { background: var(--fg-hover-color, #f3f3f3); }
					.amv-cp .sec { border: 1px solid var(--border-color, #e2e6e9); border-radius: 8px; padding: 10px 12px 0; margin-bottom: 10px; }
					.amv-cp .head { display: flex; gap: 8px; align-items: center; margin-bottom: 8px; }
					.amv-cp .head b { margin-right: auto; }
					.amv-cp .steps { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 0 12px; }
					.amv-cp .qty { width: 90px; }
					.amv-cp .sum { border-top: 1px solid var(--border-color, #e2e6e9); padding: 10px 0 12px; }
				</style>
				<div class="amv-cp">
					<div class="form-group"><label class="control-label">${__("Search")}</label>
						<input class="form-control search" autocomplete="off" placeholder="${__("Name or code, or choose below step by step")}">
						<div class="found"></div></div>
					<div class="steps levels"></div>
					<div class="steps entries"></div>
					<div class="chosen"></div>
					<button class="btn btn-sm btn-primary put" style="margin-bottom:12px">${__("Add to quotation")}</button>
				</div>`;
			for (const part of ["search", "found", "levels", "entries", "chosen", "put"]) this[part] = this.root.querySelector("." + part);
			this.search.addEventListener("input", () => {
				clearTimeout(this.wait);
				this.wait = setTimeout(() => this.find(), 300);
			});
			this.put.addEventListener("click", () => this.add());
			this.go({});
		}

		ready(yes) {
			this.put.disabled = !yes;
		}

		// ---------- by name or code ----------

		async find() {
			const text = this.search.value.trim();
			const rows = text ? await ask("find", { text }) : [];
			if (text !== this.search.value.trim()) return; // an older answer came late
			const small = (r) => [r.part && __("takes {0}", [r.part]), r.modular && __("choose its sections"), r.category, r.code].filter(Boolean).join(" · ");
			this.found.innerHTML = rows.length
				? rows.map((r, n) => `<div role="button" tabindex="0" data-n="${n}">${esc(r.name)} <span class="text-muted">${esc(small(r))}</span></div>`).join("")
				: text ? `<div class="text-muted">${__("Nothing found")}</div>` : "";
			this.found.querySelectorAll("[data-n]").forEach((el) => press(el, () => this.take(rows[el.dataset.n])));
		}

		// a found product fills every field it belongs to
		take(row) {
			this.found.innerHTML = "";
			this.search.value = "";
			return this.go(Object.fromEntries(LEVELS.map((k) => [k, row[k]])), "product", row);
		}

		// ---------- step by step ----------

		async go(at, last, row) {
			const turn = (this.turn = (this.turn || 0) + 1);
			this.clear();
			const data = await ask("lists", { ...at, last: last || "" });
			if (turn !== this.turn) return; // another choice was made meanwhile
			Object.assign(this, { at: data.at, lists: data.lists, groups: data.groups, rows: data.rows });
			this.draw_levels();
			const rows = this.rows;
			const start = (row && rows.find((r) => r.id === row.id)) || (rows.length === 1 && rows[0]);
			this.variant = start ? kind_of(start) : "";
			this.draw_entries();
			if (start) await this.open(start);
		}

		clear() {
			this.opened = (this.opened || 0) + 1;
			this.entry = this.data = this.name = null;
			this.sections = []; // one per section: {qty, main, picks: {"0": id, "0.1": id}}; a product that is not modular has one
			this.chosen.innerHTML = "";
			this.ready(false);
		}

		draw_levels() {
			const title = { brand: __("Brand"), division: __("Division"), category: __("Product type"), range: __("Range"), product: __("Product") };
			const option = (k, v) => `<option value="${esc(v)}" ${v === this.at[k] ? "selected" : ""}>${esc(v)}</option>`;
			const list = (k) => {
				const names = [...new Set(this.lists[k].map((v) => this.groups[v] || ""))].sort();
				if (k !== "product" || names.length < 2) return this.lists[k].map((v) => option(k, v)).join("");
				return names.map((g) => `<optgroup label="${esc(g)}">${this.lists[k].filter((v) => (this.groups[v] || "") === g).map((v) => option(k, v)).join("")}</optgroup>`).join("");
			};
			const open = this.at.product && !this.rows.length ? `<div class="text-muted small">${__("This name is in more than one list, choose the empty field above too")}</div>` : "";
			this.levels.innerHTML = LEVELS.filter((k) => k !== "range" || this.lists.range.length).map((k) => field(title[k], `<select class="form-control" data-level="${k}" aria-label="${title[k]}">
				<option value="">${k === "range" ? __("Any") : __("Choose")}</option>${list(k)}</select>${k === "product" ? open : ""}`)).join("");
			this.levels.querySelectorAll("[data-level]").forEach((el) => el.addEventListener("change", () => {
				const k = el.dataset.level;
				const at = { ...this.at, [k]: el.value };
				if (!el.value) LEVELS.slice(LEVELS.indexOf(k)).forEach((x) => (at[x] = "")); // emptied: what follows goes too
				this.go(at, el.value ? k : "");
			}));
		}

		// the sizes and colours of the product
		draw_entries() {
			const kinds = [...new Set(this.rows.map(kind_of))];
			const same = this.rows.filter((r) => kind_of(r) === this.variant);
			const lone = (r) => r.modular || !r.colour;
			let html = "";
			if (this.rows.length && !(this.rows.length === 1 && this.rows[0].modular)) {
				html = field(__("Size or type"), `<select class="form-control" data-kind-of="1" aria-label="${__("Size or type")}"><option value="">${__("Choose")}</option>
					${kinds.map((k) => `<option value="${esc(k)}" ${k === this.variant ? "selected" : ""}>${esc(k)}</option>`).join("")}</select>`);
				if (same.length > 1 || (same.length && !lone(same[0])))
					html += field(__("Colour"), `<select class="form-control" data-entry="1" aria-label="${__("Colour")}"><option value="">${__("Choose")}</option>
						${same.map((r) => `<option value="${esc(r.id)}" ${r === this.entry ? "selected" : ""}>${esc(r.colour || r.name)}</option>`).join("")}</select>`);
			}
			this.entries.innerHTML = html;
			const on = (what, act) => this.entries.querySelector(what)?.addEventListener("change", (e) => act(e.target.value));
			on("[data-kind-of]", (value) => {
				const colour = this.entry?.colour;
				this.variant = value;
				const fit = this.rows.filter((r) => kind_of(r) === value);
				this.clear();
				const next = fit.length === 1 ? fit[0] : fit.find((r) => colour && r.colour === colour); // the colour stays when the size changes
				this.draw_entries();
				if (next) this.open(next);
			});
			on("[data-entry]", (id) => {
				this.clear();
				const next = this.rows.find((r) => r.id === id);
				if (next) this.open(next);
			});
		}

		async open(row) {
			this.clear();
			const turn = this.opened;
			this.entry = row;
			this.draw_entries();
			const data = await ask("options", { name: row.id, modular: row.modular });
			if (turn !== this.opened) return;
			this.data = data;
			if (!data.start.length) {
				this.chosen.innerHTML = `<div class="text-muted">${__("Its parts are not approved yet, see AMV Products.")}</div>`;
				return;
			}
			this.qty = 1;
			this.side = "";
			this.sections = [this.section(data.modular ? "" : data.start[0])];
			this.draw();
		}
		section(main) {
			return { qty: 1, main, picks: {}, mixed: {} }; // mixed: where "Same colour" is not ticked
		}

		// the choices below one product, also those of a chosen part (a lift-up base asks for its gas lift)
		steps_of(section) {
			const out = [];
			// an option may bring a part of its own with it: a 198 high door on a 258 high body the 60 high door above it
			const walk = (id, path, brings = []) =>
				[...brings, ...(this.data.recs[id]?.steps || [])].forEach((step, n) => {
					const key = path ? `${path}.${n}` : String(n);
					if (step.required && step.options.length === 1) section.picks[key] = step.options[0].id;
					else if (step.same && !(section.mixed[key] && section.picks[key])) section.picks[key] = step.same;
					out.push({ ...step, key, pick: section.picks[key] });
					if (section.picks[key]) walk(section.picks[key], key, step.options.find((o) => o.id === section.picks[key])?.brings);
				});
			if (section.main) walk(section.main, "");
			return out;
		}

		ids_of(section) {
			return [section.main, ...this.steps_of(section).map((s) => s.pick)].filter(Boolean);
		}

		price_of(section) {
			return this.ids_of(section).reduce((sum, id) => sum + (this.data.recs[id]?.price || 0), 0);
		}

		complete() {
			return this.sections.length && this.sections.every((s) => s.main && this.steps_of(s).every((x) => !x.required || x.pick));
		}

		choice_html(step, n) {
			const price = (id) => (this.data.recs[id]?.price ? ` · ${money(this.data.recs[id].price)}` : ` · ${__("price to be confirmed")}`);
			const missing = step.missing ? `<div class="text-muted small">${__("{0} more fit, but are not approved yet", [step.missing])}</div>` : "";
			if (!step.required && step.options.length === 1) {
				const o = step.options[0];
				return `<div class="form-group"><label class="control-label">${__("Optional")}</label>
					<label><input type="checkbox" data-sec="${n}" data-key="${step.key}" value="${esc(o.id)}" ${step.pick ? "checked" : ""}>
					${esc(step.label)}${price(o.id)}</label>${missing}</div>`;
			}
			// what comes with the option before it: its colour, unless the tick is taken away
			const ticked = step.same && !this.sections[n].mixed[step.key];
			const tick = step.same && step.options.length > 1 ? `<label><input type="checkbox" data-sec="${n}" data-same="${step.key}" ${ticked ? "checked" : ""}> ${__("Same colour")}</label>` : "";
			if (ticked) {
				const o = step.options.find((x) => x.id === step.pick);
				return `<div class="form-group"><label class="control-label">${esc(step.label)}</label><div>${esc(o.text)}${price(o.id)}</div>${tick}</div>`;
			}
			return `<div class="form-group"><label class="control-label ${step.required ? "reqd" : ""}">${esc(step.label)}${step.required ? "" : ` (${__("optional")})`}</label>
				<select class="form-control" data-sec="${n}" data-key="${step.key}"><option value="">${step.required ? __("Choose") : __("None")}</option>
				${step.options.map((o) => `<option value="${esc(o.id)}" ${o.id === step.pick ? "selected" : ""}>${esc(o.text)}${price(o.id)}</option>`).join("")}</select>${tick}${missing}</div>`;
		}

		section_html(section, n) {
			const steps = this.steps_of(section).map((s) => this.choice_html(s, n)).join("");
			if (!this.data.modular) return `<div class="steps">${steps}</div>`;
			const recs = this.data.recs;
			// the sections of the range, its single pieces, and last the other parts, as spare parts
			const start = new Set(this.data.start);
			const kinds = (group) => [...new Map(Object.keys(recs).filter((id) => recs[id].group === group && (group !== "section" || start.has(id)))
				.map((id) => [recs[id].variant, recs[id].label])).entries()].sort((a, b) => a[1].localeCompare(b[1], undefined, { numeric: true }));
			const kind = section.kind ?? recs[section.main]?.variant ?? "";
			const list = (group) => kinds(group).map(([v, text]) => `<option value="${esc(v)}" ${v === kind ? "selected" : ""}>${esc(text)}</option>`).join("");
			// the sections of this product first, then those of the other products of its modular range
			const products = [this.data.name, ...new Set([...start].map((id) => recs[id].product).filter((p) => p !== this.data.name).sort())];
			const of = (p) => new Set([...start].filter((id) => recs[id].product === p).map((id) => recs[id].variant));
			const sections = products.length < 2 ? list("section") : products.map((p, n) => {
				const own = of(p), found = kinds("section").filter(([v]) => own.has(v));
				return found.length ? `<optgroup label="${esc(n ? __("Joins: {0}", [p]) : p)}">${found.map(([v, text]) => `<option value="${esc(v)}" ${v === kind ? "selected" : ""}>${esc(text)}</option>`).join("")}</optgroup>` : "";
			}).join("");
			const more = (title, group) => (kinds(group).length ? `<optgroup label="${title}">${list(group)}</optgroup>` : "");
			const same = kind ? Object.keys(recs).filter((id) => recs[id].variant === kind) : [];
			return `<div class="sec"><div class="head"><b>${__("Section {0}", [n + 1])}</b>
					<span>${section.main ? money(this.price_of(section)) : ""}</span>
					<input type="number" min="1" class="form-control qty" data-sec="${n}" data-qty="1" value="${section.qty}" title="${__("How many")}">
					${this.sections.length > 1 ? `<button class="btn btn-xs btn-default" data-remove="${n}">${__("Remove")}</button>` : ""}</div>
				<div class="steps">
					<div class="form-group"><label class="control-label reqd">${__("Section")}</label>
						<select class="form-control" data-sec="${n}" data-kind="1"><option value="">${__("Choose")}</option>${sections}
						${more(__("Single pieces"), "single")}${more(__("Spare parts"), "spare")}</select>
						${recs[section.main]?.joins ? `<div class="text-muted small">${esc(recs[section.main].joins)}</div>` : ""}</div>
					${kind ? `<div class="form-group"><label class="control-label reqd">${__("Colour")}</label>
						<select class="form-control" data-sec="${n}" data-main="1"><option value="">${__("Choose")}</option>
						${same.map((id) => `<option value="${esc(id)}" ${id === section.main ? "selected" : ""}>${esc(recs[id].colour || recs[id].name)} · ${money(recs[id].price)}</option>`).join("")}</select></div>` : ""}
					${steps}</div></div>`;
		}

		draw() {
			const total = this.sections.reduce((sum, s) => sum + this.price_of(s) * s.qty, 0);
			this.chosen.innerHTML = `
				${this.sections.map((s, n) => this.section_html(s, n)).join("")}
				${this.data.modular ? `<button class="btn btn-sm btn-default more" style="margin-bottom:12px">${__("Add section")}</button>` : ""}
				<div class="form-group side" hidden><label class="control-label reqd"></label>
					<select class="form-control"><option value="">${__("Choose")}</option>${[["left", __("on the left")], ["right", __("on the right")]]
						.map(([v, t]) => `<option value="${v}" ${v === this.side ? "selected" : ""}>${t}</option>`).join("")}</select></div>
				<div class="form-group"><label class="control-label">${__("Quantity")}</label>
					<input type="number" min="1" class="form-control qty all" value="${this.qty}"></div>
				<div class="sum"><label class="control-label">${__("Name on the quotation")}</label>
					<textarea class="form-control name" rows="2" ${this.complete() ? "" : "disabled"}></textarea>
					<div class="text-muted small hint"></div>
					<div style="margin-top:8px">${__("Before GST")} <b>${total ? money(total) : "₹0"}</b>${this.qty > 1 ? ` x ${this.qty} = <b>${money(total * this.qty)}</b>` : ""}</div></div>`;
			this.listen();
			this.preview();
		}

		listen() {
			const on = (what, event, act) => this.chosen.querySelectorAll(what).forEach((el) => el.addEventListener(event, () => act(el, this.sections[el.dataset.sec])));
			const again = (act) => (el, section) => {
				act(el, section);
				this.name = null;
				this.draw();
			};
			on("[data-key]", "change", again((el, s) => {
				// a new choice takes away what hung on the old one
				for (const key of Object.keys(s.picks)) if (key.startsWith(el.dataset.key + ".")) delete s.picks[key];
				const value = el.type === "checkbox" ? (el.checked ? el.value : "") : el.value;
				if (value) s.picks[el.dataset.key] = value;
				else delete s.picks[el.dataset.key];
			}));
			on("[data-same]", "change", again((el, s) => {
				s.mixed[el.dataset.same] = !el.checked;
				if (el.checked) delete s.picks[el.dataset.same];
			}));
			on("[data-kind]", "change", again((el, s) => {
				const same = Object.keys(this.data.recs).filter((id) => this.data.recs[id].variant === el.value);
				Object.assign(s, { kind: el.value, main: same.length === 1 ? same[0] : "", picks: {}, mixed: {} });
			}));
			on("[data-main]", "change", again((el, s) => Object.assign(s, { main: el.value, picks: {}, mixed: {} })));
			on("[data-qty]", "change", again((el, s) => (s.qty = Math.max(1, parseInt(el.value) || 1))));
			on("[data-remove]", "click", again((el) => this.sections.splice(el.dataset.remove, 1)));
			on(".more", "click", again(() => this.sections.push(this.section(""))));
			on(".all", "change", again((el) => (this.qty = Math.max(1, parseInt(el.value) || 1))));
			on(".name", "input", (el) => (this.name = el.value));
			on(".side select", "change", again((el) => (this.side = el.value)));
		}

		args(name) {
			return {
				sections: this.sections.map((s) => ({ ids: this.ids_of(s), qty: s.qty })),
				qty: this.qty,
				modular: this.data.modular,
				name: name || "",
				side: this.side,
			};
		}

		async preview() {
			this.ready(false);
			if (!this.complete()) return;
			const asked = JSON.stringify(this.args());
			const result = await ask("build", this.args());
			if (!this.data || !this.complete() || asked !== JSON.stringify(this.args())) return; // the choice changed meanwhile
			// a chaise or the long side of an L stands left or right: asked before it can be added
			const side = this.chosen.querySelector(".side");
			side.hidden = !result.side;
			side.querySelector("label").textContent = __("{0}, seen from the front", [(result.side || "").replace(/^./, (c) => c.toUpperCase())]);
			this.chosen.querySelector(".name").value = result.name;
			this.chosen.querySelector(".hint").textContent = [...result.info, result.sure ? "" : __("Please check the name")].filter(Boolean).join(" · ");
			this.ready(!result.side || !!this.side);
		}

		async add() {
			if (this.busy) return;
			this.busy = true;
			this.ready(false);
			try {
				const result = await ask("build", this.args(this.name));
				await this.hand_over(result.rows);
				frappe.show_alert({ message: __("{0} added", [esc(result.name)]), indicator: "green" });
			} catch (e) {
				this.ready(true); // refused: the message is on the screen, the choice stays
				return;
			} finally {
				this.busy = false;
			}
			await this.go({ brand: this.at.brand, division: this.at.division }, "division");
		}
	}
	amv_core.selling.ProductSteps = ProductSteps;
})();
