// 0.6.0: a supplier's bill as the owner approved it (1 Jan 2027, "buying format approved"). Only draws what amv_buying/bill_view.py says; no sums here.
// Used by bill_form.js on ERPNext's own Purchase Invoice.
window.amv_bill_page = (() => {
	const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
	const money = (v) => Number(v).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
	const short = (v) => Number(v).toLocaleString("en-IN", { maximumFractionDigits: 2 }); // 18,415 and 21,729.7 as in a price list
	const list_price = (v) => (Number(v) % 1 ? money(v) : short(v));
	const percent = (v) => `${Number(Number(v).toFixed(2))}%`;
	const day = (v) => String(v || "").split("-").reverse().join("-");
	const small = (v) => `<span class="l">${v}</span>`;
	const none = `<span class="l">Not given</span>`;

	const STYLE = `
		.amv-bill { --ink: #1c1c1c; --grey: #6f6f6f; --line: #e7e5e1; --soft: #f6f5f2; --todo: #8a5300; background: #fff; color: var(--ink); font-size: 14px; line-height: 1.45;
			font-variant-numeric: tabular-nums; border: 1px solid var(--line); border-radius: 10px; padding: 26px 28px; container-type: inline-size; }
		.amv-bill h3 { font-size: 20px; font-weight: 600; margin: 0 0 18px; color: var(--ink); }
		.amv-bill .l { display: block; font-size: 11.5px; color: var(--grey); font-weight: 400; }
		.amv-bill .facts { display: flex; flex-wrap: wrap; gap: 14px 30px; margin: 0 0 24px; }
		.amv-bill a { color: var(--ink); text-decoration: underline; text-underline-offset: 3px; }
		.amv-bill input { border: 1px solid var(--line); border-radius: 6px; background: #fff; color: var(--ink); padding: 3px 8px; font-size: 13px; }
		.amv-bill .wide { overflow-x: auto; }
		.amv-bill table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
		.amv-bill th { font-size: 12px; font-weight: 400; color: var(--grey); text-align: right; vertical-align: bottom; padding: 0 0 8px 9px; border-bottom: 1px solid var(--line); }
		.amv-bill td { text-align: right; vertical-align: top; padding: 12px 0 12px 9px; border-bottom: 1px solid var(--line); white-space: nowrap; }
		.amv-bill .lines { min-width: 790px; }
		.amv-bill .lines :is(th, td):nth-child(-n+2) { text-align: left; white-space: normal; }
		.amv-bill :is(th, td):first-child { padding-left: 0; }
		.amv-bill .lines td:first-child { width: 24%; }
		.amv-bill .lines td:nth-child(2) { width: 15%; }
		.amv-bill .off { display: block; font-size: 16px; font-weight: 600; }
		.amv-bill .cost { font-weight: 600; }
		.amv-bill .todo { color: var(--todo); }
		.amv-bill summary { cursor: pointer; list-style: none; }
		.amv-bill summary::-webkit-details-marker { display: none; }
		.amv-bill summary::after { content: " +"; }
		.amv-bill details[open] summary::after { content: " \\2013"; }
		.amv-bill .end { display: flex; flex-wrap: wrap; align-items: flex-start; justify-content: space-between; gap: 24px; margin-top: 20px; }
		.amv-bill .group { margin-bottom: 18px; }
		.amv-bill .group .facts { margin: 0; }
		.amv-bill h4, .amv-bill .after th[scope="rowgroup"] { font-size: 13px; font-weight: 600; color: var(--ink); }
		.amv-bill h4 { margin: 0 0 6px; }
		.amv-bill .after th[scope="rowgroup"] { padding-top: 16px; }
		.amv-bill select { border: 1px solid var(--line); border-radius: 6px; background: #fff; color: var(--ink); padding: 3px 8px; font-size: 13px; }
		.amv-bill .sum { width: 270px; font-size: 13px; }
		.amv-bill .sum td { border: 0; padding: 4px 0; }
		.amv-bill .sum td:first-child { text-align: left; color: var(--grey); }
		.amv-bill .sum .cost td { border-top: 1px solid var(--line); font-weight: 600; color: var(--ink); }
		.amv-bill .sum .big td { border-top: 1px solid var(--ink); padding-top: 10px; font-weight: 600; font-size: 15px; color: var(--ink); }
		.amv-bill .checked { font-size: 13px; color: var(--grey); margin: 22px 0 8px; }
		.amv-bill .look { font-size: 13px; color: var(--todo); margin: 0 0 8px; padding-left: 18px; }
		.amv-bill .after { margin-top: 18px; }
		.amv-bill .after :is(th, td) { font-size: 13px; padding-top: 7px; padding-bottom: 7px; white-space: normal; text-align: left; width: 30%; }
		.amv-bill .after :is(th, td):first-child { width: 40%; }
		.amv-bill .after td:nth-child(2) { color: var(--grey); }
		.amv-bill .decide { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 16px; }
		.amv-bill .decide button { border: 1px solid #cfccc6; border-radius: 6px; background: #fff; color: var(--ink); padding: 6px 18px; }
		.amv-bill .decide .yes { background: var(--ink); border-color: var(--ink); color: #fff; }
		.amv-bill .decide button:disabled { color: #a5a29c; background: #fff; border-color: #cfccc6; cursor: default; }
		.amv-bill .decide input { flex: 1 1 220px; padding: 6px 10px; }
		@container (max-width: 1000px) { .amv-bill .lines { font-size: 11.5px; } .amv-bill .lines th { font-size: 11px; } .amv-bill .lines .l { font-size: 10.5px; } .amv-bill .lines .off { font-size: 13.5px; }
			.amv-bill .lines :is(th, td):not(:first-child) { padding-left: 7px; } .amv-bill .lines td:first-child { width: 21%; } .amv-bill .lines td:nth-child(2) { width: 13%; } }
		@container (max-width: 700px) { .amv-bill h3 { font-size: 17px; } .amv-bill .sum { width: 100%; } }`;

	const packets = (x) => {
		if (!x.packets) return small("No package");
		const words = `${x.packets} package${x.packets > 1 ? "s" : ""}`;
		return x.packet_codes.length ? `<details><summary class="l">${words}</summary>${small(x.packet_codes.map(esc).join("<br>"))}</details>` : small(words);
	};

	// the brand rounds its dealer price to whole rupees, so 18% comes out as 17.99: one decimal is enough
	const discount = (x) => {
		if (x.kind === "Not given" || !x.kind) return none;
		const how = x.kind === "As on the invoice" ? "As on the invoice" : `Dealer ${percent(Number(x.dealer).toFixed(1))}${x.extra ? `<br>Extra ${percent(x.extra)}` : ""}`;
		return `<span class="off">${Number(x.overall).toFixed(2)}%</span>${small(how)}`;
	};

	const line = (x) => `<tr>
		<td>${esc(x.item)}${small(esc(x.code))}${small(`HSN ${esc(x.hsn)}`)}${x.order ? small(`Order ${esc(x.order)}`) : ""}${packets(x)}</td>
		<td><span class="l${x.role === "You decide" ? " todo" : ""}">${esc(x.role)}</span>${esc(x.belongs)}</td>
		<td>${x.mrp ? money(x.mrp) : none}</td><td>${x.cpl ? list_price(x.cpl) : none}</td><td>${x.dealer_price ? list_price(x.dealer_price) : none}</td>
		<td>${discount(x)}</td><td>${short(x.qty)}</td>
		<td class="cost">${money(x.cost)}${x.qty > 1 ? small(`${money(x.each)} each`) : ""}</td>
		<td>${money(x.gst)}${small(percent(x.gst_rate))}</td><td>${money(x.total)}</td></tr>`;

	const group = (name, facts) => `<div class="group"><h4>${name}</h4><div class="facts">${facts}</div></div>`;
	const fact = (label, value) => `<div><span class="l">${label}</span>${value}</div>`;

	// v: the answer of bill_view.py
	const html = (v) => {
		const f = v.foot;
		const half = f.taxes.length && f.gst_rate ? ` ${percent(f.gst_rate / f.taxes.length)}` : "";
		const pdf = v.pdf ? `<a href="${esc(encodeURI(v.pdf))}" target="_blank" rel="noopener">Open PDF</a>` : `<span class="todo">Missing</span>`;
		const received = v.draft ? `<input type="date" class="received" value="${esc(v.received_on)}" min="${esc(v.bill_date)}" aria-label="Date received">` : day(v.received_on);
		const choice = `<select class="settle" aria-label="Account"><option value="1" ${f.from_advance ? "selected" : ""}>${esc(f.advance_account)}</option><option value="0" ${f.from_advance ? "" : "selected"}>${esc(f.payable_account)} (pay later)</option></select>`;
		return `<style>${STYLE}</style><div class="amv-bill">
			<h3>${esc(v.bill_no)}</h3>
			${v.sent_back ? `<p class="todo">Sent back: ${esc(v.sent_back)}</p>` : ""}
			<div class="facts">${fact("Supplier", esc(v.supplier))}${fact("Bill date", day(v.bill_date))}${fact("Order", v.orders.map(esc).join(", ") || none)}${fact("Bill", pdf)}
				${fact("IRN", v.irn ? `<span title="${esc(v.irn)}">${esc(v.irn.slice(0, 12))}…</span>` : none)}${fact("Received", received)}</div>
			<div class="wide"><table class="lines"><thead><tr><th>Item</th><th>Product</th><th>MRP</th><th>CPL</th><th>Dealer<br>price</th>
				<th>Discount</th><th>Qty</th><th>Cost</th><th>GST</th><th>Total</th></tr></thead><tbody>${v.lines.map(line).join("")}</tbody></table></div>
			<div class="end">${group("Stock", fact("Items", short(f.pieces)) + fact("Packages", f.packages) + (f.weight ? fact("Weight", `${short(f.weight)} kg`) : ""))}
				<table class="sum"><tbody>${f.list_price === null ? "" : `<tr><td>CPL</td><td>${money(f.list_price)}</td></tr><tr><td>Discount ${f.off_cpl.toFixed(2)}%</td><td>− ${money(f.off_amount)}</td></tr>`}
				<tr class="cost"><td>Cost</td><td>${money(f.cost)}</td></tr>${f.taxes.map(([name, amount]) => `<tr><td>${esc(name)}${half}</td><td>${money(amount)}</td></tr>`).join("")}
				<tr class="big"><td>Total</td><td>₹${money(f.total)}</td></tr></tbody></table></div>
			${group("Payment", (v.draft ? fact("Account", choice) : "") + fact("Supplier", esc(v.supplier)) + (f.payments.length ? fact("Payment entry", f.payments.map((p) => `<a href="/desk/payment-entry/${encodeURIComponent(p)}" target="_blank" rel="noopener">${esc(p)}</a>`).join(", ")) : "") + (v.draft && v.may_decide ? fact("By hand", `<a class="by-hand" role="button" tabindex="0">Choose</a>`) : "") + fact("From advance", money(f.paid)) + fact("Payable", money(f.to_pay)) + (f.terms ? fact("Terms", esc(f.terms)) : "")
				+ f.due.filter(([d]) => d).map(([d, amount]) => fact(f.due.length > 1 ? `Due ${day(d)}` : "Due", f.due.length > 1 ? money(amount) : day(d))).join("") + fact("Advance left", money(f.advance_left)))}
			${v.waiting ? `<p class="checked">Checked: ${v.checks.map(esc).join(" · ")}</p>` : ""}
			${[...v.look, ...(v.waiting ? v.stop : [])].length ? `<ul class="look">${[...v.look, ...(v.waiting ? v.stop : [])].map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}
			${v.changes.length ? `<table class="after"><thead><tr><th>On approval</th><th>Now</th><th>After</th></tr></thead>${v.changes.map(([name, rows]) => `<tbody><tr><th colspan="3" scope="rowgroup">${esc(name)}</th></tr>${rows.map((c) => `<tr>${c.map((x) => String(x).split("\n")).map(([x, below]) => `<td>${esc(x)}${below ? small(esc(below)) : ""}</td>`).join("")}</tr>`).join("")}</tbody>`).join("")}</table>` : ""}
			${v.waiting && v.may_decide ? `<div class="decide"><button type="button" class="yes" ${v.stop.length ? "disabled" : ""}>Approve</button><button type="button" class="back">Send back</button>
				<input class="why" hidden aria-label="Reason" placeholder="Reason"></div>` : ""}</div>`;
	};

	// on: {approve(), send_back(reason), received(date), settle(from the advance?), by_hand()}
	const draw = (place, v, on) => {
		place.innerHTML = html(v);
		const at = (what) => place.querySelector(what);
		at(".received")?.addEventListener("change", (e) => on.received(e.target.value));
		at(".settle")?.addEventListener("change", (e) => on.settle(e.target.value === "1"));
		at(".by-hand")?.addEventListener("click", () => on.by_hand());
		at(".by-hand")?.addEventListener("keydown", (e) => e.key === "Enter" && on.by_hand());
		const why = at(".why"), back = at(".back");
		if (!why) return;
		at(".yes").addEventListener("click", () => on.approve());
		why.addEventListener("input", () => (back.disabled = !why.value.trim()));
		back.addEventListener("click", () => {
			if (!why.hidden) return on.send_back(why.value.trim());
			why.hidden = false;
			why.focus();
			back.disabled = true;
		});
	};

	return { draw, html };
})();
