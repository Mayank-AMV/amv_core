// 0.6.0: curation sheets as options: the PDFs are chosen, every one becomes an option with its products, and the customer gets one PDF with
// the sheets and the estimate. The buttons stand with the other options (options.js); the work is done on the server: amv_selling/curations.py.
// the first ; is needed: Frappe joins the scripts of all apps, and the one before may end without it
;(() => {
	frappe.provide("amv_core.selling");
	const S = amv_core.selling;
	const METHOD = "amv_core.amv_selling.curations.";
	const post = (what, args, message) => frappe.call({ method: METHOD + what, args, freeze: true, freeze_message: message }).then((r) => r.message);

	// Frappe's own upload window; answers with the files once it is closed, and with none when one of them did not go up
	function choose_files() {
		return new Promise((done) => {
			const files = [];
			const up = new frappe.ui.FileUploader({
				dialog_title: __("Curation sheets, one PDF for each option"),
				allow_multiple: true,
				restrictions: { allowed_file_types: [".pdf"] },
				disable_file_browser: true,
				allow_web_link: false,
				allow_take_photo: false,
				allow_google_drive: false,
				allow_toggle_private: false,
				on_success: (file) => file && files.push(file.name),
			});
			up.dialog.$wrapper.on("hidden.bs.modal", () => done(up.uploader.files.every((f) => f.request_succeeded) ? files : []));
		});
	}

	// the first sheet fills this quotation when it is still empty; every other one becomes a further option
	async function add_curations(frm) {
		if (!frm.amv_page.has_customer()) return;
		const files = await choose_files();
		if (!files.length) return;
		const sheets = await post("read", { files }, __("Reading the curation sheets"));
		if (!sheets) return;
		const filled = (frm.doc.items || []).some((r) => r.item_code);
		const first = filled ? null : sheets.shift();
		if (first) await frm.amv_page.add(first.rows); // the same way as Add a product
		if (frm.is_new() || frm.is_dirty()) await frm.save();
		if (frm.is_new() || frm.is_dirty()) return; // ERPNext said why
		await post("make", { name: frm.docname, files: sheets.map((s) => s.file), first: first?.file }, __("Making the options"));
		await frm.reload_doc();
	}

	const pack_url = (frm) => frappe.urllib.get_full_url(`/api/method/${METHOD}pack?${new URLSearchParams({ name: frm.docname })}`);

	Object.assign(S, { add_curations, pack_url });
})();
