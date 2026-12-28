// 0.6.0: the lists behind the page Selling Approvals (amv_selling/approvals.py); the script itself: js/ai_approvals/keep_plain.js
amv_keep_plain("Customer", { lantav_approval: "Waiting for approval" });
for (const doctype of ["Quotation", "Sales Order", "Sales Invoice"]) amv_keep_plain(doctype, { docstatus: "0", owner: null });