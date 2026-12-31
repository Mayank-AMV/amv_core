// 0.6.0: the button Download on ERPNext's own Quotation with our three papers, and the remarks for our own screen (amv_selling/papers.py).
// The paper for the brand is only offered when something is to be confirmed. Nothing is sent from here.
// the first ; is needed: Frappe joins the scripts of all apps, and the one before may end without it
;(() => {
	const S = amv_core.selling;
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

	function download(frm, paper) {
		if (frm.is_dirty()) return frappe.msgprint(__("Save the quotation first: a paper is made from the saved one."));
		window.open(`/api/method/amv_core.amv_selling.papers.download?name=${encodeURIComponent(frm.docname)}&paper=${paper}`);
	}

	frappe.ui.form.on("Quotation", {
		async refresh(frm) {
			if (frm.is_new() || !frappe.model.can_print(null, frm)) return;
			const group = __("Download"), name = frm.docname;
			const turn = (frm.amv_papers_turn = (frm.amv_papers_turn || 0) + 1);
			frm.add_custom_button(__("Customer"), () => download(frm, "customer"), group);
			frm.add_custom_button(__("Our copy"), () => download(frm, "own"), group);
			await S.load_remarks(codes_of(frm), true);
			if (frm.docname !== name || turn !== frm.amv_papers_turn) return; // another quotation was opened, or this one drawn again
			frm.amv_page?.name === name && frm.amv_page.draw();
			const open = (frm.doc.items || []).filter((r) => S.remarks_of([r.item_code]).ask);
			const brands = [...new Set(open.map((r) => r.brand).filter(Boolean))];
			if (open.length) frm.add_custom_button(brands.length === 1 ? brands[0] : __("Brands"), () => download(frm, "brand"), group);
		},
	});
})();
