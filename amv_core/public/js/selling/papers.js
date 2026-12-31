// 0.6.0: the three copies of a quotation (for the customer, our own, and what the brand has to confirm): the buttons to look at one and to
// download it, and the remarks for our own screen (amv_selling/papers.py). The brand's is only offered when something is open. Nothing is sent from here.
// the first ; is needed: Frappe joins the scripts of all apps, and the one before may end without it
;(() => {
	const S = amv_core.selling;
	const COPIES = [ // as PAPERS in amv_selling/papers.py
		{ paper: "customer", format: "Lantav Quotation", label: __("Customer copy"), get: __("Download customer copy") },
		{ paper: "own", format: "Lantav Our Copy", label: __("Lantav copy"), get: __("Download Lantav copy") },
		{ paper: "brand", format: "Lantav To Be Confirmed", label: __("To be confirmed"), get: __("Download to be confirmed"), wide: true },
	];
	const NOT_OFFERED = ["Lantav Estimate", "Quotation Classic", "Quotation Modern", "Quotation Modern with Images", "Quotation Bordered"];
	const SEND_PICTURE = "Please send a picture."; // as SEND_PICTURE in amv_products/questions.py
	S.SEND_PICTURE = SEND_PICTURE;
	const known = {}; // item code -> {remarks, ask, not_final}, or null: nothing is open

	S.remarks_of = (codes) => {
		const found = codes.map((c) => known[c]).filter(Boolean);
		return { remarks: [...new Set(found.flatMap((x) => x.remarks))], ask: found.some((x) => x.ask), not_final: found.some((x) => x.not_final) };
	};

	// asks only for what is not known yet; true when something new came
	S.load_remarks = async (codes, again) => {
		const wanted = [...new Set(codes)].filter((c) => c && (again || !(c in known)));
		if (!wanted.length) return false;
		const out = (await frappe.call({ method: "amv_core.amv_selling.papers.remarks_of", args: { codes: JSON.stringify(wanted) }, type: "GET" })).message || {};
		for (const c of wanted) known[c] = out[c] || null;
		return true;
	};

	const codes_of = (frm) => (frm.doc.items || []).map((r) => r.item_code).filter(Boolean);
	// a product with parts is asked for its picture once, as a whole
	S.asks_picture = (p) => p.no_picture && !S.remarks_of(p.codes).remarks.includes(SEND_PICTURE);
	const something_open = (frm) => S.products_of(frm.doc.items).some((p) => S.remarks_of(p.codes).ask || S.asks_picture(p));

	// which copy is open on this quotation; the page on Details and the tab Preview show the same one
	S.copy_of = (frm) => {
		const chosen = frm.amv_copy?.of === frm.docname ? frm.amv_copy.paper : "customer";
		return COPIES.find((c) => c.paper === (chosen === "brand" && !something_open(frm) ? "customer" : chosen));
	};

	function download(frm) {
		if (frm.is_new() || frm.is_dirty()) return frappe.msgprint(__("Save the quotation first: a PDF is made from the saved one."));
		window.open(`/api/method/amv_core.amv_selling.papers.download?name=${encodeURIComponent(frm.docname)}&paper=${S.copy_of(frm).paper}`);
	}

	// the buttons above the page: one for each copy, and Download for the one that is open. picked() draws the page anew
	S.copy_buttons = (frm, place, picked) => {
		if (!place) return;
		place.amv_picked = picked;
		const now = S.copy_of(frm);
		const shown = COPIES.filter((c) => c.paper !== "brand" || something_open(frm));
		const html = `${shown.map((c) => `<button type="button" class="btn btn-sm ${c === now ? "btn-primary" : "btn-default"}" data-copy="${c.paper}" aria-pressed="${c === now}">${c.label}</button>`).join("")}
			<button type="button" class="btn btn-sm btn-default" data-get style="margin-left: auto">${now.get}</button>`;
		if (place.amv_html === html) return;
		const focus = place.contains(document.activeElement) && document.activeElement.dataset.copy;
		place.amv_html = html;
		place.innerHTML = html;
		place.querySelectorAll("[data-copy]").forEach((el) => el.addEventListener("click", () => {
			frm.amv_copy = { of: frm.docname, paper: el.dataset.copy };
			S.copy_buttons(frm, place, place.amv_picked);
			place.amv_picked();
		}));
		place.querySelector("[data-get]").addEventListener("click", () => download(frm));
		if (focus) place.querySelector(`[data-copy="${focus}"]`)?.focus();
	};

	// the list on ERPNext's print page: our three copies. Nothing is switched off, so "Estimate with all options" goes on; the site's own choice stays
	function shorten_print_list() {
		const formats = locals[":Print Format"] || {};
		for (const name of NOT_OFFERED) if (name !== locals.DocType?.Quotation?.default_print_format) delete formats[name];
	}

	frappe.ui.form.on("Quotation", {
		async refresh(frm) {
			shorten_print_list();
			if (frm.is_new() || !frappe.model.can_print(null, frm)) return;
			const name = frm.docname;
			const turn = (frm.amv_papers_turn = (frm.amv_papers_turn || 0) + 1);
			await S.load_remarks(codes_of(frm), true);
			if (frm.docname !== name || turn !== frm.amv_papers_turn) return; // another quotation was opened, or this one drawn again
			frm.amv_page?.name === name && frm.amv_page.draw();
			S.draw_preview?.(frm);
		},
	});
})();