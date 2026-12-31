// 0.6.0: the tab "Preview" on ERPNext's own Quotation shows a copy of the saved quotation (papers.js) in our print layout, made by the same call as ERPNext's print
// page, so screen and print cannot differ. A submitted quotation opens on it, a draft on Details. The fields: amv_selling/quotation_print.py.
// the first ; is needed: Frappe joins the scripts of all apps, and the one before may end without it
;(() => {
	const TAB = "lantav_preview_tab";
	const S = amv_core.selling;

	const tab_of = (frm) => frm.layout.tabs.find((t) => t.df.fieldname === TAB);
	const say = (area, text) => area.empty().append($("<div class='text-muted text-center' style='padding: 60px 15px'>").text(text));

	function draw(area, out, wide) {
		const note = $("<div class='amv-unsaved text-muted text-center' style='padding: 8px'>").text(__("This is the last saved version. Save to see your changes."));
		area.empty().append(note, S.print_sheet(out, wide));
	}

	function show(frm) {
		const whole = frm.fields_dict.lantav_preview.$wrapper;
		if (!whole.find(".amv-sheet").length) whole.empty().append("<div class='amv-copies' style='display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 10px'></div><div class='amv-sheet'></div>");
		const area = whole.find(".amv-sheet"), buttons = whole.find(".amv-copies");
		buttons.toggle(!frm.is_new() && !!frappe.model.can_print_doc(frm));
		if (frm.is_new() || !frappe.model.can_print_doc(frm)) {
			frm.amv_preview = null;
			say(area, frm.is_new() ? __("Save the quotation first. It then shows here as it will print.") : __("This quotation may not be printed now, so there is no preview."));
			return;
		}
		S.copy_buttons(frm, buttons[0], () => show(frm));
		const copy = S.copy_of(frm);
		const version = `${frm.doc.name} ${frm.doc.modified} ${copy.paper}`;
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
			args: { doc: frm.doctype, name: frm.doc.name, print_format: copy.format, no_letterhead: 0 },
		}).then(
			(r) => {
				if (!current()) return;
				draw(area, r.message, copy.wide);
				unsaved();
			},
			() => {
				if (!current()) return;
				frm.amv_preview = null; // the next opening tries again
				say(area, __("The preview could not be loaded. Use the printer icon."));
			}
		);
	}

	// again when it is known what is open (papers.js)
	S.draw_preview = (frm) => tab_of(frm)?.is_active() && show(frm);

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
