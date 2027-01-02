// 0.6.0: the bill page (bill_page.js) on ERPNext's own Purchase Invoice. ERPNext's own fields and rows are folded away below it and open with one click.
// Only for a bill with a printed total (amv_buying/bill.py); any other purchase invoice looks as ERPNext made it.
frappe.ui.form.on("Purchase Invoice", {
	refresh(frm) {
		const place = frm.fields_dict.lantav_page?.$wrapper;
		if (!place) return;
		const ours = !frm.is_new() && frm.doc.lantav_bill_total > 0;
		const tab = $(frm.fields_dict.lantav_page_section.wrapper).parent();
		const sections = tab.children(".form-section").not(frm.fields_dict.lantav_page_section.wrapper);
		const fold = (open) => {
			frm.amv_own_open = open;
			sections.toggleClass("amv-folded", !open);
			$(frm.page.wrapper).toggleClass("amv-bill-full", !open); // ERPNext's right panel (attachments, tags, share) folds with them: its room lets every column fit
			place.find(".amv-own-fields").text(open ? __("Hide ERPNext's own fields and rows") : __("Show ERPNext's own fields and rows"));
		};
		sections.removeClass("amv-folded");
		$(frm.page.wrapper).removeClass("amv-bill-full");
		tab.toggleClass("amv-wide-bill", ours); // the whole width of the screen, so that every column is seen
		if (!ours) return place.empty();

		const name = frm.docname;
		const call = (method, args) =>
			frappe.call({ method: `amv_core.amv_buying.bill.${method}`, args: { name, modified: frm.doc.modified, ...args }, freeze: true }).then(() => {
				if (args?.pay) frm.amv_pay = null; // booked: nothing typed is left
				return frm.reload_doc();
			});
		const safe = frappe.utils.escape_html;
		const saved = () => !frm.is_dirty() || frappe.msgprint(__("Save the bill first, then look at it once more.")) === null;
		if (frm.amv_pay?.bill !== name) frm.amv_pay = { bill: name }; // what is typed for Pay now, until it is booked
		const on = {
			state: frm.amv_pay,
			received(date) {
				frm.set_value("lantav_received_on", date).then(() => frm.save());
			},
			use_advance(amount) {
				saved() && call("use_advance", { amount }).catch(() => frm.refresh());
			},
			by_hand() {
				// ERPNext's own table of advances: which payment entry, how much of it; saved, it stays as the person set it
				frm.set_value("allocate_advances_automatically", 0).then(() => frm.scroll_to_field("advances"));
			},
			approve(pay) {
				const text = pay ? __("Approve bill {0} and book the payment of {1} from {2}?", [safe(frm.doc.bill_no), format_currency(pay.amount, frm.doc.currency), safe(pay.label)])
					: __("Approve bill {0}? It is booked, and its pieces come to New arrivals.", [safe(frm.doc.bill_no)]);
				saved() && frappe.confirm(text, () => call("approve", pay ? { pay } : {}));
			},
			pay(pay) {
				saved() && frappe.confirm(__("Book the payment of {0} from {1} for bill {2}?", [format_currency(pay.amount, frm.doc.currency), safe(pay.label), safe(frm.doc.bill_no)]),
					() => call("pay_bill", { pay }));
			},
			send_back(reason) {
				call("send_back", { reason });
			},
		};
		frappe.call({ method: "amv_core.amv_buying.bill.bill_view", args: { name } }).then(({ message }) => {
			if (!message || frm.docname !== name) return;
			place.html(`<style>.amv-folded { display: none !important; } .amv-wide-bill { --page-max-width: none; } .amv-bill-full .layout-side-section { display: none !important; }</style><div class="amv-bill-here"></div><a class="amv-own-fields text-muted" role="button" tabindex="0"
				style="display: inline-block; margin: 14px 0; text-decoration: underline"></a>`);
			window.amv_bill_page.draw(place.find(".amv-bill-here")[0], message, on);
			place.find(".amv-own-fields").on("click keydown", (e) => (e.type === "click" || e.key === "Enter") && fold(!frm.amv_own_open));
			fold(!!frm.amv_own_open);
		});
	},
});
