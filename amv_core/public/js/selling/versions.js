// 0.6.0: the button Revise on an approved quotation, and the list of its versions on our quotation page (quotation_page.js, place .versions).
// The work is done on the server in one step: amv_selling/versions.py.
// the first ; is needed: Frappe joins the scripts of all apps, and the one before may end without it
;(() => {
	const METHOD = "amv_core.amv_selling.versions.";
	const esc = (v) => frappe.utils.escape_html(String(v ?? ""));
	const money = (v) => `₹${(Number(v) || 0).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

	function state_of(row, newest) {
		if (row.docstatus === 2) return newest ? __("Cancelled") : __("Closed");
		if (row.docstatus === 0) return __("Draft");
		return row.status === "Open" ? __("Approved") : __(row.status);
	}

	function list(frm, { all, prices }) {
		const last = all[all.length - 1];
		const rows = all.map((x) => `<tr class="line"><td class="l">${__("Version {0}", [x.version])}</td>
			<td class="l">${x.name === frm.docname ? `<b>${esc(x.name)}</b>` : `<a href="${frappe.utils.get_form_link("Quotation", x.name)}">${esc(x.name)}</a>`}</td>
			<td class="l">${esc(frappe.datetime.str_to_user(x.transaction_date))}</td><td>${money(x.rounded_total || x.grand_total)}</td><td class="l">${state_of(x, x === last)}</td></tr>`);
		const changed = prices.map((p) => `<li>${esc(p.name)}: ${money(p.was)} ${__("here")}, ${money(p.now)} ${__("in the price list")}</li>`);
		return `<h5>${__("Versions")}</h5><div class="scroll"><table class="list"><tbody>${rows.join("")}</tbody></table></div>
			${changed.length ? `<div class="text-warning" style="margin-top:8px">${__("The price list has changed since. The prices here stay, unless you remove the product and add it again:")}<ul>${changed.join("")}</ul></div>` : ""}`;
	}

	function revise(frm) {
		frappe.confirm(
			__("Make a new version of {0}? {0} is closed, and the new version opens as a draft with the same products, prices and discount.", [esc(frm.docname)]),
			async () => {
				const closed = frm.docname;
				const name = (await frappe.call({ method: METHOD + "revise", args: { name: closed }, freeze: true, freeze_message: __("Making the new version") })).message;
				if (!name) return;
				frm.amv_revised = name;
				await frappe.set_route("Form", "Quotation", name);
				frappe.model.remove_from_locals("Quotation", closed); // read again when it is opened
			}
		);
	}

	frappe.ui.form.on("Quotation", {
		async refresh(frm) {
			const place = frm.amv_page?.at(".versions");
			if (!place) return;
			const name = frm.docname;
			if (frm.amv_revised === name) {
				frm.amv_revised = null;
				frm.layout.tabs.find((t) => t.df.fieldname === "__details")?.set_active(); // the closed one was open on Preview; here the work goes on
			}
			if (frm.is_new() || (frm.doc.docstatus === 0 && !frm.doc.amended_from)) return void (place.innerHTML = "");
			const turn = (frm.amv_versions_asked = (frm.amv_versions_asked || 0) + 1);
			const out = (await frappe.call({ method: METHOD + "about", type: "GET", args: { name } })).message;
			if (!out || turn !== frm.amv_versions_asked || frm.docname !== name) return; // another quotation meanwhile
			place.innerHTML = out.all.length > 1 ? list(frm, out) : "";
			if (!out.why && out.may) frm.add_custom_button(__("Revise"), () => revise(frm));
		},
	});
})();
