// A stock change as the owner approves it: one line per product, now and after. The buttons only call the server (amv_stock/stock.py).
window.amv_stock = window.amv_stock || {};
window.amv_stock.draw_change = (root, data) => {
	const { esc, title, pieces, spread, style } = window.amv_stock;
	const after = (x) => (x.after ? title({ name: x.after, colour: x.after_colour }) + [["With", x.added], ["Single again", x.gone]].map(([word, list]) => (list.length ? `<small>${word}: ${list.map(esc).join(", ")}</small>` : "")).join("") : data.kind === "Take off the list" ? "Not on the list any more" : data.kind === "Delivered" ? "Delivered" : [x.to.length ? spread(x.to, x.to.length > 1 || x.pieces > 1) : "", x.apart ? `${x.apart} taken apart into single parts` : ""].filter(Boolean).join("<br>"));
	root.innerHTML = `${style}<div class="as">${data.status === "Sent back" ? `<p class="as-note">Sent back: ${esc(data.sent_back)}</p>` : ""}<div class="as-x"><table>
		<thead><tr><th>Product</th><th>Pieces</th><th class="l">Now</th><th class="l">After approval</th></tr></thead><tbody>${data.lines
			.map((x) => `<tr><td>${title(x)}${x.set || x.part ? `<small><b>${x.set ? "Complete" : "Part"}</b></small>` : ""}${x.set ? x.parts.map((p) => `<small>${p.qty > 1 ? `${p.qty} x ` : ""}${esc(p.name)} &middot; ${esc(p.code)}</small>`).join("") : `<small>${esc(x.parts[0].code)}</small>`}${x.sure ? "" : `<small class="as-note">Please check the parts</small>`}</td><td>${x.pieces}</td><td class="l">${x.now ? x.now.map(([name, place, n]) => `<small>${esc(name)}: ${spread([[place, n]], true)}</small>`).join("") : x.joined ? "Single parts" : spread([[x.from, x.pieces]])}</td><td class="l">${after(x)}</td></tr>`).join("")}</tbody></table></div>
		<div class="as-foot"><div><span>Pieces</span>${pieces(data.pieces ?? data.lines.reduce((n, x) => n + x.pieces, 0))}</div>${data.stock_entry ? `<div><span>Booked as</span><a href="/desk/stock-entry/${encodeURIComponent(data.stock_entry)}">${esc(data.stock_entry)}</a></div>` : ""}${data.source_name ? `<div><span>${esc(data.source_type)}</span>${esc(data.source_name)}</div>` : ""}</div></div>`;
};
if (window.frappe && frappe.ui && frappe.ui.form) {
	frappe.ui.form.on("AMV Stock Change", {
		refresh(frm) {
			if (frm.is_new()) return;
			frappe.call({ method: "amv_core.amv_stock.stock.change_view", type: "GET", args: { name: frm.doc.name } }).then(({ message }) => {
				const call = (method, more = {}) => frappe.call({ method: `amv_core.amv_stock.stock.${method}`, type: "POST", args: { name: frm.doc.name, modified: message.modified, ...more }, freeze: true }).then(() => frm.reload_doc());
				window.amv_stock.draw_change(frm.fields_dict.change_page.$wrapper.get(0), message);
				if (!message.may_decide) return;
				frm.page.set_primary_action(__("Approve"), () => call("approve"));
				frm.page.set_secondary_action(__("Send back"), () => frappe.prompt({ fieldname: "reason", fieldtype: "Small Text", label: __("What should be corrected?"), reqd: 1 }, ({ reason }) => call("send_back", { reason }), __("Send back")));
			});
		},
	});
}
window.amv_stock.change_form = true;
