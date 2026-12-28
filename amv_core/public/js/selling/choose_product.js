// 0.6.0: "Choose product" on ERPNext's own Quotation. Shows only what fits (amv_selling/choose.py); the server checks every choice again.
// the first ; is needed: Frappe joins the scripts of all apps, and the one before may end without it
;(() => {
	const API = "amv_core.amv_selling.choose.";
	const esc = (v) => frappe.utils.escape_html(String(v ?? ""));
	const money = (v) => (v ? Number(v).toLocaleString("en-IN", { maximumFractionDigits: 2 }) : __("price to be confirmed"));
	const ask = (method, args) => frappe.call({ method: API + method, args }).then((r) => r.message);

	class ChooseProduct {
		constructor(frm) {
			this.frm = frm;
			this.sections = []; // one per section: {qty, main, picks: {"0": id, "0.1": id}}; a product that is not modular has one
			this.dialog = new frappe.ui.Dialog({
				title: __("Choose product"),
				size: "large",
				fields: [{ fieldname: "body", fieldtype: "HTML" }],
				primary_action_label: __("Add to quotation"),
				primary_action: () => this.add(),
			});
			this.root = this.dialog.fields_dict.body.$wrapper[0];
			this.root.innerHTML = `
				<style>
					.amv-cp .form-group { margin-bottom: 12px; }
					.amv-cp label { display: block; }
					.amv-cp .found > div { padding: 7px 10px; cursor: pointer; border-radius: 6px; }
					.amv-cp .found > div:hover { background: var(--fg-hover-color, #f3f3f3); }
					.amv-cp .sec { border: 1px solid var(--border-color, #e2e6e9); border-radius: 8px; padding: 10px 12px 0; margin-bottom: 10px; }
					.amv-cp .head { display: flex; gap: 8px; align-items: center; margin-bottom: 8px; }
					.amv-cp .head b { margin-right: auto; }
					.amv-cp .steps { display: grid; grid-template-columns: 1fr 1fr; gap: 0 12px; }
					.amv-cp .qty { width: 90px; }
					.amv-cp .sum { border-top: 1px solid var(--border-color, #e2e6e9); padding-top: 10px; }
				</style>
				<div class="amv-cp">
					<div class="form-group"><label class="control-label">${__("Product")}</label>
						<input class="form-control search" autocomplete="off" placeholder="${__("Type a name, for example a bed or a wardrobe")}">
						<div class="found"></div></div>
					<div class="chosen"></div>
				</div>`;
			this.search = this.root.querySelector(".search");
			this.found = this.root.querySelector(".found");
			this.chosen = this.root.querySelector(".chosen");
			this.search.addEventListener("input", () => {
				clearTimeout(this.wait);
				this.wait = setTimeout(() => this.find(), 300);
			});
			this.dialog.show();
			this.ready(false);
		}

		ready(yes) {
			this.dialog.get_primary_btn().prop("disabled", !yes);
		}

		async find() {
			const text = this.search.value.trim();
			const rows = text ? await ask("find", { text }) : [];
			if (text !== this.search.value.trim()) return; // an older answer came late
			this.found.innerHTML = rows.length
				? rows.map((r, n) => `<div data-n="${n}">${esc(r.name)}${r.modular ? ` <span class="text-muted">${__("choose its sections")}</span>` : ""}</div>`).join("")
				: text ? `<div class="text-muted">${__("Nothing found")}</div>` : "";
			this.found.querySelectorAll("[data-n]").forEach((el) => el.addEventListener("click", () => this.open(rows[el.dataset.n])));
		}

		async open(row) {
			this.found.innerHTML = "";
			this.search.value = row.name;
			this.name = null;
			this.data = await ask("options", { name: row.id, modular: row.modular });
			if (!this.data.start.length) {
				this.chosen.innerHTML = `<div class="text-muted">${__("Its parts are not approved yet, see AMV Products.")}</div>`;
				return this.ready(false);
			}
			this.qty = 1;
			this.sections = [this.section(this.data.modular ? "" : this.data.start[0])];
			this.draw();
		}

		section(main) {
			return { qty: 1, main, picks: {} };
		}

		// the choices below one product, also those of a chosen part (a lift-up base asks for its gas lift)
		steps_of(section) {
			const out = [];
			const walk = (id, path) =>
				(this.data.recs[id]?.steps || []).forEach((step, n) => {
					const key = path ? `${path}.${n}` : String(n);
					if (step.required && step.options.length === 1) section.picks[key] = step.options[0].id;
					out.push({ ...step, key, pick: section.picks[key] });
					if (section.picks[key]) walk(section.picks[key], key);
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
			return `<div class="form-group"><label class="control-label ${step.required ? "reqd" : ""}">${esc(step.label)}${step.required ? "" : ` (${__("optional")})`}</label>
				<select class="form-control" data-sec="${n}" data-key="${step.key}"><option value="">${step.required ? __("Choose") : __("None")}</option>
				${step.options.map((o) => `<option value="${esc(o.id)}" ${o.id === step.pick ? "selected" : ""}>${esc(o.text)}${price(o.id)}</option>`).join("")}</select>${missing}</div>`;
		}

		section_html(section, n) {
			const steps = this.steps_of(section).map((s) => this.choice_html(s, n)).join("");
			if (!this.data.modular) return `<div class="steps">${steps}</div>`;
			const recs = this.data.recs;
			const kinds = [...new Set(this.data.start.map((id) => recs[id].variant))];
			const singles = [...new Set(Object.keys(recs).filter((id) => recs[id].loose).map((id) => recs[id].variant))].sort();
			const kind = section.kind ?? recs[section.main]?.variant ?? "";
			const list = (names) => names.map((k) => `<option ${k === kind ? "selected" : ""}>${esc(k)}</option>`).join("");
			const same = kind ? Object.keys(recs).filter((id) => recs[id].variant === kind) : [];
			return `<div class="sec"><div class="head"><b>${__("Section {0}", [n + 1])}</b>
					<span>${section.main ? money(this.price_of(section)) : ""}</span>
					<input type="number" min="1" class="form-control qty" data-sec="${n}" data-qty="1" value="${section.qty}" title="${__("How many")}">
					${this.sections.length > 1 ? `<button class="btn btn-xs btn-default" data-remove="${n}">${__("Remove")}</button>` : ""}</div>
				<div class="steps">
					<div class="form-group"><label class="control-label reqd">${__("Section")}</label>
						<select class="form-control" data-sec="${n}" data-kind="1"><option value="">${__("Choose")}</option>${list(kinds)}
						${singles.length ? `<optgroup label="${__("Single parts")}">${list(singles)}</optgroup>` : ""}</select></div>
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
				<div class="form-group"><label class="control-label">${__("Quantity")}</label>
					<input type="number" min="1" class="form-control qty all" value="${this.qty}"></div>
				<div class="sum"><label class="control-label">${__("On the quotation")}</label>
					<textarea class="form-control name" rows="2" ${this.complete() ? "" : "disabled"}></textarea>
					<div class="text-muted small hint"></div>
					<div style="margin-top:8px">${__("Before GST")} <b>₹ ${total ? money(total) : 0}</b>${this.qty > 1 ? ` x ${this.qty} = <b>₹ ${money(total * this.qty)}</b>` : ""}</div></div>`;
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
			on("[data-kind]", "change", again((el, s) => {
				const same = Object.keys(this.data.recs).filter((id) => this.data.recs[id].variant === el.value);
				Object.assign(s, { kind: el.value, main: same.length === 1 ? same[0] : "", picks: {} });
			}));
			on("[data-main]", "change", again((el, s) => Object.assign(s, { main: el.value, picks: {} })));
			on("[data-qty]", "change", again((el, s) => (s.qty = Math.max(1, parseInt(el.value) || 1))));
			on("[data-remove]", "click", again((el) => this.sections.splice(el.dataset.remove, 1)));
			on(".more", "click", again(() => this.sections.push(this.section(""))));
			on(".all", "change", again((el) => (this.qty = Math.max(1, parseInt(el.value) || 1))));
			on(".name", "input", (el) => (this.name = el.value));
		}

		args(name) {
			return {
				sections: this.sections.map((s) => ({ ids: this.ids_of(s), qty: s.qty })),
				qty: this.qty,
				modular: this.data.modular,
				name: name || "",
			};
		}

		async preview() {
			this.ready(false);
			if (!this.complete()) return;
			const asked = JSON.stringify(this.args());
			const result = await ask("build", this.args());
			if (!this.complete() || asked !== JSON.stringify(this.args())) return; // the choice changed meanwhile
			this.chosen.querySelector(".name").value = result.name;
			this.chosen.querySelector(".hint").textContent = [...result.info, result.sure ? "" : __("Please check the name")].filter(Boolean).join(" · ");
			this.ready(true);
		}

		async add() {
			this.ready(false);
			const result = await ask("build", this.args(this.name));
			await add_rows(this.frm, result.rows);
			this.dialog.hide();
			frappe.show_alert({ message: __("{0} added", [esc(result.name)]), indicator: "green" });
		}
	}

	// row by row, so ERPNext itself fetches each item's price, GST and picture
	const add_rows = async (frm, rows) => {
		const empty = (frm.doc.items || []).filter((d) => !d.item_code);
		empty.forEach((d) => frappe.model.clear_doc(d.doctype, d.name));
		frm.doc.items = (frm.doc.items || []).filter((d) => !empty.includes(d));
		for (const { item_code, qty, ...marks } of rows) {
			const row = frm.add_child("items", marks);
			await frappe.model.set_value(row.doctype, row.name, "item_code", item_code);
			await frappe.after_ajax();
			await frappe.model.set_value(row.doctype, row.name, "qty", qty);
			await frappe.after_ajax();
		}
		frm.refresh_field("items");
	};

	frappe.ui.form.on("Quotation", {
		refresh(frm) {
			if (frm.doc.docstatus !== 0) return;
			frm.add_custom_button(__("Choose product"), () => {
				if (!frm.doc.party_name) {
					frappe.msgprint(__("Choose the customer first, then the products."));
					return;
				}
				frm.amv_choose = new ChooseProduct(frm);
			});
		},
	});
})();
