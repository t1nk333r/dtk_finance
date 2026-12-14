// Copyright (c) 2026 Abdulrahman Aloqayli
// SPDX-License-Identifier: MIT

// Shows each row's VAT and Amount + VAT while typing. The server works them out again on
// save (dtk_finance.overrides.expense_claim), and that is what counts.

function dtk_row_vat(frm, cdt, cdn) {
	const row = locals[cdt][cdn];
	const base = frm.doc.approval_status === "Rejected" ? 0 : flt(row.sanctioned_amount);
	// Rounded to the currency precision (System Settings), as on the server.
	const vat = flt((base * flt(row.custom_vat_rate)) / 100, precision("custom_vat_amount", row));
	frappe.model.set_value(cdt, cdn, "custom_vat_amount", vat);
	frappe.model.set_value(
		cdt,
		cdn,
		"custom_amount_with_vat",
		flt(base + vat, precision("custom_amount_with_vat", row))
	);
}

frappe.ui.form.on("Expense Claim Detail", {
	// HRMS copies amount to sanctioned_amount, which fires this.
	sanctioned_amount: dtk_row_vat,
	custom_vat_rate: dtk_row_vat,
});

// GL Preview: the GL lines a submit would post, for a saved draft.
frappe.ui.form.on("Expense Claim", {
	refresh(frm) {
		if (frm.doc.docstatus === 0 && !frm.is_new()) {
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
		callback: (r) => dtk_show_gl_preview(frm, r.message || []),
	});
}

function dtk_show_gl_preview(frm, rows) {
	const currency = erpnext.get_currency(frm.doc.company);
	const money = (v) => (flt(v) ? format_currency(v, currency) : "");
	const esc = (v) => frappe.utils.escape_html(v || "");
	let debit = 0;
	let credit = 0;

	const body = rows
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

	const balanced = Math.abs(debit - credit) < 0.005;
	const html = rows.length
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
		title: __("GL Preview: {0}", [frm.doc.name]),
		size: "extra-large",
		fields: [{ fieldtype: "HTML", fieldname: "preview" }],
	});
	dialog.fields_dict.preview.$wrapper.html(html);
	dialog.show();
}
