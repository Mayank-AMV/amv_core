// 0.6.0: a supplier's bill as the owner approved it (1 Jan 2027, "buying format approved"). Only draws what amv_buying/bill_view.py says; no sums here.
// Used by bill_form.js on ERPNext's own Purchase Invoice.
window.amv_bill_page = (() => {
	const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
	const money = (v) => `${Number(v) < 0 ? "-" : ""}₹${Math.abs(Number(v)).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`; // every amount with its rupee sign
	const short = (v) => Number(v).toLocaleString("en-IN", { maximumFractionDigits: 2 }); // 18,415 and 21,729.7 as in a price list
	const list_price = (v) => (Number(v) % 1 ? money(v) : `₹${short(v)}`);
	const percent = (v) => `${Number(Number(v).toFixed(2))}%`;
	const day = (v) => String(v || "").split("-").reverse().join("-");
	const small = (v) => `<span class="l">${v}</span>`;
	const none = `<span class="l">Not given</span>`;

	const STYLE = `
		.amv-bill { --ink: #1c1c1c; --grey: #6f6f6f; --line: #e7e5e1; --soft: #f6f5f2; --todo: #8a5300; background: #fff; color: var(--ink); font-size: 14px; line-height: 1.45;
			font-variant-numeric: tabular-nums; border: 1px solid var(--line); border-radius: 10px; padding: 26px 28px; container-type: inline-size; }
		.amv-bill h3 { font-size: 20px; font-weight: 600; margin: 0 0 18px; color: var(--ink); }
		.amv-bill .pdf { font-size: 13px; font-weight: 400; margin-left: 14px; }
		.amv-bill .l { display: block; font-size: 11.5px; color: var(--grey); font-weight: 400; }
		.amv-bill .facts { display: flex; flex-wrap: wrap; gap: 14px 30px; margin: 0 0 24px; }
		.amv-bill a { color: var(--ink); text-decoration: underline; text-underline-offset: 3px; }
		.amv-bill input { border: 1px solid var(--line); border-radius: 6px; background: #fff; color: var(--ink); padding: 3px 8px; font-size: 13px; }
		.amv-bill .wide { overflow-x: auto; }
		.amv-bill table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
		.amv-bill th { font-size: 12px; font-weight: 400; color: var(--grey); text-align: right; vertical-align: bottom; padding: 0 0 8px 9px; border-bottom: 1px solid var(--line); }
		.amv-bill td { text-align: right; vertical-align: top; padding: 12px 0 12px 9px; border-bottom: 1px solid var(--line); white-space: nowrap; }
		.amv-bill .lines { min-width: 850px; font-size: clamp(9.5px, 1.05cqi, 12.5px); } .amv-bill .lines th { font-size: .96em; } .amv-bill .lines .l { font-size: .92em; } .amv-bill .lines .one { white-space: nowrap; }
		.amv-bill .lines :is(th, td) { padding-left: 5px; padding-right: 5px; } .amv-bill .lines :is(th, td):not(:first-child) { border-left: 1px solid var(--line); }
		.amv-bill .lines :is(th, td):last-child { padding-right: 0; }
		.amv-bill .lines :is(th, td):nth-child(-n+4) { text-align: left; white-space: normal; }
		.amv-bill :is(th, td):first-child { padding-left: 0; }
		.amv-bill .lines td:first-child { color: var(--grey); } .amv-bill .lines td:nth-child(2) { width: 20%; }
		.amv-bill .lines td:nth-child(3) { width: 19%; }
		.amv-bill .lines td:nth-child(4) { width: 12%; }
		.amv-bill .off { display: block; font-size: 1.28em; font-weight: 600; }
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
		.amv-bill .pays { min-width: 560px; font-size: 13px; margin-bottom: 8px; }
		.amv-bill .pays :is(th, td) { padding: 7px 0 7px 12px; width: 17%; }
		.amv-bill .pays :is(th, td):first-child { text-align: left; white-space: normal; padding-left: 0; width: 49%; }
		.amv-bill .pays input[type="number"] { width: 130px; text-align: right; }
		.amv-bill .pays .big td { font-weight: 600; border-bottom: 0; }
		.amv-bill .how { display: flex; flex-wrap: wrap; gap: 8px 14px; margin-top: 6px; }
		.amv-bill .how[hidden], .amv-bill .how label[hidden] { display: none; }
		.amv-bill .how label { margin: 0; font-weight: 400; }
		.amv-bill .how :is(input, select) { width: 118px; }
		.amv-bill .how [data-pay="account"] { width: 245px; }
		.amv-bill .how [data-pay="mode"] { width: 140px; }
		.amv-bill .pay-it { border: 1px solid var(--ink); border-radius: 6px; background: var(--ink); color: #fff; padding: 4px 16px; }
		.amv-bill .pay-it:disabled { color: #a5a29c; background: #fff; border-color: #cfccc6; }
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
		.amv-bill .also { display: none; }
		@container (max-width: 1120px) { .amv-bill .lines .one { white-space: normal; } }
		@container (max-width: 960px) { .amv-bill .lines { min-width: 0; font-size: 9.5px; } .amv-bill .lines :is(th, td) { padding-left: 4px; padding-right: 4px; } .amv-bill .lines :is(th, td):first-child { padding-left: 0; }
			.amv-bill .lines :is(th, td):last-child { padding-right: 0; } .amv-bill .lines :is(th, td):nth-child(4) { display: none; } .amv-bill .also { display: block; } .amv-bill .lines td:nth-child(-n+3) { overflow-wrap: anywhere; } .amv-bill .lines .one { white-space: normal; } }
		.amv-bill .under { display: none; }
		@container (max-width: 750px) { .amv-bill .lines { min-width: 560px; } .amv-bill .lines :is(th, td):is(:nth-child(6), :nth-child(7), :nth-child(10)) { display: none; } .amv-bill .under { display: block; } }
		@container (max-width: 700px) { .amv-bill h3 { font-size: 17px; } .amv-bill .sum { width: 100%; } }`;

	const packets = (x) => {
		if (!x.packets) return small("No package");
		return small(`${x.packets} package${x.packets > 1 ? "s" : ""}${x.packets > x.qty && !x.packet_codes.length ? ", codes not on bill" : ""}`) + x.packet_codes.map((c) => small(esc(c.code))).join("");
	};

	// every code of a line is shown; the cost stands only where the bill gives it, it is divided in Stock
	const parts = (x) => {
		const all = x.parts.reduce((n, p) => n + p.qty, 0);
		return all ? small(`${all} parts`) + x.parts.map((p) => small(`${p.qty > 1 ? `${p.qty} &times; ` : ""}${esc(p.name)} &middot; ${esc(p.code)}`)).join("") : "";
	};
	const pieces = (x) => x.packet_codes.map((c) => `<span class="l one">${c.name ? `${esc(c.name)} &middot; ` : ""}${esc(c.code)}</span>`).join("");

	// the brand rounds its dealer price to whole rupees, so 18% comes out as 17.99: one decimal is enough
	const discount = (x) => {
		if (x.kind === "Not given" || !x.kind) return none;
		const how = x.kind === "As on the invoice" ? "As on the invoice" : `Dealer ${percent(Number(x.dealer).toFixed(1))}${x.extra ? `<br>Extra ${percent(x.extra)}` : ""}`;
		return `<span class="off">${Number(x.overall).toFixed(2)}%</span>${small(how)}`;
	};

	const line = (x, n) => `<tr><td>${n + 1}</td>
		<td>${esc(x.item)}${x.colour ? small(esc(x.colour)) : ""}${small(esc(x.code))}${parts(x)}${pieces(x)}<span class="l also${x.role === "You decide" ? " todo" : ""}">${esc(x.role)}: ${esc(x.belongs)}</span></td>
		<td>${x.bill_name ? esc(x.bill_name) : none}${small(esc(x.code))}${small(`HSN ${esc(x.hsn)}`)}${x.order ? small(`Order ${esc(x.order)}`) : ""}${packets(x)}</td>
		<td><span class="l${x.role === "You decide" ? " todo" : ""}">${esc(x.role)}</span>${esc(x.belongs)}</td>
		<td>${x.mrp ? money(x.mrp) : none}<span class="l under">${x.cpl ? `CPL ${list_price(x.cpl)}` : ""}${x.dealer_price ? `<br>Dealer ${list_price(x.dealer_price)}` : ""}</span></td><td>${x.cpl ? list_price(x.cpl) : none}</td><td>${x.dealer_price ? list_price(x.dealer_price) : none}</td>
		<td>${discount(x)}</td><td>${short(x.qty)}</td><td>${x.packets || 0}</td>
		<td class="cost">${money(x.cost)}${x.qty > 1 ? small(`${money(x.each)} each`) : ""}</td>
		<td>${money(x.gst)}${small(percent(x.gst_rate))}</td><td>${money(x.total)}</td></tr>`;

	const group = (name, facts) => `<div class="group"><h4>${name}</h4><div class="facts">${facts}</div></div>`;
	const fact = (label, value) => `<div><span class="l">${label}</span>${value}</div>`;

	// How the bill is settled: from the advance, now, and the rest as credit. state: what is typed for Pay now, kept while the page is drawn again.
	const payment = (v, state) => {
		const f = v.foot, who = small(`(${esc(v.supplier)})`), edit = v.draft && v.may_decide;
		const entry = (name) => `<a href="/desk/payment-entry/${encodeURIComponent(name)}" target="_blank" rel="noopener">${esc(name)}</a>`;
		const input = (key, label, type, more = "") => `<label>${small(label)}<input data-pay="${key}" type="${type}" value="${esc(state[key] ?? "")}" ${more}></label>`;
		const row = (cells) => `<tr>${cells.map((x) => `<td>${x}</td>`).join("")}</tr>`;
		const rows = [];
		if (v.draft ? f.advance_now > 0 : f.paid > 0) {
			const used = [...f.payments.map(entry), ...(edit ? [`<a class="by-hand" role="button" tabindex="0">Choose</a>`] : [])].join(" · ");
			rows.push(row([`${esc(f.advance_account)}${who}${used ? small(used) : ""}`, v.draft ? money(f.advance_now) : "",
				edit ? `<input class="use" type="number" step="0.01" min="0" max="${Math.min(f.total, f.advance_now).toFixed(2)}" value="${f.paid.toFixed(2)}" aria-label="From the advance">` : money(f.paid),
				v.draft ? money(f.advance_left) : ""]));
		}
		f.paid_by.forEach((p) => rows.push(row([`${esc(p.account)}${who}${small(entry(p.name))}`, "", money(p.amount), ""])));
		if (v.pay)
			rows.push(row([`Pay now<div class="how" hidden><label>${small("Mode")}<select data-pay="mode"><option value=""></option>${v.pay.modes.map(([name]) => `<option ${name === state.mode ? "selected" : ""}>${esc(name)}</option>`).join("")}</select></label>
				<label>${small("Paid from")}<select data-pay="account"></select></label>${input("number", "Number", "text", 'maxlength="140"')}${input("date", "Date", "date", `max="${esc(v.pay.today)}"`)}</div>`, "",
				`<input data-pay="amount" type="number" step="0.01" min="0" max="${f.to_pay.toFixed(2)}" value="${esc(state.amount ?? "")}" placeholder="0.00" aria-label="Pay now">`,
				v.draft ? "" : `<button type="button" class="pay-it" disabled>Pay</button>`]));
		const due = f.due.filter(([d]) => d).map(([d]) => day(d)).join(", ");
		rows.push(row([`${esc(f.payable_account)}${who}${f.terms || due ? small([esc(f.terms), due && `due ${due}`].filter(Boolean).join(" · ")) : ""}`, "", `<span class="rest">${money(f.to_pay)}</span>`, ""]));
		return `<table class="pays"><thead><tr><th>Account</th><th>${v.draft ? "Available" : ""}</th><th>Amount</th><th>${v.draft ? "Left" : ""}</th></tr></thead><tbody>${rows.join("")}
			<tr class="big"><td>Total</td><td></td><td>${money(f.total)}</td><td></td></tr></tbody></table>`;
	};

	// Pay now, while it is typed: what is still missing, what is left as credit, and what the approval will do
	const follow = (place, v, state) => {
		const at = (what) => place.querySelector(what), field = (key) => at(`[data-pay="${key}"]`), f = v.foot;
		const kind_of = (mode) => (v.pay.modes.find(([name]) => name === mode) || [])[1];
		const update = () => {
			for (const key of ["amount", "mode", "number", "date"]) state[key] = field(key).value;
			const fits = v.pay.accounts.filter(([, , type]) => !["Cash", "Bank"].includes(kind_of(state.mode)) || type === kind_of(state.mode));
			if (!fits.some(([name]) => name === state.account)) state.account = state.mode && fits.length === 1 ? fits[0][0] : "";
			field("account").innerHTML = ['<option value=""></option>', ...fits.map(([name, label]) => `<option value="${esc(name)}" ${name === state.account ? "selected" : ""}>${esc(label)}</option>`)].join("");
			const amount = Math.round(Number(state.amount || 0) * 100) / 100, rest = Math.round((f.to_pay - amount) * 100) / 100;
			const [, label, type] = v.pay.accounts.find(([name]) => name === state.account) || [];
			const wrong = amount < 0 || rest < 0 || !field("amount").checkValidity();
			at(".how").hidden = !(amount > 0);
			field("number").closest("label").hidden = type === "Cash";
			at(".rest").textContent = wrong ? "Too much" : money(rest);
			at(".rest").classList.toggle("todo", wrong);
			const ready = !wrong && (!amount || (state.mode && state.account && state.date && state.date <= v.pay.today && (type === "Cash" || state.number.trim())));
			if (at(".yes")) at(".yes").disabled = !ready || v.stop.length > 0;
			if (at(".pay-it")) at(".pay-it").disabled = !ready || !amount;
			const result = at('[data-group="Payment"]');
			if (result) {
				const [, given] = v.changes.find(([name]) => name === "Payment") || [, []], who = `\n(${v.supplier})`;
				const rows = amount > 0 && !wrong ? [...given.slice(0, f.advance_now > 0 ? 1 : 0), [`${label || "Pay now"}${who}`, "–", `− ${money(amount)}`], ...(rest ? [[`${f.payable_account}${who}`, "–", money(rest)]] : [])] : given;
				result.innerHTML = group_rows("Payment", rows);
			}
			state.ready = ready && amount > 0 ? { mode: state.mode, account: state.account, label, amount, number: type === "Cash" ? "" : state.number.trim(), date: state.date, open: f.to_pay } : null;
		};
		place.querySelectorAll("[data-pay]").forEach((x) => x.addEventListener("input", () => {
			if (x.dataset.pay === "account") state.account = x.value;
			update();
		}));
		update();
	};

	const group_rows = (name, rows) => `<tr><th colspan="3" scope="rowgroup">${esc(name)}</th></tr>${rows.map((c) => `<tr>${c.map((x) => String(x).split("\n")).map(([x, below]) => `<td>${esc(x)}${below ? small(esc(below)) : ""}</td>`).join("")}</tr>`).join("")}`;

	// v: the answer of bill_view.py
	const html = (v, state = {}) => {
		const f = v.foot;
		const half = f.taxes.length && f.gst_rate ? ` ${percent(f.gst_rate / f.taxes.length)}` : "";
		const pdf = v.pdf ? `<a href="${esc(encodeURI(v.pdf))}" target="_blank" rel="noopener">Open PDF</a>` : `<span class="todo">PDF missing</span>`;
		const received = v.draft ? `<input type="date" class="received" value="${esc(v.received_on)}" min="${esc(v.bill_date)}" aria-label="Date received">` : day(v.received_on);
		return `<style>${STYLE}</style><div class="amv-bill">
			<h3>${esc(v.bill_no)}<span class="pdf">${pdf}</span></h3>
			${v.sent_back ? `<p class="todo">Sent back: ${esc(v.sent_back)}</p>` : ""}
			<div class="facts">${fact("Supplier", esc(v.supplier))}${fact("Bill date", day(v.bill_date))}${fact("Order", v.orders.map(esc).join(", ") || none)}
				${fact("IRN", v.irn ? `<span title="${esc(v.irn)}">${esc(v.irn.slice(0, 12))}…</span>` : none)}${fact("Received", received)}</div>
			<div class="wide"><table class="lines"><thead><tr><th>No.</th><th>Item</th><th>Item name on bill</th><th>Product / part of</th><th>MRP</th><th>CPL</th><th>Dealer<br>price</th>
				<th>Discount</th><th>Qty</th><th>Packages</th><th>Cost</th><th>GST</th><th>Total</th></tr></thead><tbody>${v.lines.map(line).join("")}</tbody></table></div>
			<div class="end">${group("Stock", fact("Items", v.lines.length) + fact("Qty", short(f.pieces)) + fact("Packages", f.packages))}
				<table class="sum"><tbody>${f.list_price === null ? "" : `<tr><td>CPL</td><td>${money(f.list_price)}</td></tr><tr><td>Discount ${f.off_cpl.toFixed(2)}%</td><td>− ${money(f.off_amount)}</td></tr>`}
				<tr class="cost"><td>Cost</td><td>${money(f.cost)}</td></tr>${f.taxes.map(([name, amount]) => `<tr><td>${esc(name)}${half}</td><td>${money(amount)}</td></tr>`).join("")}
				<tr class="big"><td>Total</td><td>${money(f.total)}</td></tr></tbody></table></div>
			<h4>Payment</h4><div class="wide">${payment(v, state)}</div>
			${v.waiting ? `<p class="checked">Checked: ${v.checks.map(esc).join(" · ")}</p>` : ""}
			${[...v.look, ...(v.waiting ? v.stop : [])].length ? `<ul class="look">${[...v.look, ...(v.waiting ? v.stop : [])].map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}
			${v.changes.length ? `<table class="after"><thead><tr><th>On approval</th><th>Now</th><th>After</th></tr></thead>${v.changes.map(([name, rows]) => `<tbody data-group="${esc(name)}">${group_rows(name, rows)}</tbody>`).join("")}</table>` : ""}
			${v.waiting && v.may_decide ? `<div class="decide"><button type="button" class="yes" ${v.stop.length ? "disabled" : ""}>Approve</button><button type="button" class="back">Send back</button>
				<input class="why" hidden aria-label="Reason" placeholder="Reason"></div>` : ""}</div>`;
	};

	// on: {approve(pay or null), pay(pay), send_back(reason), received(date), use_advance(amount), by_hand(), state}
	const draw = (place, v, on) => {
		const state = on.state || {};
		if (v.pay) state.date = state.date || v.pay.today;
		place.innerHTML = html(v, state);
		const at = (what) => place.querySelector(what);
		at(".received")?.addEventListener("change", (e) => on.received(e.target.value));
		at(".use")?.addEventListener("change", (e) => e.target.reportValidity() && on.use_advance(Number(e.target.value || 0)));
		at(".pay-it")?.addEventListener("click", () => on.pay(state.ready));
		if (v.pay) follow(place, v, state);
		at(".by-hand")?.addEventListener("click", () => on.by_hand());
		at(".by-hand")?.addEventListener("keydown", (e) => e.key === "Enter" && on.by_hand());
		const why = at(".why"), back = at(".back");
		if (!why) return;
		at(".yes").addEventListener("click", () => on.approve(state.ready || null));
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
