// 0.6.0: a printed page shown on the screen, for the quotation page (live, while it is made) and the tab Preview (as saved).
// the first ; is needed: Frappe joins the scripts of all apps, and the one before may end without it
;(() => {
	frappe.provide("amv_core.selling");
	const PAGE = 800, WIDE = 1150; // a printed A4 page with its margins, in pixels; WIDE lies on its side

	const html_of = (out) => {
		const css = frappe.urllib.get_base_url() + frappe.assets.bundled_asset("print.bundle.css", frappe.utils.is_rtl());
		return `<!DOCTYPE html><html><head><meta charset="utf-8"><link href="${css}" rel="stylesheet"><style>${out.style || ""}</style>
			<style>body { margin: 0; overflow: hidden; }</style></head>
			<body><div class="print-format-gutter"><div class="print-format">${out.html || ""}</div></div></body></html>`;
	};

	// as high as the page in it, and in a narrow place smaller as a whole
	function fit(frame, wide) {
		const page = frame.contentDocument && frame.contentDocument.documentElement;
		if (!page || !frame.offsetWidth) return;
		page.style.zoom = Math.min(1, frame.offsetWidth / (wide ? WIDE : PAGE));
		frame.style.height = "0";
		frame.style.height = Math.ceil(frame.contentDocument.body.getBoundingClientRect().height) + "px";
	}

	amv_core.selling.print_sheet = (out, wide) => {
		// a frame of its own keeps the print's styles away from the form; no script runs in it
		const frame = $('<iframe sandbox="allow-same-origin" style="width: 100%; border: 0; display: block">').get(0);
		let width = 0;
		frame.onload = () => fit(frame, wide);
		// again when the tab opens or the window changes
		new ResizeObserver(() => {
			if (frame.offsetWidth !== width) {
				width = frame.offsetWidth;
				fit(frame, wide);
			}
		}).observe(frame);
		frame.srcdoc = html_of(out);
		return frame;
	};
})();
