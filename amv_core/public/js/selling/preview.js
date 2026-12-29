// 0.6.0: the tab "Preview" on ERPNext's own Quotation shows the saved quotation in our print layout, made by the same call as ERPNext's print
// page, so screen and print cannot differ. A submitted quotation opens on it, a draft on Details. The fields: amv_selling/quotation_print.py.
// the first ; is needed: Frappe joins the scripts of all apps, and the one before may end without it
;(() => {
	const TAB = "lantav_preview_tab";
	const FORMAT = "Lantav Quotation";

	const tab_of = (frm) => frm.layout.tabs.find((t) => t.df.fieldname === TAB);
	const say = (area, text) => area.empty().append($("<div class='text-muted text-center' style='padding: 60px 15px'>").text(text));

	function draw(area, out) {
		const note = $("<div class='amv-unsaved text-muted text-center' style='padding: 8px'>").text(__("This is the last saved version. Save to see your changes."));
		area.empty().append(note, amv_core.selling.print_sheet(out));
	}

	function show(frm) {
		const area = frm.fields_dict.lantav_preview.$wrapper;
		if (frm.is_new() || !frappe.model.can_print_doc(frm)) {
			frm.amv_preview = null;
			say(area, frm.is_new() ? __("Save the quotation first. It then shows here as it will print.") : __("This quotation may not be printed now, so there is no preview."));
			return;
		}
		const version = `${frm.doc.name} ${frm.doc.modified}`;
		const unsaved = () => area.find(".amv-unsaved").toggle(!!frm.is_dirty());
		if (frm.amv_preview === version) {
			unsaved();
			return;
		}
		frm.amv_preview = version;
		say(area, __("Loading"));
		const current = () => frm.amv_preview === version; // another quotation may have been opened meanwhile
		frappe.call({
			method: "frappe.www.printview.get_html_and_style",
			args: { doc: frm.doctype, name: frm.doc.name, print_format: FORMAT, no_letterhead: 0 },
		}).then(
			(r) => {
				if (!current()) return;
				draw(area, r.message);
				unsaved();
			},
			() => {
				if (!current()) return;
				frm.amv_preview = null; // the next opening tries again
				say(area, __("The preview could not be loaded. Use the printer icon."));
			}
		);
	}

	frappe.ui.form.on("Quotation", {
		refresh(frm) {
			const tab = tab_of(frm);
			if (!tab) return;
			tab.df.hidden = frappe.model.can_print(null, frm) ? 0 : 1;
			tab.refresh();
			// once per quotation, and only from Details: whoever chose another tab stays there
			frm.amv_opened = frm.amv_opened || {};
			if (frm.doc.docstatus === 1 && !tab.hidden && !frm.amv_opened[frm.docname]) {
				frm.amv_opened[frm.docname] = true;
				const active = frm.get_active_tab();
				if (!active || active.df.fieldname === "__details") tab.set_active();
			}
			if (tab.is_active()) show(frm);
		},
		on_tab_change(frm) {
			const tab = tab_of(frm);
			if (tab && frm.get_active_tab() === tab) show(frm);
		},
	});
})();
