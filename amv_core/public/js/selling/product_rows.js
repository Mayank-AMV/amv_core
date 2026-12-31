// 0.6.0: a product on the quotation is one or more of ERPNext's own rows (a bed and its gas lift). Here the rows are read as products, and
// a product is added, removed, counted or discounted as a whole, always through ERPNext's own fields, so ERPNext itself does the sums.
// the first ; is needed: Frappe joins the scripts of all apps, and the one before may end without it
;(() => {
	frappe.provide("amv_core.selling");
	const num = (v) => Number(v) || 0;
	const taken_off = (row) => Math.max(num(row.discount_amount), 0) * num(row.qty);
	const set = async (row, field, value) => {
		await frappe.model.set_value(row.doctype, row.name, field, value);
		await frappe.after_ajax();
	};

	// one line under the product: a section, or a part
	const line = (name, rows) => ({ name, parts: rows.map((r) => ({ name: r.lantav_part_name || r.item_name, code: r.item_code })), before: rows.reduce((sum, r) => sum + num(r.amount) + taken_off(r), 0), open: rows.some((r) => !num(r.rate)) });

	function products_of(items) {
		const found = new Map();
		for (const row of items || []) {
			if (!row.item_code) continue;
			const key = row.lantav_set || row.name;
			if (!found.has(key)) found.set(key, []);
			found.get(key).push(row);
		}
		return [...found].map(([key, rows]) => {
			const first = rows[0];
			const before = rows.reduce((sum, r) => sum + num(r.amount) + taken_off(r), 0);
			const amount = rows.reduce((sum, r) => sum + num(r.amount), 0);
			const sections = [...new Set(rows.map((r) => r.lantav_section || ""))];
			let lines = [];
			if (sections[0] && first.lantav_section_name) lines = sections.map((s) => rows.filter((r) => r.lantav_section === s)).map((g) => line(g[0].lantav_section_name, g));
			else if (rows.length > 1) lines = rows.map((r) => line(r.lantav_part_name || r.item_name, [r]));
			return {
				key, rows, lines, before, amount,
				codes: rows.map((r) => r.item_code),
				name: first.lantav_set_name || first.item_name || first.item_code,
				small: (first.lantav_set_info || "").split("\n").filter(Boolean).join(" · "), // colour, size, note
				picture: first.lantav_set_picture || first.image || "",
				no_picture: !!first.lantav_set && rows.length > 1 && !first.lantav_set_picture && !rows.some((r) => (r === first || r.lantav_role === "Accessory") && r.image),
				qty: num(first.lantav_set ? first.lantav_set_qty : first.qty) || 1,
				percent: before > amount ? Math.round((10000 * (before - amount)) / before) / 100 : 0,
				open: rows.filter((r) => !num(r.rate)).length,
			};
		});
	}

	// row by row, so ERPNext itself fetches each item's price, GST and picture
	async function add_rows(frm, rows) {
		const empty = (frm.doc.items || []).filter((d) => !d.item_code);
		empty.forEach((d) => frappe.model.clear_doc(d.doctype, d.name));
		frm.doc.items = (frm.doc.items || []).filter((d) => !empty.includes(d));
		for (const { item_code, qty, ...marks } of rows) {
			const row = frm.add_child("items", marks);
			await set(row, "item_code", item_code);
			await set(row, "qty", qty);
		}
		frm.refresh_field("items");
	}

	// the way Frappe's own table removes a row, so ERPNext counts again
	async function remove_rows(frm, rows) {
		for (const { doctype, name } of rows) {
			await frm.script_manager.trigger("before_items_remove", doctype, name);
			frappe.model.clear_doc(doctype, name);
			await frm.script_manager.trigger("items_remove", doctype, name);
		}
		frm.dirty();
		frm.refresh_field("items");
	}

	async function set_percent(rows, percent) {
		for (const row of rows) {
			const now = num(row.discount_percentage);
			if (now !== percent || (!percent && num(row.discount_amount))) {
				if (now === percent) row.discount_percentage = null; // an amount typed in ERPNext's own row: same percent, but it has to go
				await set(row, "discount_percentage", percent);
			}
		}
	}

	async function set_qty(rows, qty) {
		const percents = rows.map((r) => num(r.discount_percentage));
		for (const row of rows) {
			if (row.lantav_set) await set(row, "lantav_set_qty", qty);
			await set(row, "qty", qty * (num(row.lantav_section_qty) || 1));
		}
		// ERPNext looks its price up again for a new quantity; the discount given here stays
		for (const [n, row] of rows.entries()) if (percents[n]) await set_percent([row], percents[n]);
	}

	// ---------- one discount: on the whole quotation, or per product, never both ----------

	const discount_kind = (doc) => {
		if (num(doc.discount_amount) || num(doc.additional_discount_percentage)) return "overall";
		return (doc.items || []).some((r) => taken_off(r) > 0) ? "product" : "";
	};

	async function set_overall(frm, unit, value) {
		if (value && frm.doc.apply_discount_on !== "Net Total") await frm.set_value("apply_discount_on", "Net Total"); // before GST
		if (unit !== "%" && num(frm.doc.additional_discount_percentage)) await frm.set_value("additional_discount_percentage", 0);
		await frm.set_value(unit === "%" ? "additional_discount_percentage" : "discount_amount", value);
		await frappe.after_ajax();
	}

	async function clear_discount(frm) {
		await set_percent(frm.doc.items || [], 0);
		await set_overall(frm, "%", 0);
		await set_overall(frm, "", 0);
	}

	Object.assign(amv_core.selling, { products_of, add_rows, remove_rows, set_qty, set_percent, discount_kind, set_overall, clear_discount });
})();
