// Copyright (c) 2026 Abdulrahman Aloqayli
// SPDX-License-Identifier: MIT

// Shows each row's VAT and Amount + VAT, and the claim's VAT total, while typing. The server
// works them out again on save (dtk_finance.overrides.expense_claim), and that is what counts.

function dtk_round(value, field, doc) {
	// Round the product to 12 digits first, as Frappe's server-side rounding does.
	return flt(flt(value, 12), precision(field, doc));
}

function dtk_update_vat(frm) {
	const rejected = frm.doc.approval_status === "Rejected";
	let total_vat = 0;
	(frm.doc.expenses || []).forEach((row) => {
		const base = rejected ? 0 : flt(row.sanctioned_amount);
		const vat = dtk_round((base * flt(row.custom_vat_rate)) / 100, "custom_vat_amount", row);
		row.custom_vat_amount = vat;
		row.custom_amount_with_vat = dtk_round(base + vat, "custom_amount_with_vat", row);
		total_vat += vat;
	});
	frm.doc.total_taxes_and_charges = dtk_round(total_vat, "total_taxes_and_charges", frm.doc);
	frm.refresh_field("expenses");
	frm.trigger("calculate_grand_total");
}

function dtk_update_vat_later(frm) {
	// HRMS's own handler sends the claim to the server (get_taxes); its reply carries the old VAT
	// figures back into the form, so recalculate after it.
	frappe.after_ajax(() => dtk_update_vat(frm));
}

frappe.ui.form.on("Expense Claim Detail", {
	// HRMS copies amount to sanctioned_amount, which fires this.
	sanctioned_amount: dtk_update_vat_later,
	custom_vat_rate: dtk_update_vat_later,
	expenses_remove: dtk_update_vat_later,
});

frappe.ui.form.on("Expense Claim", {
	approval_status: dtk_update_vat_later,

	refresh(frm) {
		// GL Preview: the GL lines a submit would post, for a saved draft.
		if (frm.doc.docstatus === 0 && !frm.is_new() && frappe.model.can_submit("Expense Claim")) {
			frm.add_custom_button(__("GL Preview"), () => dtk_gl_preview(frm));
		}
	},
});

function dtk_gl_preview(frm) {
	if (frm.is_dirty()) {
		frappe.msgprint(__("Save the claim first: the preview shows the saved claim."));
		return;
	}
	frappe.call({
		type: "GET",
		method: "dtk_finance.gl_preview.get_expense_claim_gl_preview",
		args: { name: frm.doc.name },
		freeze: true,
		callback: (r) => r.message && dtk_show_gl_preview(frm, r.message),
	});
}

function dtk_show_gl_preview(frm, { lines, warnings }) {
	const currency = erpnext.get_currency(frm.doc.company);
	const money = (v) => (flt(v) ? format_currency(v, currency) : "");
	const esc = (v) => frappe.utils.escape_html(v || "");
	let debit = 0;
	let credit = 0;

	const body = lines
		.map((d) => {
			debit += flt(d.debit);
			credit += flt(d.credit);
			const party = d.party ? `${esc(d.party_type)}: ${esc(d.party)}` : "";
			return `<tr>
				<td>${esc(d.account)}</td>
				<td class="text-right">${money(d.debit)}</td>
				<td class="text-right">${money(d.credit)}</td>
				<td>${party}</td>
				<td>${esc(d.project)}</td>
				<td>${esc(d.cost_center)}</td>
				<td>${esc(d.remarks)}</td>
			</tr>`;
		})
		.join("");

	const balanced = Math.abs(debit - credit) < 0.00005;
	const notes = (warnings || [])
		.map((w) => `<div class="alert alert-warning small mb-2">${esc(w)}</div>`)
		.join("");
	const table = lines.length
		? `<div class="mb-3">
				<span class="indicator-pill ${balanced ? "green" : "red"}">
					${balanced ? __("Balanced") : __("Not balanced")}
				</span>
			</div>
			<div class="table-responsive">
			<table class="table table-bordered table-sm">
				<thead><tr>
					<th>${__("Account")}</th>
					<th class="text-right">${__("Debit")}</th>
					<th class="text-right">${__("Credit")}</th>
					<th>${__("Party")}</th>
					<th>${__("Project")}</th>
					<th>${__("Cost Center")}</th>
					<th>${__("Remarks")}</th>
				</tr></thead>
				<tbody>${body}</tbody>
				<tfoot><tr class="font-weight-bold">
					<td>${__("Total")}</td>
					<td class="text-right">${money(debit)}</td>
					<td class="text-right">${money(credit)}</td>
					<td colspan="4"></td>
				</tr></tfoot>
			</table>
			</div>`
		: `<p class="text-muted">${__("Nothing to post: the sanctioned amount is 0.")}</p>`;

	const dialog = new frappe.ui.Dialog({
		title: __("GL Preview: {0}", [esc(frm.doc.name)]),
		size: "extra-large",
		fields: [{ fieldtype: "HTML", fieldname: "preview" }],
	});
	dialog.fields_dict.preview.$wrapper.html(notes + table);
	dialog.show();
}
