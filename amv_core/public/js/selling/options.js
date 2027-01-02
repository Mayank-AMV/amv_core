// 0.6.0: options for one customer at the top of our quotation page (quotation_page.js, place .options), the choice between them, and the
// button Make sales order. The work is done on the server: amv_selling/options.py; the order is made by ERPNext's own function.
// the first ; is needed: Frappe joins the scripts of all apps, and the one before may end without it
;(() => {
	const S = amv_core.selling;
	const METHOD = "amv_core.amv_selling.options.";
	const ESTIMATE = "Lantav Estimate";
	const esc = (v) => frappe.utils.escape_html(String(v ?? ""));
	const money = (v) => `₹${(Number(v) || 0).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
	const post = (what, args, message) => frappe.call({ method: METHOD + what, args, freeze: true, freeze_message: message }).then((r) => r.message);
	const STYLE = `
		.amv-qp .options:empty { display: none; }
		.amv-qp .options .cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 260px)); gap: 10px; margin-bottom: 10px; }
		.amv-qp .options .card-of { display: block; border: 1px solid var(--border-color, #e2e6e9); border-radius: 8px; padding: 8px 12px; color: inherit; text-decoration: none; }
		.amv-qp .options .card-of.here { border-color: var(--text-color, #171717); }
		.amv-qp .options .card-of b { font-weight: 600; }
		.amv-qp .options .small { font-size: 12px; }`;

	function state_of(x, some) {
		if (x.order) return __("Ordered");
		if (x.docstatus === 2) return __("Cancelled");
		if (x.chosen) return [__("Chosen"), x.version > 1 && __("version {0}", [x.version]), x.docstatus ? __("submitted") : __("not submitted yet")].filter(Boolean).join(", ");
		return some ? __("Not chosen") : __("Open");
	}

	function card(frm, x, some) {
		const here = x.name === frm.docname;
		const design = here ? frm.doc.lantav_design || frm.doc.lantav_curation : x.design;
		const total = here ? frm.doc.rounded_total || frm.doc.grand_total : x.total;
		const text = `<b>${__("Option {0}", [x.number])}</b>${design ? ` <span class="text-muted">${esc(design)}</span>` : ""}<div>${money(total)}</div><div class="text-muted small">${esc(state_of(x, some))}</div>`;
		return here ? `<div class="card-of here" aria-current="true">${text}</div>` : `<a class="card-of" href="${frappe.utils.get_form_link("Quotation", x.name)}">${text}</a>`;
	}

	function draw(frm) {
		const place = frm.amv_page?.at(".options");
		const out = frm.amv_options;
		if (!place || !out || out.of !== frm.docname) return;
		const all = out.options;
		const some = all.some((x) => x.chosen);
		const order = all.find((x) => x.order)?.order;
		const me = all.find((x) => x.name === frm.docname);
		const fresh = frm.is_new() && all.length;
		const acts = [];
		if (all.length > 1 && me && !order && me.docstatus < 2 && out.may_choose) {
			if (!me.chosen) acts.push(["choose", some ? __("Choose this one instead") : __("Customer chose this option"), "btn-primary"]);
			else if (!me.docstatus) acts.push(["back", __("Take back the choice"), "btn-default"]);
		}
		const filled = (frm.doc.items || []).some((r) => r.item_code);
		if (all.length > 1 && me && !some && frappe.model.can_print(null, frm)) acts.push(["estimate", __("Estimate with all options"), "btn-default"]);
		if (filled && frm.doc.docstatus === 0 && !fresh && !some && out.may_add) acts.push(["copy", __("Copy as a new option"), "btn-default"], ["empty", __("Add an empty option"), "btn-default"]);
		if (frm.doc.docstatus === 0 && !some && out.may_add) acts.push(["curations", __("Add options from curations"), "btn-default"]);
		const cards = all.length > 1 || fresh ? `<h5>${__("Options for this customer")}</h5><div class="cards">${all.map((x) => card(frm, x, some)).join("")}
			${fresh ? `<div class="card-of here" aria-current="true"><b>${__("New option")}</b><div class="text-muted small">${__("not saved yet")}</div></div>` : ""}</div>` : "";
		const html = `${cards}${acts.length ? `<div class="row-of">${acts.map(([id, text, kind]) => `<button type="button" class="btn btn-sm ${kind}" data-act="${id}">${text}</button>`).join("")}</div>` : ""}
			${order ? `<div>${__("Sales order")} <a href="${frappe.utils.get_form_link("Sales Order", order)}">${esc(order)}</a></div>` : ""}`.trim();
		if (place.amv_html === html) return;
		place.amv_html = html;
		place.innerHTML = html && `<style>${STYLE}</style><div class="part">${html}</div>`;
		const does = { choose: () => choose(frm, some), back: () => mark(frm, 0), estimate: () => estimate(frm), copy: () => add(frm, 1), empty: () => add(frm, 0), curations: () => S.add_curations(frm) };
		place.querySelectorAll("[data-act]").forEach((el) => el.addEventListener("click", async () => {
			el.disabled = true; // one press, one option
			try {
				await does[el.dataset.act]();
			} finally {
				el.disabled = false;
			}
		}));
	}

	// what is on the screen is saved first, so nothing typed is lost
	async function saved(frm) {
		if (frm.is_new() || frm.is_dirty()) await frm.save();
		return !frm.is_new() && !frm.is_dirty();
	}

	async function add(frm, copy) {
		if (!(await saved(frm))) return;
		const from = frm.docname;
		const { party_name, quotation_to, company } = frm.doc;
		const out = await post("add", { name: from, copy }, __("Making the new option"));
		if (!out) return;
		let name = out.name;
		if (!copy) {
			const doc = frappe.model.get_new_doc("Quotation");
			Object.assign(doc, { quotation_to, party_name, company, lantav_options: out.mark });
			name = doc.name;
		}
		frm.amv_revised = name; // versions.js: opens on the tab Details
		await frappe.set_route("Form", "Quotation", name);
		frappe.model.remove_from_locals("Quotation", from); // read again when it is opened: it now carries the mark
	}

	// one paper with all options, to give before the choice; the layout: amv_selling/print_format/lantav_estimate
	async function estimate(frm) {
		if (!(await saved(frm))) return;
		const name = frm.docname;
		const args = { doc: "Quotation", name, print_format: ESTIMATE, no_letterhead: 0 };
		const out = (await frappe.call({ method: "frappe.www.printview.get_html_and_style", args, freeze: true, freeze_message: __("Making the estimate") })).message;
		const pdf = new URLSearchParams({ doctype: "Quotation", name, format: ESTIMATE, no_letterhead: 0 });
		const dialog = new frappe.ui.Dialog({
			title: __("Estimate with all options"),
			size: "extra-large",
			primary_action_label: __("Get PDF"),
			primary_action: () => window.open(frappe.urllib.get_full_url(`/api/method/frappe.utils.print_format.download_pdf?${pdf}`)),
			// with the sheets the options were made from: cover, sheets, estimate
			...(frm.amv_options.options.some((x) => x.curation) && {
				secondary_action_label: __("Get PDF with the curation sheets"),
				secondary_action: () => window.open(S.pack_url(frm)),
			}),
		});
		dialog.$body.append(S.print_sheet(out));
		dialog.show();
	}

	async function mark(frm, yes) {
		if (!(await saved(frm))) return;
		await post("choose", { name: frm.docname, yes });
		for (const x of frm.amv_options.options) if (x.name !== frm.docname) frappe.model.remove_from_locals("Quotation", x.name);
		await frm.reload_doc();
	}

	function choose(frm, instead) {
		if (!instead) return mark(frm, 1);
		frappe.confirm(__("Make this the customer's choice in place of the other option? The other one is kept as not chosen."), () => mark(frm, 1));
	}

	frappe.ui.form.on("Quotation", {
		setup(frm) {
			// ERPNext puts its own buttons on after our refresh; custom_refresh is the step it runs last
			const before = frm.cscript.custom_refresh;
			frm.cscript.custom_refresh = function (...args) {
				const out = before?.apply(this, args);
				if (frm.doc.docstatus === 1) {
					frm.remove_custom_button(__("Update Items")); // it changes a submitted quotation without a new version: Revise does it
					frm.remove_custom_button(__("Sales Order"), __("Create")); // ours stands beside Revise, and only on the chosen option
				}
				return out;
			};
		},
		async refresh(frm) {
			if (!frm.amv_page) return;
			if (!frm.amv_options_listens) {
				frm.amv_options_listens = true;
				$(frm.wrapper).on("refresh-fields", () => draw(frm)); // the total on its card follows the screen
			}
			const name = frm.docname;
			const mark = frm.doc.lantav_options;
			const turn = (frm.amv_options_asked = (frm.amv_options_asked || 0) + 1);
			let out = { options: [], may_add: frappe.model.can_create("Quotation"), may_choose: false };
			if (!frm.is_new() || mark) out = (await frappe.call({ method: METHOD + "about", type: "GET", args: frm.is_new() ? { mark } : { name } })).message;
			if (!out || turn !== frm.amv_options_asked || frm.docname !== name) return; // another quotation meanwhile
			frm.amv_options = { ...out, of: name };
			draw(frm);
			const me = out.options.find((x) => x.name === name);
			const free = me && me.docstatus === 1 && !["Lost", "Ordered"].includes(me.status) && !out.options.some((x) => x.order) && (me.chosen || out.options.length === 1);
			if (free && frappe.model.can_create("Sales Order")) frm.add_custom_button(__("Make sales order"), () => frm.cscript.make_sales_order());
		},
	});
})();
