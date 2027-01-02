// 0.6.0: our way of making a quotation, on ERPNext's own Quotation: its products, the steps to add one, the discount, the totals and the
// finished quotation while it is made. Everything is kept in ERPNext's own fields; those are folded away below and open with one click.
// Parts: product_rows.js (rows as products), product_steps.js (the steps), print_sheet.js (the printed page), papers.js (the three copies, Download, and the remarks only we see), options.js (options for one customer, the choice, the sales order), versions.js (Revise and the list of versions). Fields: amv_selling/quotation.py.
// the first ; is needed: Frappe joins the scripts of all apps, and the one before may end without it
;(() => {
	const S = amv_core.selling;
	const SECTION = "lantav_page_section";
	const OWN_FIELDS = ["naming_series", "quotation_to", "is_export_with_gst", "order_type", "company", "amended_from", "customer_name"];
	const esc = (v) => frappe.utils.escape_html(String(v ?? ""));
	const num = (v) => Number(v) || 0;
	const money = (v) => `${num(v) < 0 ? "-" : ""}₹${Math.abs(num(v)).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
	const OPEN = () => `<span class="text-muted">${__("price to be confirmed")}</span>`;
	const STYLE = `
		.amv-qp { container-type: inline-size; }
		.amv-qp .cols { display: grid; gap: 28px; grid-template-columns: minmax(0, 1fr); }
		@container (min-width: 1200px) { .amv-qp .cols.with-sheet { grid-template-columns: minmax(0, 1fr) minmax(0, 1.2fr); } }
		.amv-qp h5 { font-size: 14px; font-weight: 600; margin: 0 0 8px; }
		.amv-qp .part { margin-bottom: 26px; }
		.amv-qp .versions:empty { display: none; }
		.amv-qp .versions ul { margin: 4px 0 0; padding-left: 18px; }
		.amv-qp .scroll { overflow-x: auto; }
		.amv-qp table.list { width: 100%; min-width: 520px; border-collapse: collapse; }
		.amv-qp .list th { font-weight: 400; font-size: 12px; color: var(--text-muted, #7c7c7c); padding: 0 6px 6px; text-align: right; }
		.amv-qp .list td { padding: 8px 6px 4px; text-align: right; vertical-align: top; white-space: nowrap; }
		.amv-qp .list .l { text-align: left; white-space: normal; }
		.amv-qp .list td.name { min-width: 140px; }
		.amv-qp .list td.remarks { font-size: 12px; min-width: 140px; color: var(--text-color, #383838); overflow-wrap: anywhere; }
		.amv-qp .list tr.head td { border-top: 1px solid var(--border-color, #e2e6e9); }
		.amv-qp .list tr.line td { padding: 0 6px 4px; font-size: 12px; color: var(--text-muted, #7c7c7c); }
		.amv-qp .list img { width: 44px; height: 44px; object-fit: contain; }
		.amv-qp .list input { width: 68px; padding: 2px 6px; height: 28px; text-align: right; display: inline-block; }
		.amv-qp .row-of { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
		.amv-qp .row-of select { width: auto; }
		.amv-qp .row-of input { width: 120px; }
		.amv-qp .sums { max-width: 380px; margin-left: auto; }
		.amv-qp .sums > div { display: flex; justify-content: space-between; padding: 3px 0; }
		.amv-qp .sums .total { font-size: 16px; font-weight: 600; border-top: 1px solid var(--border-color, #e2e6e9); margin-top: 4px; padding-top: 8px; }
		.amv-qp .sheet { border: 1px solid var(--border-color, #e2e6e9); border-radius: 8px; background: #fff; overflow: hidden; }
		.amv-qp .sheet:empty { display: none; }
		.amv-qp .sheet.old { opacity: 0.45; }
		.amv-qp .cols:not(.with-sheet) { max-width: 870px; }
		.amv-qp a.fold { cursor: pointer; text-decoration: underline; text-underline-offset: 3px; }
		.amv-qp a.own { display: inline-block; margin-top: 16px; }
		.amv-own-folded .amv-own { display: none !important; }
		/* the whole width of the screen, only for this tab; and ERPNext's customer block as one row of fields */
		.amv-wide { --page-max-width: none; }
		.amv-head > .section-body { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); column-gap: 20px; padding-left: 15px; padding-right: 15px; }
		.amv-head .form-column:not(.hide-control), .amv-head .form-column:not(.hide-control) > form { display: contents; }`;

	class QuotationPage {
		constructor(frm) {
			this.frm = frm;
			this.name = frm.docname;
			this.draft = frm.doc.docstatus === 0;
			this.waiting = 0; // changes being carried out
			this.kind = S.discount_kind(frm.doc);
			this.unit = num(frm.doc.discount_amount) && !num(frm.doc.additional_discount_percentage) ? "₹" : "%";
			const live = this.draft && frappe.model.can_print(null, frm);
			this.root = $(`<div class="amv-qp"><style>${STYLE}</style><div class="options"></div><div class="cols ${live ? "with-sheet" : ""}"><div>
				<div class="part versions"></div>
				<div class="part"><h5>${__("Products")}</h5><div class="scroll products"></div></div>
				${this.draft ? `<div class="part"><h5>${__("Add a product")}</h5><div class="steps-here"></div>
					<a class="fold other" role="button" tabindex="0">${__("Add another item, for example delivery")}</a></div>
				<div class="part"><h5>${__("Discount")}</h5><div class="row-of discount"></div></div>` : ""}
				<div class="part sums" aria-live="polite"></div></div>
				${live ? `<div><h5>${__("Finished quotation")}</h5><div class="row-of copies" style="margin-bottom:8px"></div><div class="text-muted note" style="margin-bottom:8px"></div><div class="sheet"></div></div>` : ""}</div>
				<a class="fold own" role="button" tabindex="0"></a></div>`)[0];
			frm.fields_dict.lantav_page.$wrapper.empty().append(this.root);
			this.sheet = this.at(".sheet");
			this.press(".own", () => this.fold(!this.frm.amv_own_open));
			this.press(".other", () => this.other());
			if (this.draft) this.steps = new S.ProductSteps(this.at(".steps-here"), (rows) => this.add(rows));
			this.fold(frm.amv_own_open);
			this.draw();
		}

		at(what) {
			return this.root.querySelector(what);
		}

		press(what, act) {
			const el = this.at(what);
			if (!el) return;
			el.addEventListener("click", act);
			el.addEventListener("keydown", (e) => e.key === "Enter" && (e.preventDefault(), act()));
		}

		// one change after the other: ERPNext asks its server for each
		change(act) {
			this.waiting += 1;
			const done = (this.queue || Promise.resolve()).then(act);
			this.queue = done.catch(() => {}).then(() => {
				this.waiting -= 1;
				this.draw();
			});
			return done;
		}

		rows_of(key) {
			return S.products_of(this.frm.doc.items).find((p) => p.key === key)?.rows || [];
		}

		has_customer() {
			if (this.frm.doc.party_name) return true;
			frappe.msgprint(__("Choose the customer first, then the products."));
			return false;
		}

		add(rows) {
			if (!this.has_customer()) return Promise.reject(new Error("no customer"));
			return this.change(() => S.add_rows(this.frm, rows));
		}

		other() {
			if (!this.has_customer()) return;
			frappe.prompt(
				[
					{ fieldname: "item_code", fieldtype: "Link", options: "Item", label: __("Item"), reqd: 1, get_query: () => ({ filters: { disabled: 0, is_sales_item: 1, has_variants: 0 } }) },
					{ fieldname: "qty", fieldtype: "Float", label: __("Quantity"), default: 1, reqd: 1 },
				],
				(v) => this.change(() => S.add_rows(this.frm, [v])),
				__("Other item"),
				__("Add")
			);
		}

		// ---------- ERPNext's own fields and rows ----------

		fold(open) {
			const { frm } = this;
			frm.amv_own_open = !!open;
			const ours = frm.fields_dict[SECTION].wrapper;
			const tab = $(ours).parent();
			for (const section of frm.layout.sections)
				if (section.df.fieldname !== "customer_section" && section.df.fieldname !== SECTION && $(section.wrapper).parent().is(tab)) $(section.wrapper).addClass("amv-own");
			for (const f of OWN_FIELDS) $(frm.fields_dict[f]?.wrapper).addClass("amv-own");
			$(frm.fields_dict.party_name?.wrapper).closest(".form-section").addClass("amv-head");
			tab.addClass("amv-wide").toggleClass("amv-own-folded", !open);
			this.at(".own").textContent = open ? __("Hide ERPNext's own fields and rows") : __("Show ERPNext's own fields and rows");
		}

		// ---------- drawing: only what changed, so nobody loses the field they are in ----------

		put(what, html, listen) {
			const el = this.at(what);
			if (!el || el.amv_html === html) return;
			const focus = el.contains(document.activeElement) && document.activeElement.dataset.id;
			el.amv_html = html;
			el.innerHTML = html;
			listen?.(el);
			if (focus) el.querySelector(`[data-id="${CSS.escape(focus)}"]`)?.focus();
		}

		draw() {
			if (this.waiting) return;
			const { frm } = this;
			const products = S.products_of(frm.doc.items);
			const found = S.discount_kind(frm.doc);
			if (found) this.kind = found; // also when it was typed in ERPNext's own fields
			this.draw_products(products);
			if (this.draft) this.draw_discount();
			this.draw_sums(products);
			this.live(products);
			// what is still open on these products; drawn again when the answer is there
			S.load_remarks(products.flatMap((p) => p.codes)).then((came) => came && this.frm.amv_page === this && this.draw(), () => {});
		}

		draw_products(all) {
			const per = this.kind === "product";
			const number = (id, value, label, more) => (this.draft ? `<input class="form-control" type="number" data-id="${esc(id)}" value="${esc(value)}" aria-label="${esc(label)}" ${more}>` : esc(value));
			const span = (per ? 7 : 6) + (this.draft ? 1 : 0);
			const dot = (x) => `<div>&bull; ${esc(x)}</div>`;
			const said = (codes) => S.remarks_of(codes).remarks.map(dot).join("");
			const of_whole = (p) => (S.asks_picture(p) ? dot(S.SEND_PICTURE) : "");
			const open = all.some((p) => said(p.codes) || of_whole(p)); // only on this screen and on our own copy
			const beside = (text) => (open ? `<td class="l remarks">${text}</td>` : "");
			// a section has more parts, so each question stands under the name of its part
			const of_line = ({ parts }) => parts.map((x) => (said([x.code]) && parts.length > 1 ? `<div class="text-muted">${esc(x.name)}</div>` : "") + said([x.code])).join("");
			this.put(".products", all.length ? `<table class="list"><thead><tr><th class="l">#</th><th></th><th class="l">${__("Product")}</th>${open ? `<th class="l">${__("Remarks")}</th>` : ""}<th>${__("Rate")}</th><th>${__("Qty")}</th>
				${per ? `<th>${__("Disc %")}</th>` : ""}<th>${__("Price")}</th>${this.draft ? "<th></th>" : ""}</tr></thead><tbody>${all.map((p, n) => `
				<tr class="head"><td class="l">${n + 1}</td><td>${p.picture ? `<img src="${esc(p.picture)}" alt="">` : ""}</td><td class="l name">${esc(p.name)}${p.small ? `<div class="text-muted" style="font-size: 12px">${esc(p.small)}</div>` : ""}</td>${beside(p.lines.length ? of_whole(p) : said(p.codes))}
					<td>${p.open === p.rows.length ? "" : money(p.before / p.qty)}</td>
					<td>${number("qty " + p.key, p.qty, __("Quantity of {0}", [p.name]), 'min="1" step="1"')}</td>
					${per ? `<td>${number("disc " + p.key, p.percent || "", __("Discount on {0} in percent", [p.name]), 'min="0" max="100" step="0.5" placeholder="0"')}</td>` : ""}
					<td>${p.open === p.rows.length ? OPEN() : money(p.amount)}</td>
					${this.draft ? `<td><button class="btn btn-xs btn-default" data-out="${esc(p.key)}" aria-label="${esc(__("Remove {0}", [p.name]))}">${__("Remove")}</button></td>` : ""}</tr>
				${p.lines.map((x) => `<tr class="line"><td></td><td></td><td class="l">${esc(x.name)}</td>${beside(of_line(x))}${x.open && !x.before ? `<td colspan="${span - 3}">${OPEN()}</td>` : `<td>${money(x.before / p.qty)}</td><td colspan="${span - 4}"></td>`}</tr>`).join("")}`).join("")}
				</tbody></table>` : `<div class="text-muted">${__("No product yet")}</div>`, (el) => {
				el.querySelectorAll("[data-id]").forEach((x) => x.addEventListener("change", () => {
					const [what, key] = x.dataset.id.split(/ (.*)/s);
					if (what === "qty") this.change(() => S.set_qty(this.rows_of(key), Math.max(1, parseInt(x.value) || 1)));
					else this.change(() => S.set_percent(this.rows_of(key), Math.min(100, Math.max(0, num(x.value)))));
					el.amv_html = ""; // drawn anew also when ERPNext's answer is the old value
				}));
				el.querySelectorAll("[data-out]").forEach((x) => x.addEventListener("click", () => this.change(() => S.remove_rows(this.frm, this.rows_of(x.dataset.out)))));
			});
		}

		draw_discount() {
			const { doc } = this.frm;
			const pick = (value, now, text) => `<option value="${value}" ${value === now ? "selected" : ""}>${text}</option>`;
			const value = num(this.unit === "%" ? doc.additional_discount_percentage : doc.discount_amount) || "";
			this.put(".discount", `<select class="form-control" data-id="kind" aria-label="${__("Discount")}">
				${pick("", this.kind, __("No discount"))}${pick("overall", this.kind, __("Overall discount"))}${pick("product", this.kind, __("Per product discount"))}</select>
				${this.kind === "overall" ? `<input class="form-control" type="number" min="0" step="0.5" data-id="value" value="${value}" placeholder="0" aria-label="${__("Discount on the whole quotation")}">
					<select class="form-control" data-id="unit" aria-label="${__("Percent or rupees")}">${pick("%", this.unit, "%")}${pick("₹", this.unit, "₹")}</select>
					<span class="text-muted">${__("on the whole quotation, before GST")}</span>` : ""}
				${this.kind === "product" ? `<span class="text-muted">${__("type it beside each product above")}</span>` : ""}`, (el) => {
				const on = (id, act) => el.querySelector(`[data-id="${id}"]`)?.addEventListener("change", (e) => (act(e.target.value), (el.amv_html = "")));
				on("kind", (kind) => {
					this.kind = kind;
					this.change(() => S.clear_discount(this.frm)); // a new discount never comes on top of the old one
				});
				on("unit", (unit) => {
					this.unit = unit;
					this.change(() => S.clear_discount(this.frm));
				});
				on("value", (v) => {
					const most = this.unit === "%" ? 100 : num(this.frm.doc.total);
					this.change(() => S.set_overall(this.frm, this.unit, Math.min(most, Math.max(0, num(v)))));
				});
			});
		}

		draw_sums(products) {
			const { doc } = this.frm;
			const before = products.reduce((sum, p) => sum + p.before, 0);
			const off = before - num(doc.net_total);
			const open = products.reduce((sum, p) => sum + p.open, 0);
			const held = products.filter((p) => p.before && S.remarks_of(p.codes).not_final);
			const percent = this.kind === "overall" && num(doc.additional_discount_percentage);
			const pay = num(doc.rounded_total) || num(doc.grand_total);
			const round = pay - num(doc.grand_total);
			const row = (label, value, more) => `<div class="${more || ""}"><span>${label}</span><span>${value}</span></div>`;
			this.put(".sums", products.length ? [
				off > 0.005 ? row(__("Price before discount"), money(before)) + row(__("Discount") + (percent ? ` ${percent}%` : ""), "- " + money(off)) : "",
				row(__("Before GST"), money(doc.net_total)),
				(doc.taxes || []).length ? row(__("GST"), money(doc.total_taxes_and_charges)) : `<div class="text-warning"><span>${__("GST is not set yet, see ERPNext's own fields below")}</span></div>`,
				Math.abs(round) > 0.004 ? row(__("Round off"), (round < 0 ? "- " : "+ ") + money(Math.abs(round))) : "",
				row(__("Grand total"), money(pay), "total"),
				open ? `<div class="text-muted">${__("{0} without a price yet", [open])}</div>` : "",
				held.length ? `<div class="text-muted">${__("Includes {0} at the list price, which is not final: the customer's copy leaves it out.", [held.map((p) => esc(p.name)).join(", ")])}</div>` : "",
			].join("") : "");
		}

		// ---------- the finished quotation, as it will print ----------

		live(products) {
			if (!this.sheet) return;
			const { doc } = this.frm;
			const copy = S.copy_of(this.frm);
			S.copy_buttons(this.frm, this.at(".copies"), () => this.draw());
			const why = !doc.party_name ? __("It shows here once a customer and a product are chosen.") : !products.length ? __("It shows here once a product is added.") : "";
			this.at(".copies").style.display = why ? "none" : "";
			clearTimeout(this.timer);
			if (why) {
				this.shown = "";
				this.asked = (this.asked || 0) + 1;
				this.at(".note").textContent = why;
				this.sheet.innerHTML = "";
				return;
			}
			const about = ["party_name", "customer_name", "transaction_date", "valid_till", "company", "company_address", "customer_address", "address_display", "contact_mobile", "terms", "taxes_and_charges", "discount_amount", "additional_discount_percentage", "net_total", "grand_total", "rounded_total", "name"];
			const state = JSON.stringify([copy.paper, about.map((k) => doc[k]), (doc.items || []).map((r) => [r.item_code, r.qty, r.rate, r.amount, r.discount_amount, r.lantav_set])]);
			if (state === this.shown) {
				if (this.good === state) {
					this.sheet.classList.remove("old");
					this.saved_or_not();
				}
				return;
			}
			this.sheet.classList.add("old");
			const only_copy = this.shown && this.copy !== copy.paper; // a press on a button: nothing more is being typed
			this.copy = copy.paper;
			this.timer = setTimeout(() => this.ask_sheet(state, copy), only_copy ? 0 : 600);
		}

		saved_or_not() {
			this.at(".note").textContent = this.frm.is_dirty() ? __("As on the screen, not saved yet.") : __("Saved.");
		}

		async ask_sheet(state, copy) {
			if (this.frm.amv_page !== this || this.frm.docname !== this.name || this.frm.doc.docstatus !== 0) return; // saved or submitted meanwhile
			const turn = (this.asked = (this.asked || 0) + 1);
			this.shown = state;
			let out;
			try {
				out = (await frappe.call({ method: "amv_core.amv_selling.live_quotation.sheet", args: { doc: this.frm.doc, paper: copy.paper } })).message;
			} catch (e) {
				out = { why: __("It could not be loaded. Save the quotation and open the tab Preview.") };
			}
			if (turn !== this.asked || this.frm.docname !== this.name) return; // something changed meanwhile
			if (out.why) {
				this.at(".note").textContent = out.why;
				return; // the last good one stays, greyed
			}
			this.good = state;
			this.saved_or_not();
			this.sheet.classList.remove("old");
			this.sheet.style.minHeight = this.sheet.offsetHeight + "px";
			$(this.sheet).empty().append(S.print_sheet(out, copy.wide));
			setTimeout(() => (this.sheet.style.minHeight = ""), 500);
		}
	}

	frappe.ui.form.on("Quotation", {
		refresh(frm) {
			if (!frm.fields_dict.lantav_page) return;
			const page = frm.amv_page;
			if (!page || page.name !== frm.docname || page.draft !== (frm.doc.docstatus === 0)) frm.amv_page = new QuotationPage(frm);
			else page.draw();
			if (frm.amv_page_listens) return;
			frm.amv_page_listens = true;
			// Frappe says this after every sum ERPNext has done
			$(frm.wrapper).on("refresh-fields", () => frm.amv_page?.name === frm.docname && frm.amv_page.draw());
		},
	});
})();
